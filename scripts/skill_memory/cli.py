"""Read and manage an embedded skill's local memory."""

import argparse
import json
import os
import sqlite3
from collections import Counter
from pathlib import Path

from . import Store, TOKEN_FIELDS, __version__


def report(rows):
    failures = {}
    for row in rows:
        code = row["error_code"]
        if code and row["outcome"] != "ok":
            failures.setdefault(code, {"count": 0, "run_ids": []})
            failures[code]["count"] += 1
            failures[code]["run_ids"].append(row["run_id"])
    return {"runs": rows, "summary": {
        "outcomes": dict(Counter(row["outcome"] for row in rows)),
        "recoveries": dict(Counter(row["recovery"] for row in rows if row["recovery"])),
        "dispatches": sum(row["dispatches"] for row in rows),
        "unknown_usage_attempts": sum(row["unknown_attempts"] for row in rows),
        "known_tokens": {
            key: sum(observed) if (observed := [row["tokens"][key] for row in rows
                                                 if row["tokens"][key] is not None]) else None
            for key in TOKEN_FIELDS
        },
        "unresolved": failures,
    }}


def main(argv=None, default_skill=None):
    parser = argparse.ArgumentParser(prog="skill-memory", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--skill", default=default_skill, required=default_skill is None)
    parser.add_argument("--workspace", default=os.environ.get("SKILL_MEMORY_DIR"))
    subcommands = parser.add_subparsers(dest="command", required=True)
    for name in ("report", "export-otlp"):
        sub = subcommands.add_parser(name)
        sub.add_argument("--limit", type=int, default=100)
        sub.add_argument("--run-id")
        if name == "export-otlp":
            sub.add_argument("--endpoint", required=True)
    subcommands.add_parser("recall").add_argument("--error")
    subcommands.add_parser("disable").add_argument("lesson_id")
    args = parser.parse_args(argv)
    if not args.workspace:
        parser.error("Set SKILL_MEMORY_DIR or pass --workspace.")
    try:
        store = Store(Path(args.workspace).resolve(), args.skill)
        if args.command == "recall":
            result = {"lessons": store.recall(args.error)}
        elif args.command == "disable":
            result = {"disabled": store.database.is_file() and store.disable(args.lesson_id)}
        else:
            rows = store.runs(args.limit, args.run_id)
            if args.command == "report":
                result = report(rows)
            else:
                from .otlp import export
                result = {"signals": export(args.endpoint, args.skill, rows), "runs": len(rows)}
    except ImportError:
        parser.exit(1, "Install the optional opentelemetry-proto dependency to export.\n")
    except (ValueError, OSError, sqlite3.Error) as exc:
        message = str(exc) if isinstance(exc, ValueError) else "Skill memory store is unavailable."
        parser.exit(1, message + "\n")
    print(json.dumps({"skill_id": args.skill, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
