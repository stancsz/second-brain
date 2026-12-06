"""Repeat bulk recovery using the original artifacts and a shared setup limit."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
from time import perf_counter

import adapters
from adapters import BasicMemory, Engram, MarkdownVault, SecondBrain
from fixtures import FAMILIES, cases
from run import digest, retrieve, summarize, verified_receipts, write_json, write_receipts


BULK_SECONDS = 600


def fingerprint(path):
    if path.is_file():
        return digest(path)
    # Include human-readable note paths and bytes. Local index and lock state
    # are not part of this portable Markdown fingerprint.
    inventory = [(file.relative_to(path).as_posix(), digest(file))
                 for file in sorted(path.rglob("*.md")) if file.is_file()]
    if not inventory:
        raise ValueError("Source artifact has no Markdown notes")
    return hashlib.sha256(json.dumps(inventory).encode("utf-8")).hexdigest()


def artifacts(original, system):
    if system == "engram":
        return original / "engram-export.json"
    return original / ("notes" if system == "second-brain" else "vault")


def restore(system, source, dest, engram):
    if system == "engram":
        product = Engram(dest, engram)
        try:
            product.close()
            product.run(engram, "import", str(source))
            product.connect([engram, "mcp", "--project", adapters.PROJECT])
        except BaseException:
            product.close()
            raise
        return product
    copied = dest / source.name
    shutil.copytree(source, copied)
    if fingerprint(copied) != fingerprint(source):
        raise ValueError("Restored copy differs from source")
    factory = {"second-brain": SecondBrain, "basic-memory": BasicMemory,
               "markdown": MarkdownVault}[system]
    product = factory(dest)
    if system == "second-brain":
        try:
            product.run(*product.cli, "stats")
        except BaseException:
            product.close()
            raise
    return product


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", type=Path, help="original frozen run directory with local artifacts")
    parser.add_argument("output", type=Path)
    parser.add_argument("--engram", type=Path)
    args = parser.parse_args()
    origin = args.origin.resolve()
    record, _ = verified_receipts(origin)
    system = record["system"]
    engram = str(args.engram.resolve()) if args.engram else None
    if system == "engram" and (not engram or digest(args.engram) != record["version"]["executable_sha256"]):
        raise ValueError("Supply the identical Engram executable used in the original run")
    manifest = record["roster"]
    roster = cases(manifest["seed"], manifest["n"] // len(FAMILIES))
    source = artifacts(origin / "original", system)
    source_hash = fingerprint(source)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    # The recall receipts remain byte-for-byte the same after JSON decoding.
    with gzip.open(origin / "receipts.jsonl.gz", "rt", encoding="utf-8") as handle:
        original_rows = [json.loads(line) for line in handle]
    recall = [row for row in original_rows if row["phase"] == "recall"]
    capture_errors = {row["id"]: row["error"] for row in recall
                      if (row["error"] or "").startswith(("capture:", "correction:"))}
    print(f"{system}: rechecking recovery from {source_hash[:16]}", flush=True)
    started = perf_counter()
    query_seconds = adapters.TIMEOUT
    product, error = None, None
    try:
        adapters.TIMEOUT = BULK_SECONDS
        product = restore(system, source, output / "restored", engram)
        if perf_counter() - started > BULK_SECONDS:
            raise TimeoutError(f"Bulk recovery exceeded {BULK_SECONDS} seconds")
    except Exception as exc:
        error = f"restore: {exc}"
    finally:
        adapters.TIMEOUT = query_seconds
    elapsed = perf_counter() - started
    print(f"{system}: restored setup finished after {elapsed:.2f}s", flush=True)
    try:
        recovered = list(retrieve(product, roster, "recovered", capture_errors, error))
    finally:
        if product:
            product.close()
    if fingerprint(source) != source_hash:
        raise ValueError("Original source artifact changed during recheck")
    rows = recall + recovered
    receipts = output / "receipts.jsonl.gz"
    write_receipts(receipts, rows)
    record["recovery_recheck"] = {
        "allowance_seconds": BULK_SECONDS, "query_seconds": query_seconds,
        "first_recovery": record["summary"]["recovered"],
        "first_terminal_error": record["terminal_error"],
        "original_receipts_sha256": record["receipts_sha256"],
        "source_artifact_sha256": source_hash,
        "protocol_sha256": digest(Path(__file__)),
    }
    record.update(summary=summarize(rows, roster), terminal_error=error,
                  receipts_sha256=digest(receipts))
    record["times"]["restore_seconds"] = elapsed
    write_json(output / "run.json", record)
    print(record["summary"])


if __name__ == "__main__":
    main()
