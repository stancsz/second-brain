"""Explicit, local-only recall across selected Second Brain source directories.

Sources are opt-in JSONL exports with one record per line. See docs/unified-recall.md.
This reader never initializes or changes a source store.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

PRIVATE = re.compile(r"(?i)(?:[a-z]:[\\/]|/(?:users|home|root)/|https?://|bearer\s+|(?:password|secret|token|api[_-]?key)\s*[:=]|sk-[a-z0-9_-]{16,}|gh[pousr]_|github_pat_|-----BEGIN |transcript)")
SOURCES = {"knowledge", "student", "project"}


def collect(paths: dict[str, Path], query: str, scope: str | None = None, now=None):
    now = now or datetime.now(timezone.utc)
    terms = {x.casefold() for x in re.findall(r"[\w-]+", query) if len(x) > 1}
    hits = []
    for source, root in paths.items():
        if source not in SOURCES or not root.is_dir():
            raise ValueError("source unavailable")
        for file in sorted(root.glob("*.jsonl")):
            for line in file.read_text(encoding="utf-8").splitlines():
                record = json.loads(line)
                if not isinstance(record, dict) or record.get("source") != source:
                    raise ValueError("source mismatch")
                record_scope = record.get("scope")
                if not isinstance(record_scope, str) or not record_scope or (scope and record_scope != scope):
                    continue
                if record.get("status") not in ("active", "verified") or record.get("withdrawn") is True:
                    continue
                expiry = record.get("expires_at")
                if expiry:
                    exp = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
                    if exp.tzinfo is None or exp <= now:
                        continue
                body = record.get("content")
                if not isinstance(body, str) or PRIVATE.search(body):
                    continue
                if terms and not terms.intersection(re.findall(r"[\w-]+", body.casefold())):
                    continue
                hits.append({"source": source, "scope": record_scope, "id": record.get("id"), "content": body})
    return hits


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("query")
    p.add_argument("--scope", required=True, help="Exact project or skill scope to recall")
    for source in sorted(SOURCES):
        p.add_argument("--" + source + "-dir", type=Path, help="Explicit local JSONL source directory")
    a = p.parse_args(argv)
    paths = {s: getattr(a, s + "_dir") for s in SOURCES if getattr(a, s + "_dir") is not None}
    if not paths:
        p.error("Pass at least one explicit source directory.")
    try:
        result = collect(paths, a.query, a.scope)
    except (OSError, ValueError, json.JSONDecodeError):
        p.exit(1, "Recall source unavailable or invalid; no fallback was used.\n")
    print(json.dumps({"scope": a.scope, "results": result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
