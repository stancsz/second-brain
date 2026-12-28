#!/usr/bin/env python3
"""Canonical local store helpers.

The OKF Markdown Bundle is authoritative. SQLite remains the fast working index,
but every successful user-facing mutation must flush the current database into
its paired Bundle before the operation is reported as durable.
"""

from __future__ import annotations

import os
import json
import hashlib
import sqlite3
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path


DEFAULT_DB_PATH = Path.home() / ".secondbrain" / "brain.db"
DEFAULT_BUNDLE_PATH = Path.home() / ".secondbrain" / "okf"
DIRTY_MARKER = ".secondbrain-dirty"
DIRTY_CONFLICT = "an external edit interrupted the canonical write\n"
SYNC_MARKER = ".secondbrain-sync"
PAIR_STATE = ".secondbrain-state.json"
PAIR_STATE_FORMAT = "secondbrain-pair-state-v1"
LOCK_TIMEOUT_SECONDS = 30.0
BODY_CORRECTION_SCAN_LIMIT = 4 * 1024 * 1024
SCAN_WORKERS = 6
SCAN_BATCH_SIZE = 24
SCAN_PREFIX_SIZE = 4097
_LOCK_STATE = threading.local()
_SCAN_POOL = None
_SCAN_POOL_LOCK = threading.Lock()


class CanonicalStoreError(RuntimeError):
    """The paired SQLite/Bundle state cannot be opened or reconciled safely."""


class BundlePairMismatch(CanonicalStoreError):
    """The bytes written/read from a Bundle do not represent the working DB."""


class _BundleSnapshotTooLarge(Exception):
    """The requested byte snapshot exceeds its working-memory budget."""


def _clean_env(name: str) -> str | None:
    value = os.environ.get(name, "").strip()
    return value or None


def resolve_db_path(explicit: str | os.PathLike[str] | None = None) -> Path:
    """Resolve the working SQLite index without creating it."""
    value = explicit if explicit is not None else _clean_env("SECONDBRAIN_DB")
    return Path(value).expanduser() if value is not None else DEFAULT_DB_PATH


def resolve_bundle_path(
    db_path: str | os.PathLike[str],
    explicit: str | os.PathLike[str] | None = None,
) -> Path:
    """Resolve the Bundle paired with ``db_path``.

    The default brain uses ``~/.secondbrain/okf``. A custom database gets an
    isolated ``<db-stem>.okf`` sibling unless ``SECONDBRAIN_BUNDLE`` or an
    explicit path selects a different Bundle. This prevents tests and alternate
    brains from silently overwriting the default user's canonical files.
    """
    value = explicit if explicit is not None else _clean_env("SECONDBRAIN_BUNDLE")
    if value is not None:
        return Path(value).expanduser()

    db = Path(db_path).expanduser()
    try:
        is_default = db.resolve(strict=False) == DEFAULT_DB_PATH.resolve(strict=False)
    except OSError:
        is_default = db.absolute() == DEFAULT_DB_PATH.absolute()
    if is_default:
        return DEFAULT_BUNDLE_PATH
    return Path(str(db) + ".okf")


def open_brain(
    db_path: str | os.PathLike[str] | None = None,
    bundle_path: str | os.PathLike[str] | None = None,
    *,
    _verify_pair: bool = True,
    read_pair=None,
):
    """Open the working index, rebuilding it after a local wipe when possible."""
    from brain import SecondBrain

    database = resolve_db_path(db_path)
    canonical = resolve_bundle_path(database, bundle_path)
    import bundle
    for path in (_marker_path(canonical), _state_path(canonical)):
        bundle._check_windows_path(path)
        bundle._check_windows_path(path.with_name(path.name + f".tmp-{os.getpid()}"))
    bundle._check_windows_path(canonical.with_name(canonical.name + ".lock"))
    if database.exists():
        brain = SecondBrain(database)
        try:
            with bundle_lock(canonical):
                if _sync_marker_path(canonical).exists():
                    # A sync marker explicitly transfers authority to Markdown.
                    # Rebuild the disposable projection on the next open; this
                    # makes a crash between rebuild/receipt cleanup recoverable
                    # without allowing stale SQLite to overwrite pulled files.
                    brain.close()
                    import bundle

                    rebuilt = bundle.rebuild(canonical, database)
                    finish_sync(rebuilt, canonical)
                    return rebuilt
                # The dirty marker is the durable record of an interrupted
                # write-through. Recover it before comparing the old receipt.
                if _marker_path(canonical).exists():
                    _flush_locked(brain, canonical)
                state = _read_pair_state(canonical)
                if (
                    canonical.is_dir()
                    and state is None
                    and _bundle_has_concepts(canonical)
                ):
                    raise CanonicalStoreError(
                        "both the working database and an unpaired Bundle contain data; "
                        "refusing to guess which is newer. Back up both, then rebuild or "
                        "export explicitly."
                    )
                if (_verify_pair and state is not None
                        and state != _pair_state(brain, canonical, read_pair)):
                    raise CanonicalStoreError(
                        "the working database and canonical Bundle are out of sync; "
                        "refusing to overwrite either. Restore the paired database or "
                        "rebuild it from a verified Bundle."
                    )
        except BaseException:
            brain.close()
            raise
        return brain
    if canonical.is_dir() and _bundle_has_concepts(canonical):
        with bundle_lock(canonical):
            if _sync_marker_path(canonical).exists():
                import bundle

                rebuilt = bundle.rebuild(canonical, database)
                finish_sync(rebuilt, canonical)
                return rebuilt
            if _marker_path(canonical).exists():
                raise CanonicalStoreError(
                    "the working database is missing and its Bundle has an incomplete "
                    "export marker; restore a verified snapshot or the paired database"
                )
            # Reject unknown state formats before replacing them. Missing state
            # is accepted for legacy Bundles and regenerated after rebuild.
            _read_pair_state(canonical)
            import bundle

            brain = bundle.rebuild(canonical, database)
            _write_pair_state(brain, canonical)
        return brain
    return SecondBrain(database)


def flush_bundle(brain, bundle_path: str | os.PathLike[str] | None = None) -> dict:
    """Incrementally materialize a committed brain into its canonical Bundle.

    Importing ``bundle`` lazily keeps the data layer free of a circular import:
    ``bundle.py`` itself imports :class:`SecondBrain` for rebuild operations.
    """
    import bundle

    destination = resolve_bundle_path(brain.db_path, bundle_path)
    return bundle.export(brain, destination)


@contextmanager
def bundle_lock(bundle_path: Path, timeout: float = LOCK_TIMEOUT_SECONDS):
    """Serialize writers to one Bundle; OS locks are released after a crash."""
    bundle_path = Path(bundle_path)
    lock_path = bundle_path.with_name(bundle_path.name + ".lock")
    lock_key = str(lock_path.resolve(strict=False)).casefold()
    held = getattr(_LOCK_STATE, "held", set())
    if lock_key in held:
        yield
        return
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = lock_path.open("a+b")
    handle.seek(0, os.SEEK_END)
    if handle.tell() == 0:
        handle.write(b"0")
        handle.flush()
    handle.seek(0)
    started = time.monotonic()
    acquired = False
    try:
        while not acquired:
            try:
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
            except (BlockingIOError, OSError):
                if time.monotonic() - started >= timeout:
                    raise TimeoutError(
                        f"timed out waiting for canonical Bundle writer: {bundle_path}"
                    )
                time.sleep(0.05)
        _LOCK_STATE.held = held | {lock_key}
        yield
    finally:
        if acquired:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        _LOCK_STATE.held = held
        handle.close()


def _marker_path(bundle_path: Path) -> Path:
    return bundle_path / DIRTY_MARKER


def _sync_marker_path(bundle_path: Path) -> Path:
    return bundle_path / SYNC_MARKER


def _state_path(bundle_path: Path) -> Path:
    return bundle_path / PAIR_STATE


def _bundle_has_concepts(bundle_path: Path) -> bool:
    """Return whether a Bundle contains managed Concept Markdown."""
    for path in bundle_path.rglob("*.md"):
        relative = path.relative_to(bundle_path)
        posix = relative.as_posix()
        if (
            ".git" not in relative.parts
            and path.name not in {"index.md", "log.md"}
            and not posix.endswith(".conflict.md")
        ):
            return True
    return False


def _hash_rows(digest, table: str, rows: list[dict[str, object]]) -> None:
    digest.update(table.encode("ascii") + b"\0")
    for row in rows:
        encoded = json.dumps(
            row, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)


def _database_state(brain) -> dict[str, object]:
    """Hash the rebuild-stable meaning of the SQLite projection.

    Projection-only identifiers and timestamps (tag/relation/pending UUIDs and
    ``created_at``) are intentionally excluded because a Bundle rebuild mints
    them again. Everything represented by OKF Markdown is normalized and
    included, so this digest remains stable across devices while still catching
    graph, tag, content, metadata, and soft-delete drift.
    """
    digest = hashlib.sha256()
    metadata_keys = {
        "okf_type",
        "description",
        "sb_subject",
        "sb_valid_from",
        "sb_valid_to",
        "sb_supersedes",
        "sb_affect",
    }
    concepts = []
    for row in brain.con.execute(
        "SELECT id, title, content, collection, sources, updated_at, "
        "deleted_at, metadata FROM concepts ORDER BY id"
    ).fetchall():
        try:
            sources = json.loads(row["sources"] or "[]")
        except (TypeError, json.JSONDecodeError):
            sources = row["sources"]
        try:
            metadata = json.loads(row["metadata"] or "{}")
        except (TypeError, json.JSONDecodeError):
            metadata = {"_invalid_json": row["metadata"]}
        if not isinstance(metadata, dict):
            metadata = {"_invalid_value": metadata}
        concepts.append(
            {
                "id": row["id"],
                "title": row["title"],
                "content": row["content"],
                "collection": row["collection"],
                "sources": sources,
                "updated_at": row["updated_at"],
                "deleted_at": row["deleted_at"],
                "metadata": {
                    key: metadata[key]
                    for key in sorted(metadata_keys)
                    if key in metadata
                },
            }
        )

    concept_tags = [
        dict(row)
        for row in brain.con.execute(
            "SELECT ct.concept_id, t.name FROM concept_tags ct "
            "JOIN tags t ON t.id=ct.tag_id ORDER BY ct.concept_id, t.name"
        ).fetchall()
    ]
    # Wikilink relations and pending links are derived from Concept content on
    # every rebuild. Hash only authored/manual edges; hashing derived row timing
    # would make soft-deleted links device-dependent.
    relations = [
        dict(row)
        for row in brain.con.execute(
            "SELECT from_id, to_id, relation_type, strength, source "
            "FROM relations WHERE source='manual' "
            "ORDER BY from_id, to_id, source"
        ).fetchall()
    ]
    logical_tables = {
        "concepts": concepts,
        "concept_tags": concept_tags,
        "relations": relations,
    }
    for table, rows in logical_tables.items():
        _hash_rows(digest, table, rows)
    counts = {table: len(rows) for table, rows in logical_tables.items()}
    return {"state_sha256": digest.hexdigest(), "counts": counts}


def _managed_bundle_entries(bundle_path: Path) -> list[tuple[str, str]]:
    files = []
    pending = [(os.fspath(bundle_path), "")]
    excluded = {DIRTY_MARKER, SYNC_MARKER, PAIR_STATE, ".gitignore", ".git"}
    while pending:
        path, prefix = pending.pop()
        try:
            entries = os.scandir(path)
        except FileNotFoundError:
            if prefix:
                raise
            return []
        with entries:
            for entry in entries:
                name = entry.name
                if entry.is_dir(follow_symlinks=False):
                    # Repository and editor state are not part of the Bundle.
                    if name not in {".git", ".obsidian"}:
                        pending.append((entry.path, prefix + name + "/"))
                elif (name not in excluded and not name.endswith(".conflict.md")
                      and not (name.startswith(".") and ".tmp-" in name)
                      and entry.is_file()):
                    files.append((prefix + name, entry.path))
    return sorted(files)


def _hash_bundle_bytes(entries) -> str:
    digest = hashlib.sha256()
    for relative, data in entries:
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return digest.hexdigest()


def _read_bundle_chunk(entries):
    chunks = []
    for relative, path in entries:
        descriptor = os.open(path, os.O_RDONLY | os.O_BINARY)
        try:
            data = os.read(descriptor, SCAN_PREFIX_SIZE)
        finally:
            os.close(descriptor)
        # Read large files individually so the concurrent queue stays small.
        if len(data) == SCAN_PREFIX_SIZE:
            chunks.append((relative.encode("utf-8"), path))
        else:
            chunks.append((relative.encode("utf-8"), data))
    return chunks


def _file_bytes(path, remaining=None):
    with open(path, "rb") as handle:
        if remaining is None:
            return handle.read()
        size = os.fstat(handle.fileno()).st_size
        if size > remaining:
            raise _BundleSnapshotTooLarge()
        # Bound the read and refuse a file an editor grew after fstat.
        data = handle.read(size + 1)
        if len(data) > size:
            raise BundlePairMismatch("canonical Bundle changed while being read")
        return data


def _serial_bundle_bytes(entries, remaining=None):
    for relative, path in entries:
        data = _file_bytes(path, remaining)
        if remaining is not None:
            remaining -= len(data)
            if remaining < 0:
                raise _BundleSnapshotTooLarge()
        yield relative.encode("utf-8"), data


def _parallel_bundle_bytes(entries, remaining=None):
    # Short note files are I/O-bound on Windows. Keep the exact byte format
    # and deterministic order while overlapping reads in bounded groups.
    if remaining is not None:
        # The queue can hold six pending batches plus the batch being consumed.
        remaining -= (SCAN_WORKERS + 1) * SCAN_BATCH_SIZE * SCAN_PREFIX_SIZE
    global _SCAN_POOL
    with _SCAN_POOL_LOCK:
        if _SCAN_POOL is None:
            _SCAN_POOL = ThreadPoolExecutor(max_workers=SCAN_WORKERS, thread_name_prefix="bundle-hash")

    work = iter(entries[start:start + SCAN_BATCH_SIZE]
                for start in range(0, len(entries), SCAN_BATCH_SIZE))
    pending = deque(_SCAN_POOL.submit(_read_bundle_chunk, next(work))
                    for _ in range(SCAN_WORKERS))
    try:
        while pending:
            chunk = pending.popleft()
            batch = next(work, None)
            if batch is not None:
                pending.append(_SCAN_POOL.submit(_read_bundle_chunk, batch))
            for name, data in chunk.result():
                if isinstance(data, str):
                    data = _file_bytes(data, remaining)
                if remaining is not None:
                    remaining -= len(data)
                    if remaining < 0:
                        raise _BundleSnapshotTooLarge()
                yield name, data
    finally:
        # Do not leave outstanding readers across a subsequent atomic write.
        for work_item in pending:
            work_item.cancel()
        for work_item in pending:
            if not work_item.cancelled():
                work_item.exception()


def _use_parallel_scan(entries):
    return os.name == "nt" and len(entries) >= 128


def _bundle_state_sha256(bundle_path: Path) -> str:
    entries = _managed_bundle_entries(bundle_path)
    reader = _parallel_bundle_bytes if _use_parallel_scan(entries) else _serial_bundle_bytes
    return _hash_bundle_bytes(reader(entries))


class ReadProjectionProof:
    """Reuse a semantic hash only for identical bytes from SQLite's open snapshot."""

    def __init__(self):
        self.digest = None
        self.state = None

    @staticmethod
    def _projection_digest(brain):
        serialize = getattr(brain.con, "serialize", None)
        if serialize is None:
            return None
        limit = 8 * 1024 * 1024
        try:
            page_size = brain.con.execute("PRAGMA page_size").fetchone()[0]
            pages = brain.con.execute("PRAGMA page_count").fetchone()[0]
            if page_size * pages > limit:
                return None
            data = serialize()
            return hashlib.sha256(data).digest() if len(data) <= limit else None
        except (OSError, RuntimeError, sqlite3.Error):
            return None

    def semantic_state(self, brain):
        before = self._projection_digest(brain)
        if before is not None and before == self.digest:
            return self.state
        state = _database_state(brain)
        if before is not None and before == self._projection_digest(brain):
            self.digest, self.state = before, state
        else:
            self.digest, self.state = None, None
        return state


def _pair_state(brain, bundle_path: Path, read_pair=None) -> dict[str, object]:
    return {
        "format": PAIR_STATE_FORMAT,
        "database": _database_state(brain) if read_pair is None else read_pair.semantic_state(brain),
        "bundle_state_sha256": _bundle_state_sha256(bundle_path),
    }


def _validate_existing_pair(brain, bundle_path: Path) -> None:
    """Refuse a stale writer after it acquires the Bundle lock."""
    state = _read_pair_state(bundle_path)
    if state is None and _bundle_has_concepts(bundle_path):
        raise CanonicalStoreError(
            "the canonical Bundle contains data but has no valid pair-state; "
            "refusing a stale or unpaired write. Rebuild explicitly first."
        )
    if state is not None and state != _pair_state(brain, bundle_path):
        raise CanonicalStoreError(
            "the working database or canonical Bundle changed since it was "
            "opened; refusing a stale write. Reopen or rebuild before retrying."
        )


def _write_pair_state(brain, bundle_path: Path, verified_state=None) -> None:
    path = _state_path(bundle_path)
    temporary = path.with_name(path.name + f".tmp-{os.getpid()}")
    state = verified_state if verified_state is not None else _pair_state(brain, bundle_path)
    temporary.write_text(
        json.dumps(state, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def _verify_bundle_projection(brain, bundle_path: Path) -> None:
    """Round-trip the just-written Bundle before blessing its pair-state.

    This catches a non-cooperating Markdown/Obsidian writer that changes a file
    between export and receipt creation. The marker remains set on failure, so
    recovery cannot silently bless a mixed generation.
    """
    import bundle

    rebuilt = bundle.rebuild_for_verification(bundle_path)
    try:
        expected = _database_state(brain)
        actual = _database_state(rebuilt)
        if expected != actual:
            raise BundlePairMismatch(
                "canonical Bundle changed during export; refusing to bless a mixed "
                "database/Markdown generation"
            )
    finally:
        rebuilt.close()


def _read_pair_state(bundle_path: Path) -> dict[str, object] | None:
    try:
        value = json.loads(_state_path(bundle_path).read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict):
        return None
    if value.get("format") != PAIR_STATE_FORMAT:
        raise CanonicalStoreError(
            f"unsupported or corrupt canonical pair-state in {_state_path(bundle_path)}"
        )
    if not isinstance(value.get("database"), dict) or not isinstance(
        value.get("bundle_state_sha256"), str
    ):
        raise CanonicalStoreError(
            f"unsupported or corrupt canonical pair-state in {_state_path(bundle_path)}"
        )
    return value


def _write_dirty_marker(bundle_path: Path) -> None:
    bundle_path.mkdir(parents=True, exist_ok=True)
    marker = _marker_path(bundle_path)
    temporary = marker.with_name(marker.name + f".tmp-{os.getpid()}")
    temporary.write_text("canonical export incomplete; retry from the paired database\n", encoding="utf-8")
    os.replace(temporary, marker)


def _clear_dirty_marker(bundle_path: Path) -> None:
    marker = _marker_path(bundle_path)
    try:
        marker.unlink()
    except FileNotFoundError:
        pass


def begin_sync(bundle_path: str | os.PathLike[str]) -> None:
    """Persist that Git may make the Bundle newer than SQLite."""
    bundle_path = Path(bundle_path)
    bundle_path.mkdir(parents=True, exist_ok=True)
    marker = _sync_marker_path(bundle_path)
    temporary = marker.with_name(marker.name + f".tmp-{os.getpid()}")
    temporary.write_text(
        json.dumps({"format": "secondbrain-sync-v1", "authority": "bundle"}) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, marker)


def sync_pending(bundle_path: str | os.PathLike[str]) -> bool:
    return _sync_marker_path(Path(bundle_path)).exists()


def finish_sync(brain, bundle_path: str | os.PathLike[str]) -> None:
    """Pair a validated post-pull projection and clear the sync journal."""
    bundle_path = Path(bundle_path)
    _write_pair_state(brain, bundle_path)
    try:
        _sync_marker_path(bundle_path).unlink()
    except FileNotFoundError:
        pass


def _export_verified(brain, bundle_path: Path) -> dict:
    result = flush_bundle(brain, bundle_path)
    _verify_bundle_projection(brain, bundle_path)
    return result


def _flush_locked(brain, bundle_path: Path) -> dict:
    try:
        interrupted = _marker_path(bundle_path).read_text(encoding="utf-8")
    except FileNotFoundError:
        interrupted = None
    if interrupted == DIRTY_CONFLICT:
        raise CanonicalStoreError(
            "an external edit interrupted the canonical write; automatic recovery "
            "would overwrite Markdown. Back up the Bundle and reconcile the edited "
            "files before rebuilding."
        )
    result = _export_verified(brain, bundle_path)
    _write_pair_state(brain, bundle_path)
    _clear_dirty_marker(bundle_path)
    return result


def recover_if_dirty(brain, bundle_path: str | os.PathLike[str] | None = None) -> bool:
    """Finish an interrupted write-through before allowing another operation."""
    destination = resolve_bundle_path(brain.db_path, bundle_path)
    if _sync_marker_path(destination).exists():
        raise CanonicalStoreError(
            "the Bundle is authoritative after an interrupted Git sync; reopen "
            "through store.open_brain so SQLite is rebuilt instead of exported"
        )
    if not _marker_path(destination).exists():
        return False
    with bundle_lock(destination):
        if _marker_path(destination).exists():
            _flush_locked(brain, destination)
            return True
    return False


def _bundle_snapshot(destination: Path) -> dict[str, bytes] | None:
    entries = _managed_bundle_entries(destination)
    if _use_parallel_scan(entries):
        try:
            return {name.decode("utf-8"): data for name, data in
                    _parallel_bundle_bytes(entries, BODY_CORRECTION_SCAN_LIMIT)}
        except _BundleSnapshotTooLarge:
            # The serial path has the entire budget available for file bytes.
            pass
    try:
        return {name.decode("utf-8"): data for name, data in
                _serial_bundle_bytes(entries, BODY_CORRECTION_SCAN_LIMIT)}
    except _BundleSnapshotTooLarge:
        return None


def _snapshot_pair(brain, files: dict[str, bytes]) -> dict[str, object]:
    return {"format": PAIR_STATE_FORMAT, "database": _database_state(brain),
            "bundle_state_sha256": _hash_bundle_bytes(
                (relative.encode("utf-8"), data) for relative, data in files.items()
            )}


def _known_body_correction(brain, destination: Path, ident: str):
    import bundle

    files = _bundle_snapshot(destination)
    if files is None:
        _validate_existing_pair(brain, destination)
        return None
    receipt = _read_pair_state(destination)
    if receipt is None:
        _validate_existing_pair(brain, destination)
        return None
    if receipt != _snapshot_pair(brain, files):
        raise CanonicalStoreError("the working database or canonical Bundle changed since it was "
                                  "opened; refusing a stale write. Reopen or rebuild before retrying.")
    correction = bundle.BodyCorrection.prepare(brain, files, ident)
    return (correction, files) if correction is not None else None


def _export_body_correction(brain, destination: Path, prior):
    import bundle

    if prior is None:
        return None
    correction, files = prior
    updates = correction.render(brain, files)
    if updates is None:
        return None
    encoded = {relative: text.encode("utf-8") for relative, text in updates.items()}
    if (sum(map(len, files.values())) +
            sum(len(data) - len(files[relative]) for relative, data in encoded.items())
            > BODY_CORRECTION_SCAN_LIMIT):
        return None
    root = destination.resolve()
    for relative in updates:
        path = destination / relative
        if path.is_symlink() or path.resolve() != root / relative:
            return None
        try:
            current = path.read_bytes()
        except OSError as exc:
            raise BundlePairMismatch("canonical Bundle changed before saving the correction") from exc
        if current != files[relative]:
            raise BundlePairMismatch("canonical Bundle changed before saving the correction")

    expected = files.copy()
    for relative, text in updates.items():
        data = encoded[relative]
        if data != files[relative]:
            bundle._atomic_write_text(destination / relative, text)
            expected[relative] = data
    # Every unchanged file must still be identical to the fully verified input.
    # Do not overwrite an outside edit by retrying export after this check fails.
    try:
        actual = _bundle_snapshot(destination)
    except OSError as exc:
        raise BundlePairMismatch("canonical Bundle changed while saving the correction") from exc
    if actual != expected:
        raise BundlePairMismatch("canonical Bundle changed while saving the correction")
    return _snapshot_pair(brain, actual)


@contextmanager
def canonical_mutation(brain, bundle_path: str | os.PathLike[str] | None = None,
                       *, content_ident: str | None = None):
    """Make one SQLite mutation durable, serialized, and recoverable.

    The marker is written before the caller mutates SQLite. A successful exit
    exports the committed database and removes the marker. If the process or
    export fails after the database commit, the marker remains: snapshots refuse
    that Bundle and the next CLI/MCP operation retries the export. An exception
    before commit is rolled back and reconciled to the unchanged database.
    """
    destination = resolve_bundle_path(brain.db_path, bundle_path)
    import bundle
    # Refuse an unusable Windows root before acquiring the lock or writing
    # the dirty marker. Export also checks the individual Concept paths.
    for path in (_marker_path(destination), _state_path(destination)):
        bundle._check_windows_path(path)
        bundle._check_windows_path(path.with_name(path.name + f".tmp-{os.getpid()}"))
    with bundle_lock(destination):
        previous_defer = getattr(brain, "_defer_commits", False)
        if previous_defer:
            raise CanonicalStoreError("nested canonical mutations are not supported")
        owns_dirty_marker = False
        body_correction = None
        # A fail-closed pairing check must happen outside the rollback/reconcile
        # block. If it refuses a manually edited Bundle, never overwrite that
        # edit while handling the refusal.
        if _sync_marker_path(destination).exists():
            raise CanonicalStoreError(
                "an interrupted Git sync must finish before another mutation"
            )
        if _marker_path(destination).exists():
            _flush_locked(brain, destination)
        elif destination.exists() and any(destination.iterdir()):
            if content_ident:
                body_correction = _known_body_correction(brain, destination, content_ident)
            else:
                _validate_existing_pair(brain, destination)
        try:
            _write_dirty_marker(destination)
            owns_dirty_marker = True
            brain._defer_commits = True
            yield
            verified_state = _export_body_correction(brain, destination, body_correction)
            result = None
            if verified_state is None:
                result = _export_verified(brain, destination)
            brain.con.commit()
            if verified_state is None:
                _write_pair_state(brain, destination)
            else:
                _write_pair_state(brain, destination, verified_state)
            _clear_dirty_marker(destination)
            return result
        except BundlePairMismatch:
            import bundle

            brain.con.rollback()
            bundle._atomic_write_text(_marker_path(destination), DIRTY_CONFLICT)
            raise
        except CanonicalStoreError:
            brain.con.rollback()
            raise
        except BaseException:
            brain.con.rollback()
            if owns_dirty_marker:
                try:
                    _flush_locked(brain, destination)
                except Exception:
                    # Leave the marker so a stale Bundle cannot be snapped.
                    pass
            raise
        finally:
            brain._defer_commits = previous_defer


@contextmanager
def open_canonical_edit(ident: str | None = None):
    """Open and validate a default-profile write under one uninterrupted Bundle lock."""
    db_path = resolve_db_path()
    bundle_path = resolve_bundle_path(db_path)
    with bundle_lock(bundle_path):
        # The mutation boundary immediately validates the complete pair.
        brain = open_brain(db_path, bundle_path, _verify_pair=False)
        try:
            with canonical_mutation(brain, bundle_path, content_ident=ident):
                yield brain
        finally:
            brain.close()


def replace_canonical(brain, bundle_path: str | os.PathLike[str] | None = None) -> dict:
    """Replace a Bundle after an intentional database swap (for activation)."""
    destination = resolve_bundle_path(brain.db_path, bundle_path)
    with bundle_lock(destination):
        _write_dirty_marker(destination)
        return _flush_locked(brain, destination)


@contextmanager
def canonical_replacement_guard(
    db_path: str | os.PathLike[str],
    bundle_path: str | os.PathLike[str] | None = None,
):
    """Mark and lock a Bundle before replacing its working database.

    The caller must finish with :func:`replace_canonical`. If it crashes or
    raises first, the marker remains so snapshots are refused and the next open
    can recover from whichever complete database occupies ``db_path``.
    """
    destination = resolve_bundle_path(db_path, bundle_path)
    with bundle_lock(destination):
        _write_dirty_marker(destination)
        yield destination
