"""Time the same sourced memory workflow, one local product at a time."""

import argparse
import gzip
import json
import math
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import statistics
import subprocess
from time import perf_counter

import adapters
from adapters import BasicMemory, Engram, Local, MarkdownVault, SecondBrain
from fixtures import FAMILIES, PASSED, cases, roster_digest, score, select, validate_controls
from recheck_recovery import fingerprint
from run import digest, retrieve, setup, summarize, write_json, write_receipts


SYSTEMS = ("second-brain", "basic-memory", "engram", "markdown")
ORDERS = (
    SYSTEMS,
    ("basic-memory", "markdown", "second-brain", "engram"),
    ("engram", "second-brain", "markdown", "basic-memory"),
    ("markdown", "engram", "basic-memory", "second-brain"),
)
SEEDS = {"smoke": 31847, "baseline": 72280, "confirmation": 928417,
         "confirmation-optimized": 614833}
CONFIRMATION_PHASES = {"confirmation", "confirmation-optimized"}
BULK_SECONDS = 600
TOOLS_SECONDS = 60
METRICS = ("recall_median_ms", "corrections_seconds", "first_verified_after_restore_seconds")


class SerialSecondBrain(SecondBrain):
    def search(self, query):
        hits = self.mcp.tool("brain_search", query=query, limit=5)
        notes = []
        for hit in hits:
            # The current Second Brain API already returns the full text and sources.
            if not {"title", "content", "sources"}.issubset(hit):
                hit = self.mcp.tool("brain_show", ident=hit["id"])
            notes.append({"title": hit["title"], "body": hit["content"],
                          "native_sources": hit["sources"]})
        return notes

    def update(self, note):
        if "brain_update" in self.mcp.tools:
            self.mcp.tool("brain_update", ident=self.ids[note.title], content=note.body)
        else:
            super().update(note)


class SerialEngram(Engram):
    def __init__(self, directory, executable, portable=None):
        if portable is None:
            super().__init__(directory, executable)
            return
        Local.__init__(self, directory)
        self.executable = executable
        self.env.update(ENGRAM_DATA_DIR=str(directory / "data"), ENGRAM_PROJECT=adapters.PROJECT,
                        ENGRAM_CLOUD_AUTOSYNC="0")
        self.run(executable, "import", str(portable))
        self.connect([executable, "mcp", "--project", adapters.PROJECT])


def version_for(system, engram, revision):
    if system == "second-brain":
        return {"revision": revision, "product_sha256": {
            file.name: digest(file) for file in sorted((adapters.ROOT / "scripts").glob("*.py"))
        }}
    _, version = setup(argparse.Namespace(system=system, engram=engram))
    return version


def open_product(system, directory, engram, portable=None):
    if system == "engram":
        return SerialEngram(directory, engram, portable)
    if portable is not None:
        shutil.copytree(portable, directory / portable.name)
    return {"second-brain": SerialSecondBrain, "basic-memory": BasicMemory,
            "markdown": MarkdownVault}[system](directory)


def source_artifact(product, system):
    if system == "engram":
        export = product.directory / "engram-export.json"
        product.run(product.executable, "export", str(export), "--project", adapters.PROJECT)
        return export
    return product.bundle if system == "second-brain" else product.vault


def prepare(system, directory, engram, roster):
    product = open_product(system, directory, engram)
    try:
        for case in roster:
            for note in case.initial:
                product.add(note)
        ids = dict(product.ids)
    finally:
        product.close()
    portable = source_artifact(product, system)
    return portable, ids


def reuse_prepared(system, parent):
    """Recover untimed inputs from an earlier attempt on the same roster."""
    directory = parent / "prepared" / system
    if system == "second-brain":
        index = (directory / "index.db").resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(index, uri=True) as database:
            ids = dict(database.execute("SELECT title, id FROM concepts"))
        return directory / "notes", ids
    if system == "engram":
        return directory / "engram-export.json", {}
    return directory / "vault", {}


def check_deadline(elapsed, limit):
    if elapsed > limit:
        raise TimeoutError(f"Operation exceeded {limit} seconds")


def apply_corrections(product, roster):
    receipts = []
    for case in roster:
        if case.correction is None:
            continue
        started = perf_counter()
        error = None
        try:
            product.update(case.correction)
            check_deadline(perf_counter() - started, TOOLS_SECONDS)
        except Exception as exc:
            error = str(exc)
        receipts.append({"id": case.id, "seconds": perf_counter() - started, "error": error})
    return receipts


def measure(system, directory, engram, roster, source, ids):
    directory.mkdir(parents=True)
    original = None
    try:
        adapters.TIMEOUT = BULK_SECONDS
        original = open_product(system, directory / "working", engram, source)
        original.ids.update(ids)
        # Opening Second Brain's portable artifact rebuilds lazily on the first tool call.
        # Materialize that initial state before the correction timer, like the other arms.
        original.search(roster[0].query)
        adapters.TIMEOUT = TOOLS_SECONDS
        corrections = apply_corrections(original, roster)
        errors = {row["id"]: f"correction: {row['error']}" for row in corrections if row["error"]}
        for case in roster[:min(10, len(roster))]:
            original.search(case.query)
        scores = list(retrieve(original, roster, "recall", errors))
    finally:
        adapters.TIMEOUT = TOOLS_SECONDS
        if original:
            original.close()
    portable = source_artifact(original, system)
    portable_sha256 = fingerprint(portable)
    representative = next(case for case in roster if case.correction is not None)
    restored = None
    try:
        adapters.TIMEOUT = BULK_SECONDS
        started = perf_counter()
        restored = open_product(system, directory / "restored", engram, portable)
        answer = select(representative.query, representative.scope,
                        restored.search(representative.query))
        elapsed = perf_counter() - started
        check_deadline(elapsed, BULK_SECONDS)
        if score(representative, answer) != "verified":
            raise ValueError("Fresh client did not recover the corrected sourced record")
        adapters.TIMEOUT = TOOLS_SECONDS
        scores.extend(retrieve(restored, roster, "recovered", errors))
    finally:
        adapters.TIMEOUT = TOOLS_SECONDS
        if restored:
            restored.close()
    if fingerprint(portable) != portable_sha256:
        raise ValueError("Portable artifact was changed in place")
    totals = summarize(scores, roster)
    return scores, {
        "metrics": {"recall_median_ms": totals["recall"]["median_ms"],
                    "corrections_seconds": sum(row["seconds"] for row in corrections),
                    "first_verified_after_restore_seconds": elapsed},
        "accuracy": totals,
        "corrections": corrections,
        "recovery": {"case": representative.id, "answer": answer,
                     "portable_sha256": portable_sha256},
    }


def run(args):
    validate_controls()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    adapters.ROOT = args.second_brain_root.resolve()
    revision = args.second_brain_revision
    engram = str(args.engram.resolve())
    roster = cases(SEEDS[args.phase], 2 if args.phase == "smoke" else 50)
    systems = (args.only,) if args.only else SYSTEMS
    if args.phase in CONFIRMATION_PHASES and args.only:
        raise ValueError("Confirmation requires all arms")
    orders = ORDERS if args.phase in CONFIRMATION_PHASES else (systems,)
    prior = args.prepared_from.resolve() if args.prepared_from else None
    if prior:
        prior_manifest = json.loads((prior / "manifest.json").read_text(encoding="utf-8"))
        if prior_manifest["roster_sha256"] != roster_digest(roster):
            raise ValueError("Prepared input was generated for a different roster")
    versions = {system: version_for(system, args.engram, revision) for system in systems}
    manifest = {
        "phase": args.phase, "seed": SEEDS[args.phase], "cases": len(roster),
        "roster_sha256": roster_digest(roster), "orders": orders, "versions": versions,
        "python": platform.python_version(), "platform": platform.platform(),
        "code_sha256": {p.name: digest(p) for p in (
            Path(__file__), Path(adapters.__file__), Path(__file__).with_name("fixtures.py"),
            Path(__file__).with_name("run.py"), Path(__file__).with_name("recheck_recovery.py"),
        )},
    }
    write_json(output / "manifest.json", manifest)
    model_cache = output / "embedding-models"
    if "basic-memory" in systems:
        os.environ["FASTEMBED_CACHE_PATH"] = str(model_cache)
        if prior:
            cached = prior / "embedding-models"
            if not cached.is_dir():
                cached = prior / "prepared/basic-memory/config/fastembed_cache"
            shutil.copytree(cached, model_cache)
    prepared = {}
    for system in systems:
        action = "reusing" if prior else "preparing"
        print(f"{system}: {action} inputs for {len(roster)} assigned cases", flush=True)
        try:
            prepared[system] = (reuse_prepared(system, prior) if prior else
                                prepare(system, output / "prepared" / system, engram, roster))
        except Exception as exc:
            write_json(output / f"prepare-{system}-error.json", {"error": str(exc)})
            print(f"{system}: preparation failed: {exc}", flush=True)
    if "basic-memory" in prepared:
        model_weights = {file.relative_to(model_cache).as_posix(): digest(file)
                         for file in sorted(model_cache.rglob("*.onnx"))}
        if not model_weights:
            raise ValueError("Basic Memory embedding weights are missing before timing")
        manifest["basic_memory_model_weights"] = model_weights
    os.environ.update(HF_HUB_OFFLINE="1", UV_OFFLINE="1")
    manifest["timed_environment"] = {"HF_HUB_OFFLINE": "1", "UV_OFFLINE": "1"}
    manifest["starting_artifact_sha256"] = {
        system: fingerprint(portable) for system, (portable, _) in prepared.items()
    }
    write_json(output / "manifest.json", manifest)
    for number, order in enumerate(orders, 1):
        for system in order:
            directory = output / f"round-{number}" / system
            print(f"round {number}: {system}", flush=True)
            try:
                if system not in prepared:
                    raise RuntimeError("No portable starting state due to preparation failure")
                source, ids = prepared[system]
                rows, record = measure(system, directory, engram, roster, source, ids)
                path = directory / "receipts.jsonl.gz"
                write_receipts(path, rows)
                record.update(receipts_sha256=digest(path), error=None)
            except Exception as exc:
                record = {"error": str(exc)}
                directory.mkdir(parents=True, exist_ok=True)
            write_json(directory / "result.json", record)
            print(json.dumps(record.get("metrics", record), ensure_ascii=True), flush=True)
    if any(fingerprint(portable) != manifest["starting_artifact_sha256"][system]
           for system, (portable, _) in prepared.items()):
        raise ValueError("A starting artifact changed during timing")
    manifest["starting_artifacts_unchanged"] = True
    write_json(output / "manifest.json", manifest)


def adjudicate(root):
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if manifest["phase"] in CONFIRMATION_PHASES:
        if (manifest["cases"] != 300 or manifest["seed"] != SEEDS[manifest["phase"]]
                or manifest["orders"] != [list(order) for order in ORDERS]):
            raise ValueError("Confirmation manifest differs from the frozen design")
        if (not manifest.get("starting_artifacts_unchanged")
                or set(manifest["starting_artifact_sha256"]) != set(SYSTEMS)
                or not manifest.get("basic_memory_model_weights")
                or manifest.get("timed_environment") != {"HF_HUB_OFFLINE": "1", "UV_OFFLINE": "1"}):
            raise ValueError("Confirmation must use unchanged inputs and preinstalled model weights")
    roster = cases(manifest["seed"], manifest["cases"] // len(FAMILIES))
    by_id = {case.id: case for case in roster}
    expected_corrections = {case.id for case in roster if case.correction is not None}
    if roster_digest(roster) != manifest["roster_sha256"]:
        raise ValueError("Unknown roster")
    results, invalid = {}, []
    for number, order in enumerate(manifest["orders"], 1):
        for system in order:
            directory = root / f"round-{number}" / system
            record = json.loads((directory / "result.json").read_text(encoding="utf-8"))
            if record["error"] or any(row["error"] for row in record["corrections"]):
                invalid.append([number, system, "operation error"])
                continue
            path = directory / "receipts.jsonl.gz"
            if digest(path) != record["receipts_sha256"]:
                raise ValueError(f"Receipt hash mismatch at round {number} {system}")
            with gzip.open(path, "rt", encoding="utf-8") as handle:
                rows = [json.loads(line) for line in handle]
            if len(rows) != 2 * len(by_id):
                raise ValueError(f"Unexpected query assignments at round {number} {system}")
            for phase in ("recall", "recovered"):
                phase_rows = [row for row in rows if row["phase"] == phase]
                if len(phase_rows) != len(by_id) or {row["id"] for row in phase_rows} != set(by_id):
                    raise ValueError(f"Incomplete assignments at round {number} {system}")
                for row in phase_rows:
                    case = by_id[row["id"]]
                    answer = None if row["error"] else select(case.query, case.scope, row["candidates"])
                    if score(case, answer, row["error"]) != row["outcome"] or answer != row["answer"]:
                        raise ValueError(f"Unreproducible score at round {number} {system}")
            accuracy = summarize(rows, roster)
            if accuracy != record["accuracy"]:
                raise ValueError(f"Accuracy summary mismatch at round {number} {system}")
            if (len(record["corrections"]) != len(expected_corrections)
                    or {row["id"] for row in record["corrections"]} != expected_corrections):
                raise ValueError(f"Incomplete correction assignments at round {number} {system}")
            if not all(math.isfinite(record["metrics"][key]) and record["metrics"][key] > 0
                       for key in METRICS):
                raise ValueError(f"Invalid elapsed time at round {number} {system}")
            if record["metrics"]["recall_median_ms"] != accuracy["recall"]["median_ms"]:
                raise ValueError(f"Recall timing mismatch at round {number} {system}")
            if abs(record["metrics"]["corrections_seconds"]
                   - sum(correction["seconds"] for correction in record["corrections"])) > 1e-9:
                raise ValueError(f"Correction timing mismatch at round {number} {system}")
            representative = next(case for case in roster if case.correction is not None)
            if (record["recovery"]["case"] != representative.id
                    or score(representative, record["recovery"]["answer"]) != "verified"):
                raise ValueError(f"Unverified timed recovery at round {number} {system}")
            if any(row["outcome"] not in PASSED for row in rows):
                invalid.append([number, system, "accuracy below 100%"])
            results.setdefault(system, {})[number] = record["metrics"]
    medians = {system: {metric: statistics.median(row[metric] for row in rounds.values())
                        for metric in METRICS}
               for system, rounds in results.items()}
    wins = {}
    for metric in METRICS:
        relevant = ("second-brain", "basic-memory", "engram")
        if all(set(results.get(system, {})) == set(range(1, 5)) for system in relevant):
            peer = min(relevant[1:], key=lambda s: medians[s][metric])
            own = medians["second-brain"][metric]
            faster = medians[peer][metric]
            all_rounds = all(
                results["second-brain"][round_num][metric] < results[s][round_num][metric]
                for s in relevant[1:] for round_num in range(1, 5)
            )
            wins[metric] = {"reference": peer, "all_rounds": all_rounds,
                            "improvement_pct": 100 * (1 - own / faster),
                            "passed": all_rounds and own <= 0.9 * faster}
    return {"phase": manifest["phase"], "cases": manifest["cases"], "medians": medians,
            "round_values": results, "invalid": invalid, "wins": wins,
            "claim_passed": manifest["phase"] in CONFIRMATION_PHASES and not invalid
            and set(wins) == set(METRICS) and all(item["passed"] for item in wins.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    launch = commands.add_parser("run")
    launch.add_argument("phase", choices=SEEDS)
    launch.add_argument("output", type=Path)
    launch.add_argument("--engram", required=True, type=Path)
    launch.add_argument("--second-brain-root", type=Path, default=adapters.ROOT)
    launch.add_argument("--second-brain-revision", required=True)
    launch.add_argument("--prepared-from", type=Path)
    launch.add_argument("--only", choices=SYSTEMS)
    summarize_command = commands.add_parser("adjudicate")
    summarize_command.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        run(args)
    else:
        print(json.dumps(adjudicate(args.output), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
