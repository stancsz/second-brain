# Second Brain market position and benchmark

**Reviewed 2026-12-05.** Second Brain is a beta tool for developers and
researchers who hand work between AI agent clients. Its local core is open
source and free. A user can keep a decision in an ordinary Markdown Bundle,
correct it, and recover it with source and scope intact after replacing the
SQLite index. Optional services and model provider costs are separate.

## The job

A build agent saves a deployment or architecture decision. Another agent
starts fresh after a correction and needs the current decision, the affected
environment, the revision, and a source it can inspect. A backup is useful
only if a fresh workspace can recover that evidence. For native host and
format guarantees, see the [compatibility matrix](COMPATIBILITY.md).

## Which tool fits which job

Pricing is in USD as listed on 2026-12-05. The software price is separate
from operator time, model use, and infrastructure. Hosted features below
come from vendor documentation. See the results for configurations actually
exercised.

| Product | Capture, find, and correct | Inspection and recovery | Setup, UI, and cost |
| --- | --- | --- | --- |
| **Second Brain local** | Agent Skill, CLI, and stdio MCP use the same local store. Use search and full read to check a source. A CLI correction writes through to Markdown. | OKF Markdown is authoritative. A fresh index rebuilds from it, and local snapshots provide a backup path. | Python standard library core. Users configure each host and decide how to sync or back up files. CLI and file editing are the main interfaces. MIT and $0 with no required account. [README](../README.md) |
| **Basic Memory local** | Local MCP can create, overwrite, and read notes, traverse links, and search by keyword, vector, or hybrid mode. Revision checks can reject stale overwrites. | The agent can read the Markdown and its frontmatter. A new local project indexes the copied folder. | Connect a local MCP server and choose a project folder. File editors work directly with the notes. Local embedding setup can download a model. Optional managed cloud is separate. [MCP tools](https://docs.basicmemory.com/local/mcp-tools-local), [configuration](https://docs.basicmemory.com/reference/configuration) |
| **Engram local** | MCP and CLI for coding agent memory, with full-text search and a stable topic key for updates. Inspect the full observation to check evidence. | SQLite is the local store. Its documented JSON export and import transfer data to a fresh directory. | Install one binary and initialize a project. MCP, CLI, and TUI are available. Free local operation, with optional cloud paths. [Engram](https://github.com/Gentleman-Programming/engram) |
| **Obsidian** | A person writes, searches, links, and corrects notes in the vault. An agent with filesystem access can read the same files. Community integrations can expose them through other interfaces. | Plain Markdown is directly inspectable. Copying the vault preserves the notes. Optional Sync adds managed version history and device sync. | Desktop and mobile notes UI, free core without signup. Sync starts at $4/user/month billed yearly or $5 monthly. Publish starts at $8/site/month yearly or $10 monthly. [Storage](https://obsidian.md/help/data-storage), [pricing](https://obsidian.md/pricing) |
| **Mem0** | An app adds, searches, and updates memory via its SDK. OSS supports local models and a vector store. Managed graph memory is a separate feature. | Inspect SDK records and metadata. Deployment and transfer depend on the chosen backend. | OSS configuration includes a model and vector store. The managed plan lists a 30-day allowance, larger quotas with a supplied model key, and capped usage billing. [OSS setup](https://docs.mem0.ai/open-source/configuration), [pricing](https://mem0.ai/pricing) |
| **Letta** | Keep state and long-term memory across conversations for a persistent agent. SDK and CLI workflows operate around that stateful identity. | The documented local backend keeps state on the user's system. Cloud offers the same agent through CLI and web. | Free hosted plan up to three stateful agents with a supplied model key or eligible plan. Pro is $20/month and includes credits. [Stateful agents](https://docs.letta.com/concepts/stateful-agents), [pricing](https://docs.letta.com/pricing) |
| **Zep** | A developer sends episodes and retrieves context from the temporal graph or Context MCP. | The graph supports context and history queries. The hosted service manages persistence and documents customer VPC deployment for enterprise. | It requires an integration and account for cloud use. Free prototype allowance of 10,000 credits/month. Flex is $125/month for 50,000 credits before overage. [Docs](https://help.getzep.com/v4/llms.txt), [pricing](https://www.getzep.com/pricing/) |
| **Notion** | People edit workspace pages or databases and use search. Custom Agents can use connected content and run on schedules or triggers. | Inspect workspace pages and export supported content. Cloud workspace permissions and configuration stay relevant to the workflow. | Rich shared editing UI. Listed yearly billing is $10/seat/month for Plus and $20 for Business. Custom Agents use credits on eligible Business and Enterprise plans. [Plans](https://www.notion.com/pricing), [agent credits](https://www.notion.com/help/buy-and-track-notion-credits-for-custom-agents), [export](https://www.notion.com/help/export-your-content) |

Basic Memory overlaps most with the file-owned, cross-client job. Engram is
a strong comparison for coding-agent setup and recall. Obsidian is useful as
a human-facing editor for the same class of files and a check on whether
agent memory software improves on a simple workflow. The platforms above
also optimize for managed infrastructure or a specific agent runtime. We
compare their behavior only where the task and evidence match.

## Practical benchmark

See the [protocol and claim gate](plans/competitive-memory-benchmark.md).
The matched test uses 300 synthetic decisions or unsupported questions,
50 each for straightforward recall, paraphrases, conflicting scopes,
corrections, missing evidence, and unsourced notes. The caller checks the
top five native results against the requested service, scope, and source.
Every assigned error or timeout counts in the denominator. Recovery is
measured after restarting with only the portable artifact each tool
supports.

A simple vault comparison uses shell-equivalent lookup against ordinary
Markdown files. It exercises the file workflow without a running Obsidian
app or a third-party Obsidian plugin. It uses the named service supplied in
the query, as does the shared evidence checker.

### First matched run

| Local workflow | Recall | After recovery | Median recall, ms | 50 corrections, s |
| --- | ---: | ---: | ---: | ---: |
| Second Brain at ee86305 | 300/300 | 300/300 | 410 | 124.8 |
| Basic Memory 1.0.0, hybrid | 300/300 | 0/300 scored after setup timed out | 390 | 34.1 |
| Engram 3.7.2, any-token FTS | 300/300 | 300/300 | 131 | 33.6 |
| Plain Markdown vault | 300/300 | 300/300 | 13 | <0.1 |

Second Brain answered all 200 answerable cases and correctly abstained on
all 100 unsupported cases in both phases. No fabricated source answers
or losses among previously passing cases were observed. Its first recovery
setup took 5.1 seconds. Basic Memory's project creation and reindexing
exceeded the per-request 60-second limit during recovery. The first-run
denominator includes those 300 blocked queries. The timeout did not test
whether the finished index would contain the copied notes.

### Recovery recheck and verdict

| Local workflow | Verified recall | Verified after recheck | Bulk recovery setup, s |
| --- | ---: | ---: | ---: |
| Second Brain | 300/300 | 300/300 | 2.11 |
| Basic Memory | 300/300 | 300/300 | 69.57 |
| Engram | 300/300 | 300/300 | 4.47 |
| Plain Markdown vault | 300/300 | 300/300 | 4.06 |

**Second Brain met the competitive threshold on this workload.**
The recovery recheck gave each workflow the same 600-second setup allowance,
kept the 60-second query limit, and used the original portable artifacts.
Both peer contrasts tied at 0 percentage points for recall and recovery.
The paired resampling bounds were [0, 0] because every case had the same
pass result. This supports parity on the fixed cases. It does not rank
overall retrieval quality, speed, or usability.

These are elapsed times for this Windows workstation with overlapping jobs.
They include product and adapter work, including CLI process startup for
Second Brain edits. They leave out installation time, operator labor,
electricity, and ongoing maintenance. The runs used free local modes and
incurred no memory service charges. A serial performance test is needed to
compare speed independently of the host load and invocation choices.

The plain vault reaching the same score is a useful control. The queries
name the service, and the fixed caller validates structured fields. The
next distinguishing workload should include alias-only questions, more
competing revisions for the same project, and a separate timing run for
capture, correction, and recovery. Preserve the free local path and the
current provenance checks when improving either workflow.

### Live handoff and secondary checks

- **Codex CLI 0.154.0 and Claude Code 2.1.251.** Each wrote a sourced
  synthetic checkout decision through MCP. After a CLI correction and a
  Bundle copy to a fresh directory, the other host returned two attempts
  in production, revision r2, the same source URL, and the original
  Concept ID. A separate CLI read verified each recovered note. Claude
  used local Ollama qwen3.5:4b. The Codex CLI event stream did not report
  its model identifier. See the [Codex to Claude receipt](../benchmarks/evidence/v1/codex-to-claude.json)
  and [Claude to Codex receipt](../benchmarks/evidence/v1/claude-to-codex.json).
- **Mem0 OSS 2.2.1 with local nomic-embed-text and Qdrant.** A pilot using
  title as metadata scored 116/300. Adding the same title to the searchable
  text raised vector-only retrieval to 205/300. Adding FastEmbed's BM25
  keyword support raised the result to 238/300, with 138 correct answers,
  100 correct abstentions, and 62 misses. These secondary runs reused the
  same cases to diagnose retrieval and used explicit capture with extraction
  disabled. They did not measure recovery or Mem0's managed offering. All
  three configurations are in the evidence.
- **Paid workflows.** Letta, Zep, Notion, and Obsidian Sync have documented
  capability and pricing comparisons above. This run did not provision
  hosted accounts or measure their end-to-end outcomes.

[Replay the benchmark](../benchmarks/README.md) ·
[Frozen manifest and first-run receipts](../benchmarks/evidence/v1) ·
[Recovery recheck receipts](../benchmarks/evidence/recovery-recheck)
