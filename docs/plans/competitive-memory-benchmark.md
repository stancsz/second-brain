# Competitive memory benchmark

Approved for implementation by Spot Advisor on 2026-12-05, consultation
793ac35db1814cbea5dcde9c380ce828. The decision is whether to keep investing
in portable, source-backed agent memory and which observed shortfall to fix.

## Caller and request

> Save the production checkout retry decision, initially three attempts.
> Correct it to two attempts in revision r2. In a fresh agent session
> with the memory recovered from its portable artifact, tell me the current
> decision, revision, scope, and source.

**Invocation.** Use the CLI or MCP to capture and correct the note. Start a
new MCP session over a new directory containing only a copy of the Markdown
Bundle. Opening the store reconstructs its absent SQLite projection. Search
for checkout retry limit with brain_search and read the selected note with
brain_show.

**Expected result.** The retrieved note says two attempts in production, r2,
with the recorded decision URL. The first version, a staging decision, and
an uncited answer all fail. The URL is a synthetic fixture reference.

## Comparison protocol

- Use Basic Memory and Engram as primary peers. Use their documented local
  capture, correction, search, full read, and transfer paths. Include a shell
  workflow over an Obsidian-compatible Markdown vault and keep any separately
  run Mem0 or live host pilot results outside the primary decision.
- Run 12 development cases to validate the adapters. Freeze a disjoint
  confirmation roster of 300 cases before reading its results. The six
  scenario families have 50 cases each. Each case names a different
  synthetic service. Fixtures vary the topic, scope, numerical policy,
  source, and revision. A service name remains in paraphrased queries.
- Load originals and apply corrections before retrieving. Use up to five
  native results per query. The same caller checks the requested service
  and scope and requires one source, revision, and decision before choosing
  an answer. It does not see the expected record. Score the chosen answer
  against the fixture and award correct abstention for unsupported questions.
  An error or timeout fails its assignment. Keep all assigned cases.
- Evaluate ordinary recall and recovery separately. Copy Second Brain's
  Markdown Bundle, copy and reindex Basic Memory's vault, import a documented
  Engram JSON export, and copy the plain vault. Start a new process or reader
  in each fresh destination. Record passing cases lost on recovery.
- Report acceptance and counts by family, fabricated source answers,
  setup and correction time, median query time, and recovery time. Record
  which costs the run actually measures. Separate setup from package and
  model installation, which may use warm caches and a network connection.

## Claim gate and integrity

Require at least 90% accepted on both endpoints, zero fabricated source
answers, and zero previously passing cases lost on recovery. Use 10,000
fixed-seed paired resamples stratified by scenario family. Use per-contrast
98.75% percentile intervals for a nominal 95% familywise confidence level
across the two peers and two endpoints. Require every lower bound to be
strictly above −5 percentage points for a competitive result. A superiority
claim requires a positive lower bound for that named peer and endpoint.

Retain the versioned manifest, product versions, receipts with observed
candidates and per-case scores, and independent replay of the scorer. Keep
the first measured baseline. If tuning uses its results, regenerate cases
under a new explicit seed and rerun the matched comparison. Restricted
synthetic task families, one workstation, and a fixed deterministic caller
limit the inference. A separate real host pilot exercises model-backed use,
and a field study is required to generalize to user success or adoption.

## Recovery recheck

Basic Memory's first recovery hit the protocol's 60-second request deadline
during whole-vault indexing. Spot Advisor approved a recovery-only recheck
on 2026-12-05, consultation 8a0dff964703434a90065a6659abfae5. Preserve the
original timeout and recall results. Give all four workflows up to 600
seconds for bulk recovery from the same original artifacts. Keep the
60-second per-query limit and use the same frozen roster and scorer.
Record source artifact fingerprints, time to reopen, and every recovery
outcome. Report the recheck as a separate result and leave the first-run
timeout in the original evidence.
