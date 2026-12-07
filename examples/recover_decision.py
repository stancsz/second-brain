"""Try a sourced correction and a Markdown-only recovery in temporary stores."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


CLI = Path(__file__).resolve().parents[1] / "scripts" / "brain_cli.py"
TITLE = "Atlas storage decision"
SOURCE = "https://example.com/decisions/atlas"
ORIGINAL = "Use SQLite as the primary store."
CORRECTION = "Markdown is the source of truth. SQLite is the search index."


def cli(profile: Path, env: dict[str, str], *args: str):
    result = subprocess.run(
        [sys.executable, str(CLI), "--json", "--db", str(profile / "brain.db"),
         "--bundle", str(profile / "okf"), *args],
        env=env, capture_output=True, encoding="utf-8", timeout=30,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"CLI exited with {result.returncode}")
    return json.loads(result.stdout)


def main() -> None:
    with TemporaryDirectory(prefix="second-brain-demo-") as temporary:
        root = Path(temporary)
        env = {key: value for key, value in os.environ.items()
               if not key.upper().startswith("SECONDBRAIN_")}
        env.update(HOME=temporary, USERPROFILE=temporary, PYTHONIOENCODING="utf-8")
        writer, reader = root / "writer", root / "reader"

        decision = cli(writer, env, "add", TITLE, ORIGINAL, "--collection", "Decisions",
                       "--source", SOURCE)
        concept_id = decision["id"]
        cli(writer, env, "update", concept_id, "--content", CORRECTION)
        # Copy the canonical Markdown bundle, without the disposable index.
        shutil.copytree(writer / "okf", reader / "okf")
        index = reader / "brain.db"
        if index.exists():
            raise RuntimeError("The fresh profile already has a SQLite index")
        recovered = cli(reader, env, "show", concept_id)
        expected = {"id": concept_id, "title": TITLE, "content": CORRECTION,
                    "sources": [SOURCE]}
        if not index.is_file() or recovered is None or any(
            recovered.get(key) != value for key, value in expected.items()
        ):
            raise RuntimeError("The rebuilt index did not recover the corrected decision")

        print(TITLE)
        print(CORRECTION)
        print(f"Source: {SOURCE}")
        print(f"Verified the same Concept ID after rebuilding SQLite: {concept_id}")


if __name__ == "__main__":
    main()
