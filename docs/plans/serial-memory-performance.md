# Serial benchmark for sourced local memory

Decision reviewed by Spot Advisor in consultation 8b3e2443b490495a92a8881f4453591e.
Measure whether a local agent can look up, correct, and recover a sourced
decision faster in Second Brain than in Basic Memory or Engram. Keep
plain Markdown as a file-workflow control. Keep the open source core offline
and preserve the canonical Bundle, write pairing, and recovery guarantees.

## Workload

**Caller and request.** A coding agent asks for the production checkout retry
policy, corrects it from three attempts to two, then verifies the result in a
fresh client after local recovery.

**Invocation.** Use each tool's normal CLI, MCP, or vault-file workflow.
Select the first valid sourced match from up to five native search hits.
Read full content when the search response does not already provide it.
Apply each correction by a known note identifier as a separate operation.
Create the portable artifact using the supported path, then open it from a
fresh working directory.

**Expected result.** The reader returns two attempts in production, revision
r2, the original source, and a record belonging to the same decision.
The 300-case grader includes positive, negative, and stale-result controls.

## Methods and thresholds

1. Develop on seed 31847. Measure the original product at ade5242 with
   seed 72280. Freeze the candidate before opening the 300-case confirmation
   roster with seed 928417. Pin the input and scorer hashes, product
   versions, Windows environment, and round order in the evidence manifest.
2. Prepare the input once per arm outside the timed operations. Within each
   round, start from a fresh writable copy of the same input. Run only one
   arm at a time. Rotate four arms across four rounds so each occupies each
   order position once. Package and model downloads are outside timing.
   Preinstall Basic Memory's embedding weights during preparation and use
   the same isolated cache with Hugging Face and uv in offline mode in
   every timed arm.
3. Measure 50 individually acknowledged, durable corrections, end-to-end
   median latency across 300 queries after 10 untimed warm-up queries, and
   elapsed time from an existing portable artifact to the first verified fact
   in a fresh reader. Independently rescore all 300 cases after recovery.
   Enforce 60 seconds for an ordinary tool operation and 600 seconds for
   bulk recovery. Retain timeouts, incomplete arms, and incorrect answers.
4. A claim needs 300/300 correct on ordinary and recovered recall, valid
   corrections, and no fabricated sources or lost cases. For each of three
   timings, Second Brain must be faster than both primary peers in all
   four matched rounds and at least 10% faster than the faster peer at
   the median. The plain vault measures the cost of a simpler workflow.
5. Keep the first results. Profile the largest gap and isolate changes
   before retesting. Verify correctness through the normal CLI and MCP
   entry points. A failed threshold stays visible in the evidence. Any
   claim applies to these tool versions, data, and workstation.

## Corrected confirmation setup

The first confirmation attempt was stopped when Basic Memory's fresh
configuration directory downloaded its model during the timed workflow.
The [interrupted record](../../benchmarks/evidence/serial-performance/interrupted)
retains the completed result and the reason the attempt is excluded.
The corrected replay used the same prepared portable inputs, roster,
round order, endpoints, and thresholds. It installed the embedding weights
before timing and froze the product with the detected-edit recovery guard.
Spot Advisor accepted the guard in consultation
`cffb58692566497da529957aa8aa775e` and the corrected setup in
`3e242a79b9cb460780734e297e774f6f`.

## Optimized follow-up

The original confirmation and its diagnostic replication stay separate.
The follow-up measures the same workflow and endpoints with seed 614833,
300 fresh cases, and the original four orders and claim threshold. The
product uses bounded exact Windows reads for correction snapshots and
for the enumerated rebuild files. All other rebuild steps and portable
artifacts use the same implementation and format. The local verified tar
snapshot was slower in the development recovery pilot, so the original
portable paths remain in use. Advisor accepted the measured code target
and fresh confirmation in consultation `b92b566a0aae47719cabe8520f1e905d`.
