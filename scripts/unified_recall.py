"""Explicit, local-only recall across selected Second Brain source directories.

Sources are opt-in JSONL exports with one record per line. See docs/unified-recall.md.
This reader never initializes or changes a source store.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys

PRIVATE = re.compile(r"(?i)(?:[a-z]:[\\/]|/(?:users|home|root)/|https?://|bearer\s+|(?:password|secret|token|api[_-]?key)\s*[:=]|sk-[a-z0-9_-]{16,}|gh[pousr]_|github_pat_|-----BEGIN |transcript)")
PERSONAL = re.compile(
    r"(?i)(?:\b\d{1,6}\s+(?:[a-z0-9]+\s+){1,4}(?:street|st|avenue|ave|road|rd|lane|ln|drive|dr|court|ct|boulevard|blvd)\b"
    r"|(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}(?!\d))"
)


def private_text(text):
    return bool(PRIVATE.search(text) or PERSONAL.search(text))

SOURCES = {"knowledge", "student", "project"}


def result_item(source, scope, ident, content, excerpts=False):
    opaque = hashlib.sha256(f"{source}\0{scope}\0{ident}\0{content}".encode("utf-8")).hexdigest()[:20]
    item = {"ref": opaque, "type": {"knowledge":"knowledge-concept", "student":"student-family", "project":"project-record"}[source]}
    if excerpts:
        item["excerpt"] = content[:500]
    return item


def collect(paths: dict[str, Path], query: str, scope: str | None = None, now=None, excerpts=False):
    if not isinstance(scope, str) or not scope.strip():
        raise ValueError("explicit nonblank scope required")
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
                if not isinstance(record_scope, str) or not record_scope or record_scope != scope:
                    continue
                if record.get("status") not in ("active", "verified") or record.get("withdrawn") is True:
                    continue
                expiry = record.get("expires_at")
                if expiry:
                    exp = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
                    if exp.tzinfo is None or exp <= now:
                        continue
                body = record.get("content")
                if not isinstance(body, str) or private_text(body):
                    continue
                if terms and not terms.intersection(re.findall(r"[\w-]+", body.casefold())):
                    continue
                hits.append(result_item(source, record_scope, record.get("id"), body, excerpts))
    return hits


def recall_student(memory_script: Path, family: str, excerpts=False):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", family):
        raise ValueError("scope")
    proc = subprocess.run([sys.executable, "-I", "-B", str(memory_script), "recall", family], capture_output=True, text=True, timeout=45, check=False)
    if proc.returncode:
        raise ValueError("student unavailable")
    payload = json.loads(proc.stdout)
    rendered = json.dumps(payload, ensure_ascii=False)
    if excerpts and private_text(rendered):
        raise ValueError("unsafe student result")
    return result_item("student", family, "family", rendered, excerpts)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("query")
    p.add_argument("--scope", required=True, help="Exact project or skill scope to recall")
    p.add_argument("--include-excerpts", action="store_true", help="Opt in to at most 500 characters of locally printed matching text; screening is best-effort")
    p.add_argument("--knowledge-db", type=Path, help="Explicit existing Second Brain SQLite index (read-only)")
    p.add_argument("--student-family", action="store_true", help="Opt in to Student MEMORY recall for the exact --scope family, using the installed trusted entrypoint")
    p.add_argument("--project-dir", type=Path, help="Explicit project experience JSONL directory")
    for source in sorted(SOURCES - {"project"}):
        p.add_argument("--" + source + "-dir", type=Path, help="Explicit local JSONL source directory")
    p.add_argument("--project-jsonl-dir", dest="project_dir", type=Path, help="Explicit project JSONL directory")
    a = p.parse_args(argv)
    if not a.scope.strip():
        p.error("--scope must be nonblank")
    paths = {s: getattr(a, s + "_dir") for s in SOURCES if getattr(a, s + "_dir") is not None}
    if not paths and not a.knowledge_db and not a.student_family:
        p.error("Pass at least one explicit source directory.")
    try:
        result = collect(paths, a.query, a.scope, excerpts=a.include_excerpts)
        if a.knowledge_db:
            terms = {x.casefold() for x in re.findall(r"[\w-]+", a.query) if len(x) > 1}
            # Read the live WAL as well as the main database. SQLite may manage
            # shared-memory sidecars, but this connection cannot write the DB.
            db = sqlite3.connect(a.knowledge_db.resolve().as_uri() + "?mode=ro", uri=True)
            try:
                # Apply the text and privacy filters before the result limit.
                # A recent unrelated note must not hide an older matching one.
                rows = db.execute("SELECT id,title,content,collection FROM concepts WHERE deleted_at IS NULL AND collection=? ORDER BY updated_at DESC, id", (a.scope,))
                matched = 0
                for ident, title, content, collection in rows:
                    body = f"{title}\n{content or ''}"
                    if (not terms or terms.intersection(re.findall(r"[\w-]+", body.casefold()))) and not private_text(body):
                        result.append(result_item("knowledge", collection, ident, body, a.include_excerpts))
                        matched += 1
                        if matched >= 100:
                            break
            finally:
                db.close()
        if a.student_family:
            trusted = Path.home() / ".codex" / "skills" / "student" / "memory.py"
            if not trusted.is_file() or trusted.is_symlink():
                raise ValueError("student unavailable")
            result.append(recall_student(trusted, a.scope, a.include_excerpts))
    except (OSError, ValueError, sqlite3.Error, subprocess.SubprocessError):
        p.exit(1, "Recall source unavailable or invalid; no fallback was used.\n")
    print(json.dumps({"results": result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
