"""Compare paired Second Brain revisions on the original development workload."""
import hashlib
import json
from pathlib import Path
import sqlite3
import statistics
import sys

repo = Path.cwd().resolve()
sys.path.insert(0, str(repo / "benchmarks"))
import serial_performance as perf
from fixtures import cases

study = Path(sys.argv[1])
prototype = study / "conflict-source"
prepared = study / "baseline/prepared/second-brain"
out = study / "parallel-combined-dev"
out.mkdir(exist_ok=False)
roster = cases(perf.SEEDS["baseline"], 50)
with sqlite3.connect(prepared.joinpath("index.db").as_uri() + "?mode=ro", uri=True) as db:
    ids = dict(db.execute("SELECT title, id FROM concepts"))
source = prepared / "notes"
initial = perf.fingerprint(source)
orders = ("merged", "prototype", "prototype", "merged")
records = {}
for number, arm in enumerate(orders, 1):
    perf.adapters.ROOT = repo if arm == "merged" else prototype
    parent = out / f"{number}-{arm}"
    source_hash = hashlib.sha256((perf.adapters.ROOT / "scripts/store.py").read_bytes()).hexdigest()
    print(f"{number}: {arm}", flush=True)
    rows, record = perf.measure("second-brain", parent, None, roster, source, ids)
    receipt = parent / "receipts.jsonl.gz"
    perf.write_receipts(receipt, rows)
    if any(r["error"] for r in record["corrections"]):
        raise SystemExit("Correction operation did not finish")
    if any(r["outcome"] not in perf.PASSED for r in rows) or len(rows) != 600:
        raise SystemExit("Development recall or recovery check did not pass")
    record["store_sha256"] = source_hash
    record["receipts_sha256"] = perf.digest(receipt)
    perf.write_json(parent / "result.json", record)
    records.setdefault(arm, []).append(record["metrics"])
    print(json.dumps(record["metrics"]), flush=True)
if perf.fingerprint(source) != initial:
    raise SystemExit("Starting Bundle changed during development evaluation")
medians = {arm: {metric: statistics.median(row[metric] for row in results)
                for metric in perf.METRICS}
           for arm, results in records.items()}
perf.write_json(out / "summary.json", {"medians": medians, "round_values": records,
                                     "starting_bundle_sha256": initial, "seed": perf.SEEDS["baseline"]})
print(json.dumps(medians))
