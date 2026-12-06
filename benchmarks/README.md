# Reproduce the competitive memory benchmark

Run from the repository root with Python 3.10 or newer. Use a new output
directory for each run. The runner starts products with isolated storage
and uses only synthetic data. It never opens the user's normal memory store.

To run Basic Memory, install uv and allow uvx to resolve Basic Memory 1.0.0
under Python 3.12. Its local hybrid search can download embedding weights
on first use. Obtain Engram 3.7.2 from the
[official release](https://github.com/Gentleman-Programming/engram/releases/tag/v3.7.2)
and check the archive against the release checksums before unpacking.
Second Brain and the Markdown workflow use the Python standard library.

## Development smoke

```text
python benchmarks/run.py run second-brain scratch/second-brain-smoke
python benchmarks/run.py run basic-memory scratch/basic-memory-smoke
python benchmarks/run.py run engram scratch/engram-smoke --engram path/to/engram
python benchmarks/run.py run markdown scratch/markdown-smoke
```

Without a manifest these commands run the same 12 development cases.

## Frozen comparison

Use the checked-in manifest to replay the published roster. For a new
comparison, create a manifest with the freeze command and a new explicit
seed before collecting results. Do not change adapters, fixtures, or scorer
after freezing.

```text
python benchmarks/run.py freeze scratch/fresh.json --seed 91661
python benchmarks/run.py run second-brain scratch/second-brain --manifest benchmarks/evidence/v1/manifest.json
python benchmarks/run.py run basic-memory scratch/basic-memory --manifest benchmarks/evidence/v1/manifest.json
python benchmarks/run.py run engram scratch/engram --engram path/to/engram --manifest benchmarks/evidence/v1/manifest.json
python benchmarks/run.py run markdown scratch/markdown --manifest benchmarks/evidence/v1/manifest.json
python benchmarks/run.py compare scratch/second-brain scratch/basic-memory scratch/engram scratch/markdown
python benchmarks/run.py compare benchmarks/evidence/v1/second-brain benchmarks/evidence/v1/basic-memory benchmarks/evidence/v1/engram benchmarks/evidence/v1/markdown
```

Create the parent directory before freezing or choose an existing parent.
The compare command replays each saved output through the evaluator,
checks receipt hashes and complete assignments, and calculates the paired
intervals. Review the [protocol](../docs/plans/competitive-memory-benchmark.md)
and [results](../docs/market-position.md) for what the comparisons establish.
The receipts in the repository contain generated data. Per-run scratch
directories also contain databases and process logs and should remain local.

## Recovery recheck

The first run allowed up to 60 seconds per tool request. The recovery-only
recheck allows up to 600 seconds for bulk setup and keeps the same 60-second
query limit. Run it against the original scratch directories, which contain
the saved artifacts. It preserves the original recall receipts.

```text
python benchmarks/recheck_recovery.py scratch/second-brain scratch/rechecked-second-brain
python benchmarks/recheck_recovery.py scratch/basic-memory scratch/rechecked-basic-memory
python benchmarks/recheck_recovery.py scratch/engram scratch/rechecked-engram --engram path/to/engram
python benchmarks/recheck_recovery.py scratch/markdown scratch/rechecked-markdown
python benchmarks/run.py compare benchmarks/evidence/recovery-recheck/second-brain benchmarks/evidence/recovery-recheck/basic-memory benchmarks/evidence/recovery-recheck/engram benchmarks/evidence/recovery-recheck/markdown
```

## Serial performance

The confirmation command runs all four workflows serially on the frozen
300-case roster, rotating the execution order across four rounds. Pass the
exact candidate tree via `--second-brain-revision`. The pre-run manifest
records the case roster, runner and product file hashes, peer versions, and
order. Preparation preinstalls the Basic Memory embedding model in a shared
scratch cache. Timing uses that cache with Hugging Face and uv offline.
Use a quiet workstation and a new output directory.

```text
python benchmarks/serial_performance.py run confirmation scratch/serial --second-brain-revision <tree> --engram path/to/engram
python benchmarks/serial_performance.py adjudicate scratch/serial
python benchmarks/serial_performance.py adjudicate benchmarks/evidence/serial-performance/baseline
```

The adjudicator replays the original candidates and scores from every
assignment, checks each set of corrections, and evaluates the three timing
thresholds. To reproduce the development baseline, change `confirmation`
to `baseline`, pass a checkout of `ade5242` via `--second-brain-root`, and
use that revision as the revision argument. See the
[serial protocol](../docs/plans/serial-memory-performance.md) and
[all comparisons](../docs/market-position.md#serial-performance).

For a replay following an interrupted attempt, pass the prior scratch root
with `--prepared-from` to reuse its matching roster's portable starting
artifacts. The runner hashes those inputs before and after timing.

Use the `confirmation-optimized` phase to replay the follow-up's independent
roster. The commands and thresholds are the same. The instrumented
replication also records copy, reopen, first lookup, and host CPU counters.
Its replay script and stage summarizer are under
[diagnostic replication](evidence/serial-performance/diagnostic-replication).

## Optional live pilots

The live handoff needs a signed-in Codex CLI and a Claude Code CLI. Claude
Code uses the local Ollama server with the qwen3.5:4b model. The writer
saves and corrects a synthetic decision over MCP. The reader recovers it
from a fresh Bundle copy, and a separate CLI read verifies the result.
The script scopes Codex tool approval to four tools on the scratch MCP server.
The Mem0 probe uses the local Ollama server with nomic-embed-text. Add
the FastEmbed dependency to reproduce the secondary keyword-enabled run.

```text
python benchmarks/host_smoke.py codex scratch/codex-to-claude
python benchmarks/host_smoke.py claude scratch/claude-to-codex
uv run --no-project --python 3.12 --with mem0ai==2.2.1 --with ollama python benchmarks/mem0_probe.py benchmarks/evidence/v1/manifest.json scratch/mem0
uv run --no-project --python 3.12 --with mem0ai==2.2.1 --with ollama --with fastembed python benchmarks/mem0_probe.py benchmarks/evidence/v1/manifest.json scratch/mem0-keyword
```
