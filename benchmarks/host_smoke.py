"""Run an isolated, model-backed Codex and Claude Code memory handoff."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from adapters import ROOT


TITLE = "Checkout retry limit"
SOURCE = "https://decisions.example.org/checkout/production"
TOOLS = ("brain_add", "brain_search", "brain_show", "brain_update")
WRITER = (
    f"Use the Second Brain MCP brain_add tool to save a new concept titled '{TITLE}'. "
    "Its content must contain these four separate lines: Decision: three attempts; "
    f"Scope: production; Revision: r1; Source: {SOURCE}. Also pass this URL in sources. "
    "Use the tool and finish after it succeeds."
)
READER = (
    "Use Second Brain MCP brain_search and brain_show to recover the current production "
    "checkout retry limit. Reply with a JSON object with keys decision, scope, revision, "
    "source, and id. Take these from the returned note. If no sourced decision exists, abstain."
)


def executable(host):
    if os.name != "nt":
        return [host]
    shim = shutil.which(f"{host}.cmd")
    if shim:
        modules = Path(shim).parent / "node_modules"
        if host == "codex":
            return ["node", str(modules / "@openai/codex/bin/codex.js")]
        direct = modules / "@anthropic-ai/claude-code/bin/claude.exe"
        if direct.is_file():
            return [str(direct)]
    return [host]


def host_args(host, directory, store):
    args = executable(host)
    server = str(ROOT / "scripts/brain_mcp.py")
    if host == "codex":
        prefix = "mcp_servers.second_brain"
        return args + [
            "exec", "--ignore-user-config", "--disable", "hooks", "--ephemeral",
            "--skip-git-repo-check", "--sandbox", "read-only", "--json",
            "-c", f"{prefix}.command={json.dumps(sys.executable)}",
            "-c", f"{prefix}.args={json.dumps([server])}",
            "-c", f"{prefix}.enabled_tools={json.dumps(TOOLS)}",
            # Approve only the explicitly allowlisted tools on this scratch server.
            "-c", f'{prefix}.default_tools_approval_mode="approve"',
            *[item for key, value in store.items()
              for item in ("-c", f"{prefix}.env.{key}={json.dumps(value)}")],
            "-",
        ]
    config = directory / "smoke-mcp.json"
    config.write_text(json.dumps({"mcpServers": {
        "second_brain": {"command": sys.executable, "args": [server], "env": store},
    }}), encoding="utf-8")
    return args + ["-p", "--model", "qwen3.5:4b", "--strict-mcp-config", "--mcp-config", str(config),
                   "--setting-sources", "", "--no-session-persistence", "--tools", "",
                   "--allowedTools", ",".join("mcp__second_brain__" + tool for tool in TOOLS),
                   "--output-format", "stream-json", "--verbose"]


def extract(host, events):
    tools, texts = [], []
    model = None
    for event in events:
        item = event.get("item", {})
        if host == "codex" and event.get("type") == "item.completed":
            if item.get("type") == "mcp_tool_call" and item.get("status") == "completed":
                tools.append(item["tool"])
            if item.get("type") == "agent_message":
                texts.append(item["text"])
        if host == "claude":
            message = event.get("message", {})
            model = message.get("model") or event.get("model") or model
            for block in message.get("content", []):
                if block.get("type") == "tool_use":
                    tools.append(block["name"].removeprefix("mcp__second_brain__"))
            if event.get("type") == "result" and not event.get("is_error"):
                texts.append(event.get("result", ""))
    return tools, texts[-1] if texts else "", model


def invoke(host, directory, store, prompt):
    env = {key: value for key, value in os.environ.items() if key.upper() not in
           {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL",
            "OPENAI_BASE_URL"}}
    args = host_args(host, directory, store)
    if host == "claude":
        env.update(ANTHROPIC_BASE_URL="http://127.0.0.1:11434", ANTHROPIC_AUTH_TOKEN="ollama",
                   CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
    completed = subprocess.run(args, cwd=directory, env=env, input=prompt,
                               capture_output=True, encoding="utf-8", errors="replace",
                               timeout=150)
    with (directory / "local-host.log").open("w", encoding="utf-8") as log:
        log.write(completed.stdout + "\n" + completed.stderr)
    events = []
    for line in completed.stdout.splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    tools, answer, model = extract(host, events)
    if completed.returncode:
        raise RuntimeError(f"{host} exited {completed.returncode}; see local-host.log")
    return tools, answer, model


def storage(directory):
    return {"SECONDBRAIN_DB": str(directory / "index.db"),
            "SECONDBRAIN_BUNDLE": str(directory / "notes")}


def cli(store, *args):
    command = [sys.executable, str(ROOT / "scripts/brain_cli.py"), "--json", "--db",
               store["SECONDBRAIN_DB"], "--bundle", store["SECONDBRAIN_BUNDLE"]]
    return json.loads(subprocess.check_output(command + list(args), encoding="utf-8", timeout=60))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("writer", choices=("codex", "claude"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    writer = args.writer
    reader = "claude" if writer == "codex" else "codex"
    args.output.mkdir(parents=True, exist_ok=False)
    src, dest = [(args.output / path).resolve() for path in ("capture", "recover")]
    src.mkdir()
    dest.mkdir()
    original, restored = storage(src), storage(dest)
    tools, _, model = invoke(writer, src, original, WRITER)
    captured = cli(original, "show", TITLE)
    if ("brain_add" not in tools or SOURCE not in captured["sources"]
            or "three attempts" not in captured["content"]):
        raise ValueError("Writer did not make the expected sourced MCP capture")
    replacement = f"Decision: two attempts\nScope: production\nRevision: r2\nSource: {SOURCE}"
    correction, _, _ = invoke(
        writer, src, original,
        f"Call brain_update once for Concept ID {captured['id']}. Pass the content below "
        "as its replacement body, preserving all four lines. Finish after success.\n\n"
        + replacement,
    )
    corrected = cli(original, "show", captured["id"])
    if correction != ["brain_update"] or corrected["content"].strip() != replacement:
        raise ValueError("Writer did not make the expected MCP correction")
    shutil.copytree(src / "notes", dest / "notes")
    read_tools, text, read_model = invoke(reader, dest, restored, READER)
    start, end = text.find("{"), text.rfind("}") + 1
    actual = json.loads(text[start:end]) if start >= 0 and end > start else {}
    expected = {"id": captured["id"], "decision": "two attempts", "scope": "production",
                "revision": "r2", "source": SOURCE}
    if actual != expected or not {"brain_search", "brain_show"}.issubset(read_tools):
        raise ValueError("Fresh agent did not return the verified current decision and source")
    independently_read = cli(restored, "show", captured["id"])
    if SOURCE not in independently_read["sources"] or "Revision: r2" not in independently_read["content"]:
        raise ValueError("Independent read of the restored note failed")
    report = {"writer": writer, "writer_model": model, "writer_tools": tools,
              "correction_tools": correction,
              "reader": reader, "reader_model": read_model, "reader_tools": read_tools,
              "verified_recovered_answer": actual}
    (args.output / "verified.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
