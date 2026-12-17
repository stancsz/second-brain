"""Exercise the installed-style process boundary against temporary home directories."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "skill_lessons.py"


class SkillLessonsTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.env = {**os.environ, "HOME": temp.name, "USERPROFILE": temp.name,
                    "SECONDBRAIN_DB": str(self.home / "personal.db"),
                    "SECONDBRAIN_BUNDLE": str(self.home / "personal")}
        self.base = self.home / ".codex" / "skill-memories"
        self.sample = dict(trigger="busy", revision="r1", source="test-1", observed="Busy",
                           outcome="failed", steps=["Inspect state"], check="No receipt",
                           stop="Uncertain dispatch")

    def invoke(self, skill="advisor", *, item=None, trigger="busy", ok=True):
        cmd = [sys.executable, "-B", str(SCRIPT), "--skill", skill]
        cmd += ["record"] if item is not None else ["recall", trigger]
        result = subprocess.run(cmd, cwd=self.home, env=self.env, capture_output=True,
                                input=json.dumps(item, ensure_ascii=False).encode(), timeout=20)
        if not ok:
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(b"private-input", result.stderr + result.stdout)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def snapshot(self):
        return {f: (f.stat().st_mtime_ns, f.read_bytes()) for f in self.base.rglob("*") if f.is_file()}

    def test_round_trip_same_trigger_across_skills_and_read_only_recall(self):
        self.assertEqual(self.invoke()["lessons"], [])
        self.assertFalse(self.base.exists())
        expected = {}
        for skill in ("advisor", "offload", "next", "student", "rd-orchestrator",
                      "rd-qa", "rd-standards", "rd-wiki", "rd-workflow", "rd-readme"):
            item = dict(self.sample, source=skill, observed="忙碌")
            failure = self.invoke(skill, item=item)
            self.assertEqual(failure, self.invoke(skill, item=item))
            recovery = self.invoke(skill, item=dict(item, outcome="verified", check="One receipt",
                                                    steps=["Check status", "Count receipts"]))
            expected[skill] = [recovery["id"], failure["id"]]
        before = self.snapshot()
        for skill, ids in expected.items():
            result = self.invoke(skill)
            self.assertEqual(result["skill"], skill)
            self.assertEqual([entry["id"] for entry in result["lessons"]], ids)
            self.assertEqual([entry["source"] for entry in result["lessons"]], [skill, skill])
            self.assertEqual(result["lessons"][0]["steps"], ["Check status", "Count receipts"])
            self.assertEqual(self.invoke(skill, trigger="missing")["lessons"], [])
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.home / "personal.db").exists())
        self.assertFalse((self.home / "personal").exists())

    def test_invalid_record_does_not_initialize_a_store(self):
        for change in ({"trigger": "../escape"}, {"source": "a path"}, {"steps": []},
                       {"steps": ["step"] * 9}, {"command": "run"}, {"outcome": "probably"},
                       {"observed": "password=private-input"}, {"observed": "x" * 241},
                       {"observed": "[[a link]]"}, {"stop": "\n"}):
            with self.subTest(change=change):
                self.invoke(item={**self.sample, **change}, ok=False)
        self.invoke("../other", ok=False)
        self.assertFalse(self.base.exists())

    def test_rejects_unpaired_changed_or_overlapping_store(self):
        self.invoke(item=self.sample)
        root = self.base / "advisor"
        self.env["SECONDBRAIN_DB"] = str(root / "brain.db")
        self.invoke(ok=False)
        del self.env["SECONDBRAIN_DB"]
        note = next((root / "okf" / "busy").glob("*.md"))
        note.write_text("private-input", encoding="utf-8")
        self.invoke(ok=False)
        self.invoke(item=self.sample, ok=False)
        self.assertEqual(note.read_text(encoding="utf-8"), "private-input")
        (root / "brain.db").rename(root / "saved.db")
        self.invoke(ok=False)

    def test_refuses_redirected_store(self):
        self.invoke(item=self.sample)
        try:
            (self.base / "next").symlink_to(self.base / "advisor", target_is_directory=True)
        except OSError:
            # Windows may deny symlinks to non-admin callers. A hard-linked
            # database must not let another skill read or mutate its source.
            other = self.base / "next"
            other.mkdir()
            (other / "brain.db").hardlink_to(self.base / "advisor" / "brain.db")
            (other / "okf").mkdir()
        self.invoke("next", ok=False)
        self.invoke("next", item=self.sample, ok=False)
