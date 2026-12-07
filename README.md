# Second Brain

[简体中文](README.zh.md) · [Quickstart](#recover-a-decision) · [Install](#install) · [Release v0.4.0](https://github.com/stancsz/second-brain/releases/tag/v0.4.0)

Switch coding agents and the next one may repeat an old decision without knowing what changed or where it came from.
**Second Brain lets that agent recover the corrected decision and its source from Markdown files you own.**

The MIT-licensed local core runs on Python 3.10+ without an account or model API key. Markdown is the canonical store. SQLite is the search index and can be rebuilt from those files.

## Competitive comparisons

| Local workflow | Verified recall / recovery | Single recall ↓ | 50 corrections ↓ | Usable recovery ↓ |
| --- | ---: | ---: | ---: | ---: |
| **Second Brain** | 1,200/1,200 · 1,200/1,200 | **14.55 ms** | **3.72 s** | **0.70 s** |
| Basic Memory 1.0.0 (hybrid) | 1,200/1,200 · 1,200/1,200 | 293.87 ms | 17.96 s | 60.42 s |
| Engram 3.7.2 | 1,200/1,200 · 1,200/1,200 | 20.31 ms | 9.80 s | 2.67 s |
| Plain Markdown (file control) | 1,200/1,200 · 1,200/1,200 | 8.73 ms | 0.017 s | 0.34 s |

Four serial rounds on Windows with 300 held-out synthetic cases per round. Times are medians, and lower is better. Compared with Engram, Second Brain took **28% less time to recall**, **62% less time for 50 corrections**, and **74% less time to recover**. It led both memory tools in all four correction and recovery rounds and in three recall rounds. The quiet-start replay completed one round. Plain Markdown was the fastest file-workflow control.

[Round results, limits, and replay](docs/market-position.md#serial-performance) · [Obsidian, Mem0, and paid plans](docs/market-position.md#which-tool-fits-which-job)

## Recover a decision

Give your agent this task: “Save the Atlas storage decision with its source, correct it, then recover the corrected decision after rebuilding the search index.”

With Git and Python 3.10+ installed, clone the release and run the example. From an existing checkout, run the last line.

```sh
git clone --branch v0.4.0 --depth 1 https://github.com/stancsz/second-brain.git
cd second-brain
python examples/recover_decision.py
```

The example uses two temporary profiles. It saves an initial decision, corrects it, and copies only its Markdown Bundle to the second profile. A fresh CLI process rebuilds SQLite and checks the corrected text, source and original ID.

Example output, with an ID generated during your run:

```text
Atlas storage decision
Markdown is the source of truth. SQLite is the search index.
Source: https://example.com/decisions/atlas
Verified the same Concept ID after rebuilding SQLite: <generated ID>
```

[Runnable example](examples/recover_decision.py) · [Recorded Codex-to-Claude MCP handoff](benchmarks/evidence/serial-performance/optimized-confirmation/live-mcp-handoff.json)

## Install

- **Agent Skill or MCP:** Use the [host setup guide](docs/HOST_SETUP.md) for Claude Code, Codex, Gemini CLI, OpenCode, and Cline. It includes the native paths, configuration, and how to verify discovery in a fresh session.
- **CLI only:** Run `python -m pip install .` from the release checkout in a virtual environment, or install the wheel from the [release assets](https://github.com/stancsz/second-brain/releases/tag/v0.4.0). Run `brain --help` to check the installation. The [command guide](docs/USAGE.md) covers profile paths, backup, restore, and rollback preparation.

The Windows installer smoke copied the skill into `.agents` and `.claude`. The isolated `.agents` copy passed CLI save and search. Native skill discovery for Gemini CLI, OpenCode, and Cline remains unverified. The recorded cross-client handoff used Codex and Claude Code. Obsidian import/export is tested at the Markdown format level. Live provider verification varies by backend. [Compatibility and evidence](docs/COMPATIBILITY.md)

## Work with your files

```mermaid
flowchart TD
    A["Agent Skill, MCP, or CLI"] --> B["Markdown Bundle"]
    B -->|Rebuild after index loss| C["SQLite search index"]
    B -->|Save a recovery copy| D["Verified snapshot"]
```

- [Correct and retrieve a decision through CLI or MCP](docs/USAGE.md#core-workflow)
- [Exchange Markdown with Obsidian](docs/USAGE.md#obsidian-compatibility)
- [Sync through Git](docs/USAGE.md#git-sync) or [back up and restore a verified snapshot](references/storage.md)
- [Protect private notes before remote sync](docs/USAGE.md#security-before-remote-sync)

## Evidence and feedback

See the [benchmark replay instructions](benchmarks/README.md), [North Star](NORTHSTAR.md), and [unpublished research draft](paper/main.pdf). Check [what changed in v0.4.0](CHANGELOG.md) and the [upgrade and rollback procedure](docs/RELEASE_CHECKLIST.md#upgrade-and-rollback) before changing a working installation.

For a bug, include the version, OS or host, a minimal synthetic reproduction, and the expected and actual results. `python scripts/brain_doctor.py --json` provides a read-only diagnostic report. Share only relevant, redacted excerpts. [Report an issue](https://github.com/stancsz/second-brain/issues) · [Private security reporting](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [MIT License](LICENSE)
