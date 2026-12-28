import os
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bundle
from brain import SecondBrain
import store


class BundleAtomicTests(unittest.TestCase):
    def test_short_exclusive_temporary_and_cleanup_on_replace_failure(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / ("long-title-" * 8 + ".md")
            path.write_text("original", encoding="utf-8")
            def fail_replace(source, destination):
                self.assertEqual(Path(source).parent, path.parent)
                self.assertLess(len(Path(source).name), 24)
                self.assertEqual(Path(source).read_text(encoding="utf-8"), "new")
                raise OSError("replace failed")
            with mock.patch.object(bundle.os, "replace", side_effect=fail_replace):
                with self.assertRaisesRegex(OSError, "replace failed"):
                    bundle._atomic_write_text(path, "new")
            self.assertEqual(path.read_text(encoding="utf-8"), "original")
            self.assertEqual(list(path.parent.iterdir()), [path])
            bundle._atomic_write_text(path, "new")
            self.assertEqual(path.read_text(encoding="utf-8"), "new")

    @unittest.skipUnless(os.name == "nt", "Win32 path limit")
    def test_near_limit_write_and_oversize_refusal(self):
        with tempfile.TemporaryDirectory() as td:
            parent = Path(td) / ("a" * 40)
            parent.mkdir()
            path = parent / ("b" * (254 - len(str(parent)) - 4) + ".md")
            bundle._atomic_write_text(path, "safe")
            self.assertEqual(path.read_text(encoding="utf-8"), "safe")
            long_path = parent / ("c" * (295 - len(str(parent)) - 4) + ".md")
            with self.assertRaisesRegex(ValueError, "shorter SECONDBRAIN_BUNDLE"):
                bundle._atomic_write_text(long_path, "unsafe")
            self.assertEqual(list(parent.iterdir()), [path])

    @unittest.skipUnless(os.name == "nt", "Win32 path limit")
    def test_temporary_path_must_fit_even_when_target_fits(self):
        with tempfile.TemporaryDirectory() as td:
            parent = Path(td) / ("a" * 70)
            parent = parent / ("b" * (250 - len(str(parent)) - 1))
            target = parent / "a.md"
            bundle._check_windows_path(target)
            with self.assertRaisesRegex(ValueError, "shorter SECONDBRAIN_BUNDLE"):
                bundle._check_write_path(target)

    def test_export_preflight_refuses_before_removing_existing_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            brain = SecondBrain(root / "brain.db")
            try:
                brain.add("First", "one")
                brain.add("Second", "two")
                destination = root / "bundle"
                bundle.export(brain, destination)
                before = {p.relative_to(destination): p.read_bytes()
                          for p in destination.rglob("*") if p.is_file()}
                brain.add("Long title", "three")
                check = bundle._check_windows_path
                def reject(path):
                    if path.name == "long-title.md":
                        raise ValueError("Windows Bundle path is too long")
                    check(path)
                with mock.patch.object(bundle, "_check_windows_path", side_effect=reject):
                    with self.assertRaisesRegex(ValueError, "too long"):
                        bundle.export(brain, destination)
                after = {p.relative_to(destination): p.read_bytes()
                         for p in destination.rglob("*") if p.is_file()}
                self.assertEqual(before, after)
            finally:
                brain.close()

    @unittest.skipUnless(os.name == "nt", "Win32 path limit")
    def test_long_root_refused_before_dirty_marker_or_lock(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            brain = SecondBrain(root / "brain.db")
            try:
                destination = root / ("x" * 100) / ("y" * 150)
                with self.assertRaisesRegex(ValueError, "shorter SECONDBRAIN_BUNDLE"):
                    with store.canonical_mutation(brain, destination):
                        self.fail("mutation should not begin")
                self.assertFalse(destination.exists())
            finally:
                brain.close()

    @unittest.skipUnless(os.name == "nt", "Win32 path limit")
    def test_cli_reports_long_root_without_creating_database(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            database = root / "brain.db"
            destination = root / ("x" * 100) / ("y" * 150)
            cli = Path(__file__).resolve().parents[1] / "scripts" / "brain_cli.py"
            result = subprocess.run(
                [sys.executable, "-B", str(cli), "--db", str(database), "--bundle", str(destination),
                 "--json", "add", "Title", "Body"],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("shorter SECONDBRAIN_BUNDLE", result.stdout)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(database.exists())
            self.assertFalse(destination.exists())
