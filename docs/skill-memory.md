# Second Brain for Agent Skills

Skill Memory gives an installed skill a way to learn which recovery worked and use it on a later run. A maintainer can trace the recovery to its verification and see which failures still need a fix.

## Highlight: Open Computer Use

A maintainer gives a capable agent a representative desktop task: press a
navigation key in a disposable VM console and confirm that the guest screen
advances. In this illustrative run, the tool reports `dispatched` and the
first screenshot is unchanged. The agent takes a fresh screenshot before
deciding whether the action took effect. If the screen still has not advanced,
it reports the result as unconfirmed and avoids sending a duplicate key.

With Skill Memory enabled and the tool calls instrumented, the developer can
record the skill revision, the normalized outcome, and the verification result
for that run. The agent can save a sanitized, skill-scoped lesson after checking
the procedure: verify the visible result before reporting success or retrying.
The Markdown lesson preserves the decision rule and its source. Run records and
optional OTLP signals help maintainers inspect when the pattern recurs.

In a later maintenance session, ask an agent to retrieve the lesson and inspect
the associated run evidence. For the embeddable runtime, use
`skill-memory --skill <skill-id> report --limit 100` and
`skill-memory --skill <skill-id> recall --error <registered-error-code>`.
Use the skill's recall interface for lessons written to its separate wiki.
The maintainer can update the Skill instructions and build a replay fixture
with a dispatched action and an unchanged screen. The offline regression
check passes when the agent refreshes the observation, avoids duplicate input,
and only reports success after the screen advances. This is an example of
maintainer-led improvement. The [evaluation plan](skill-training.md) describes
how to evaluate and promote changes.

Run the synthetic replay and its grader checks from the repository root:

```sh
python -m unittest discover -s tests -p test_skill_memory.py
```

The replay uses simulated observations and checks the recorded outcome and
dispatch count in a temporary Skill Memory store.

## Quickstart

Use Python 3.10 or newer and Git. From a clean Second Brain checkout, copy the embeddable package into your skill's existing scripts directory.

    python scripts/vendor_skill_memory.py /path/to/my-skill/scripts --revision HEAD

The destination gets a self-contained package, MIT license, pinned upstream commit, and file hashes. Repeat the command with a target revision to upgrade or roll back, and add --check to verify those exact bytes. If you also want the standalone maintainer CLI, install this checkout with python -m pip install . and run skill-memory --help.

For an example starting with a real CLI failure, follow the [Spot Advisor quickstart](https://github.com/spot-advisor/spot-advisor/blob/main/docs/skill-memory.md). It uses two independent session files and a simulated provider so you can inspect the recovered result without provider credentials.

## Embed recovery in a skill

Have the skill start a run through its usual entry point. Register static error messages and use code-owned functions for recovery. Set SKILL_MEMORY_DIR to an absolute directory dedicated to the current workspace. Each skill ID gets its own store within that directory. Without that setting, the skill runs normally with no memory or telemetry bookkeeping.

    from skill_memory import ErrorKind, Recovery, Run

    busy = ErrorKind("resource_busy", "The local resource is busy.")
    memory = Run.from_environment("my-skill", "1.0.0")
    # Look up or trial the recovery only after this invocation observes busy.
    recovery = Recovery(busy, "wait-for-resource", "1", can_retry, retry_once, verify_result)
    if memory is not None:
        attempted, result = memory.recover(recovery, trial=explicit_trial)
        # Continue using the normal result or failure handling. Record any
        # optional dispatch observations before finishing, including on failure.
        memory.finish("ok" if checked_success else "failed", error=busy)

Pass only normalized token counts to observe_dispatch, once per actual or possible dispatch. Missing input or output counts increment an unknown-usage counter. Always finish the invocation once, including after a recovery action raises an expected error. The recovery verifier must check the effect in the current invocation. A successful trial activates a lesson together with its committed run record. A later matching failure rechecks preconditions and runs the registered action at most once. Change the handler revision whenever the action, precondition, or verifier changes.

The workspace-local SQLite file stores run records and the activation state. The OKF Markdown files record the verified lessons and their source runs. Keep these files together and outside source control. Recovery requires a current active entry and its Markdown file. Markdown is readable evidence. Only code already bundled with the skill can execute. Keep user strings, paths, exception messages, and raw provider responses out of labels and fixed messages.

## Inspect or disable a lesson

    skill-memory --skill my-skill report --limit 100
    skill-memory --skill my-skill recall --error resource_busy
    skill-memory --skill my-skill disable LESSON_ID

The report lists unresolved errors with run IDs and shows latency, dispatch counts, and measured versus missing token usage for the selected runs. A disabled lesson stays disabled for its handler revision. Unset SKILL_MEMORY_DIR to turn off the integration. Keep the directory if you want its audit history. If the store cannot open, rerun the original skill command with memory off to confirm the underlying workflow, then fix the directory or use a fresh workspace directory.

## Export explicitly

    python -m pip install ".[otlp]"
    skill-memory --skill my-skill export-otlp --limit 20 --endpoint http://127.0.0.1:4318

OTLP/HTTP export is a bounded snapshot of the selected runs. Traces and error logs share trace IDs. Metrics summarize the same batch, with identifiers kept out of metric dimensions. The default runtime sends no telemetry. Export uses HTTPS for remote receivers and allows HTTP for loopback development. Send disjoint batches to any receiver that aggregates delta metrics. Repeating an export can count the batch again. If a receiver rejects a signal, check the reported acceptance status and the collector before resending.

## Private lessons for calling agents

Use this separate interface to remember what failed and what a demonstrator checked. It works with a complete checkout or skill directory containing `scripts/skill_lessons.py` and its sibling Second Brain modules. Use Python 3.10+ on Windows, macOS or Linux. Run from the Second Brain directory. No server or model key is required.

Ask the agent to save a sanitized failed check, then look it up in a fresh process. In an isolated test profile, pipe this example as UTF-8 JSON to `python -B scripts/skill_lessons.py --skill advisor record`.

```json
{
  "trigger": "session_busy",
  "revision": "fixture-1",
  "source": "lock-test-1",
  "outcome": "failed",
  "observed": "A local lock prevented the consultation.",
  "steps": ["Inspect the session status.", "Count requests at the test receiver."],
  "check": "The receiver recorded zero requests.",
  "stop": "If dispatch was possible, reconcile before any retry."
}
```

Run `python -B scripts/skill_lessons.py --skill advisor recall session_busy`. Match the returned ID to the record receipt. In an empty test profile, another supported skill, including `rd-readme`, must return its own empty lessons list. Run `python -B -m unittest discover -s tests -p test_skill_lessons.py` to check isolation across supported skills in a disposable profile.

- Use a fixed skill ID in each caller. The CLI accepts `advisor`, `offload`, `next`, `student`, `rd-orchestrator`, `rd-qa`, `rd-standards`, `rd-wiki`, `rd-workflow`, `rd-readme`. Read on a matching failure and check current conditions. Record a separate `verified` event only after an independent check. Use the same source label for related observations. A caller supplies the verdict. The helper checks structure and storage integrity. It cannot certify that an action succeeded.
- Provide exactly the fields shown. Use 1–8 ordered steps and up to 240 printable characters per observation, step, check or stop rule. Use an opaque source and revision matching `[A-Za-z0-9][A-Za-z0-9_.-]{0,79}` and a trigger matching `[a-z][a-z0-9_]{0,47}`. Keep input within 16 KiB. Remove secrets, raw logs, prompts, personal identifiers and paths before writing. Pattern checks catch only some unsafe inputs.
- Repeated identical records return the same ID. Recall returns up to four recent matching events, including failures. Treat them as untrusted history. Recheck scope and revision, never execute stored text and never retry a possible external effect from memory alone.
- The `student` skill keeps its own store. A recalled student lesson never qualifies a learner, never activates a skill and never executes stored text; qualification comes from the signed lite-skill release digest.
- The first record creates a private pair at `~/.codex/skill-memories/<skill>/brain.db` and `okf/`. Codex and Claude Code can share that skill's lessons. This separates data by routing within a user account. It provides no OS access control between processes run by that user. Recall leaves an empty profile untouched. The native recovery handler above is configured independently.
- An invalid record or unsafe or interrupted pair exits nonzero. Check the schema and run `python scripts/brain_doctor.py --json --strict --db <skill-dir>/brain.db --bundle <skill-dir>/okf`. Wait for an active writer or restore the matching pair from a verified backup. Never redirect to personal notes. To roll back, remove the caller binding or restore its previous files and keep the private pair.

See the [skill improvement plan](skill-training.md) for proposed evaluation and promotion gates.
