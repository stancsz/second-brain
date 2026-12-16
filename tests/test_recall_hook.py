#!/usr/bin/env python3
"""Tests for the proactive-recall hook (Mode 2).

The hook runs on every UserPromptSubmit, so it must be fast, must never
block a prompt (always exit 0), must turn arbitrary prose into a safe FTS
query, and must never surface raw conversation transcripts.
"""
import json
from contextlib import ExitStack
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

HOOKS_DIR = Path(__file__).parent.parent / "hooks"
SCRIPTS_DIR = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(HOOKS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR))
import recall_memories as recall  # noqa: E402
from brain import SecondBrain  # noqa: E402

HOOK = HOOKS_DIR / "recall_memories.py"


class TestInstall(unittest.TestCase):
    def test_repeat_install_preserves_settings_bytes(self):
        script = (HOOKS_DIR.parent / "install.sh").read_text(encoding="utf-8")
        block = script.split("python3 - <<PYEOF\n")[-1].split("\nPYEOF")[0]
        with tempfile.TemporaryDirectory() as folder:
            settings = Path(folder) / "settings.json"
            block = block.replace("$PY_SETTINGS_FILE", str(settings))
            subprocess.run([sys.executable, "-c", block], check=True, capture_output=True)
            data = json.loads(settings.read_text(encoding="utf-8"))
            self.assertEqual(len(data["hooks"]), 3)
            settings.write_text(json.dumps(data), encoding="utf-8")
            before = settings.read_bytes()
            subprocess.run([sys.executable, "-c", block], check=True, capture_output=True)
            self.assertEqual(settings.read_bytes(), before)


class TestBuildFtsQuery(unittest.TestCase):
    def test_strips_punctuation_and_operators(self):
        # Raw prompt has chars that would break FTS5 MATCH; result must be safe.
        q = recall._build_fts_query("What's the deal with the checkout-service? (broken!)")
        self.assertIsNotNone(q)
        self.assertNotIn("(", q)
        self.assertNotIn("?", q)
        self.assertNotIn("-", q)
        # Every term is double-quoted (literal) and OR-joined.
        self.assertIn('"checkout"', q)
        self.assertIn(" OR ", q)

    def test_drops_stopwords_and_short_tokens(self):
        q = recall._build_fts_query("what is the to a in on of")
        self.assertIsNone(q)  # nothing meaningful survives

    def test_low_signal_prompt_returns_none(self):
        self.assertIsNone(recall._build_fts_query("ok thanks!"))
        self.assertIsNone(recall._build_fts_query(""))

    def test_dedupes_terms(self):
        q = recall._build_fts_query("redis redis redis caching")
        self.assertEqual(q.count('"redis"'), 1)

    def test_caps_term_count(self):
        prompt = " ".join(f"term{i}" for i in range(50))
        q = recall._build_fts_query(prompt, max_terms=10)
        self.assertEqual(q.count(" OR ") + 1, 10)

    def test_resulting_query_is_valid_fts(self):
        # The produced query must actually run against FTS5 without error.
        with tempfile.TemporaryDirectory() as td, ExitStack() as cleanup:
            b = SecondBrain(Path(td) / "b.db")
            cleanup.callback(b.close)
            b.add("Checkout timeout", "raised gateway timeout to 30s")
            q = recall._build_fts_query("why is checkout timing out?? (urgent)")
            hits = b.search(q, limit=5)  # must not raise
            self.assertTrue(any("Checkout" in h["title"] for h in hits))


class TestRecall(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.db = str(Path(self.td) / "brain.db")
        b = SecondBrain(self.db)
        self.addCleanup(b.close)
        b.add("Checkout service timeout fix",
              "raised API gateway timeout to 30s after the incident",
              collection="Engineering", tags=["checkout", "incident"])
        b.add("Redis caching layer",
              "session keys TTL 300s, invalidate on logout",
              collection="Engineering", tags=["redis"])
        # A raw transcript in the Conversations collection — must be excluded.
        b.add("2026-01-01 chat",
              '{"type":"user","message":"checkout incident postmortem"}',
              collection="Conversations", tags=["auto-capture"])
        b.close()

    def test_related_prompts_share_one_store_and_unique_searches(self):
        import store
        with mock.patch.object(store, "open_brain", wraps=store.open_brain) as opened, \
             mock.patch.object(SecondBrain, "search", autospec=True, side_effect=SecondBrain.search) as search:
            rows = recall._recall_many(["checkout", "checkout!", "redis"], self.db, 3)
            self.assertEqual(opened.call_count, 1)
            self.assertEqual(search.call_count, 2)
            self.assertEqual([r["title"] for r in rows], ["Checkout service timeout fix", "Redis caching layer"])
        self.assertEqual(recall._recall_many(["checkout", "redis"], self.db, 1), rows[:1])
        with self.assertRaises(ValueError):
            recall._recall_many(["redis"] * 4, self.db, 3)

    def test_recalls_relevant_concept(self):
        out = recall._recall("checkout timeout problem", self.db, limit=5)
        titles = [d["title"] for d in out]
        self.assertIn("Checkout service timeout fix", titles)

    def test_excludes_conversations_collection(self):
        # "incident" appears in both the Engineering note and the transcript;
        # the transcript must never be surfaced.
        out = recall._recall("incident postmortem", self.db, limit=5)
        colls = {d.get("collection") for d in out}
        self.assertNotIn("Conversations", colls)

    def test_irrelevant_prompt_returns_empty(self):
        self.assertEqual(recall._recall("haiku about the ocean", self.db, limit=5), [])

    def test_low_signal_prompt_returns_empty(self):
        self.assertEqual(recall._recall("ok thanks", self.db, limit=5), [])

    def test_limit_is_honored(self):
        out = recall._recall("engineering redis checkout incident session", self.db, limit=1)
        self.assertLessEqual(len(out), 1)

    def test_only_collection_can_include_conversations(self):
        # If explicitly scoped to Conversations, the exclusion is bypassed.
        out = recall._recall("checkout", self.db, limit=5, only_collection="Conversations")
        self.assertTrue(all(d["collection"] == "Conversations" for d in out))


class TestCompactRecallProjection(unittest.TestCase):
    """The recall hook must read a compact projection.

    The hook renders id/title/content/collection only, so it must not decode
    sources/metadata JSON or run one tag query per result. The rows and their
    order must stay identical to the default (fully hydrated) search, and the
    excluded Conversations transcript must still be dropped.
    """

    PROMPT = "checkout incident postmortem"

    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.db = str(Path(self.td) / "brain.db")
        b = SecondBrain(self.db)
        self.addCleanup(b.close)
        b.add("Checkout service timeout fix",
              "raised API gateway timeout to 30s after the incident",
              collection="Engineering", tags=["checkout", "incident"])
        b.add("Redis cache eviction policy",
              "checkout session keys TTL 300s, invalidate on logout",
              collection="Engineering", tags=["redis"])
        # A raw transcript in the Conversations collection - excluded.
        b.add("2026-01-01 chat",
              '{"type":"user","message":"checkout incident postmortem"}',
              collection="Conversations", tags=["auto-capture"])
        b.close()

        # Count the per-result tag queries the default projection triggers.
        self.tag_calls = []
        original = SecondBrain._tags_for

        def counting(brain, concept_id):
            self.tag_calls.append(concept_id)
            return original(brain, concept_id)

        patcher = mock.patch.object(SecondBrain, "_tags_for", counting)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_hook_recall_runs_no_tag_queries(self):
        self.tag_calls.clear()
        out = recall._recall(self.PROMPT, self.db, limit=2)
        self.assertTrue(out)
        self.assertEqual(self.tag_calls, [])
        for row in out:
            self.assertEqual(set(row), {"id", "title", "content", "collection"})

    def test_compact_context_matches_default_order_including_exclusion(self):
        b = SecondBrain(self.db)
        self.addCleanup(b.close)
        query = recall._build_fts_query(self.PROMPT)

        self.tag_calls.clear()
        default = b.search(query, limit=20)
        self.assertGreater(len(self.tag_calls), 0)  # default API still hydrates
        self.assertTrue(default)

        self.tag_calls.clear()
        out = recall._recall(self.PROMPT, self.db, limit=2)
        self.assertEqual(self.tag_calls, [])

        # The excluded transcript is present in the raw ranking ...
        excluded = [d for d in default
                    if d["collection"] in recall.EXCLUDED_COLLECTIONS]
        self.assertTrue(excluded)
        # ... and absent from the hook's context.
        out_ids = [d["id"] for d in out]
        for row in excluded:
            self.assertNotIn(row["id"], out_ids)

        # The remaining rows keep the exact default order and content.
        kept = [d for d in default
                if d["collection"] not in recall.EXCLUDED_COLLECTIONS]
        self.assertEqual(out_ids, [d["id"] for d in kept])
        self.assertEqual(
            [(d["id"], d["title"], d["content"], d["collection"]) for d in out],
            [(d["id"], d["title"], d["content"], d["collection"]) for d in kept],
        )
        # The rendered context is byte-identical to the default projection.
        self.assertEqual(
            recall._format_context(out),
            recall._format_context([
                {k: d[k] for k in ("id", "title", "content", "collection")}
                for d in kept
            ]),
        )

    def test_default_search_api_and_results_unchanged(self):
        b = SecondBrain(self.db)
        self.addCleanup(b.close)

        self.tag_calls.clear()
        results = b.search("checkout")
        self.assertTrue(results)
        self.assertGreater(len(self.tag_calls), 0)
        first = results[0]
        for key in ("id", "title", "content", "collection", "sources",
                    "metadata", "tags", "created_at", "updated_at"):
            self.assertIn(key, first)
        self.assertIsInstance(first["sources"], list)
        self.assertIsInstance(first["metadata"], dict)
        self.assertIsInstance(first["tags"], list)

        compact = b.search("checkout", compact=True)
        self.assertEqual([d["id"] for d in compact], [d["id"] for d in results])

    def test_compact_is_keyword_only(self):
        b = SecondBrain(self.db)
        self.addCleanup(b.close)
        with self.assertRaises(TypeError):
            b.search("checkout", None, None, 5, True)


class TestHookNeverBlocks(unittest.TestCase):
    """Subprocess-level guarantee: every input exits 0."""

    def _run(self, stdin_text, env_extra=None):
        env = dict(os.environ)
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [sys.executable, str(HOOK)],
            input=stdin_text, capture_output=True, text=True, env=env,
        )

    def test_empty_stdin(self):
        self.assertEqual(self._run("").returncode, 0)

    def test_failing_verifier_preserves_assertion_without_temp_cleanup_error(self):
        with tempfile.TemporaryDirectory() as td:
            marker = "UNIQUE_VERIFIER_REPLACE_FAILURE_13"
            script = (
                "import sys, unittest\n"
                "from unittest.mock import patch\n"
                f"sys.path.insert(0, {str(SCRIPTS_DIR)!r})\n"
                f"sys.path.insert(0, {str(Path(__file__).parent)!r})\n"
                "import test_doctor\n"
                "suite = unittest.TestSuite([test_doctor.TestDoctor('test_paired_report_uses_read_only_projection')])\n"
                f"with patch.object(test_doctor.store, 'replace_canonical', side_effect=AssertionError({marker!r})):\n"
                "    result = unittest.TextTestRunner().run(suite)\n"
                "    raise SystemExit(0 if result.wasSuccessful() else 1)\n"
            )
            result = subprocess.run(
                [sys.executable, "-c", script], capture_output=True, text=True,
                cwd=Path(__file__).resolve().parents[1], timeout=30,
            )
            combined = result.stdout + result.stderr
            self.assertNotEqual(0, result.returncode)
            self.assertIn(f"AssertionError: {marker}", combined)
            self.assertNotIn("PermissionError", combined)
            self.assertNotIn("WinError 32", combined)
            self.assertNotIn("Exception ignored in", combined)

    def test_garbage_stdin(self):
        self.assertEqual(self._run("}{not json").returncode, 0)

    def test_missing_prompt(self):
        self.assertEqual(self._run('{"hook_event_name":"UserPromptSubmit"}').returncode, 0)

    def test_skip_switch_silences_output(self):
        with tempfile.TemporaryDirectory() as td, ExitStack() as cleanup:
            db = str(Path(td) / "b.db")
            b = SecondBrain(db)
            cleanup.callback(b.close)
            b.add("Checkout timeout", "gateway 30s")
            b.close()
            proc = self._run('{"prompt":"checkout timeout"}',
                             {"SECONDBRAIN_DB": db, "SECONDBRAIN_SKIP_RECALL": "1"})
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout.strip(), "")

    def test_relevant_prompt_injects_context(self):
        with tempfile.TemporaryDirectory() as td, ExitStack() as cleanup:
            db = str(Path(td) / "b.db")
            b = SecondBrain(db)
            cleanup.callback(b.close)
            b.add("Checkout timeout fix", "raised gateway timeout to 30s",
                  collection="Engineering")
            b.close()
            proc = self._run('{"prompt":"why does checkout keep timing out?"}',
                             {"SECONDBRAIN_DB": db})
            self.assertEqual(proc.returncode, 0)
            self.assertIn("second-brain", proc.stdout)
            self.assertIn("Checkout timeout fix", proc.stdout)


if __name__ == "__main__":
    unittest.main()
