# Second Brain for Agent Skills

Skill Memory gives an installed skill a way to learn which recovery worked and use it on a later run. A maintainer can trace the recovery to its verification and see which failures still need a fix.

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
