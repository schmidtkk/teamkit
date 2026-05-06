#!/usr/bin/env bash
# RTK Real Claude Code E2E Runner
#
# This is a USER-RUN, OUTSIDE-CLAUDE script for validating that a real
# local Claude Code CLI can consume the installed TeamKit process and
# produce an RTK-compatible run bundle.
#
# It deliberately does NOT run from inside a Claude Code session: the
# user runs this from a normal terminal so the test is not a self-loop.
#
# RTK itself never needs an API key. This runner needs your local
# Claude Code launcher to be available — by default that is `ccsp`,
# which the user's ~/.bashrc sets up via `minimax`. The defaults below
# render the launch command exactly as:
#
#     source ~/.bashrc >/dev/null 2>&1 || true; minimax && ccsp
#
# Override with --claude-prefix / --claude-cmd / --claude-suffix /
# --no-bashrc if your environment uses a different launcher (bare
# `claude`, a `cc` wrapper, a `ccproxy &&` prefix, etc.).
#
# Usage:
#   bash demos/claude_code_e2e_runner.sh [options]
#
# Options:
#   --mode manual|auto       manual = print the launch command + prompt,
#                                     do not invoke anything (always works).
#                            auto   = try to run the launcher non-
#                                     interactively if a supported flag
#                                     is detected on `<claude-cmd>`;
#                                     otherwise fall back to manual.
#   --hooks                  Install Claude Code project hooks
#                            (.claude/settings.local.json) for hook E2E.
#   --run-id <id>            Run identifier (default: real_claude_e2e_001).
#   --target-dir <dir>       Where to materialise the demo repo
#                            (default: /tmp/rtk-claude-e2e-<run-id>).
#   --rtk-repo <dir>         Path to the RTK repo
#                            (default: directory containing this script's parent).
#   --claude-prefix <str>    Prefix that runs before the Claude launcher.
#                            Default: "minimax &&"
#   --claude-cmd <str>       Command that launches Claude Code.
#                            Default: "ccsp"
#   --claude-suffix <str>    Optional suffix appended after the launcher.
#                            Default: ""
#   --no-bashrc              Do not source ~/.bashrc in the rendered
#                            command (default: bashrc IS sourced).
#   --prepare-only           Stop after preparing the repo. Do not print
#                            the manual instructions or run the launcher.
#                            (Used by the test suite.)
#   --no-clean               Do not wipe an existing target dir.
#   -h, --help               Show this help and exit 0.
set -euo pipefail

print_help() {
  sed -n '2,55p' "${BASH_SOURCE[0]}" | sed 's/^#\s\?//'
}

# --- defaults ---
MODE="manual"
HOOKS=0
RUN_ID="real_claude_e2e_001"
TARGET_DIR=""
PREPARE_ONLY=0
NO_CLEAN=0
RTK_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

CLAUDE_PREFIX_DEFAULT="minimax &&"
CLAUDE_CMD_DEFAULT="ccsp"
CLAUDE_SUFFIX_DEFAULT=""
CLAUDE_PREFIX="$CLAUDE_PREFIX_DEFAULT"
CLAUDE_CMD="$CLAUDE_CMD_DEFAULT"
CLAUDE_SUFFIX="$CLAUDE_SUFFIX_DEFAULT"
SOURCE_BASHRC=1

# --- parse args ---
while [ $# -gt 0 ]; do
  case "$1" in
    --mode)            MODE="${2:?--mode needs a value}"; shift 2 ;;
    --hooks)           HOOKS=1; shift ;;
    --run-id)          RUN_ID="${2:?--run-id needs a value}"; shift 2 ;;
    --target-dir)      TARGET_DIR="${2:?--target-dir needs a value}"; shift 2 ;;
    --rtk-repo)        RTK_REPO="${2:?--rtk-repo needs a value}"; shift 2 ;;
    --claude-prefix)   CLAUDE_PREFIX="${2-}"; shift 2 ;;
    --claude-cmd)      CLAUDE_CMD="${2:?--claude-cmd needs a value}"; shift 2 ;;
    --claude-suffix)   CLAUDE_SUFFIX="${2-}"; shift 2 ;;
    --no-bashrc)       SOURCE_BASHRC=0; shift ;;
    --prepare-only)    PREPARE_ONLY=1; shift ;;
    --no-clean)        NO_CLEAN=1; shift ;;
    -h|--help)         print_help; exit 0 ;;
    *)                 echo "ERROR  unknown argument: $1" >&2; print_help; exit 2 ;;
  esac
done

case "$MODE" in
  manual|auto) ;;
  *) echo "ERROR  --mode must be 'manual' or 'auto', got: $MODE" >&2; exit 2 ;;
esac

case "$RUN_ID" in
  ''|*[!A-Za-z0-9._-]*)
    echo "ERROR  invalid --run-id: '$RUN_ID' (allowed: A-Z a-z 0-9 _ . -)" >&2
    exit 2 ;;
esac

if [ -z "$CLAUDE_CMD" ]; then
  echo "ERROR  --claude-cmd must be a non-empty command name" >&2
  exit 2
fi

if [ -z "$TARGET_DIR" ]; then
  TARGET_DIR="/tmp/rtk-claude-e2e-${RUN_ID}"
fi

# --- resolve absolute paths ---
RTK_REPO="$(cd "$RTK_REPO" && pwd)"
mkdir -p "$(dirname "$TARGET_DIR")"

if [ ! -f "$RTK_REPO/src/teamkit.py" ]; then
  echo "ERROR  RTK_REPO does not look like the RTK repo: $RTK_REPO" >&2
  echo "       (expected $RTK_REPO/src/teamkit.py)" >&2
  exit 2
fi

PROMPT_TEMPLATE="$RTK_REPO/demos/prompts/claude-code-e2e-system.md"
if [ ! -f "$PROMPT_TEMPLATE" ]; then
  echo "ERROR  E2E prompt template missing: $PROMPT_TEMPLATE" >&2
  exit 2
fi

# --- render launch command ---
# Manual mode prints `render_launch_command`'s output verbatim.
# Auto mode appends the non-interactive flag + prompt on the launcher
# command using the same prefix/suffix.
render_launch_command() {
  local extra="${1-}"   # e.g. " --print 'prompt'" or empty
  local cmd=""
  if [ "$SOURCE_BASHRC" = "1" ]; then
    cmd+='source ~/.bashrc >/dev/null 2>&1 || true; '
  fi
  if [ -n "$CLAUDE_PREFIX" ]; then
    cmd+="$CLAUDE_PREFIX $CLAUDE_CMD"
  else
    cmd+="$CLAUDE_CMD"
  fi
  if [ -n "$extra" ]; then
    cmd+="$extra"
  fi
  if [ -n "$CLAUDE_SUFFIX" ]; then
    cmd+=" $CLAUDE_SUFFIX"
  fi
  printf '%s' "$cmd"
}

# --- info ---
echo "RTK repo:    $RTK_REPO"
echo "Target dir:  $TARGET_DIR"
echo "Run id:      $RUN_ID"
echo "Mode:        $MODE"
echo "Hooks:       $([ "$HOOKS" = "1" ] && echo enabled || echo disabled)"
echo "Launcher:    $(render_launch_command)"
echo

# --- prepare temp repo ---
if [ "$NO_CLEAN" = "0" ] && [ -e "$TARGET_DIR" ]; then
  rm -rf -- "$TARGET_DIR"
fi
mkdir -p "$TARGET_DIR"

(
  cd "$TARGET_DIR"
  if [ ! -d .git ]; then
    git init -q
    git config user.email "rtk-e2e@example.invalid"
    git config user.name  "rtk-e2e"
  fi
  if [ ! -f README.md ]; then
    printf '# RTK Real Claude E2E demo\n\nTemp repo created by demos/claude_code_e2e_runner.sh.\n' > README.md
    git add README.md
    git commit -q -m "initial demo repo"
  fi
)

# --- install RTK ---
python3 "$RTK_REPO/src/teamkit.py" init default          --target-dir "$TARGET_DIR" >/dev/null
python3 "$RTK_REPO/src/teamkit.py" validate              --target-dir "$TARGET_DIR" >/dev/null
python3 "$RTK_REPO/src/teamkit.py" config-validate       --target-dir "$TARGET_DIR" >/dev/null
echo "RTK installed and validated in target."

# --- write CLAUDE.md from template (with substitutions) ---
HOOKS_NOTE_TEXT=""
if [ "$HOOKS" = "1" ]; then
  HOOKS_NOTE_TEXT="$(cat <<'EOF'
## Hooks are enabled for this run

`.claude/settings.local.json` has been installed in this repo. Each
subagent transition is intercepted by `hook_enforcer.py`, which records
hook state and writes a `teamkit-hook-enforcement` gate result. If a
required card/evidence is missing when a hook fires, the hook will
exit non-zero and the runtime will surface the block. Treat any hook
block as a real failure — do not work around it by deleting hook
state.

EOF
)"
fi

CLAUDE_MD="$TARGET_DIR/CLAUDE.md"
python3 - "$PROMPT_TEMPLATE" "$RUN_ID" "$RTK_REPO" "$HOOKS_NOTE_TEXT" "$CLAUDE_MD" <<'PY'
import sys
src, run_id, rtk_repo, hooks_note, dst = sys.argv[1:]
text = open(src, encoding="utf-8").read()
text = text.replace("{{RUN_ID}}", run_id)
text = text.replace("{{RTK_REPO}}", rtk_repo)
text = text.replace("{{HOOKS_NOTE}}", hooks_note)
open(dst, "w", encoding="utf-8").write(text)
PY

mkdir -p "$TARGET_DIR/.claude/teamkit"
cp "$CLAUDE_MD" "$TARGET_DIR/.claude/teamkit/e2e-system.md"

echo "CLAUDE.md written: $CLAUDE_MD"

# --- optional: install Claude Code project hooks ---
if [ "$HOOKS" = "1" ]; then
  HOOKS_REGISTRY_SRC="$RTK_REPO/tests/hook_fixtures/claude_hooks_valid/hooks.json"
  HOOKS_REGISTRY_DST="$TARGET_DIR/.claude/teamkit/hooks.json"
  cp "$HOOKS_REGISTRY_SRC" "$HOOKS_REGISTRY_DST"
  echo "Hook registry installed: $HOOKS_REGISTRY_DST"

  SETTINGS_SRC="$RTK_REPO/templates/default/adapters/claude-code/settings.example.json"
  SETTINGS_DST="$TARGET_DIR/.claude/settings.local.json"
  python3 - "$SETTINGS_SRC" "$RTK_REPO" "$RUN_ID" "$SETTINGS_DST" <<'PY'
import sys
src, rtk, run_id, dst = sys.argv[1:]
text = open(src, encoding="utf-8").read()
text = text.replace("python3 src/hook_enforcer.py",
                    "python3 " + rtk + "/src/hook_enforcer.py")
text = text.replace("python3 src/teamkit.py",
                    "python3 " + rtk + "/src/teamkit.py")
text = text.replace("${TEAMKIT_RUN_ID}", run_id)
open(dst, "w", encoding="utf-8").write(text)
PY
  echo "Claude Code settings installed: $SETTINGS_DST"
  echo "  matchers were copied verbatim from settings.example.json — verify"
  echo "  matcher names against your installed Claude Code version if hooks"
  echo "  do not appear to fire."
fi

if [ "$PREPARE_ONLY" = "1" ]; then
  echo
  echo "[--prepare-only] Repo prepared. Not invoking Claude. Exiting."
  exit 0
fi

# --- print run + validate instructions ---
PROMPT_FOR_USER="$(cat <<EOF
Use the installed RTK team process.

Run id:
$RUN_ID

Read CLAUDE.md in this repo. It contains the full task, including
the strict acceptance criteria and the post-run validation commands.
Produce a complete \`.agent-runs/$RUN_ID/\` bundle and run the three
validation commands at the end of CLAUDE.md before claiming completion.
EOF
)"

HOOKS_FLAG=""
if [ "$HOOKS" = "1" ]; then HOOKS_FLAG=" --hooks"; fi
VALIDATOR_CMD="bash $RTK_REPO/demos/validate_claude_code_e2e.sh \"$TARGET_DIR\" \"$RUN_ID\"$HOOKS_FLAG"

LAUNCH_CMD_PLAIN="$(render_launch_command)"

print_manual_instructions() {
  cat <<EOF

============================================================
  Manual mode — please run the following yourself
============================================================

cd "$TARGET_DIR"
$LAUNCH_CMD_PLAIN

Then paste this prompt into Claude Code:

------------------------------------------------------------
$PROMPT_FOR_USER
------------------------------------------------------------

After Claude exits, run:

$VALIDATOR_CMD

============================================================
EOF
}

case "$MODE" in
  manual)
    print_manual_instructions
    exit 0
    ;;
  auto)
    if ! command -v "$CLAUDE_CMD" >/dev/null 2>&1; then
      echo "WARN   --mode auto requested, but '$CLAUDE_CMD' is not on PATH."
      echo "       Falling back to manual instructions."
      print_manual_instructions
      exit 0
    fi
    HELP_OUT="$($CLAUDE_CMD --help 2>&1 || true)"
    AUTO_FLAG=""
    if   echo "$HELP_OUT" | grep -qE '(^|[[:space:]])--print([[:space:]]|$)'; then
      AUTO_FLAG="--print"
    elif echo "$HELP_OUT" | grep -qE '(^|[[:space:]])-p([[:space:]]|,|$)'; then
      AUTO_FLAG="-p"
    fi
    if [ -z "$AUTO_FLAG" ]; then
      echo "WARN   No supported non-interactive flag (--print / -p) detected"
      echo "       in '$CLAUDE_CMD --help'. Falling back to manual instructions."
      print_manual_instructions
      exit 0
    fi

    # Render the auto command — keep prefix/suffix semantics intact.
    # The prompt is single-quoted; embedded single quotes in the prompt
    # are escaped via the standard '\'' close-open trick.
    ESCAPED_PROMPT="${PROMPT_FOR_USER//\'/\'\\\'\'}"
    AUTO_CMD="$(render_launch_command " $AUTO_FLAG '$ESCAPED_PROMPT'")"

    echo "Detected non-interactive flag on $CLAUDE_CMD: $AUTO_FLAG"
    echo "Auto command (cwd=$TARGET_DIR):"
    echo "  $AUTO_CMD"
    (cd "$TARGET_DIR" && bash -c "$AUTO_CMD")
    AUTO_RC=$?
    echo
    echo "$CLAUDE_CMD exited with rc=$AUTO_RC"
    echo
    echo "Now running deterministic post-run validation:"
    echo "  $VALIDATOR_CMD"
    echo
    eval "$VALIDATOR_CMD"
    ;;
esac
