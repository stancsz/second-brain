# Second Brain

[简体中文](README.zh.md) · [Release v0.4.0](https://github.com/stancsz/second-brain/releases/tag/v0.4.0)

Switch coding agents mid-project and the next one can repeat an old decision without knowing what changed or where it came from. **Second Brain keeps the corrected decision and its source findable after the switch.**

**A free Markdown brain for your agents and skills.** Give them a local LLM wiki built from standard OKF Markdown files. Read the notes in Obsidian or another Markdown editor.

The MIT-licensed local core runs on Python 3.10+ without an account or model API key. Use the same local store through an Agent Skill, stdio MCP server, or CLI. The Markdown Bundle is canonical; SQLite is a rebuildable search index.

## Try it with your coding agent

**Caller and request** — From the repository root, ask your coding agent:

> Run the local recovery demo. Show me the corrected Atlas decision, its example source, and the Concept ID verified after the fresh profile rebuilds SQLite.

**Invocation**

```sh
python examples/recover_decision.py
```

**Expected result**

```text
Atlas storage decision
Markdown is the source of truth. SQLite is the search index.
Source: https://example.com/decisions/atlas
Verified the same Concept ID after rebuilding SQLite: <generated ID>
```

This demo creates two temporary profiles, copies only the Markdown Bundle, and checks the corrected text, example source URI, and same Concept ID after SQLite is rebuilt. The source URI is a fixture, and the ID is generated for each run. The script verifies both values directly.

<picture>
  <source media="(max-width: 640px)" srcset="docs/assets/decision-survives-move-en-mobile.svg">
  <img src="docs/assets/decision-survives-move-en.svg" alt="Three steps: correct and cite the Atlas storage decision; move only the Markdown Bundle to a fresh profile; rebuild SQLite and recover the corrected decision with the same Concept ID." />
</picture>

*Check the corrected decision, its example source URI, and the same Concept ID after SQLite is rebuilt; the demo asserts all three.*

## What your agents and skills get

- **One local memory:** Agent Skill, MCP, and CLI use the same local store for capturing, correcting, and retrieving project knowledge.
- **Files you can inspect:** the standard OKF Markdown Bundle is the source of truth. SQLite speeds local search and can be rebuilt from those files.
- **A free local core:** MIT-licensed local use needs no account or model API key. Your agent host may have its own setup and account requirements.
- **Markdown you can read in Obsidian:** notes remain ordinary Markdown. Obsidian import and export are tested at the format level; see the [compatibility notes](docs/COMPATIBILITY.md) for the supported scope.

**Personal agent memory** builds a user-owned knowledge base from selected goals, decisions, and lessons as the user works with an agent. Agents can recall the work and its sources across sessions.

**Second Brain for Agent Skills** is an optional dependency that gives instrumented skills their own memory and observability. Local run records and verified Markdown lessons help maintainers diagnose failures and turn them into regression cases. Maintainers can explicitly export selected logs, metrics, and traces via OpenTelemetry (OTLP). [See the Open Computer Use example](docs/skill-memory.md#highlight-open-computer-use).

## Install

- **Agent Skill or MCP:** follow the [host setup guide](docs/HOST_SETUP.md) for Claude Code, Codex, Gemini CLI, OpenCode, or Cline. It gives host-specific paths and setup checks. See the [compatibility matrix](docs/COMPATIBILITY.md) for evidence of package validation, registration, and live activation.
- **CLI only:** from the repository root, install in a virtual environment with `python -m pip install .`, then run `brain --help`. The [command guide](docs/USAGE.md) covers profiles, backup, restore, and rollback preparation. You can also install the wheel from the [release assets](https://github.com/stancsz/second-brain/releases/tag/v0.4.0).

## How the files work

The Agent Skill, MCP server, and CLI read and update one local OKF Markdown Bundle. SQLite is a disposable search projection that can be rebuilt from the Bundle. Git provides bidirectional file sync; verified snapshots provide a separate backup and restore path.

- [Correct, source, and retrieve a decision through CLI or MCP](docs/USAGE.md#core-workflow)
- [Exchange Markdown with Obsidian](docs/USAGE.md#obsidian-compatibility)
- [Sync through Git](docs/USAGE.md#git-sync) or [back up and restore a verified snapshot](references/storage.md)
- [Protect private notes before remote sync](docs/USAGE.md#security-before-remote-sync)

## Performance evidence

### Measured local performance

| Local workflow | Verified recall / recovery | Single recall ↓ | 50 corrections ↓ | Usable recovery ↓ |
| --- | ---: | ---: | ---: | ---: |
| **Second Brain** | 1,200/1,200 · 1,200/1,200 | **14.55 ms** | **3.72 s** | **0.70 s** |
| Basic Memory 1.0.0 (hybrid) | 1,200/1,200 · 1,200/1,200 | 293.87 ms | 17.96 s | 60.42 s |
| Engram 3.7.2 | 1,200/1,200 · 1,200/1,200 | 20.31 ms | 9.80 s | 2.67 s |
| Plain Markdown (file control) | 1,200/1,200 · 1,200/1,200 | 8.73 ms | 0.017 s | 0.34 s |

An earlier pre-release build ran four serial rounds on Windows with 300 held-out synthetic cases per round. Times are medians, and lower is better. Compared with Engram, Second Brain took **28% less time to recall**, **62% less time for 50 corrections**, and **74% less time to recover**. It led both memory tools in all four correction and recovery rounds and in three recall rounds. One quiet-start replay completed. Plain Markdown was the fastest file-workflow control.

These figures describe the fixed local workload. They do not establish overall retrieval quality or usability. Read the [first matched run and recovery recheck](docs/market-position.md#practical-benchmark), [all serial rounds and replay instructions](docs/market-position.md#serial-performance), and the [benchmark replay guide](benchmarks/README.md).

### Product and cost comparison

| Product | Best fit | Storage and cost | In the benchmark |
| --- | --- | --- | --- |
| **Second Brain** | Recover a corrected decision and its source across coding agents | Local Markdown with a rebuildable SQLite index. MIT, $0, no account or model key for the core. | Yes |
| Basic Memory | Build an agent-accessible Markdown knowledge graph | Local Markdown. Free local setup and optional managed cloud. | Yes |
| Engram | Save and recall coding observations through MCP, CLI, or TUI | Local SQLite with JSON export. Free local setup and optional cloud. | Yes |
| Obsidian | Write and link notes in a desktop or mobile vault | Local Markdown. Free editor with optional paid Sync and Publish. | No |
| Mem0 | Add memory to an app through an SDK | Configurable models and stores for OSS. Hosted plans available. | No |
| Letta | Run an agent with a persistent identity and memory | Local backend and free or paid hosted plans. | No |
| Zep | Query historical context from a temporal graph | Managed graph with free credits and paid tiers. | No |
| Notion | Collaborate on a team wiki, docs, and databases | Cloud workspace with free and paid plans. | No |

[Detailed workflows, pricing, and sources](docs/market-position.md#which-tool-fits-which-job).

## Compatibility and evidence boundaries

The portable surfaces are the Agent Skill package, local stdio MCP server, and CLI. Native skill discovery and lifecycle behavior vary by host; the [compatibility matrix](docs/COMPATIBILITY.md) distinguishes repo-tested, package-validated, documented, and live-tested evidence.

The Windows installer smoke copied the skill into `.agents` and `.claude`; the isolated `.agents` copy passed CLI save and search. Native skill discovery for Gemini CLI, OpenCode, and Cline remains unverified. The recorded cross-client MCP handoff used Codex and Claude Code.

Obsidian support is verified for Markdown import and export. The repository does not provide a native Obsidian plugin or live two-way vault sync. Cloud storage verification varies by backend. Check the linked evidence before relying on a host or provider capability.

For project direction and current scope, read the [North Star](NORTHSTAR.md), [compatibility and evidence](docs/COMPATIBILITY.md), and [what changed in v0.4.0](CHANGELOG.md). Before updating a working installation, review the [upgrade and rollback procedure](docs/RELEASE_CHECKLIST.md#upgrade-and-rollback). The bundled [research manuscript](paper/main.pdf) is an unpublished draft.

## Feedback

For a bug, include the version, OS or host, a minimal synthetic reproduction, and the expected and actual results. `python scripts/brain_doctor.py --json` creates a read-only diagnostic report. Share only the relevant redacted excerpt; never include credentials or private note contents.

[Report an issue](https://github.com/stancsz/second-brain/issues) · [Private security reporting](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [MIT License](LICENSE)
