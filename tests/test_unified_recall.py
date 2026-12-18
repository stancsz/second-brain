import json
import os
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sqlite3
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from unified_recall import collect


class UnifiedRecallTests(unittest.TestCase):
    def test_explicit_sources_filter_scope_expiry_and_private_content(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            src = base / "student"
            src.mkdir()
            records = [
                {"source": "student", "scope": "alpha", "status": "verified", "id": "ok", "content": "Check evidence before retry."},
                {"source": "student", "scope": "beta", "status": "verified", "id": "cross", "content": "Check evidence before retry."},
                {"source": "student", "scope": "alpha", "status": "active", "id": "old", "expires_at": "2020-01-01T00:00:00Z", "content": "Check evidence before retry."},
                {"source": "student", "scope": "alpha", "status": "active", "id": "secret", "content": "token: sk-testsecret"},
            ]
            (src / "lessons.jsonl").write_text("\n".join(map(json.dumps, records)), encoding="utf-8")
            result = collect({"student": src}, "evidence retry", "alpha", datetime(2026, 1, 1, tzinfo=timezone.utc))
            self.assertEqual([r["id"] for r in result], ["ok"])

    def test_missing_directory_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError, "unavailable"):
                collect({"project": Path(td) / "missing"}, "recall", "alpha")

    def test_cli_requires_and_honors_explicit_scope(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "knowledge"
            src.mkdir()
            (src / "notes.jsonl").write_text(json.dumps({"source":"knowledge", "scope":"p1", "status":"active", "id":"k1", "content":"local decision"}), encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "unified_recall.py"), "decision", "--scope", "p2", "--knowledge-dir", str(src)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(json.loads(run.stdout)["results"], [])

    def test_read_only_knowledge_database_connector(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "brain.db"
            con = sqlite3.connect(db)
            try:
                con.execute("CREATE TABLE concepts (id TEXT,title TEXT,content TEXT,collection TEXT,deleted_at TEXT,updated_at TEXT)")
                con.execute("INSERT INTO concepts VALUES ('a','Decision','Check retry evidence','proj-a',NULL,'2026')")
                con.execute("INSERT INTO concepts VALUES ('b','Foreign','Check retry evidence','proj-b',NULL,'2026')")
                con.commit()
            finally:
                con.close()
            run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / "unified_recall.py"), "retry", "--scope", "proj-a", "--knowledge-db", str(db)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual([r["id"] for r in json.loads(run.stdout)["results"]], ["a"])
            con = sqlite3.connect(db)
            try:
                self.assertEqual(con.execute("SELECT count(*) FROM concepts").fetchone()[0], 2)
            finally:
                con.close()

    def test_student_connector_uses_allowlisted_family_argv(self):
        from unified_recall import recall_student
        with tempfile.TemporaryDirectory() as td:
            entry = Path(td) / "memory.py"
            entry.write_text("import json,sys\nassert sys.argv[1:] == ['recall','fixture_family']\nprint(json.dumps({'lessons': []}))\n", encoding="utf-8")
            result = recall_student(entry, "fixture_family")
            self.assertEqual(result["source"], "student")
            self.assertEqual(json.loads(result["content"]), {"lessons": []})
            with self.assertRaises(ValueError):
                recall_student(entry, "fixture_family; arbitrary")


if __name__ == "__main__":
    unittest.main()
