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
| **Second Brain local** | Agent Skill, CLI, and stdio MCP use the same local store. Search includes sources. A CLI or MCP correction writes through to Markdown. | OKF Markdown is authoritative. A fresh index rebuilds from it, and local snapshots provide a backup path. | Python standard library core. Users configure each host and decide how to sync or back up files. CLI and file editing are the main interfaces. MIT and $0 with no required account. [README](../README.md) |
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
incurred no memory service charges.

The plain vault reaching the same score is a useful control. The queries
name the service, and the fixed caller validates structured fields. The
serial comparison below measures recall, correction, and recovery
independently of those overlapping runs.

## Serial performance

The [serial protocol](plans/serial-memory-performance.md) times a native search
with a sourced answer check, 50 individually acknowledged corrections, and the
first independently verified answer in a fresh workspace using the product's
portable artifact. Every arm verifies all 300 cases again after recovery. The
file-workflow control uses plain Markdown. Obsidian's editor and the hosted
plans appear in the [documented comparison](#which-tool-fits-which-job).

### Optimized four-round confirmation

On 300 fresh held-out cases, all four workflows verified 1,200/1,200 assignments
in each phase across the four rounds. All 50 corrections per arm and round
completed. Compared with Engram, Second Brain used **28% less time for recall**,
**62% less for 50 corrections**, and **74% less for usable recovery**. It led
on corrections and recovery in all four rounds, and on recall in three.

Cells show single recall time, time for 50 corrections, and time to the first
verified recovered answer, in that order.

| Round | Second Brain | Basic Memory | Engram | Plain Markdown |
| --- | ---: | ---: | ---: | ---: |
| 1 | 30.67 ms / 8.16 s / 0.62 s | 280.56 ms / 17.53 s / 50.33 s | 20.70 ms / 9.50 s / 2.57 s | 7.85 ms / 0.013 s / 0.43 s |
| 2 | 15.02 ms / 4.01 s / 0.89 s | 327.60 ms / 17.47 s / 69.53 s | 19.92 ms / 10.69 s / 2.97 s | 12.87 ms / 0.021 s / 0.41 s |
| 3 | 14.07 ms / 3.23 s / 0.74 s | 307.18 ms / 19.92 s / 61.53 s | 22.33 ms / 10.10 s / 2.77 s | 6.80 ms / 0.016 s / 0.26 s |
| 4 | 12.43 ms / 3.43 s / 0.65 s | 276.56 ms / 18.39 s / 59.30 s | 18.47 ms / 9.04 s / 2.40 s | 9.62 ms / 0.018 s / 0.24 s |

Second Brain was frozen at tree `15556d3530e372e32150fb75024212e9ef13c1a0`. All rounds ran one at a
time on the same Windows workstation using free local modes. Installation was
excluded. Basic Memory used preinstalled embedding weights with offline
package and model access. The same portable formats and tasks were used. The
first round's recall loss kept the three-metric claim gate open. Earlier runs
remain available below.

[Confirmation manifest and receipts](../benchmarks/evidence/serial-performance/optimized-confirmation) ·
[Adjudicated results](../benchmarks/evidence/serial-performance/optimized-confirmation/summary.json) ·
[Freeze approval](../benchmarks/evidence/serial-performance/optimized-confirmation/freeze-approval.json) ·
[Replay instructions](../benchmarks/README.md#serial-performance)

### Quiet-start check

The follow-up replay used the same optimized product and roster. Before a
timed arm could start, the workstation had to meet prespecified CPU and disk
thresholds over a complete 15-second window. Every arm had up to 120 seconds
to qualify. In the completed first round, Second Brain recorded 12.31 ms for
recall, 3.35 s for 50 corrections, and 0.61 s for recovery. Engram recorded
18.87 ms, 8.99 s, and 3.18 s. All four workflows verified 300/300 in each
phase. The workstation failed to qualify before timing Basic Memory in
round 2, so the attempt stopped with four of sixteen arms recorded. The
all-round timing criterion remains open.

[Eligibility, thresholds, and first-round receipts](../benchmarks/evidence/serial-performance/quiet-start-attempt)

### Four-round confirmation

On 300 held-out cases, all four workflows verified 1,200/1,200 assignments in
each phase across the four rounds. All 50 corrections per arm and round
completed. Second Brain led both memory tools in **3/4 rounds for recall**,
**2/4 for corrections**, and **3/4 for recovery**. The three-metric threshold
remains open. Replication and optimization continue with these results
retained as the original confirmation.

Cells show single recall time, time for 50 corrections, and time to the first
verified recovered answer, in that order.

| Round | Second Brain | Basic Memory | Engram | Plain Markdown |
| --- | ---: | ---: | ---: | ---: |
| 1 | 12.74 ms / 5.65 s / 1.10 s | 275.18 ms / 16.82 s / 52.32 s | 20.68 ms / 14.39 s / 2.71 s | 7.37 ms / 0.017 s / 0.27 s |
| 2 | 37.36 ms / 28.08 s / 14.60 s | 329.94 ms / 18.64 s / 66.51 s | 28.20 ms / 14.10 s / 3.74 s | 18.96 ms / 0.036 s / 0.80 s |
| 3 | 16.95 ms / 17.15 s / 3.26 s | 474.21 ms / 70.97 s / 213.49 s | 35.37 ms / 13.45 s / 4.21 s | 12.99 ms / 0.016 s / 0.77 s |
| 4 | 24.45 ms / 19.23 s / 4.27 s | 395.76 ms / 36.47 s / 123.29 s | 35.52 ms / 58.86 s / 6.00 s | 27.70 ms / 0.029 s / 0.92 s |

Second Brain was frozen at tree `db3ca524527cfed6a3c3768c0cc3943f164b5936`. All rounds ran one at a
time on the same Windows workstation using free local modes. Installation was
excluded. Basic Memory used preinstalled embedding weights with offline
package and model access. The original trial that installed weights during
timing is recorded separately.

[Confirmation manifest and receipts](../benchmarks/evidence/serial-performance/confirmation) ·
[Adjudicated results](../benchmarks/evidence/serial-performance/confirmation/summary.json) ·
[Interrupted attempt](../benchmarks/evidence/serial-performance/interrupted) ·
[Replay instructions](../benchmarks/README.md#serial-performance)

### Instrumented replication

A second four-round run replayed the original roster on the same product
revision. All four workflows again verified 1,200/1,200 assignments in both
phases. Second Brain took 12.81 ms for recall and 7.21 s for 50 corrections,
compared with 21.32 ms and 10.72 s for Engram. It led both memory tools in
each round for both measures. Median recovery was 1.66 s versus 2.79 s.
Second Brain led both peers in three recovery rounds. In round 2, it took
3.11 s against Engram's 2.89 s. Copying the Bundle took 2.17 s in that
round and 0.25–0.55 s in the other three. The stage timings show where the
time went and leave the cause of the copy variance unresolved.

[Replication records](../benchmarks/evidence/serial-performance/diagnostic-replication) ·
[Stage timing and host CPU observations](../benchmarks/evidence/serial-performance/diagnostic-replication/stages.csv)

### Development runs

The baseline ran the four workflows one at a time. Candidate runs reuse
the same 300 cases and the same Second Brain starting Bundle. Every timed
product run below verified 300/300 cases before and after restoration.

| Development revision | Single recall (ms) | 50 corrections (s) | Usable recovery (s) |
| --- | ---: | ---: | ---: |
| [Second Brain baseline](../benchmarks/evidence/serial-performance/baseline/round-1/second-brain/result.json) | 44.56 | 29.70 | 1.41 |
| [Basic Memory 1.0.0](../benchmarks/evidence/serial-performance/baseline/round-1/basic-memory/result.json) | 308.18 | 18.81 | 104.83 |
| [Engram 3.7.2](../benchmarks/evidence/serial-performance/baseline/round-1/engram/result.json) | 19.28 | 9.69 | 2.26 |
| [Plain Markdown](../benchmarks/evidence/serial-performance/baseline/round-1/markdown/result.json) | 7.92 | 0.016 | 0.24 |
| [Candidate 1](../benchmarks/evidence/serial-performance/candidate-1/result.json) | 34.30 | 16.06 | 1.79 |
| [Candidate 2](../benchmarks/evidence/serial-performance/candidate-2/result.json) | 30.80 | 45.44 | 1.20 |
| [Candidate 3](../benchmarks/evidence/serial-performance/candidate-3/result.json) | 24.53 | 6.15 | 1.61 |
| [Candidate 4](../benchmarks/evidence/serial-performance/candidate-4/result.json) | 20.58 | 5.93 | 1.36 |
| [Candidate 5](../benchmarks/evidence/serial-performance/candidate-5/result.json) | 22.71 | 6.52 | 1.95 |
| [Candidate 6](../benchmarks/evidence/serial-performance/candidate-6/result.json) | 12.86 | 5.97 | 1.66 |

Candidate 1 added MCP corrections and in-memory rebuild verification. Candidate
2's initial per-file reads slowed corrections. Candidate 3 fixed those reads
and overlapped byte checks. Candidate 4 reused a semantic SQLite proof only when
the open snapshot's full bytes matched. Candidate 5 tried a read-only opening
without schema checks. Candidate 6 reverted that opening change and used
bounded, unbuffered Windows reads. Probes that retained file handles conflicted
with replacement, and a directory watcher missed an in-place change while
the file was still open. Neither probe entered the candidate.

In the later paired pilot, the bounded Windows correction scan and rebuild
reader brought 50 corrections from 5.67 s to 3.22 s and usable recovery from
1.23 s to 0.63 s. The verified local tar snapshot took 2.70 s to recover in
its own pilot compared with 1.45 s for the portable folder. All development
trials verified the same records. The confirmation retained the folder route.
[Paired and snapshot pilots](../benchmarks/evidence/serial-performance/follow-up-development)

### Live handoff and secondary checks

- **MCP correction handoff.** On both timed Second Brain revisions, Codex
  captured the synthetic decision and called `brain_update` to correct it.
  Claude Code opened a fresh copy of the Bundle and returned the corrected
  decision with the same Concept ID, source, production scope, and revision.
  A separate CLI read verified each restored note. [Original receipt](../benchmarks/evidence/serial-performance/live-mcp-handoff.json) · [Optimized receipt](../benchmarks/evidence/serial-performance/optimized-confirmation/live-mcp-handoff.json)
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
