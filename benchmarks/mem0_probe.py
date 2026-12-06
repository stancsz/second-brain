"""Secondary retrieval comparison with Mem0 OSS and local Ollama embeddings."""

import argparse
from collections import Counter
import importlib.util
import os
from pathlib import Path
import statistics
from time import perf_counter

from fixtures import PASSED, cases, roster_digest
from run import capture, read_json, retrieve, write_json, write_receipts


class Mem0:
    def __init__(self, out):
        os.environ["MEM0_TELEMETRY"] = "false"
        os.environ["MEM0_DIR"] = str(out / "mem0")
        from mem0 import Memory

        ollama = {"ollama_base_url": "http://127.0.0.1:11434"}
        self.memory = Memory.from_config({
            "version": "v1.1",
            "history_db_path": str(out / "history.db"),
            "vector_store": {"provider": "qdrant", "config": {
                "path": str(out / "qdrant"), "embedding_model_dims": 768,
                "collection_name": "benchmark", "on_disk": True,
            }},
            "llm": {"provider": "ollama", "config": {"model": "qwen3.5:4b", **ollama}},
            "embedder": {"provider": "ollama", "config": {
                "model": "nomic-embed-text", "embedding_dims": 768, **ollama,
            }},
        })
        self.ids = {}

    def add(self, note):
        result = self.memory.add(self.text(note), user_id="benchmark", infer=False,
                                 metadata={"title": note.title})
        self.ids[note.title] = result["results"][0]["id"]

    def update(self, note):
        self.memory.update(self.ids[note.title], text=self.text(note),
                           metadata={"title": note.title})

    @staticmethod
    def text(note):
        # Mem0 embeds the text, not its metadata. Other products search note titles.
        return f"{note.title}\n\n{note.body}"

    def search(self, query):
        hits = self.memory.search(query, filters={"user_id": "benchmark"}, top_k=5)["results"]
        return [{"title": hit["metadata"]["title"], "body": hit["memory"]} for hit in hits]

    def close(self):
        self.memory.close()
        self.memory.vector_store.client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = read_json(args.manifest)
    roster = cases(manifest["seed"], manifest["n"] // len(manifest["families"]))
    if roster_digest(roster) != manifest["roster_sha256"]:
        raise ValueError("Unexpected frozen roster")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    started = perf_counter()
    product = Mem0(out)
    setup = perf_counter() - started
    print(f"Mem0 OSS: {len(roster)} cases using local embeddings", flush=True)
    try:
        errors, times = capture(product, roster)
        print(f"Mem0 OSS: capture complete with {len(errors)} case errors", flush=True)
        rows = list(retrieve(product, roster, "recall", errors))
    finally:
        product.close()
    write_receipts(out / "receipts.jsonl.gz", rows)
    valid_times = [row["elapsed_ms"] for row in rows if row["error"] is None]
    result = {"version": "2.2.1", "embedding": "Ollama nomic-embed-text",
              "fastembed_installed": importlib.util.find_spec("fastembed") is not None,
              "capture_mode": "explicit title and note text; infer=False", "n": len(roster),
              "roster_sha256": manifest["roster_sha256"], "setup_seconds": setup, **times,
              "accepted": sum(row["outcome"] in PASSED for row in rows),
              "outcomes": dict(Counter(row["outcome"] for row in rows)),
              "median_ms": statistics.median(valid_times) if valid_times else None}
    write_json(out / "run.json", result)
    print(result)


if __name__ == "__main__":
    main()
