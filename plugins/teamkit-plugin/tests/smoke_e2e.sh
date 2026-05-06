#!/usr/bin/env bash
# Smoke E2E for the teamkit plugin.
#
# Exercises the init -> enable-hooks -> manual hook event -> uninstall
# chain end-to-end without invoking a real `claude` session. This is the
# offline equivalent of run 006 (docs/demo/real-claude-code-e2e.md).
#
# Validates that the plugin's slash commands would, when expanded, do
# the right thing — by running the same Bash invocations the slash
# command bodies tell Claude to run.
#
# Stdlib only. Should pass on any machine that can run RTK's existing
# test sweep.

set -euo pipefail

# Resolve paths.
PLUGIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RTK_REPO="$(cd "$PLUGIN_DIR/../.." && pwd)"
ENABLE_HOOKS="$PLUGIN_DIR/scripts/enable_hooks.py"
DISABLE_HOOKS="$PLUGIN_DIR/scripts/disable_hooks.py"
TEAMKIT="$RTK_REPO/src/teamkit.py"
HOOK_ENFORCER="$RTK_REPO/src/hook_enforcer.py"

if [ ! -f "$TEAMKIT" ] || [ ! -f "$HOOK_ENFORCER" ]; then
  echo "FAIL  RTK not found at $RTK_REPO" >&2
  exit 2
fi

# Set up scratch repo.
SCRATCH="${RTK_PLUGIN_SMOKE_DIR:-/tmp/rtk-plugin-smoke-$$}"
RUN_ID="plugin_smoke_001"
cleanup() {
  if [ "${KEEP_SCRATCH:-0}" != "1" ]; then
    rm -rf -- "$SCRATCH"
  fi
}
trap cleanup EXIT

rm -rf -- "$SCRATCH"
mkdir -p "$SCRATCH"
(cd "$SCRATCH" && git init -q && git config user.email t@x && git config user.name t \
  && echo '# scratch' > README.md && git add README.md && git commit -q -m init)

passed=0
failed=0
section() { printf '\n%s\n' "$1"; }
ok()   { printf '  PASS  %s\n' "$1"; passed=$((passed+1)); }
bad()  { printf '  FAIL  %s\n' "$1"; printf '         %s\n' "$2"; failed=$((failed+1)); }

# ---------------------------------------------------------------------
section "1. /teamkit:init equivalent"
# ---------------------------------------------------------------------
out=$(python3 "$TEAMKIT" init default --target-dir "$SCRATCH" 2>&1) \
  && ok "init exit 0" \
  || bad "init exit 0" "$out"
[ -f "$SCRATCH/.claude/agents/team-coordinator.md" ] \
  && ok "team-coordinator.md present" \
  || bad "team-coordinator.md present" ""
[ -f "$SCRATCH/.claude/teamkit/manifest.json" ] \
  && ok "manifest.json present" \
  || bad "manifest.json present" ""
[ -f "$SCRATCH/.claude/teamkit/team.config.json" ] \
  && ok "team.config.json present" \
  || bad "team.config.json present" ""

# ---------------------------------------------------------------------
section "2. /teamkit:validate equivalent"
# ---------------------------------------------------------------------
out=$(python3 "$TEAMKIT" validate --target-dir "$SCRATCH" 2>&1) \
  && ok "validate exit 0" \
  || bad "validate exit 0" "$out"

# ---------------------------------------------------------------------
section "3. /teamkit:config-validate equivalent"
# ---------------------------------------------------------------------
out=$(python3 "$TEAMKIT" config-validate --target-dir "$SCRATCH" 2>&1) \
  && ok "config-validate exit 0" \
  || bad "config-validate exit 0" "$out"

# ---------------------------------------------------------------------
section "4. /teamkit:enable-hooks equivalent"
# ---------------------------------------------------------------------
out=$(python3 "$ENABLE_HOOKS" --target-dir "$SCRATCH" --run-id "$RUN_ID" 2>&1) \
  && ok "enable_hooks exit 0" \
  || bad "enable_hooks exit 0" "$out"
[ -f "$SCRATCH/.claude/settings.local.json" ] \
  && ok "settings.local.json written" \
  || bad "settings.local.json written" ""
grep -q "$RTK_REPO/src/hook_enforcer.py" "$SCRATCH/.claude/settings.local.json" \
  && ok "absolute hook_enforcer.py path" \
  || bad "absolute hook_enforcer.py path" ""
grep -q "$RUN_ID" "$SCRATCH/.claude/settings.local.json" \
  && ok "run id baked in" \
  || bad "run id baked in" ""
chain_count=$(grep -o ' && ' "$SCRATCH/.claude/settings.local.json" | wc -l)
[ "$chain_count" -ge 3 ] \
  && ok "&& chains preserved (>=3, got $chain_count)" \
  || bad "&& chains preserved (>=3, got $chain_count)" ""
[ -f "$SCRATCH/.claude/teamkit/hooks.json" ] \
  && ok "hooks.json (registry) written" \
  || bad "hooks.json (registry) written" ""

# ---------------------------------------------------------------------
section "5. Drive the 7-event hook chain manually"
# ---------------------------------------------------------------------
# We're simulating what /teamkit:enable-hooks set up. We need a stub run
# bundle on disk so requiredCards / requiredFiles checks pass. Use the
# existing mock_harness_run.py (deterministic; no agents).
python3 "$RTK_REPO/demos/mock_harness_run.py" \
  --target-dir "$SCRATCH" --run-id "$RUN_ID" >/dev/null 2>&1 \
  && ok "mock_harness_run produced bundle" \
  || bad "mock_harness_run produced bundle" ""

# Drive the 7-event chain through hook_enforcer.py — same chain
# the SubagentStop / Stop hooks would fire end-to-end.
chain=(
  "coordinator.intent.opened   coordinator intent"
  "coordinator.plan.ready      coordinator plan"
  "implementer.change.applied  implementer change"
  "tester.test.verified        tester      test"
  "reviewer.risk.reviewed      reviewer    risk"
  "reviewer.decision.ready     reviewer    decision"
  "coordinator.handoff.ready   coordinator handoff"
)
chain_pass=1
for entry in "${chain[@]}"; do
  read -r ev role stage <<< "$entry"
  if ! python3 "$HOOK_ENFORCER" \
        --repo "$SCRATCH" --run-id "$RUN_ID" \
        --event "$ev" --role "$role" --stage "$stage" >/dev/null 2>&1; then
    bad "hook_enforcer recorded $ev" ""
    chain_pass=0
    break
  fi
done
[ "$chain_pass" = "1" ] && ok "all 7 events recorded by hook_enforcer"

state="$SCRATCH/.claude/teamkit/runtime/$RUN_ID/hook-state.json"
[ -f "$state" ] \
  && ok "hook-state.json written" \
  || bad "hook-state.json written" ""

events_recorded=$(python3 -c "
import json
d = json.load(open('$state'))
print(len(d.get('events', [])))
")
[ "$events_recorded" = "7" ] \
  && ok "hook-state.json has 7 events" \
  || bad "hook-state.json has 7 events" "got $events_recorded"

attest_count=$(ls "$SCRATCH/.claude/teamkit/runtime/$RUN_ID/attestations/" 2>/dev/null | wc -l)
[ "$attest_count" = "7" ] \
  && ok "7 attestations written" \
  || bad "7 attestations written" "got $attest_count"

# ---------------------------------------------------------------------
section "6. Bundle validators see the green hook gate"
# ---------------------------------------------------------------------
out=$(python3 "$TEAMKIT" validate-run "$SCRATCH/.agent-runs/$RUN_ID" 2>&1) \
  && ok "validate-run exit 0" \
  || bad "validate-run exit 0" "$out"

out=$(python3 "$TEAMKIT" score-run "$SCRATCH/.agent-runs/$RUN_ID" 2>&1)
echo "$out" | grep -qE 'Suggested status:.*(merge_ready|review_ready)' \
  && ok "score-run status >= review_ready" \
  || bad "score-run status >= review_ready" "$out"

out=$(python3 "$TEAMKIT" adapter-check "$SCRATCH/.agent-runs/$RUN_ID" 2>&1)
echo "$out" | grep -qE 'Compatibility:.*Level [2-4]' \
  && ok "adapter-check >= Level 2" \
  || bad "adapter-check >= Level 2" "$out"

gate_pass=$(python3 -c "
import json
d = json.load(open('$SCRATCH/.agent-runs/$RUN_ID/gates/gate-results.json'))
hits = [r for r in d.get('results', []) if r.get('id') == 'teamkit-hook-enforcement']
if hits and hits[0].get('status') == 'pass':
    print('1')
else:
    print('0')
")
[ "$gate_pass" = "1" ] \
  && ok "gate-results.json contains passing teamkit-hook-enforcement" \
  || bad "gate-results.json contains passing teamkit-hook-enforcement" ""

# ---------------------------------------------------------------------
section "7. /teamkit:disable-hooks equivalent"
# ---------------------------------------------------------------------
out=$(python3 "$DISABLE_HOOKS" --target-dir "$SCRATCH" 2>&1) \
  && ok "disable_hooks exit 0" \
  || bad "disable_hooks exit 0" "$out"
[ ! -f "$SCRATCH/.claude/settings.local.json" ] \
  && ok "settings.local.json removed" \
  || bad "settings.local.json removed" ""

# ---------------------------------------------------------------------
section "8. /teamkit:uninstall --apply --yes --backup equivalent"
# ---------------------------------------------------------------------
out=$(python3 "$TEAMKIT" uninstall --target-dir "$SCRATCH" --apply --yes --backup 2>&1) \
  && ok "uninstall --apply exit 0" \
  || bad "uninstall --apply exit 0" "$out"
[ ! -f "$SCRATCH/.claude/agents/team-coordinator.md" ] \
  && ok "team-coordinator.md removed" \
  || bad "team-coordinator.md removed" ""
[ ! -f "$SCRATCH/.claude/teamkit/manifest.json" ] \
  && ok "manifest.json removed" \
  || bad "manifest.json removed" ""

# ---------------------------------------------------------------------
echo
echo "=================================================="
printf "Results: %d passed, %d failed\n" "$passed" "$failed"
echo "=================================================="
[ "$failed" = "0" ] && exit 0 || exit 1
