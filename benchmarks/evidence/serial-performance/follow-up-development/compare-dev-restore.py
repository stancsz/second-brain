"""Compare two existing portable restores on the same development Bundle."""
import json
from pathlib import Path
import statistics
import subprocess
import sys
from time import perf_counter

repo = Path.cwd().resolve()
sys.path.insert(0, str(repo / "benchmarks"))
import serial_performance as perf
from fixtures import cases, select, score

study = Path(sys.argv[1])
source = study / "candidate-6/working/notes"
out = study / "portable-restore-dev"
out.mkdir(exist_ok=False)
store = out / "snapshot-store"
control = perf.fingerprint(source)
roster = cases(perf.SEEDS["baseline"], 50)
example = next(case for case in roster if case.correction is not None)
storage = [sys.executable, repo / "scripts/storage_cli.py", "--json"]
data = subprocess.check_output([*storage, "push", "--backend", "local", "--store", store, "--bundle", source],
                               encoding="utf-8", timeout=600)
snapshot = json.loads(data)["snapshot_id"]
arms = ("folder", "snapshot", "snapshot", "folder")
notes = {}
for number, arm in enumerate(arms, 1):
    directory = out / f"trial-{number}-{arm}"
    started = perf_counter()
    if arm == "folder":
        client = perf.open_product("second-brain", directory, None, source)
    else:
        subprocess.run([*storage, "pull", "--backend", "local", "--store", store,
                        "--dest", directory / "notes", "--snapshot", snapshot],
                       capture_output=True, check=True, timeout=600)
        client = perf.SerialSecondBrain(directory)
    try:
        answer = select(example.query, example.scope, client.search(example.query))
        duration = perf_counter() - started
        if score(example, answer) != "verified":
            raise SystemExit("First recovered answer did not verify")
        rows = list(perf.retrieve(client, roster, "recovered", {}))
        if len(rows) != 300 or any(row["outcome"] not in perf.PASSED for row in rows):
            raise SystemExit("Recovery did not preserve all answers")
    finally:
        client.close()
    receipt = directory / "receipts.jsonl.gz"
    perf.write_receipts(receipt, rows)
    perf.write_json(directory / "result.json",
                    {"arm": arm, "seconds": duration, "snapshot": snapshot if arm == "snapshot" else None,
                     "first_verified": answer, "scored": len(rows), "receipt_sha256": perf.digest(receipt)})
    print(f"{arm}: {duration:.3f}s; 300/300", flush=True)
    notes.setdefault(arm, []).append(duration)
if perf.fingerprint(source) != control:
    raise SystemExit("Source Bundle changed")
summary = {"case_seed": perf.SEEDS["baseline"], "source_sha256": control,
           "trial_seconds": notes, "median_seconds": {k: statistics.median(v) for k, v in notes.items()}}
perf.write_json(out / "summary.json", summary)
print(json.dumps(summary["median_seconds"]))
