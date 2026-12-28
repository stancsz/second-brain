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
            self.assertEqual([r["type"] for r in result], ["student-family"])
            self.assertNotIn("Check evidence before retry.", json.dumps(result))

    def test_missing_directory_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError, "unavailable"):
                collect({"project": Path(td) / "missing"}, "recall", "alpha")

    def test_blank_scope_never_searches_any_source(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "notes.jsonl").write_text(
                json.dumps({"source": "project", "scope": "other", "status": "active",
                            "id": "x", "content": "Retry evidence"}), encoding="utf-8")
            for scope in (None, "", "  \t"):
                with self.assertRaisesRegex(ValueError, "scope"):
                    collect({"project": root}, "retry", scope)
            for scope in ("", "  \t"):
                run = subprocess.run(
                    [sys.executable, "-B", str(ROOT / "scripts" / "unified_recall.py"),
                     "retry", "--scope", scope, "--project-dir", str(root)],
                    capture_output=True, text=True,
                )
                self.assertNotEqual(run.returncode, 0)
                self.assertIn("nonblank", run.stderr)
                self.assertEqual(run.stdout, "")
            self.assertEqual(len(collect({"project": root}, "retry", "other")), 1)
            self.assertEqual(collect({"project": root}, "retry", "different"), [])

    def test_cli_requires_and_honors_explicit_scope(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "knowledge"
            src.mkdir()
            (src / "notes.jsonl").write_text(json.dumps({"source":"knowledge", "scope":"p1", "status":"active", "id":"k1", "content":"local decision 123 Main Street 403-555-0198 transcript begins"}), encoding="utf-8")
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
            self.assertEqual([r["type"] for r in json.loads(run.stdout)["results"]], ["knowledge-concept"])
            self.assertNotIn("Check retry evidence", run.stdout)
            con = sqlite3.connect(db)
            try:
                self.assertEqual(con.execute("SELECT count(*) FROM concepts").fetchone()[0], 2)
            finally:
                con.close()

    def test_student_connector_uses_allowlisted_family_argv(self):
        from unified_recall import recall_student
        with tempfile.TemporaryDirectory() as td:
            entry = Path(td) / "memory.py"
            entry.write_text("import json,sys\nassert sys.argv[1:] == ['recall','fixture_family']\nprint(json.dumps({'lessons': ['123 Main Street 403-555-0198 transcript body']}))\n", encoding="utf-8")
            result = recall_student(entry, "fixture_family")
            self.assertEqual(result["type"], "student-family")
            self.assertNotIn("123 Main Street", json.dumps(result))
            with self.assertRaises(ValueError):
                recall_student(entry, "fixture_family", excerpts=True)
            with self.assertRaises(ValueError):
                recall_student(entry, "fixture_family; arbitrary")

    def test_knowledge_filters_before_limiting_and_fails_closed_on_invalid_db(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "brain.db"
            con = sqlite3.connect(db)
            try:
                con.execute("CREATE TABLE concepts (id TEXT,title TEXT,content TEXT,collection TEXT,deleted_at TEXT,updated_at TEXT)")
                con.executemany(
                    "INSERT INTO concepts VALUES (?,?,?,?,NULL,?)",
                    [(str(i), "Recent", "Unrelated", "project", "2026") for i in range(101)]
                    + [("old", "Decision", "Unique retry evidence", "project", "2020")],
                )
                con.commit()
            finally:
                con.close()
            cmd = [sys.executable, "-B", str(ROOT / "scripts" / "unified_recall.py"),
                   "retry", "--scope", "project", "--knowledge-db"]
            run = subprocess.run(cmd + [str(db)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(len(json.loads(run.stdout)["results"]), 1)
            missing = Path(td) / "missing.db"
            run = subprocess.run(cmd + [str(missing)], capture_output=True, text=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("no fallback", run.stderr)
            self.assertNotIn("Traceback", run.stderr)
            self.assertFalse(missing.exists())

    def test_knowledge_reads_committed_wal_without_changing_database(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "brain.db"
            writer = sqlite3.connect(db)
            try:
                self.assertEqual(writer.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
                writer.execute("CREATE TABLE concepts (id TEXT,title TEXT,content TEXT,collection TEXT,deleted_at TEXT,updated_at TEXT)")
                writer.commit()
                writer.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                writer.execute("INSERT INTO concepts VALUES ('a','Decision','Retry evidence','project',NULL,'2026')")
                writer.commit()
                before = db.read_bytes()
                run = subprocess.run(
                    [sys.executable, "-B", str(ROOT / "scripts" / "unified_recall.py"),
                     "retry", "--scope", "project", "--knowledge-db", str(db)],
                    capture_output=True, text=True,
                )
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(len(json.loads(run.stdout)["results"]), 1)
                self.assertEqual(db.read_bytes(), before)
                self.assertEqual(writer.execute("SELECT count(*) FROM concepts").fetchone()[0], 1)
            finally:
                writer.close()

    def test_obvious_contact_details_are_filtered_across_sources(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for source in ("knowledge", "student", "project"):
                directory = root / source
                directory.mkdir()
                bodies = ["Retry at 123 Main Street", "Retry at 403-555-0198", "Retry after review"]
                records = [{"source": source, "scope": "p", "status": "verified",
                            "id": str(i), "content": body} for i, body in enumerate(bodies)]
                (directory / "notes.jsonl").write_text("\n".join(map(json.dumps, records)), encoding="utf-8")
                results = collect({source: directory}, "retry", "p", excerpts=True)
                self.assertEqual([r["excerpt"] for r in results], ["Retry after review"])
            db = root / "brain.db"
            con = sqlite3.connect(db)
            try:
                con.execute("CREATE TABLE concepts (id TEXT,title TEXT,content TEXT,collection TEXT,deleted_at TEXT,updated_at TEXT)")
                con.executemany("INSERT INTO concepts VALUES (?,?,?,'p',NULL,'2026')",
                                [(str(i), "Decision", body) for i, body in enumerate(bodies)])
                con.commit()
            finally:
                con.close()
            run = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts" / "unified_recall.py"),
                 "retry", "--scope", "p", "--knowledge-db", str(db), "--include-excerpts"],
                capture_output=True, text=True,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(len(json.loads(run.stdout)["results"]), 1)
            self.assertNotIn("Main Street", run.stdout)
            self.assertNotIn("555-0198", run.stdout)

    def test_project_default_hides_synthetic_personal_content(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td)
            (src / "exp.jsonl").write_text(json.dumps({"source":"project", "scope":"p", "status":"verified", "id":"exp", "content":"Observed at 123 Main Street; call 403-555-0198. Transcript starts here."}), encoding="utf-8")
            result = collect({"project":src}, "observed transcript", "p")
            self.assertEqual(result, [])
            for canary in ("123 Main Street", "403-555-0198", "Transcript starts"):
                self.assertNotIn(canary, json.dumps(result))


if __name__ == "__main__":
    unittest.main()
