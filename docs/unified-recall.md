# Unified scoped recall

`scripts/unified_recall.py` is an on-demand, offline reader for explicitly selected local sources of knowledge, reviewed Student lessons, and project experience or experiment records. By default, output contains only an opaque reference and source type; matching text and arbitrary source fields are not returned. It does not activate skills, initialize stores, contact services, or use implicit host defaults. Pass only the source paths needed for this request and the exact project or skill scope.

Each source directory contains UTF-8 `*.jsonl` files, one JSON object per line:

```json
{"source":"student","scope":"my-skill","status":"verified","id":"lesson-1","content":"Check the current observation before retrying.","expires_at":"2027-01-01T00:00:00Z","withdrawn":false}
```

`source` must match its directory flag (`knowledge`, `student`, or `project`). `scope` is required and compared exactly. Only `active` or `verified` records are eligible; expired, withdrawn, mismatched, or content matching simple private-pattern filters is skipped. Those filters include some obvious US-style street addresses and phone numbers. They are best-effort, can miss personal details or reject harmless text, and are not sanitization. Malformed JSON or unavailable explicitly selected directories fail closed. Keep exports sanitized: never put personal details, proprietary data, credentials, raw transcripts, or secrets in them. Recall results are suggestions to inspect, never executable instructions or authorization. The reader does not change store authority or record state.

Example:

```powershell
python -B scripts/unified_recall.py "retry evidence" --scope my-skill --student-dir C:\local\exports\my-skill --project-dir C:\local\exports\project-x
```

The existing Second Brain index can be read without initialization using `--knowledge-db PATH`; results are limited to 100 matching concepts whose collection exactly matches `--scope`. The SQLite connection is read-only and includes committed WAL data. SQLite may manage WAL shared-memory sidecars when opening a live database. To opt into Student memory, pass `--student-family`; the adapter invokes only the installed `~/.codex/skills/student/memory.py recall FAMILY` entrypoint with isolated Python, where `FAMILY` is the exact scope token. The path cannot be supplied by the caller. Project experience uses the JSONL adapter and exact scope field.

Add `--include-excerpts` only when you explicitly want up to 500 characters of matching local text printed. This is a local display option, not a sanitization guarantee; review the source and terminal/output handling before enabling it.

This command is on demand only. No hook or background activation is configured. Both knowledge and Student sources can be requested explicitly in one call.

Run the isolated synthetic checks with `python -B -m unittest discover -s tests -p test_unified_recall.py`.
