"""Capture bounded, caller-checked observations in a skill's own Second Brain."""

from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import stat
import sys
from types import SimpleNamespace

import store

TRIGGER = re.compile(r"[a-z][a-z0-9_]{0,47}")
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
FIELDS = {"trigger", "revision", "source", "observed", "steps", "outcome", "check", "stop"}
# Defense in depth. Callers must still sanitize observations before capture.
PRIVATE = re.compile(
    r"(?i)(?:[a-z]:[\\/]|[/\\](?:users|home|root|tmp)[/\\]|https?://|"
    r"bearer\s+|(?:password|secret|token|api[_-]?key)\s*[:=]|"
    r"sk-[a-z0-9_-]{16,}|gh[pousr]_|github_pat_|-----BEGIN |\[\[)"
)


def validate(item):
    if not isinstance(item, dict) or item.keys() != FIELDS:
        raise ValueError("fields")
    steps = item["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= 8:
        raise ValueError("steps")
    for value in [*(item[k] for k in FIELDS - {"steps"}), *steps]:
        if (not isinstance(value, str) or not 1 <= len(value) <= 240
                or not value.strip() or not value.isprintable() or PRIVATE.search(value)):
            raise ValueError("unsafe value")
    if (not TRIGGER.fullmatch(item["trigger"]) or item["outcome"] not in ("failed", "verified")
            or not all(LABEL.fullmatch(item[k]) for k in ("source", "revision"))):
        raise ValueError("label")
    return item


def check_path(path):
    if path.is_symlink():
        raise ValueError("link")
    if path.exists():
        info = path.lstat()
        if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or (path.is_file() and info.st_nlink != 1)):
            raise ValueError("redirect")


def paths(skill):
    home = Path.home().resolve()
    root = home / ".codex" / "skill-memories" / skill
    db, bundle = root / "brain.db", root / "okf"
    for path in (root.parent.parent, root.parent, root, db, bundle):
        check_path(path)
    if any((p / ".git").exists() for p in (root, *root.parents)):
        raise ValueError("repository")
    personal = store.resolve_db_path()
    for path in (personal, store.resolve_bundle_path(personal)):
        target = path.resolve()
        if target.is_relative_to(root) or root.is_relative_to(target):
            raise ValueError("personal store overlap")
    for sidecar in ("brain.db-wal", "brain.db-shm", "brain.db-journal", "okf.lock"):
        check_path(root / sidecar)
    if db.exists() or bundle.exists():
        if not db.is_file() or not bundle.is_dir():
            raise ValueError("incomplete pair")
        for path in bundle.rglob("*"):
            check_path(path)
        if any((bundle / marker).exists() for marker in (store.DIRTY_MARKER, store.SYNC_MARKER)):
            raise ValueError("interrupted write")
    return db, bundle


def recall(skill, trigger):
    if not TRIGGER.fullmatch(trigger):
        raise ValueError("trigger")
    db, bundle = paths(skill)
    if not db.exists():
        return []
    # Read one snapshot without initializing, repairing or updating a store.
    wal = db.with_name("brain.db-wal")
    if wal.exists() and wal.stat().st_size:
        raise ValueError("write pending")
    # Immutable mode avoids creating WAL/SHM files on a read-only selection.
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)) as con:
        con.row_factory = sqlite3.Row
        con.execute("BEGIN")
        if not store._read_pair_state(bundle):
            raise ValueError("no pair receipt")
        store._validate_existing_pair(SimpleNamespace(con=con), bundle)
        rows = con.execute(
            "SELECT id, content FROM concepts WHERE collection=? AND deleted_at IS NULL "
            "ORDER BY updated_at DESC, rowid DESC LIMIT 4", (trigger,)
        )
        result = []
        for row in rows:
            item = json.loads(row["content"])
            if item.pop("skill") != skill or validate(item)["trigger"] != trigger:
                raise ValueError("scope")
            result.append({"id": row["id"], **item})
        return result


def record(skill, item):
    validate(item)
    db, bundle = paths(skill)
    content = json.dumps({"skill": skill, **item}, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(content.encode()).hexdigest()[:20]
    title = f"{skill} {item['trigger']} {item['outcome']} {digest}"
    db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(store.open_brain(db, bundle)) as brain:
        with store.canonical_mutation(brain, bundle):
            existing = brain.con.execute(
                "SELECT id,content FROM concepts WHERE title=? AND deleted_at IS NULL", (title,)
            ).fetchone()
            if existing:
                if existing["content"] != content:
                    raise ValueError("conflict")
                ident = existing["id"]
            else:
                note = brain.add(title, content, item["trigger"], [skill, item["outcome"]])
                ident = note["id"]
    return {"skill": skill, "id": ident, "outcome": item["outcome"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--skill", required=True,
        choices=(
            "advisor", "offload", "next", "student", "rd-orchestrator",
            "rd-qa", "rd-standards", "rd-wiki", "rd-workflow", "rd-readme",
        ),
    )
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("recall").add_argument("trigger")
    commands.add_parser("record", help="Read a sanitized UTF-8 lesson JSON object on stdin.")
    args = parser.parse_args()
    try:
        if args.action == "record":
            raw = sys.stdin.buffer.read(16385)
            if len(raw) > 16384:
                raise ValueError("too large")
            result = record(args.skill, json.loads(raw.decode("utf-8-sig")))
        else:
            result = {"skill": args.skill, "lessons": recall(args.skill, args.trigger)}
    except (ValueError, OSError, RuntimeError, sqlite3.Error, KeyError, AttributeError, TypeError):
        parser.exit(1, "Invalid lesson or unavailable private store. Check the schema and pair. No fallback.\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
