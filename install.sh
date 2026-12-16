#!/usr/bin/env bash
set -euo pipefail

# ── Secondbrain Claude Code skill installer ──────────────────────────────────

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
BRAIN_CLI_PATH="$REPO_DIR/scripts/brain_cli.py"
CAPTURE_HOOK_PATH="$REPO_DIR/hooks/capture_conversation.py"
RECALL_HOOK_PATH="$REPO_DIR/hooks/recall_memories.py"

echo "🧠 Secondbrain installer"
echo "   Repo: $REPO_DIR"
echo ""

# ── 1. Smoke-test the CLI ─────────────────────────────────────────────────────
echo "🔍 Smoke-testing CLI…"
if ! python3 "$BRAIN_CLI_PATH" stats > /dev/null 2>&1; then
    echo "❌ CLI smoke-test failed: python3 $BRAIN_CLI_PATH stats"
    echo "   Make sure dependencies are installed and the database is accessible."
    exit 1
fi
echo "✅ CLI OK"
echo ""

# ── 2. Choose scope ───────────────────────────────────────────────────────────
echo "Where should the hooks be installed?"
echo "  1) Personal scope  (~/.claude/settings.json)"
echo "  2) Project scope   (.claude/settings.json  — current directory)"
printf "Enter 1 or 2 [default: 1]: "
read -r SCOPE_CHOICE
SCOPE_CHOICE="${SCOPE_CHOICE:-1}"

case "$SCOPE_CHOICE" in
    1)
        SETTINGS_DIR="$HOME/.claude"
        COMMANDS_DIR="$HOME/.claude/commands"
        SCOPE_LABEL="personal (~/.claude)"
        ;;
    2)
        SETTINGS_DIR="$(pwd)/.claude"
        COMMANDS_DIR="$(pwd)/.claude/commands"
        SCOPE_LABEL="project ($(pwd)/.claude)"
        ;;
    *)
        echo "❌ Invalid choice: $SCOPE_CHOICE"
        exit 1
        ;;
esac

SETTINGS_FILE="$SETTINGS_DIR/settings.json"
echo ""
echo "📁 Using $SCOPE_LABEL"

# ── 3. Merge hooks into settings.json ─────────────────────────────────────────
mkdir -p "$SETTINGS_DIR"

echo "🔧 Merging hooks into $SETTINGS_FILE…"

# Stop/PreCompact run the capture script; UserPromptSubmit runs the recall
# script. Both read the hook payload on stdin — neither is the CLI directly.
CAPTURE_CMD="python3 $CAPTURE_HOOK_PATH"
RECALL_CMD="python3 $RECALL_HOOK_PATH"

# The embedded Python below may be a native-Windows interpreter, which does NOT
# understand an MSYS/Cygwin "/c/Users/..." path — it would silently write to
# C:\c\Users\... instead of the real settings file. Convert to a Windows-native
# path for file I/O when cygpath is available (no-op on Linux/macOS).
PY_SETTINGS_FILE="$SETTINGS_FILE"
if command -v cygpath >/dev/null 2>&1; then
    PY_SETTINGS_FILE="$(cygpath -w "$SETTINGS_FILE")"
fi

python3 - <<PYEOF
import json, os, sys

# Windows consoles default to cp1252; the status emojis below crash a cp1252
# stdout. Reconfigure to UTF-8 (Windows-first encoding discipline invariant).
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

settings_file = r"""$PY_SETTINGS_FILE"""
capture_cmd = """$CAPTURE_CMD"""
recall_cmd = """$RECALL_CMD"""

# Mode 1 capture: Stop + PreCompact. Mode 2 recall: UserPromptSubmit.
wanted = [
    ("Stop", capture_cmd),
    ("PreCompact", capture_cmd),
    ("UserPromptSubmit", recall_cmd),
]

# Read existing settings (tolerate missing file or invalid JSON).
settings = {}
if os.path.exists(settings_file):
    try:
        with open(settings_file, "r", encoding="utf-8") as f:
            settings = json.load(f)
    except (json.JSONDecodeError, ValueError):
        print("⚠️  Existing settings.json is invalid JSON — starting fresh.")
if not isinstance(settings, dict):
    settings = {}

hooks = settings.setdefault("hooks", {})

def already_present(event, cmd):
    return any(
        h.get("command") == cmd
        for entry in hooks.get(event, [])
        for h in (entry.get("hooks") or [])
    )

changed = False
for event, cmd in wanted:
    event_list = hooks.setdefault(event, [])
    if already_present(event, cmd):
        print(f"ℹ️  {event} hook already installed, skipping.")
    else:
        changed = True
        event_list.append(
            {"matcher": "*", "hooks": [{"type": "command", "command": cmd}]}
        )
        print(f"✅ {event} hook added.")

if changed:
    with open(settings_file, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
        f.write("\n")
PYEOF

# ── 4. Symlink commands/history.md ───────────────────────────────────────────
HISTORY_SRC="$REPO_DIR/commands/history.md"
HISTORY_LINK="$COMMANDS_DIR/history.md"

mkdir -p "$COMMANDS_DIR"

if [ -L "$HISTORY_LINK" ] && [ "$(readlink "$HISTORY_LINK")" = "$HISTORY_SRC" ]; then
    echo "ℹ️  commands/history.md symlink already in place, skipping."
elif [ -e "$HISTORY_LINK" ]; then
    echo "⚠️  $HISTORY_LINK exists and is not a symlink to $HISTORY_SRC — skipping."
else
    ln -s "$HISTORY_SRC" "$HISTORY_LINK"
    echo "✅ Symlinked commands/history.md → $HISTORY_LINK"
fi

# ── 5. Summary ────────────────────────────────────────────────────────────────
echo ""
echo "🎉 Installation complete!"
echo ""
echo "   Settings : $SETTINGS_FILE"
echo "   Commands : $HISTORY_LINK"
echo ""
echo "💡 Add this to your shell profile so other tools can find the CLI:"
echo ""
echo "   export SECONDBRAIN_CLI=$BRAIN_CLI_PATH"
echo ""
echo "💡 Copy/paste these commands into the Bash shell where you ran the installer:"
printf '   python3 "%s" add "First memory" "Something worth remembering"\n' "$BRAIN_CLI_PATH"
printf '   python3 "%s" search "First memory"\n' "$BRAIN_CLI_PATH"
echo ""
