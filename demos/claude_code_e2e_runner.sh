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
#   --budget-usd <amt>       Cost cap for --mode auto (passed to claude
#                            --max-budget-usd). Default: 1.00.
#   --timeout-seconds <n>    Max wall time for the claude session in
#                            --mode auto. Default: 600 (10 min).
#   --prepare-only           Stop after preparing the repo. Do not print
#                            the manual instructions or run the launcher.
#                            (Used by the test suite.)
#   --no-clean               Do not wipe an existing target dir.
#   -h, --help               Show this help and exit 0.
set -euo pipefail

print_help() {
  sed -n '2,60p' "${BASH_SOURCE[0]}" | sed 's/^#\s\?//'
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
BUDGET_USD="1.00"
TIMEOUT_SECONDS="600"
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
    --budget-usd)      BUDGET_USD="${2:?--budget-usd needs a value}"; shift 2 ;;
    --timeout-seconds) TIMEOUT_SECONDS="${2:?--timeout-seconds needs a value}"; shift 2 ;;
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

if [ ! -f "$RTK_REPO/plugins/teamkit-plugin/src/teamkit.py" ]; then
  echo "ERROR  RTK_REPO does not look like the RTK repo: $RTK_REPO" >&2
  echo "       (expected $RTK_REPO/plugins/teamkit-plugin/src/teamkit.py)" >&2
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
python3 "$RTK_REPO/plugins/teamkit-plugin/src/teamkit.py" init default          --target-dir "$TARGET_DIR" >/dev/null
python3 "$RTK_REPO/plugins/teamkit-plugin/src/teamkit.py" validate              --target-dir "$TARGET_DIR" >/dev/null
python3 "$RTK_REPO/plugins/teamkit-plugin/src/teamkit.py" config-validate       --target-dir "$TARGET_DIR" >/dev/null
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
  HOOKS_REGISTRY_SRC="$RTK_REPO/plugins/teamkit-plugin/templates/default/adapters/claude-code/hooks.json"
  HOOKS_REGISTRY_DST="$TARGET_DIR/.claude/teamkit/hooks.json"
  cp "$HOOKS_REGISTRY_SRC" "$HOOKS_REGISTRY_DST"
  echo "Hook registry installed: $HOOKS_REGISTRY_DST"

  SETTINGS_SRC="$RTK_REPO/plugins/teamkit-plugin/templates/default/adapters/claude-code/settings.example.json"
  SETTINGS_DST="$TARGET_DIR/.claude/settings.local.json"
  python3 - "$SETTINGS_SRC" "$RTK_REPO" "$RUN_ID" "$SETTINGS_DST" <<'PY'
import sys
src, rtk, run_id, dst = sys.argv[1:]
text = open(src, encoding="utf-8").read()
text = text.replace("python3 src/hook_enforcer.py",
                    "python3 " + rtk + "/plugins/teamkit-plugin/src/hook_enforcer.py")
text = text.replace("python3 src/teamkit.py",
                    "python3 " + rtk + "/plugins/teamkit-plugin/src/teamkit.py")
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
    # --mode auto is FULLY automated:
    #   1. captures the full claude session (stream-json + hook events)
    #      under <target>/.e2e/
    #   2. runs validate-run / score-run / adapter-check
    #   3. invokes demos/analyze_claude_code_e2e.py to produce a
    #      report.md + report.json + a single PASS/FAIL exit code.
    #
    # We deliberately use the bare `claude` binary here (NOT the user's
    # interactive `ccsp` alias) because:
    #   - aliases don't expand in non-interactive `bash -c`
    #   - --print / --output-format stream-json are claude flags, not
    #     ccsp wrapper flags
    # The launcher prefix (e.g. `minimax &&`) is still preserved by
    # render_launch_command — only the command name is forced to claude.
    AUTO_LAUNCHER="claude"
    if ! command -v "$AUTO_LAUNCHER" >/dev/null 2>&1; then
      echo "WARN   --mode auto requires '$AUTO_LAUNCHER' on PATH; not found."
      echo "       Falling back to manual instructions."
      print_manual_instructions
      exit 0
    fi
    HELP_OUT="$($AUTO_LAUNCHER --help 2>&1 || true)"
    if ! echo "$HELP_OUT" | grep -qE '(^|[[:space:]])--print([[:space:]]|$)'; then
      echo "WARN   '$AUTO_LAUNCHER --help' does not advertise --print."
      echo "       Falling back to manual instructions."
      print_manual_instructions
      exit 0
    fi
    HAS_STREAM_JSON=0
    if echo "$HELP_OUT" | grep -qE '\bstream-json\b'; then
      HAS_STREAM_JSON=1
    fi
    HAS_HOOK_EVENTS=0
    if echo "$HELP_OUT" | grep -qE '(^|[[:space:]])--include-hook-events([[:space:]]|$)'; then
      HAS_HOOK_EVENTS=1
    fi
    HAS_BUDGET=0
    if echo "$HELP_OUT" | grep -qE '(^|[[:space:]])--max-budget-usd([[:space:]]|$)'; then
      HAS_BUDGET=1
    fi
    HAS_DSP=0
    if echo "$HELP_OUT" | grep -qE '(^|[[:space:]])--dangerously-skip-permissions([[:space:]]|$)'; then
      HAS_DSP=1
    fi
    HAS_ADD_DIR=0
    if echo "$HELP_OUT" | grep -qE '(^|[[:space:]])--add-dir([[:space:]]|$)'; then
      HAS_ADD_DIR=1
    fi
    HAS_SETTINGS=0
    if echo "$HELP_OUT" | grep -qE '(^|[[:space:]])--settings([[:space:]]|$)'; then
      HAS_SETTINGS=1
    fi

    E2E_DIR="$TARGET_DIR/.e2e"
    mkdir -p "$E2E_DIR"

    # Build claude args defensively — only add a flag if the installed
    # claude advertises it. This keeps auto mode forward/backward compatible
    # across Claude Code versions.
    CLAUDE_ARGS=( --print )
    if [ "$HAS_STREAM_JSON" = "1" ]; then
      CLAUDE_ARGS+=( --output-format stream-json --verbose )
      if [ "$HAS_HOOK_EVENTS" = "1" ]; then
        CLAUDE_ARGS+=( --include-hook-events )
      fi
    fi
    if [ "$HAS_DSP" = "1" ]; then
      CLAUDE_ARGS+=( --dangerously-skip-permissions )
    fi
    if [ "$HAS_ADD_DIR" = "1" ]; then
      CLAUDE_ARGS+=( --add-dir "$TARGET_DIR" )
    fi
    if [ "$HAS_BUDGET" = "1" ]; then
      CLAUDE_ARGS+=( --max-budget-usd "$BUDGET_USD" )
    fi
    if [ "$HOOKS" = "1" ] && [ "$HAS_SETTINGS" = "1" ]; then
      CLAUDE_ARGS+=( --settings "$TARGET_DIR/.claude/settings.local.json" )
    fi
    CLAUDE_ARGS+=( "$PROMPT_FOR_USER" )

    # Render argv as a quoted shell string for `bash -c`. Use `printf %q`
    # so embedded quotes/newlines in the prompt survive intact.
    QUOTED_ARGS=""
    for a in "${CLAUDE_ARGS[@]}"; do
      QUOTED_ARGS+=" $(printf '%q' "$a")"
    done

    # Pre-launch line: source bashrc (for proxy etc), apply optional prefix
    # (e.g. `minimax`). Then invoke claude directly.
    BASHRC_LINE=""
    if [ "$SOURCE_BASHRC" = "1" ]; then
      BASHRC_LINE='source ~/.bashrc >/dev/null 2>&1 || true; '
    fi
    PREFIX_LINE=""
    if [ -n "$CLAUDE_PREFIX" ]; then
      # Strip a trailing '&&' so we can chain with our own claude invocation.
      PREFIX_LINE="$(echo -n "$CLAUDE_PREFIX" | sed 's/[[:space:]]*&&[[:space:]]*$//')"
      if [ -n "$PREFIX_LINE" ]; then
        PREFIX_LINE="$PREFIX_LINE && "
      fi
    fi
    AUTO_CMD="${BASHRC_LINE}${PREFIX_LINE}claude${QUOTED_ARGS}"
    if [ -n "$CLAUDE_SUFFIX" ]; then
      AUTO_CMD+=" $CLAUDE_SUFFIX"
    fi

    {
      echo "# Rendered claude command for --mode auto"
      echo "# Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
      echo "# cwd: $TARGET_DIR"
      echo "$AUTO_CMD"
    } > "$E2E_DIR/claude-cmd"

    HOOKS_FLAG_FOR_VAL=""
    if [ "$HOOKS" = "1" ]; then HOOKS_FLAG_FOR_VAL=" --hooks"; fi

    echo
    echo "============================================================"
    echo "  Auto mode — running claude non-interactively"
    echo "============================================================"
    echo
    echo "Detected claude flags:"
    echo "  --print              : yes"
    echo "  --output-format stream-json : $([ "$HAS_STREAM_JSON" = "1" ] && echo yes || echo no)"
    echo "  --include-hook-events       : $([ "$HAS_HOOK_EVENTS" = "1" ] && echo yes || echo no)"
    echo "  --max-budget-usd            : $([ "$HAS_BUDGET" = "1" ] && echo "yes (cap=\$$BUDGET_USD)" || echo no)"
    echo "  --dangerously-skip-permissions: $([ "$HAS_DSP" = "1" ] && echo yes || echo no)"
    echo "  --add-dir                   : $([ "$HAS_ADD_DIR" = "1" ] && echo yes || echo no)"
    if [ "$HOOKS" = "1" ]; then
      echo "  --settings (for hook config): $([ "$HAS_SETTINGS" = "1" ] && echo yes || echo no)"
    fi
    echo
    echo "Capturing:"
    echo "  $E2E_DIR/claude-stream.jsonl"
    echo "  $E2E_DIR/claude-stderr.log"
    echo "  $E2E_DIR/claude-rc"
    echo
    echo "Timeout: ${TIMEOUT_SECONDS}s. Budget cap: \$${BUDGET_USD}."
    echo

    # Run claude with timeout, capturing stdout/stderr separately.
    #
    # Use `bash -ic` (interactive) here, NOT `bash -c`. Many users have
    # the standard non-interactive guard near the top of ~/.bashrc:
    #
    #     case $- in *i*) ;; *) return;; esac
    #
    # which makes a plain `bash -c "source ~/.bashrc; ..."` return
    # before any aliases / functions / proxy setup load. With `-i`,
    # bash treats itself as interactive, so ~/.bashrc runs in full,
    # `minimax` (or whichever launcher prefix the user configured)
    # resolves, and proxy env vars are exported.
    #
    # Stdin is bound to /dev/null so the shell doesn't try to read.
    # Bash will still print "cannot set terminal process group ... no
    # job control" to stderr — that is harmless and gets captured into
    # claude-stderr.log; the analyzer ignores it.
    set +e
    timeout --foreground --signal=TERM "${TIMEOUT_SECONDS}s" \
      bash -ic "cd $(printf '%q' "$TARGET_DIR") && $AUTO_CMD" \
        < /dev/null \
        > "$E2E_DIR/claude-stream.jsonl" \
        2> "$E2E_DIR/claude-stderr.log"
    AUTO_RC=$?
    set -e
    echo "$AUTO_RC" > "$E2E_DIR/claude-rc"
    echo "claude exited with rc=$AUTO_RC"
    if [ "$AUTO_RC" -eq 124 ]; then
      echo "  (rc=124 = timeout reached after ${TIMEOUT_SECONDS}s)"
    fi
    echo

    # Run the file-level validator and capture its log too. This is
    # informational; the analyzer below will re-run validate-run/score-run/
    # adapter-check itself and synthesise the final verdict.
    set +e
    bash "$RTK_REPO/demos/validate_claude_code_e2e.sh" \
        "$TARGET_DIR" "$RUN_ID"$HOOKS_FLAG_FOR_VAL \
        > "$E2E_DIR/validate.log" 2>&1
    set -e
    echo "validate_claude_code_e2e.sh log: $E2E_DIR/validate.log"
    echo

    # Run the analyzer — this is the source of the final verdict + report.
    ANALYZER_ARGS=( --target-dir "$TARGET_DIR" --run-id "$RUN_ID" --rtk-repo "$RTK_REPO" )
    if [ "$HOOKS" = "1" ]; then
      ANALYZER_ARGS+=( --hooks )
    fi
    set +e
    python3 "$RTK_REPO/demos/analyze_claude_code_e2e.py" "${ANALYZER_ARGS[@]}"
    ANALYZER_RC=$?
    set -e

    echo
    echo "============================================================"
    if [ "$ANALYZER_RC" -eq 0 ]; then
      echo "  E2E AUTO RESULT: PASS"
    else
      echo "  E2E AUTO RESULT: FAIL"
    fi
    echo "  Full report: $E2E_DIR/report.md"
    echo "  JSON report: $E2E_DIR/report.json"
    echo "============================================================"
    exit $ANALYZER_RC
    ;;
esac
