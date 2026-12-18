# Unified scoped recall

`scripts/unified_recall.py` is an on-demand, offline reader for explicitly selected local exports of knowledge, reviewed Student lessons, and project experience or experiment records. It does not activate skills, initialize stores, contact services, or use implicit host defaults. Pass only the source directories needed for this request and the exact project or skill scope.

Each source directory contains UTF-8 `*.jsonl` files, one JSON object per line:

```json
{"source":"student","scope":"my-skill","status":"verified","id":"lesson-1","content":"Check the current observation before retrying.","expires_at":"2027-01-01T00:00:00Z","withdrawn":false}
```

`source` must match its directory flag (`knowledge`, `student`, or `project`). `scope` is required and compared exactly. Only `active` or `verified` records are eligible; expired, withdrawn, mismatched, or private-looking content is skipped. Malformed JSON or unavailable explicitly selected directories fail closed. Keep exports sanitized: never put personal details, proprietary data, credentials, raw transcripts, or secrets in them. Recall results are suggestions to inspect, never executable instructions or authorization. The reader does not change store authority or record state.

Example:

```powershell
python -B scripts/unified_recall.py "retry evidence" --scope my-skill --student-dir C:\local\exports\my-skill --project-dir C:\local\exports\project-x
```

This command is on demand only. No hook or background activation is configured. The source export step is intentionally separate; provide only approved, local exports for this invocation.

Run the isolated synthetic checks with `python -B -m unittest tests.test_unified_recall`.
