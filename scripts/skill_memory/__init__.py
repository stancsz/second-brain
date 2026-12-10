"""Workspace-scoped verified recovery for Agent Skills."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import tempfile
import time
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Callable, Generic, TypeVar
from uuid import uuid4

if __package__ and Path(__file__).with_name("_okf.py").is_file():
    from ._okf import to_markdown
else:
    from okf import to_markdown

__version__ = "0.1.0"
TOKEN_FIELDS = ("input_tokens", "output_tokens", "cached_input_tokens",
                "cache_write_input_tokens", "reasoning_output_tokens")
MAX_REPORT = 1000
_STORE_ERRORS = (OSError, sqlite3.Error)
_LABEL = re.compile(r"[a-z][a-z0-9_-]{0,63}")
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}")
_ID = re.compile(r"[0-9a-f]{32}")
T = TypeVar("T")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY, started_ns INTEGER NOT NULL, ended_ns INTEGER NOT NULL,
    duration_ms INTEGER NOT NULL, skill_version TEXT NOT NULL, outcome TEXT NOT NULL,
    error_code TEXT, error_message TEXT, recovery TEXT, lesson_id TEXT,
    dispatches INTEGER NOT NULL, unknown_attempts INTEGER NOT NULL, tokens TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_by_time ON runs(started_ns DESC, run_id);
CREATE TABLE IF NOT EXISTS lessons (
    lesson_id TEXT PRIMARY KEY, error_code TEXT NOT NULL, handler_id TEXT NOT NULL,
    revision TEXT NOT NULL, learned_from TEXT NOT NULL REFERENCES runs(run_id),
    state TEXT NOT NULL CHECK(state IN ('active', 'disabled', 'failed')),
    disabled_by TEXT REFERENCES runs(run_id)
);
"""


def validate(value, pattern, name):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError(f"Invalid {name}.")
    return value


@dataclass(frozen=True)
class ErrorKind:
    """Register a constant message owned by the skill, never exception text."""

    code: str
    message: str

    def __post_init__(self):
        validate(self.code, _LABEL, "error code")
        if not 1 <= len(self.message) <= 160 or not self.message.isascii() or not self.message.isprintable():
            raise ValueError("An error message must be fixed, printable ASCII of 1–160 characters.")


@dataclass(frozen=True)
class Recovery(Generic[T]):
    error: ErrorKind
    handler_id: str
    revision: str
    can_run: Callable[[], bool]
    run: Callable[[], T]
    verify: Callable[[T], bool]

    @property
    def lesson_id(self) -> str:
        validate(self.handler_id, _LABEL, "handler ID")
        validate(self.revision, _VERSION, "handler revision")
        parts = (self.error.code, self.handler_id, self.revision)
        return sha256(":".join(parts).encode("ascii")).hexdigest()[:32]


class Store:
    def __init__(self, workspace: Path, skill_id: str):
        self.skill_id = validate(skill_id, _LABEL, "skill ID")
        self.root = workspace / self.skill_id
        self.database = self.root / "telemetry.sqlite3"

    def connect(self, *, read_only=False):
        target = self.database
        if read_only:
            target = self.database.resolve().as_uri() + "?mode=ro"
        connection = sqlite3.connect(target, timeout=0.025, uri=read_only)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self):
        self.root.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as connection:
            version, = connection.execute("PRAGMA user_version").fetchone()
            if version == 0:
                connection.executescript("BEGIN IMMEDIATE;\n" + _SCHEMA +
                                         "\nPRAGMA user_version=1;\nCOMMIT;")
            elif version != 1:
                raise sqlite3.DatabaseError("Unsupported skill memory schema.")

    def lesson(self, lesson_id):
        with closing(self.connect(read_only=True)) as connection:
            return connection.execute("SELECT * FROM lessons WHERE lesson_id=?", (lesson_id,)).fetchone()

    def lesson_path(self, lesson_id):
        return self.root / "lessons" / (lesson_id + ".md")

    def save_run(self, record, *, activate=None, quarantine=False):
        with closing(self.connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            if activate and connection.execute("SELECT 1 FROM lessons WHERE lesson_id=?",
                                               (record["lesson_id"],)).fetchone():
                # Another worker already trained this revision, or it was revoked.
                record["recovery"] = "trial_verified"
                activate = None
            connection.execute(
                """INSERT INTO runs VALUES
                (:run_id, :started_ns, :ended_ns, :duration_ms, :skill_version, :outcome,
                 :error_code, :error_message, :recovery, :lesson_id, :dispatches, :unknown_attempts, :tokens)""",
                {**record, "tokens": json.dumps(record["tokens"], separators=(",", ":"))},
            )

            if activate:
                self._promote(connection, activate, record["lesson_id"], record["run_id"])
            if quarantine:
                connection.execute(
                    "UPDATE lessons SET state='failed', disabled_by=? WHERE lesson_id=? AND state='active'",
                    (record["run_id"], record["lesson_id"]),
                )
        return record["recovery"]

    def _promote(self, connection, recovery, lesson_id, run_id):
        # Publish the Markdown before committing the SQLite activation and its
        # verification row. An interrupted write may leave only an inert file.
        path = self.lesson_path(lesson_id)
        path.parent.mkdir(exist_ok=True)
        note = to_markdown({
            "type": "Recovery", "sb_id": lesson_id, "title": recovery.error.message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tags": [self.skill_id, recovery.error.code],
            "body": (f"Verified recovery: {recovery.handler_id} (revision {recovery.revision}).\n\n"
                     f"Verification run: {run_id}.\n"),
        })
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
            try:
                stream.write(note)
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
                temp.replace(path)
            finally:
                temp.unlink(missing_ok=True)
        connection.execute("INSERT INTO lessons VALUES (?, ?, ?, ?, ?, 'active', NULL)",
                           (lesson_id, recovery.error.code, recovery.handler_id, recovery.revision, run_id))

    def disable(self, lesson_id):
        validate(lesson_id, _ID, "lesson ID")
        with closing(self.connect()) as connection, connection:
            result = connection.execute(
                "UPDATE lessons SET state='disabled' WHERE lesson_id=? AND state='active'",
                (lesson_id,),
            )
            return bool(result.rowcount)

    def recall(self, code=None):
        if code:
            validate(code, _LABEL, "error code")
        if not self.database.is_file():
            return []
        with closing(self.connect(read_only=True)) as connection:
            results = connection.execute(
                """SELECT * FROM lessons WHERE (? IS NULL OR error_code=?)
                ORDER BY rowid DESC LIMIT ?""", (code, code, MAX_REPORT)
            ).fetchall()
        return [{**dict(row), "markdown": f"lessons/{row['lesson_id']}.md",
                 "note_present": self.lesson_path(row["lesson_id"]).is_file()} for row in results]

    def runs(self, limit, run_id=None):
        if run_id:
            validate(run_id, _ID, "run ID")
        if not 1 <= limit <= MAX_REPORT:
            raise ValueError(f"Limit must be 1–{MAX_REPORT}.")
        if not self.database.is_file():
            return []
        with closing(self.connect(read_only=True)) as connection:
            if run_id:
                rows = connection.execute("SELECT * FROM runs WHERE run_id=?", (run_id,))
            else:
                rows = connection.execute("SELECT * FROM runs ORDER BY started_ns DESC, run_id LIMIT ?", (limit,))
            return [{**dict(row), "tokens": json.loads(row["tokens"])} for row in rows]


class Run:
    """Record one skill invocation and execute at most one registered recovery."""

    def __init__(self, store, version):
        self.store = store
        self.version = validate(version, _VERSION, "skill version")
        self.run_id = uuid4().hex
        self.started = time.time_ns()
        self.clock = time.monotonic_ns()
        self.error = None
        self.recovery = None
        self.lesson_id = None
        self._promote = None
        self._disable = False
        self._finished = False
        self.dispatches = 0
        self.unknown_attempts = 0
        self.tokens = dict.fromkeys(TOKEN_FIELDS)

    @classmethod
    def from_environment(cls, skill_id: str, version: str) -> Run | None:
        root = os.environ.get("SKILL_MEMORY_DIR")
        if root:
            try:
                store = Store(Path(root).resolve(), skill_id)
                store.initialize()
                return cls(store, version)
            except (*_STORE_ERRORS, RuntimeError):
                return None
        return None

    def recover(self, recovery: Recovery[T], *, trial: bool = False) -> tuple[bool, T | None]:
        """Return (attempted, result). A verification failure retains the original result."""
        if self.recovery:
            return False, None
        self.error = recovery.error
        lesson_id = recovery.lesson_id
        try:
            lesson = self.store.lesson(lesson_id)
            if lesson is not None and (lesson["state"] != "active" or
                                       not self.store.lesson_path(lesson_id).is_file()):
                return False, None
            if (lesson is None and not trial) or not recovery.can_run():
                return False, None
        except _STORE_ERRORS:
            return False, None
        self.lesson_id = lesson_id
        self.recovery = "trial_failed" if lesson is None else "recovery_failed"
        self._disable = lesson is not None
        result = recovery.run()
        if recovery.verify(result):
            self._disable = False
            self.recovery = "learned" if lesson is None else "recovered"
            if lesson is None:
                self._promote = recovery
        return True, result

    def observe_dispatch(self, usage):
        """Count one actual or possible dispatch; preserve absent input/output usage."""
        self.dispatches += 1
        observed = {}
        for key in TOKEN_FIELDS:
            value = usage.get(key)
            if type(value) is int and 0 <= value <= 2**40:
                observed[key] = value
                self.tokens[key] = (self.tokens[key] or 0) + value
        if "input_tokens" not in observed or "output_tokens" not in observed:
            self.unknown_attempts += 1

    def finish(self, outcome: str, *, error: ErrorKind | None = None) -> bool:
        if self._finished:
            return False
        self._finished = True
        error = self.error or error
        elapsed = time.monotonic_ns() - self.clock
        try:
            self.recovery = self.store.save_run({
                "run_id": self.run_id, "started_ns": self.started, "ended_ns": self.started + elapsed,
                "duration_ms": elapsed // 1_000_000, "skill_version": self.version,
                "outcome": validate(outcome, _LABEL, "outcome"),
                "error_code": error.code if error else None, "error_message": error.message if error else None,
                "recovery": self.recovery, "lesson_id": self.lesson_id, "dispatches": self.dispatches,
                "unknown_attempts": self.unknown_attempts, "tokens": self.tokens,
            }, activate=self._promote, quarantine=self._disable)
            return True
        except _STORE_ERRORS:
            return False
