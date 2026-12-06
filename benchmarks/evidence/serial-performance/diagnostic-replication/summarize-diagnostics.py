import csv
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
output = csv.writer(sys.stdout, lineterminator="\n")
output.writerow(["round", "tool", "artifact_copy_s", "native_open_s", "first_lookup_s",
                 "usable_recovery_s", "mean_host_busy_pct_during_arm"])
for file in sorted(root.glob("round-*/*/diagnostics.json")):
    event = json.loads(file.read_text(encoding="utf-8"))
    result_file = file.with_name("result.json")
    if not result_file.exists():
        continue
    result = json.loads(result_file.read_text(encoding="utf-8"))
    if result.get("error"):
        continue
    def span(left, right):
        return event[right]["counter"] - event[left]["counter"]
    copy = span("artifact_copy_start", "artifact_copy_end") if "artifact_copy_end" in event else 0
    opening = span("restore_open_start", "restore_open_end") - copy
    first = span("restored_lookup_start", "restored_lookup_end")
    wall = result["metrics"]["first_verified_after_restore_seconds"]
    cpu_left = event["arm_start"]["host_100ns_idle_kernel_user"]
    cpu_right = event["arm_end"]["host_100ns_idle_kernel_user"]
    idle, kernel, user = (right - left for left, right in zip(cpu_left, cpu_right))
    busy = 100 * (1 - idle / (kernel + user))
    output.writerow([file.parent.parent.name, file.parent.name,
                     *[round(value, 4) for value in (copy, opening, first, wall, busy)]])
