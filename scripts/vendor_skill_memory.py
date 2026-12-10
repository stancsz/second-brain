"""Copy a committed Skill Memory bundle into an Agent Skill's scripts directory."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "__init__.py": "scripts/skill_memory/__init__.py",
    "cli.py": "scripts/skill_memory/cli.py",
    "otlp.py": "scripts/skill_memory/otlp.py",
    "_okf.py": "scripts/okf.py",
    "LICENSE": "LICENSE",
}


def bundle(revision: str):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args])

    commit = git("rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}").decode().strip()
    files = {name: git("show", f"{commit}:{source}") for name, source in FILES.items()}
    files["UPSTREAM.json"] = (json.dumps({
        "repository": "https://github.com/stancsz/second-brain",
        "revision": commit,
        "sha256": {name: sha256(content).hexdigest() for name, content in files.items()},
    }, indent=2, sort_keys=True) + "\n").encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scripts", type=Path, help="Destination Agent Skill's scripts directory")
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    destination = args.scripts / "skill_memory"
    for name, content in bundle(args.revision).items():
        path = destination / name
        if args.check:
            if not path.is_file() or path.read_bytes() != content:
                parser.exit(1, f"Bundle mismatch: {name}\n")
        else:
            destination.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
