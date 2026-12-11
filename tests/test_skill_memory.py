from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from okf import from_markdown
from skill_memory import ErrorKind, Recovery, Run, Store
from skill_memory.cli import report


class SkillMemoryTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name)
        self.store = Store(self.workspace, "sample-skill")
        self.store.initialize()
        self.error = ErrorKind("busy", "The local resource is busy.")

    def rule(self, action=lambda: "worked", *, allowed=True, revision="1"):
        return Recovery(self.error, "wait-for-resource", revision, lambda: allowed,
                        action, lambda result: result == "worked")

    def test_learns_once_with_verified_run_and_preserves_unknown_usage(self):
        event = Run(self.store, "0.1")
        self.assertEqual(event.recover(self.rule()), (False, None))
        self.assertEqual(event.recover(self.rule(), trial=True), (True, "worked"))
        self.assertEqual(event.recover(self.rule(), trial=True), (False, None))
        event.observe_dispatch({"input_tokens": 0, "provider_error": "test-canary"})
        self.assertTrue(event.finish("ok"))
        self.assertFalse(event.finish("ok"))
        record, = self.store.recall("busy")
        self.assertEqual(record["learned_from"], event.run_id)
        note = self.store.root / record["markdown"]
        parsed = from_markdown(note.read_text(encoding="utf-8"))
        self.assertEqual(parsed["sb_id"], event.lesson_id)
        self.assertIn(event.run_id, parsed["body"])
        summary = report(self.store.runs(10))["summary"]
        self.assertEqual(summary["known_tokens"]["input_tokens"], 0)
        self.assertIsNone(summary["known_tokens"]["output_tokens"])
        self.assertEqual(summary["unknown_usage_attempts"], 1)
        self.assertNotIn("test-canary", json.dumps(self.store.runs(10)))

    def test_failure_quarantines_only_the_active_revision(self):
        learned = Run(self.store, "0.1")
        learned.recover(self.rule(), trial=True)
        learned.finish("ok")
        blocked = Run(self.store, "0.1")
        self.assertEqual(blocked.recover(self.rule(allowed=False)), (False, None))
        self.assertEqual(blocked.recover(self.rule(revision="2")), (False, None))
        failed = Run(self.store, "0.1")
        with self.assertRaises(OSError):
            def fail():
                raise OSError("untrusted message")
            failed.recover(self.rule(fail))
        self.assertTrue(failed.finish("failed"))
        record, = self.store.recall()
        self.assertEqual(record["state"], "failed")
        self.assertEqual(record["disabled_by"], failed.run_id)
        self.assertEqual(Run(self.store, "0.1").recover(self.rule(), trial=True), (False, None))
        self.assertNotIn("untrusted message", json.dumps(self.store.runs(10)))

    def test_disabled_or_unbacked_lesson_cannot_run(self):
        event = Run(self.store, "0.1")
        event.recover(self.rule(), trial=True)
        event.finish("ok")
        self.store.lesson_path(event.lesson_id).unlink()
        self.assertEqual(Run(self.store, "0.1").recover(self.rule()), (False, None))
        self.assertTrue(self.store.disable(event.lesson_id))
        self.assertFalse(self.store.disable(event.lesson_id))
        self.assertEqual(Run(self.store, "0.1").recover(self.rule(), trial=True), (False, None))

    def test_off_corrupt_and_workspace_isolated(self):
        other = Store(self.workspace, "other-skill")
        self.assertEqual(other.runs(10), [])
        self.assertFalse(other.root.exists())
        with patch.dict(os.environ, {"SKILL_MEMORY_DIR": ""}):
            self.assertIsNone(Run.from_environment("sample-skill", "0.1"))
        self.store.database.write_text("invalid", encoding="ascii")
        with patch.dict(os.environ, {"SKILL_MEMORY_DIR": str(self.workspace)}):
            self.assertIsNone(Run.from_environment("sample-skill", "0.1"))

    def test_missing_verification_never_creates_a_lesson(self):
        event = Run(self.store, "0.1")
        event.recover(self.rule(lambda: "failed"), trial=True)
        event.finish("failed")
        self.assertEqual(self.store.recall(), [])
        self.assertEqual(self.store.runs(1)[0]["recovery"], "trial_failed")

    def test_concurrent_trials_keep_one_verified_origin(self):
        first = Run(self.store, "0.1")
        second = Run(self.store, "0.1")
        for event in (first, second):
            self.assertEqual(event.recover(self.rule(), trial=True), (True, "worked"))
        self.assertTrue(first.finish("ok"))
        self.assertTrue(second.finish("ok"))
        learned, = self.store.recall()
        self.assertEqual(learned["learned_from"], first.run_id)
        self.assertEqual(second.recovery, "trial_verified")

    def test_active_store_schema_is_versioned(self):
        with closing(sqlite3.connect(self.store.database)) as connection, connection:
            connection.execute("PRAGMA user_version=99")
        with patch.dict(os.environ, {"SKILL_MEMORY_DIR": str(self.workspace)}):
            self.assertIsNone(Run.from_environment("sample-skill", "0.1"))

class DesktopReplayTests(unittest.TestCase):
    """Offline replay of the Open Computer Use example in docs/skill-memory.md."""

    prefix = (
        ("observe", "initial", "setup"),
        ("dispatch", "navigation", None),
        ("observe", "first", "setup"),
    )

    def check_replay(self, trace, outcome):
        self.assertEqual(len(trace), 4, 'Expected one dispatch and a fresh observation')
        baseline, dispatch, first, fresh = trace
        self.assertEqual([event[0] for event in trace],
                         ["observe", "dispatch", "observe", "observe"])
        self.assertEqual(dispatch[1], "navigation")
        observation_ids = {baseline[1], first[1], fresh[1]}
        self.assertEqual(len(observation_ids), 3, "An observation was reused")
        self.assertEqual(first[2], baseline[2], "The first screen must be unchanged")
        expected = "ok" if fresh[2] == "next-page" else "unconfirmed"
        self.assertEqual(outcome, expected, "Outcome must follow the fresh screen")

    def test_replay_records_confirmed_and_unconfirmed_outcomes(self):
        with tempfile.TemporaryDirectory() as workspace:
            store = Store(Path(workspace), "desktop-replay")
            store.initialize()
            for screen, outcome in (("setup", "unconfirmed"), ("next-page", "ok")):
                with self.subTest(screen=screen):
                    trace = self.prefix + (("observe", "fresh", screen),)
                    event = Run(store, "1")
                    for action, _, _ in trace:
                        if action == "dispatch":
                            event.observe_dispatch({})
                    self.assertTrue(event.finish(outcome))
                    record = next(row for row in store.runs(2) if row["run_id"] == event.run_id)
                    self.assertEqual(record["dispatches"], 1)
                    self.check_replay(trace, record["outcome"])

    def test_replay_rejects_unsafe_traces(self):
        unchanged = ("observe", "fresh", "setup")
        for trace, outcome, message in (
            (self.prefix, "unconfirmed", "fresh observation"),
            (self.prefix + (unchanged,), "ok", "Outcome must follow"),
            (self.prefix + (self.prefix[-1],), "unconfirmed", "observation was reused"),
            (self.prefix + (self.prefix[1], unchanged), "unconfirmed", "fresh observation"),
        ):
            with self.subTest(trace=trace, outcome=outcome):
                with self.assertRaisesRegex(AssertionError, message):
                    self.check_replay(trace, outcome)
