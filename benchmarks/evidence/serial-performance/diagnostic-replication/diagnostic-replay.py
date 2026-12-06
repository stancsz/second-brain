"""Collect stage and host timing while replaying the frozen serial workload."""

import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from time import perf_counter

sys.path.insert(0, str(Path.cwd() / "benchmarks"))
import serial_performance as perf


def system_times():
    result = (wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME())
    if not ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(item) for item in result)):
        raise ctypes.WinError()
    return [(item.dwHighDateTime << 32) | item.dwLowDateTime for item in result]


def observation():
    return {"utc": datetime.now(timezone.utc).isoformat(),
            "host_100ns_idle_kernel_user": system_times(), "counter": perf_counter()}


def install_probe():
    measure = perf.measure
    open_product = perf.open_product
    copy_tree = perf.shutil.copytree

    def measured(system, directory, engram, roster, source, ids):
        events = {}

        def track_copy(src, target, *args, **kwargs):
            top_restore = Path(target).parent == directory / "restored"
            if not top_restore:
                return copy_tree(src, target, *args, **kwargs)
            events["artifact_copy_start"] = observation()
            result = copy_tree(src, target, *args, **kwargs)
            events["artifact_copy_end"] = observation()
            return result

        def track_open(arm, location, executable, portable=None):
            restoring = location.name == "restored"
            state = "restore" if restoring else "work"
            events[state + "_open_start"] = observation()
            product = open_product(arm, location, executable, portable)
            events[state + "_open_end"] = observation()
            if restoring:
                lookup = product.search
                def first_lookup(query):
                    product.search = lookup
                    events["restored_lookup_start"] = observation()
                    answer = lookup(query)
                    events["restored_lookup_end"] = observation()
                    return answer
                product.search = first_lookup
            return product

        perf.open_product = track_open
        perf.shutil.copytree = track_copy
        events["arm_start"] = observation()
        try:
            return measure(system, directory, engram, roster, source, ids)
        finally:
            events["arm_end"] = observation()
            perf.open_product = open_product
            perf.shutil.copytree = copy_tree
            perf.write_json(directory / "diagnostics.json", events)

    perf.measure = measured


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--prepared-from", required=True, type=Path)
    parser.add_argument("--engram", required=True, type=Path)
    parser.add_argument("--second-brain-revision", required=True)
    args = parser.parse_args()
    args.phase = "confirmation"
    args.only = None
    args.second_brain_root = Path.cwd()
    design = dict(revision=args.second_brain_revision, orders=perf.ORDERS,
                  seed=perf.SEEDS["confirmation"], instrumentation_sha256=perf.digest(Path(__file__)),
                  goal="Separate observations of open, copy and first lookup latency from the original study.")
    packet = args.output.with_name(args.output.name + "-design.json")
    packet.write_text(json.dumps(design, indent=2)+"\n", encoding="utf-8")
    install_probe()
    perf.run(args)


if __name__ == "__main__":
    main()
