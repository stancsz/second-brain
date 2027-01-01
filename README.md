# Second Brain

**English** | [简体中文](README.zh.md) · [Website](https://stancsz.github.io/second-brain/) · [Release v0.4.0](https://github.com/stancsz/second-brain/releases/tag/v0.4.0)

**Switch agents without explaining the same decision twice.**

Second Brain keeps decisions and their sources in local Markdown files you can edit in Obsidian. In the Atlas demo, a fresh profile recovers the revised storage decision and the note that supports it. SQLite only indexes the notes.

[Try it without an API key](#recover-the-atlas-decision) · [Install](#install) · [Test your agent host](https://github.com/stancsz/second-brain/issues/new?template=host_compatibility.yml)

## Recover the Atlas decision

Ask your agent to **recover the Atlas decision from Markdown and show the note, source and ID**. Clone or download this repository, then run the demo from its root with Python 3.10+. It needs no installation, account or API key.

```sh
python examples/recover_decision.py
```

<picture>
  <source media="(max-width: 640px)" srcset="assets/atlas-en-mobile.svg">
  <img src="assets/atlas-en.svg" alt="Atlas originally used SQLite as the primary store. The recovered note says Markdown is authoritative and SQLite indexes it." />
</picture>

The [demo](examples/recover_decision.py) corrects “Use SQLite as the primary store.” It copies only the Markdown Bundle to a fresh profile, rebuilds SQLite and prints the result.

> **Atlas storage decision**<br>
> Markdown is the source of truth. SQLite is the search index.<br>
> Source: `https://example.com/decisions/atlas`<br>
> Verified the same Concept ID after rebuilding SQLite: `<generated ID>`

Look for **Verified the same Concept ID**. Each run generates a new ID, uses an example URL and removes both temporary profiles on exit.

## Keep a decision across sessions

After [connecting your agent](docs/HOST_SETUP.md), try this with a decision you want to keep. The CLI defaults to `~/.secondbrain/`. These notes persist after the session ends.

1. **Save** a decision and its source. Ask your agent for the Concept ID.
2. **Correct** the note by ID when the decision changes. Updating the same note keeps its source attached.
3. **Ask in another session** “What did we decide about storage, and where was it recorded?” Have the agent [search and open the note](docs/USAGE.md#core-workflow), then check its answer against the source and ID.

### Give a skill a memory

A desktop agent sends a keypress, but the screen looks unchanged. Should it press again?

In the [Open Computer Use example](docs/skill-memory.md#highlight-open-computer-use), the agent takes a fresh screenshot first. If the screen still hasn't changed, it reports the action as unconfirmed and avoids a duplicate keypress. The replay uses simulated observations.

Skill maintainers can opt into **Skill Memory** to save verified lessons and turn failed runs into regression tests. Exporting selected telemetry through [OpenTelemetry](docs/skill-memory.md#export-explicitly) is optional.

## One brain behind a student workforce

A reviewed student loop keeps its decisions in memory instead of in chat history. The governing model lives in the [AGENTS.md registry](https://github.com/stancsz/agents-md), and Second Brain holds the durable side: the user's own notes and each skill's own private lesson store.

```text
                    Stan
                      │
            Luna / Terra — Orchestrator
                      │
       ┌──────────────┼──────────────┐
       │              │              │
  Astra 6.3          Students      Student Memory
  Master             Workforce     & Qualification
       │              │              │
  Planning           Luna         Who learned what
  Taste              Terra        Quality history
  Demonstration      Sol          Proven competence
  Teaching           Specialists  Cost and efficiency
  Final judgment     QA           Failure patterns
       │              │              │
       └──────────────┴──────────────┘
                Continuous learning
```

Every role keeps its own boundary. The registry holds the policy. The orchestrator coordinates. Lite Skill decides qualification from a signed release digest. Offload delegates bounded work with a receipt. Spot Advisor reviews decisions. Second Brain stores what survives, per skill and per user, and recall never activates a skill or qualifies a learner.

## Install

- **Agent Skill or MCP** — [Set up your host](docs/HOST_SETUP.md) for Claude Code, Codex, Gemini CLI, OpenCode or Cline. Check the [compatibility matrix](docs/COMPATIBILITY.md) for live tests and setup limits.
- **CLI** — In an activated virtual environment at the repository root, run `python -m pip install .`, then `brain --help`. A [prebuilt wheel](https://github.com/stancsz/second-brain/releases/tag/v0.4.0) is also available.

## Your files, your control

The Agent Skill, stdio MCP server and CLI share one local OKF Markdown Bundle. Those files hold your notes. SQLite indexes them for search and can be rebuilt. The MIT-licensed local core works offline without an account or model API key.

- [Exchange Markdown with Obsidian](docs/USAGE.md#obsidian-compatibility).
- [Sync changes with Git](docs/USAGE.md#git-sync) or [restore a verified snapshot](references/storage.md).
- [Protect private notes before remote sync](docs/USAGE.md#security-before-remote-sync).

## Local performance

In a [four-round Windows benchmark](docs/market-position.md#optimized-four-round-confirmation), all four workflows verified **1,200/1,200** recall checks and **1,200/1,200** recovery checks using 300 synthetic cases per round. Median time to the first verified answer after recovery was **0.70 s** for a prerelease build of Second Brain, 2.67 s for Engram and 60.42 s for Basic Memory. Plain Markdown was the fastest control at **0.34 s**.

This measures one local workload. Retrieval quality and ease of use need separate tests. [Replay the benchmark](benchmarks/README.md#serial-performance) or [compare workflows and costs](docs/market-position.md#which-tool-fits-which-job).

## Compatibility

The Windows installer smoke test copied the skill into `.agents` and `.claude`. The isolated `.agents` copy passed CLI save and search. Native skill discovery for Gemini CLI, OpenCode, and Cline remains unverified. The recorded [cross-client MCP handoff](docs/market-position.md#live-handoff-and-secondary-checks) used Codex and Claude Code.

Obsidian support covers tested Markdown import and export. There is no native plugin or live vault sync. [Cloud backup coverage varies by provider](docs/COMPATIBILITY.md).

[Project goals](NORTHSTAR.md) · [Changelog](CHANGELOG.md) · [Upgrade and rollback](docs/RELEASE_CHECKLIST.md#upgrade-and-rollback) · [Unpublished paper](paper/main.pdf)

## Feedback

Include the version, OS or host, a small synthetic example and what you expected and observed. For diagnostics, run `python scripts/brain_doctor.py --json` and share only a redacted excerpt. Keep credentials and private notes out of reports.

[Report an issue](https://github.com/stancsz/second-brain/issues) · [Private security reporting](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [MIT License](LICENSE)
