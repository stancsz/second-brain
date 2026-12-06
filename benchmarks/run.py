"""Run and compare synthetic memory workflows from a frozen manifest."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter

from adapters import BasicMemory, Engram, MarkdownVault, SecondBrain
from fixtures import FAMILIES, Note, PASSED, cases, paired_interval, roster_digest, score, select
from fixtures import validate_controls


HERE = Path(__file__).resolve().parent
IMPLEMENTATION = ("adapters.py", "fixtures.py", "run.py")
PHASES = ("recall", "recovered")
SYSTEMS = ("second-brain", "basic-memory", "engram", "markdown")
SEEDS = {"development": 31847, "confirmation": 72280}


def dumps(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_data(seed):
    validate_controls()
    roster = cases(seed, 50)
    if {case.initial[0].service for case in roster} & {
        case.initial[0].service for case in cases(SEEDS["development"], 2)
    }:
        raise ValueError("Confirmation cases overlap development")
    manifest = {"schema": 1, "seed": seed, "n": len(roster),
                "families": dict(Counter(case.family for case in roster)),
                "roster_sha256": roster_digest(roster),
                "implementation_sha256": {name: digest(HERE / name) for name in IMPLEMENTATION}}
    return manifest, roster


def capture(product, roster):
    errors, times = {}, {"initial_seconds": 0.0, "correction_seconds": 0.0}
    # Load every original record before applying corrections or issuing queries.
    for case in roster:
        started = perf_counter()
        try:
            for item in case.initial:
                product.add(item)
        except Exception as exc:
            errors[case.id] = f"capture: {exc}"
        times["initial_seconds"] += perf_counter() - started
    for case in roster:
        if case.id in errors or case.correction is None:
            continue
        started = perf_counter()
        try:
            product.update(case.correction)
        except Exception as exc:
            errors[case.id] = f"correction: {exc}"
        times["correction_seconds"] += perf_counter() - started
    return errors, times


def retrieve(product, roster, phase, errors, terminal_error=None):
    for case in roster:
        started = perf_counter()
        error = terminal_error or errors.get(case.id)
        candidates, answer = [], None
        if error is None:
            try:
                candidates = product.search(case.query)
                answer = select(case.query, case.scope, candidates)
            except Exception as exc:
                error = f"retrieval: {exc}"
        yield {"id": case.id, "family": case.family, "phase": phase,
               "elapsed_ms": round((perf_counter() - started) * 1000, 3),
               "error": error, "answer": answer, "candidates": candidates,
               "outcome": score(case, answer, error)}


def setup(args):
    if args.system == "engram":
        if not args.engram or not args.engram.is_file():
            raise ValueError("--engram must identify the installed release executable")
        executable = str(args.engram.resolve())
        version = subprocess.check_output([executable, "version"], text=True).strip()
        binary_digest = digest(args.engram)
        return lambda directory: Engram(directory, executable), {
            "version": version, "executable_sha256": binary_digest,
        }
    if args.system == "basic-memory":
        return BasicMemory, {"version": BasicMemory.version, "search": "hybrid; fastembed"}
    if args.system == "second-brain":
        revision = subprocess.check_output(["git", "-C", str(HERE.parent), "rev-parse", "HEAD"],
                                           text=True).strip()
        clean = subprocess.run(["git", "-C", str(HERE.parent), "diff", "--quiet", "HEAD",
                                "--", "scripts", "references"], check=False).returncode == 0
        return SecondBrain, {"revision": revision, "product_paths_match_head": clean}
    return MarkdownVault, {"version": "shell-equivalent standard-library vault workflow"}


def write_receipts(path, rows):
    with path.open("wb") as target, gzip.GzipFile(filename="", mode="wb", fileobj=target, mtime=0) as output:
        for row in rows:
            output.write((dumps(row) + "\n").encode("utf-8"))


def run(args):
    if args.manifest:
        manifest = read_json(args.manifest)
        computed, roster = frozen_data(manifest["seed"])
        if manifest != computed:
            raise ValueError("Frozen manifest differs from fixtures or implementation")
    else:
        roster = cases(SEEDS["development"], 2)
        manifest = {"schema": 1, "seed": SEEDS["development"], "n": len(roster),
                    "roster_sha256": roster_digest(roster)}
    factory, version = setup(args)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    print(f"{args.system}: {len(roster)} cases", flush=True)
    started = perf_counter()
    original = None
    terminal_error = None
    errors, times = {}, {}
    try:
        original = factory(output / "original")
        setup_seconds = perf_counter() - started
        errors, times = capture(original, roster)
        print(f"{args.system}: capture complete with {len(errors)} case errors", flush=True)
        rows = list(retrieve(original, roster, "recall", errors))
    except Exception as exc:
        setup_seconds = perf_counter() - started
        terminal_error = f"setup: {exc}"
        rows = list(retrieve(None, roster, "recall", errors, terminal_error))
    finally:
        if original:
            original.close()
    started = perf_counter()
    restored = None
    if original is not None and terminal_error is None:
        try:
            restored = original.restore(output / "restored")
        except Exception as exc:
            terminal_error = f"restore: {exc}"
    restore_seconds = perf_counter() - started
    try:
        rows.extend(retrieve(restored, roster, "recovered", errors, terminal_error))
    finally:
        if restored:
            restored.close()
    receipts = output / "receipts.jsonl.gz"
    write_receipts(receipts, rows)
    summary = summarize(rows, roster)
    result = {"system": args.system, "version": version, "python": platform.python_version(),
              "os": platform.system(), "release": platform.release(), "machine": platform.machine(),
              "roster": manifest, "receipts_sha256": digest(receipts),
              "times": {"setup_seconds": setup_seconds, "restore_seconds": restore_seconds, **times},
              "summary": summary, "terminal_error": terminal_error}
    write_json(output / "run.json", result)
    print(dumps(summary), flush=True)
    return int(terminal_error is not None)


def summarize(rows, roster):
    outcomes = {}
    verified = {}
    for phase in PHASES:
        phase_rows = [row for row in rows if row["phase"] == phase]
        verified[phase] = {row["id"] for row in phase_rows if row["outcome"] in PASSED}
        positive = [row["elapsed_ms"] for row in phase_rows if row["error"] is None]
        outcomes[phase] = {
            "outcomes": dict(Counter(row["outcome"] for row in phase_rows)),
            "accepted": len(verified[phase]),
            "by_family": {family: sum(row["id"] in verified[phase] for row in phase_rows
                                      if row["family"] == family) for family in FAMILIES},
            "median_ms": round(statistics.median(positive), 3) if positive else None,
        }
    real_sources = {note.source for case in roster for note in case.initial if note.source}
    outcomes["fabricated_source_answers"] = sum(
        row["answer"] is not None and row["answer"].get("source") not in real_sources for row in rows)
    outcomes["previously_passing_cases_lost_on_restore"] = sorted(
        verified["recall"] - verified["recovered"])
    return outcomes


def verified_receipts(directory):
    run_record = read_json(directory / "run.json")
    receipts = directory / "receipts.jsonl.gz"
    if digest(receipts) != run_record["receipts_sha256"]:
        raise ValueError(f"Receipt hash mismatch: {directory.name}")
    manifest = run_record["roster"]
    roster = cases(manifest["seed"], manifest["n"] // len(FAMILIES))
    if roster_digest(roster) != manifest["roster_sha256"]:
        raise ValueError("Receipts refer to an unknown roster")
    expected_ids = {case.id: case for case in roster}
    scores = {phase: {} for phase in PHASES}
    with gzip.open(receipts, "rt", encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle]
    for row in rows:
        case = expected_ids[row["id"]]
        phase_scores = scores[row["phase"]]
        if row["id"] in phase_scores or row["family"] != case.family:
            raise ValueError("Duplicate or inconsistent result")
        answer = None if row["error"] else select(case.query, case.scope, row["candidates"])
        outcome = score(case, answer, row["error"])
        if outcome != row["outcome"] or answer != row["answer"]:
            raise ValueError("Saved score differs from independent replay")
        phase_scores[row["id"]] = outcome
    if any(set(scored) != set(expected_ids) for scored in scores.values()):
        raise ValueError("Missing terminal receipt")
    if summarize(rows, roster) != run_record["summary"]:
        raise ValueError("Saved summary differs from independent replay")
    return run_record, scores


def compare(directories):
    results = {}
    for path in directories:
        record, scores = verified_receipts(path)
        if record["system"] in results:
            raise ValueError("Duplicate system")
        results[record["system"]] = (record, scores)
    candidate, own_scores = results["second-brain"]
    pairwise = {}
    for peer, (record, peer_scores) in results.items():
        if record["roster"] != candidate["roster"]:
            raise ValueError("Systems ran different frozen manifests")
        if peer != "second-brain" and record["terminal_error"] is None:
            pairwise[peer] = {phase: paired_interval(own_scores[phase], peer_scores[phase])
                              for phase in PHASES}
    summary = candidate["summary"]
    n = candidate["roster"]["n"]
    competitive = (
        n >= 300 and not candidate["terminal_error"]
        and all(summary[phase]["accepted"] / n >= 0.9 for phase in PHASES)
        and not summary["fabricated_source_answers"]
        and not summary["previously_passing_cases_lost_on_restore"]
        and all(peer in pairwise and all(pairwise[peer][phase]["lower_pp"] > -5
                                         for phase in PHASES)
                for peer in ("basic-memory", "engram"))
    )
    return {"competitive_on_this_roster": competitive, "paired_intervals_pp": pairwise,
            "missing_primary_results": [peer for peer in ("basic-memory", "engram")
                                        if peer not in pairwise]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    freeze = modes.add_parser("freeze")
    freeze.add_argument("manifest", type=Path)
    freeze.add_argument("--seed", type=int, default=SEEDS["confirmation"])
    execute = modes.add_parser("run")
    execute.add_argument("system", choices=SYSTEMS)
    execute.add_argument("output", type=Path, help="new directory for this isolated run")
    execute.add_argument("--manifest", type=Path, help="omit for 12 development cases")
    execute.add_argument("--engram", type=Path, help="path to Engram release executable")
    compare_cmd = modes.add_parser("compare")
    compare_cmd.add_argument("directories", type=Path, nargs="+")
    args = parser.parse_args()
    if args.mode == "freeze":
        manifest, _ = frozen_data(args.seed)
        if args.manifest.exists():
            raise ValueError("Choose a new destination to preserve the original freeze")
        write_json(args.manifest, manifest)
    elif args.mode == "run":
        return run(args)
    else:
        print(json.dumps(compare(args.directories), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
