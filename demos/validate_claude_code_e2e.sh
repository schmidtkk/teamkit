#!/usr/bin/env bash
# RTK Real Claude Code E2E — post-run validator
#
# Read-only, deterministic. Independently checks a bundle that was
# produced by a real Claude Code session (or any harness). It does NOT
# read the agent's narrative — it reads the files on disk.
#
# Usage:
#   bash demos/validate_claude_code_e2e.sh <target-dir> <run-id> [--hooks]
#
# Arguments:
#   <target-dir>   Demo repo directory (the dir that contains .claude/
#                  and .agent-runs/).
#   <run-id>       Run identifier matching .agent-runs/<run-id>/.
#   --hooks        Also check runtime/attestations/hook-enforcement
#                  artifacts produced by hook_enforcer.py.
#
# Exit codes:
#   0   PASS — bundle is valid and (when --hooks) hook artifacts present.
#   1   FAIL — at least one check failed; reasons are printed.
#   2   Usage error.
set -u   # NOT -e: we want every check to run and report.

print_help() {
  sed -n '2,18p' "${BASH_SOURCE[0]}" | sed 's/^#\s\?//'
}

if [ "${1-}" = "-h" ] || [ "${1-}" = "--help" ]; then
  print_help
  exit 0
fi

if [ $# -lt 2 ]; then
  print_help
  exit 2
fi

TARGET="$1"
RUN_ID="$2"
HOOKS=0
if [ "${3-}" = "--hooks" ]; then
  HOOKS=1
fi

case "$RUN_ID" in
  ''|*[!A-Za-z0-9._-]*)
    echo "ERROR  invalid run id: '$RUN_ID'" >&2
    exit 2 ;;
esac

if [ ! -d "$TARGET" ]; then
  echo "ERROR  target dir not found: $TARGET" >&2
  exit 2
fi

RTK_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEAMKIT="$RTK_REPO/plugins/teamkit-plugin/src/teamkit.py"
BUNDLE="$TARGET/.agent-runs/$RUN_ID"

PASS=0
FAIL=0

ok()   { PASS=$((PASS+1)); echo "  PASS  $*"; }
bad()  { FAIL=$((FAIL+1)); echo "  FAIL  $*"; }
note() { echo "  ----  $*"; }

echo "RTK repo:    $RTK_REPO"
echo "Target dir:  $TARGET"
echo "Run id:      $RUN_ID"
echo "Bundle dir:  $BUNDLE"
echo "Hooks:       $([ "$HOOKS" = "1" ] && echo yes || echo no)"
echo
echo "--- bundle structure ---"

if [ ! -d "$BUNDLE" ]; then
  bad "bundle directory missing: $BUNDLE"
  bad "  diagnosis: model did not produce a bundle, OR Claude wrote it under a different run id"
  echo
  echo "RESULT  FAIL ($FAIL failures)"
  exit 1
fi
ok "bundle directory exists"

for f in run.json \
         cards/intent.json cards/plan.json cards/change.json \
         cards/decision.json cards/risk.json cards/test.json \
         cards/handoff.json \
         evidence/diff.patch evidence/test-output.txt evidence/git-status.txt \
         gates/gate-results.json
do
  if [ -e "$BUNDLE/$f" ]; then
    ok "$f"
  else
    bad "$f missing"
  fi
done

if [ -e "$BUNDLE/events.jsonl" ]; then
  ok "events.jsonl present (Level 3 capable)"
else
  note "events.jsonl absent — bundle will land at Level 2 in adapter-check"
fi

echo
echo "--- teamkit validate-run ---"
if python3 "$TEAMKIT" validate-run "$BUNDLE" 2>&1 | tee /tmp/_e2e_validate.out | tail -2; then
  if grep -q "Run bundle valid" /tmp/_e2e_validate.out; then
    ok "validate-run: PASS"
  else
    bad "validate-run: failed (see output above)"
  fi
else
  bad "validate-run: failed (see output above)"
fi

echo
echo "--- teamkit score-run ---"
python3 "$TEAMKIT" score-run "$BUNDLE" > /tmp/_e2e_score.out 2>&1
SCORE_RC=$?
SUGGESTED="$(grep '^Suggested status:' /tmp/_e2e_score.out | tail -1 | sed 's/^Suggested status: //')"
if [ "$SCORE_RC" -ne 0 ]; then
  bad "score-run exited $SCORE_RC"
fi
case "$SUGGESTED" in
  merge_ready|review_ready)
    ok "score-run: $SUGGESTED"
    ;;
  blocked_by_missing_cards|blocked_by_drift|completed_partially_explained|completed_unexplained)
    bad "score-run: $SUGGESTED (run is not review-ready)"
    note "  diagnosis: model produced an incomplete or drift-flagged bundle; inspect score-run output"
    ;;
  *)
    bad "score-run: unexpected status '$SUGGESTED'"
    ;;
esac

echo
echo "--- teamkit adapter-check ---"
python3 "$TEAMKIT" adapter-check "$BUNDLE" > /tmp/_e2e_adapter.out 2>&1
LVL_LINE="$(grep '^Compatibility:' /tmp/_e2e_adapter.out | head -1)"
EXPL_LINE="$(grep '^Explainability status:' /tmp/_e2e_adapter.out | head -1)"
if [ -n "$LVL_LINE" ]; then ok "$LVL_LINE"; else bad "adapter-check: no Compatibility line"; fi
if [ -n "$EXPL_LINE" ]; then
  case "$EXPL_LINE" in
    *"not blocked by gates"*) ok "$EXPL_LINE" ;;
    *"blocked by failing gates"*)
      bad "$EXPL_LINE"
      note "  diagnosis: structural compatibility is fine but a gate has status=fail"
      ;;
    *) note "$EXPL_LINE" ;;
  esac
fi

if [ "$HOOKS" = "1" ]; then
  echo
  echo "--- hook artifacts (--hooks) ---"
  RUNTIME_DIR="$TARGET/.claude/teamkit/runtime/$RUN_ID"
  STATE="$RUNTIME_DIR/hook-state.json"
  ATT_DIR="$RUNTIME_DIR/attestations"
  HOOK_GATE="$BUNDLE/gates/hook-enforcement.json"

  if [ -f "$STATE" ]; then
    ok "hook-state.json present: $STATE"
  else
    bad "hook-state.json missing: $STATE"
    note "  diagnosis: Claude Code hooks did not fire."
    note "  → check that .claude/settings.local.json was loaded by your Claude Code"
    note "  → verify SubagentStop / PostToolUse / Stop matcher names against your version"
    note "  → this is a hook configuration failure, NOT a TeamKit validator failure"
  fi

  if [ -d "$ATT_DIR" ]; then
    n="$(ls -1 "$ATT_DIR" 2>/dev/null | wc -l | tr -d ' ')"
    if [ "$n" -gt 0 ]; then
      ok "$n attestation file(s) under $ATT_DIR"
    else
      bad "attestations directory is empty: $ATT_DIR"
    fi
  else
    bad "attestations directory missing: $ATT_DIR"
  fi

  if [ -f "$HOOK_GATE" ]; then
    HOOK_STATUS="$(python3 -c "import json,sys;print(json.load(open('$HOOK_GATE')).get('status',''))" 2>/dev/null || echo "")"
    case "$HOOK_STATUS" in
      pass) ok "hook-enforcement.json status=pass" ;;
      fail) bad "hook-enforcement.json status=fail (a hook event was rejected by hook_enforcer)";;
      *)    bad "hook-enforcement.json present but status='$HOOK_STATUS'" ;;
    esac
  else
    bad "hook-enforcement.json missing: $HOOK_GATE"
  fi

  HOOK_IN_RESULTS="$(python3 -c "
import json
gr = json.load(open('$BUNDLE/gates/gate-results.json'))
ids = [r.get('id') for r in gr.get('results', []) if isinstance(r, dict)]
print('teamkit-hook-enforcement' in ids)
" 2>/dev/null || echo "False")"
  if [ "$HOOK_IN_RESULTS" = "True" ]; then
    ok "gate-results.json contains teamkit-hook-enforcement entry"
  else
    bad "gate-results.json does NOT contain a teamkit-hook-enforcement entry"
    note "  diagnosis: hook_enforcer never ran (or its upsert failed)"
  fi
fi

echo
if [ "$FAIL" -eq 0 ]; then
  echo "RESULT  PASS ($PASS checks)"
  exit 0
else
  echo "RESULT  FAIL ($FAIL failure(s) of $((PASS+FAIL)) checks)"
  exit 1
fi
