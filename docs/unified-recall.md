# Unified scoped recall

`scripts/unified_recall.py` is an on-demand, offline reader for explicitly selected local sources of knowledge, reviewed Student lessons, and project experience or experiment records. It does not activate skills, initialize stores, contact services, or use implicit host defaults. Pass only the source paths needed for this request and the exact project or skill scope.

Each source directory contains UTF-8 `*.jsonl` files, one JSON object per line:

```json
{"source":"student","scope":"my-skill","status":"verified","id":"lesson-1","content":"Check the current observation before retrying.","expires_at":"2027-01-01T00:00:00Z","withdrawn":false}
```

`source` must match its directory flag (`knowledge`, `student`, or `project`). `scope` is required and compared exactly. Only `active` or `verified` records are eligible; expired, withdrawn, mismatched, or private-looking content is skipped. Malformed JSON or unavailable explicitly selected directories fail closed. Keep exports sanitized: never put personal details, proprietary data, credentials, raw transcripts, or secrets in them. Recall results are suggestions to inspect, never executable instructions or authorization. The reader does not change store authority or record state.

Example:

```powershell
python -B scripts/unified_recall.py "retry evidence" --scope my-skill --student-dir C:\local\exports\my-skill --project-dir C:\local\exports\project-x
```

The existing Second Brain index can be read without initialization using `--knowledge-db PATH`; results are limited to concepts whose collection exactly matches `--scope`. The Student connector uses the allowlisted invocation `python -I -B MEMORY.PY recall FAMILY`, where `MEMORY.PY` is an explicitly supplied trusted entrypoint and `FAMILY` is the exact scope token. Project experience uses the JSONL adapter and exact scope field. Never point the reader at an untrusted executable or unreviewed export.

This command is on demand only. No hook or background activation is configured. For example, use `--student-memory PATH` in place of `--student-dir DIR` when a trusted Student entrypoint is available. Both sources can be requested explicitly in one call.

Run the isolated synthetic checks with `python -B -m unittest tests.test_unified_recall`.
