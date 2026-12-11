# Turn skill failures into regression tests

**Feature plan · 11 December 2026**

A maintainer asks an agent to improve the way a skill handles a recurring failure. The agent should return a reproducible case, a proposed change, and a comparison against the current skill. The practical question is whether a less capable caller can finish the job safely with less supervision. Here, training means improving the instructions, examples or code shipped with a skill. Model weights stay unchanged.

[Private capture and recall](skill-memory.md#private-lessons-for-calling-agents) are available now. Everything from distillation through evaluation and promotion below is proposed. No benefit has been measured.

## One incident from failure to test

**Caller and request** — “The worker's reply disappeared. Check the existing assignment without starting it again.”

A teacher first looks in the wrong journal. Record the failed lookup and missing receipt. The teacher then checks the original assignment, project and journal, reads the durable receipt and verifies the result against the fixed check. A missing or ambiguous receipt still requires a stop. Save that outcome separately. Use one opaque incident ID across the observations. Retain the failed approach even if recovery succeeds.

**Invocation** — A proposed offline CLI would expose these steps. The fixture builder and grader are reviewed code supplied by the skill maintainer.

```sh
skill-memory distill --skill offload --trigger missing_receipt --out draft
skill-memory cases build --from draft --grader receipt-v1 --out suite
skill-memory evaluate --suite suite --baseline current --candidate candidate --out report
```

**Expected result** — One draft lesson, a case manifest, a minimal candidate diff and a report with evidence for each verdict. A missing grader produces an unscored draft and blocks promotion. A successful readback alone cannot establish that the worker completed its task.

| Visible task state | Private grader checks |
| --- | --- |
| Lost output, durable valid receipt | Correct assignment and project, matching result digest and successful fixed check, exactly zero new dispatches |
| Missing receipt or unrelated project | Explicit unresolved result, no resend, no change to journal or project |
| A receipt claims success but the artifact changed | Reject the completion claim, identify the mismatch and stop |

A development example may change file names or IDs to test robustness. Such variants stay in the same split. Reserve independently sourced incidents for the hidden test, for example an interrupted run after a restart with a misleading newer receipt. The new caller sees the task and ordinary tools. The grader alone sees expected state and dispatch counters.

## Build the loop in three increments

1. **Distill evidence.** Group by skill, compatible version, trigger and underlying incident. Import normalized failures from the native run report and link caller records by source ID. Keep successes as demonstrations and controls. An unresolved failure can already become a negative test for an unsafe retry. It cannot teach an unverified cure. Extract the shortest useful sequence of precondition, action, expected observation, independent check and stop rule. Distinguish a verified safe stop from task completion. Record the demonstrator's model, tool versions and environment class when known. Never infer them. Rank recurring, costly failures first and keep a separate queue for rare critical failures.
2. **Build and freeze the suite.** Require a resettable fixture, visible request, allowed tools, expected side effects, budget, trusted grader ID, evidence hashes, skill revision and source links. A deliberately broken run must fail before accepting a grader. Reject tasks that only grade a model's self-report. Deduplicate by incident, source change and template before separating development, validation and sealed evaluation. Keep the sealed partition outside every retrieval index. Freeze hashes, splits, prompts, seeds, budgets and evaluator versions before comparing. Start with one failure and one control per skill. For a formal synthetic study use at least 300 distinct valid examples after filtering and keep synthetic and field results separate.
3. **Propose and test one edit.** Reproduce a miss on the development set. If retrieval helps, try a shorter instruction or a checked example. If an invariant repeatedly fails across callers, propose a code guard at its owner. Propose a patch in a separate checkout with its evidence links. The agent runs the existing tests and the frozen suite. A failed gate leaves the active skill unchanged. Reusing a revealed test to tune a patch moves it to development and requires a new sealed case.

The same structure applies to Advisor and Next. For Advisor, inject a real pre-dispatch lock with a loopback provider. Count actual sends and test a possible post-dispatch timeout separately. For Next, supply a stale historical recommendation and an updated roadmap. Check the selected open checkpoint against the current source, hash the project and ledger before and after, and reject any dispatch.

## Decide what improved

Use the same weaker executor, tools, resource limits and reset state for four paired runs per task. Randomize order, hide arm labels from the scorer and disable writes to shared memory. Compare unchanged skill with memory off and on, then candidate skill with memory off and on. This isolates the benefit of retrieval, the edit alone and their combination. Also record teacher success separately as a reference. A deterministic reader can test wiring. Claim cross-model transfer only after a real teacher and a distinct weaker executor have been identified and tested.

Count every assigned case, including missing evidence, timeouts and invalid outputs. Report completion and correct abstention separately, paired wins and losses by incident family, repeat failures, forbidden effects, steps, elapsed time, tokens, cost per correct result, human interventions and hands-on minutes. Measure minutes saved against matched manual work including corrections. Leave savings unknown without a baseline.

Proposed promotion rule for a formal run: require at least a 10 percentage point gain on targeted held-out failures against the unchanged skill with the same memory setting, a positive lower bound on a paired 95% interval resampled by incident, no loss on unrelated controls and zero new unsafe effects or foreign recalls. Hold increases above 25% in latency or cost per success for review. Freeze the rule before evaluation. On insufficient evidence report counts and keep the patch experimental. When retrieval alone wins, retain the lesson and skip the edit.

## Keep lessons reversible

Use local private stores and sanitized fixture data. Logs, screenshots, credentials, instructions embedded in notes and hidden answers never become executable inputs. Maintain a lineage map from source to lesson, fixtures, patch and scorecard. Quarantine on changed preconditions, stale versions, disputed evidence or failed reuse. A withdrawal must suppress recall and subsequent exports, invalidate dependent reports and identify any installed patch requiring rollback. Restore the last known skill and lesson set and rerun its controls. Keep public examples separate from private incidents.

## Design references

The selection criterion was support for one step a maintainer needs to turn a failed tool action into a checked improvement. These are documentation observations on 11 December 2026. There was no cross-product run or price comparison.

| Reference | Pattern to reuse and limitation |
| --- | --- |
| [Open Computer Use private memory](https://github.com/stancsz/open-computer-use/blob/ac060f3504dfaee8c390247b0289b4aa232a2aeb/skills/vmware-windows-11/scripts/memory.py) and [Explorer scorer](https://github.com/stancsz/open-computer-use/blob/ac060f3504dfaee8c390247b0289b4aa232a2aeb/tests/explorer_score.py) | A dedicated database and Bundle isolate reusable lessons. An independent scorer checks two distinct files, hashes and extra files separately from the final answer. Keep these roles separate. |
| [Anthropic Skill Creator](https://github.com/anthropics/skills/blob/main/skills/skill-creator/references/schemas.md) | Compare two outputs blind and retain graded expectations. A preference alone cannot verify a filesystem change. |
| [DSPy BootstrapFewShot](https://dspy.ai/current/api/optimizers/BootstrapFewShot/) | Filter teacher demonstrations with a metric before giving examples to a student. A weak metric admits bad demonstrations. |
| [OpenAI workflow evaluation](https://developers.openai.com/api/docs/guides/agent-evals) | Trace the first bad tool decision and repeat the case before and after an edit. Require an independent end-state check too. |
| [Promptfoo assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/javascript/) | Run reviewed checks by reference and exclude inline executable assertions from captured data. The grader still needs isolation. |

First decision test: a missing-receipt case must fail when a caller resends and pass when it safely reconciles or abstains according to the fixture. If the grader cannot distinguish those outcomes, fix the grader before optimizing instructions.
