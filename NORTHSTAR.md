# second-brain North Star

A coding agent can recover a prior decision, its source and its scope across supported clients from a local bundle the user owns.

## Mission

Give agents durable, source-backed memory that users and skill developers can
inspect and reuse across sessions.

- **Personal agent memory.** As a user works with an agent, the agent can save
  selected goals, decisions, project context, and lessons to the user's own
  knowledge base. Over time, sourced recall lets the agent resume work and
  understand the user's intent without asking them to reconstruct prior sessions.
- **Memory and observability for Agent Skills.** Skill developers can embed
  Second Brain as an optional dependency and instrument their tools to keep
  skill-scoped run records and verified lessons. A maintainer or maintenance
  agent can use that evidence to diagnose failures, update the skill, and
  turn observed cases into regression tests. See the
  [Open Computer Use example](docs/skill-memory.md#highlight-open-computer-use).

## What to invest in

Prioritize preservation and source-backed recall over producing more fluent memory summaries.

Keep the open source local core free and useful offline. An agent must be
able to capture, correct, recall, export, and recover memory without a Second
Brain account, subscription, or model API key. Optional setup, hosting, and
external model services are separate.

Aim to lead free tools at recovering the current, sourced project decision
across agent clients. Use matched benchmarks against strong free peers to
decide what to improve. Publish the task, versions, results, and limitations
together. See [market comparison and benchmark](docs/market-position.md).

## First comparison

Record a synthetic decision with provenance, rebuild the disposable index and retrieve it through another supported interface. Compare the recovered identity, source and revision. A plausible reconstruction without provenance fails.

If rebuilding changes the recovered fact or loses its source, fix canonical storage and retrieval before expanding integrations.

Use one representative case and one deliberately failing case for the first comparison. Have a second reader check the evidence. Expand to a second independent case only when both judgments are reproducible. Record idle operating cost separately. The discovery-stage label applies to this proposed measurement. Adoption, unit cost and sustainable funding still require observations.

Project evidence · [README.md](README.md)

The first matched replay met the competitive threshold for sourced recall
and recovery on 300 synthetic cases against Basic Memory and Engram.
Use the [published results and limits](docs/market-position.md) when
choosing the next benchmark or product change.

## Decision contract

```northstar-json
{
  "version": 1,
  "status": "draft",
  "stage": "pre-pmf",
  "job": "A coding agent can recover a prior decision, its source and its scope across supported clients from a local bundle the user owns.",
  "unit_cost": "Unmeasured. Record indexing, retrieval and correction time for the first matched workload, including failed attempts and corrections.",
  "funding": "Use the project maintainer’s time and operating budget as the planning constraint. Funding limit and recurring receipts are unmeasured.",
  "value": {
    "id": "verified-memory-recalls",
    "rule": "For each monthly intake count one verified result per distinct original case. Qualifying result: Recover the same sourced fact across clients after rebuilding the index. Keep every eligible start on the roster, including unfinished cases. Replays of a case count once.",
    "counter": "acceptance-rate"
  },
  "economic": {
    "id": "cost-per-outcome",
    "rule": "For the same monthly intake, allocate indexing, retrieval and correction time across all attempts. Record labor hours and direct charges separately. Divide each by distinct verified outcomes. Price hours only at a stated rate. Missing inputs or no successes give an unknown unit cost.",
    "counter": "correction-load"
  },
  "supporting": [
    {
      "id": "acceptance-rate",
      "rule": "Independently accepted cases / all eligible starts in the same intake. Record open and failed cases at cutoff. Reject this false success: Fluent recall without provenance."
    },
    {
      "id": "correction-load",
      "rule": "Sum reviewer and operator minutes spent correcting, retrying or handling exceptions across the intake; divide by all eligible starts. Compare with the same workload using the current workflow."
    }
  ],
  "non_goals": [
    {
      "decision": "Prioritize preservation and source-backed recall over producing more fluent memory summaries.",
      "signals": [
        "Fluent recall without provenance"
      ]
    }
  ],
  "tests": {
    "pivot": {
      "result": "unknown",
      "reason": "Score the same case through the current workflow and the proposed path using the same result: Recover the same sourced fact across clients after rebuilding the index. Check that both readers assign the same case identity and acceptance."
    },
    "economic_link": {
      "result": "unknown",
      "reason": "On the next comparable intake, compare accepted results and total effort with the current method. More accepted cases justify further budget only if quality holds and the added work is affordable."
    },
    "anti_gaming": {
      "result": "unknown",
      "reason": "Replay a duplicate and challenge the reviewer with this case: Fluent recall without provenance. Verify the duplicate earns no extra credit and the false success fails."
    }
  },
  "roles": {
    "founder": "Fund a further trial only after the first comparison records acceptance, direct costs and support effort.",
    "product": "Prioritize preservation and source-backed recall over producing more fluent memory summaries.",
    "engineering": "Record a synthetic decision with provenance, rebuild the disposable index and retrieve it through another supported interface. Compare the recovered identity, source and revision. A plausible reconstruction without provenance fails.",
    "user": "A coding agent can recover a prior decision, its source and its scope across supported clients from a local bundle the user owns."
  }
}
```
