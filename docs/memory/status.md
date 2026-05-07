# RTK Project Memory

## Current Status
GitHub issues #1 and #2 closed in v0.2.0-alpha2 — `team-*` agents now
load in Claude Code, and `/teamkit:cleanup` is the one-shot teardown.

### Issue #1 — `team-*` subagents not loaded by Claude Code (frontmatter mismatch)

Root cause confirmed: the RTK 8-field "narrow" schema embedded four
fields Claude Code's project-local subagent loader rejects/ignores
(`disallowedTools`, `permissionMode`, `role`, `templateVersion`), AND
emitted `tools:` as a YAML list rather than the canonical
comma-separated string Claude Code expects. The result: agents validated
clean via `/teamkit:validate` but never appeared under `subagent_type`
when Claude Code started.

Fix shipped:
- `src/schema/agent-frontmatter.json` rewritten to a 4-field schema
  (`name`, `description`, `tools`, `model`); `additionalProperties:false`
  now rejects the four moved fields. `tools` is `oneOf [CSV string,
  array]` so back-compat with hand-edited list form is preserved.
- `src/validate.py` parser extended: CSV-form `tools: Read, Bash`
  normalises to a list (single-token CSV → 1-item list) so toolName enum
  validation runs against either input form.
- All four `templates/default/agents/team-*.md` rewritten to the 4-field
  shape with CSV `tools:`. Bodies (process contract, role responsibilities)
  unchanged.
- RTK protocol metadata moved to `.claude/teamkit/team.config.json`:
  - `disallowedTools` → `members[*].disallowedTools` (NEW field, schema
    + validator updated, default config populated to match what each
    agent file used to declare)
  - `permissionMode`, `role`, `model` already lived there
  - `templateVersion` dropped entirely (manifest sha256 is precise)
- `tests/test_schema.py` rewritten for 4-field shape (90 tests, was
  186 across the now-removed assertions). New regression guards:
  every shipped template passes validation AND has only the 4 keys
  AND emits canonical CSV form. Explicit rejection tests for each
  moved field.
- `docs/schema-reference.md` rewritten to explain the migration, the
  Claude Code load constraint, and where moved fields live now.

Breaking schema change: repos installed with old templates need to
re-run `/teamkit:init default --force` (or run `/teamkit:cleanup
--apply --yes --backup` first) before `/teamkit:validate` will pass.

### Issue #2 — `/teamkit:cleanup` bundled command

Three-step teardown (`disable-hooks` → `uninstall` → manual
`rm -rf .agent-runs/`) collapsed into a single dry-run-by-default
command:

- `plugins/teamkit-plugin/scripts/cleanup.py` — stdlib helper. Plans
  three categories (hooks, templates, runs), with one union backup at
  `.claude/.rtk-cleanup-backup.<ts>/` containing `hooks/`, `templates/`,
  `runs/` subdirs preserving original layout.
  - `--apply` and `--yes` mirror the existing fine-grained commands
  - `--backup` is union; the inner `disable_hooks.py` still writes its
    own `.rtk-disable-backup.<ts>/` (harmless duplicate, both inside
    `.claude/`).
  - `--remove-runs` is opt-in. Bundles match when `run.json#teamId`
    equals installed `team.config.json#team.name`. Without an installed
    team config, only TeamKit-shaped bundles (with `cards/` + `gates/`)
    are matched.
- `plugins/teamkit-plugin/commands/cleanup.md` slash command.
- 26 new tests in `plugins/teamkit-plugin/tests/test_plugin.py`:
  empty-dir behaviour, dry-run preview lists every category, full apply
  with backup + remove-runs verifies all four artifact categories gone
  + backup contains all three subdirs, opt-in semantics for runs,
  idempotency.

### Full test sweep

1,007 tests across 17 suites + 1 smoke shell harness, ALL GREEN:
test_schema 90, test_process 42, test_manifest_schema 62,
test_teamkit_cli 166, test_teamkit_maintenance 43, test_teamkit_g 60,
test_teamkit_validate_full 47, test_teamkit_uninstall_apply 65,
test_run_bundle_schema 24, test_validate_run_bundle 24,
test_explainability_score 15, test_team_config 44, test_hook_enforcer 31,
test_claude_hook_demo 23, test_real_claude_e2e_scripts 85,
test_demo_harness 35, test_plugin 125, smoke_e2e 26.

## Previous Status — teamkit Claude Code plugin (Phase A) COMPLETE

`plugins/teamkit-plugin/` ships:
- `.claude-plugin/plugin.json` — name=teamkit, version=0.1.0,
  stdlib-only, no pip deps.
- 13 slash commands wrapping every RTK CLI subcommand:
  init, validate, spawn-prompt, diff, upgrade-preview, uninstall,
  validate-run, score-run, adapter-check, config-validate, e2e-auto,
  enable-hooks, disable-hooks. Direct RTK invocations use
  `${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py`.
- `scripts/enable_hooks.py` — stdlib path-rewriter mirroring
  demos/claude_code_e2e_runner.sh:240-249. Refuses overwrite without
  --force, takes timestamped .bak. Preserves the &&-chained hook
  commands from commit 504450c (text-replace, never JSON re-render).
  Has `--self-test` that asserts 8 && chains survive the rewrite.
- `scripts/disable_hooks.py` — symmetric removal with tamper-detection
  (refuses if hooks.json byte-changed; --force overrides). Backs up to
  `.claude/.rtk-disable-backup.<ts>/`.
- 2 skills: `using-teamkit` (workflow guidance, trigger phrases for
  team setup / validation) and `rtk-card-protocol` (loaded when
  `.agent-runs/*/cards/*.json` files are touched).
- One plugin-shipped hook: SessionStart that prints a one-line
  "TeamKit available" banner ONLY if cwd lacks
  `.claude/teamkit/manifest.json` (silent for already-set-up repos).
- `tests/test_plugin.py` — 99 stdlib tests covering manifest shape,
  command frontmatter, skill metadata, hooks.json shape,
  enable_hooks self-test, full enable+disable round trip, banner
  behavior. Wired into README's test sweep.
- `tests/smoke_e2e.sh` — 26 checks driving the offline equivalent of
  hook_claude_e2e_006 through the plugin's helper scripts:
  init → validate → config-validate → enable-hooks (8 && chains
  preserved) → 7-event hook chain via hook_enforcer → validate-run +
  score-run + adapter-check seeing the green gate → disable-hooks →
  uninstall --apply --yes --backup. ALL 26 GREEN.
- `.claude-plugin/marketplace.json` at the RTK repo ROOT — uses the
  `git-subdir` source type (verified via official Anthropic docs +
  the Expo plugin example at anthropics/claude-plugins-official
  commit ce0166d) to point at `plugins/teamkit-plugin/` inside this
  repo. No submodule needed.

README "Distribution as a plugin" section rewritten from speculative
("being considered") to concrete (plugin lives at
plugins/teamkit-plugin/, install via local --plugin-dir or
marketplace once `<owner>/teamkit` is published).

Full sweep: 509 tests across 8 suites all green
(existing 384: hook_enforcer 31, claude_hook_demo 23,
real_claude_e2e_scripts 85, demo_harness 35, team_config 44,
teamkit_cli 166 + new plugin 99 + new smoke 26).

Phase B of the plan (the standalone `plugin-maker` plugin in
~/workspace/plugin-maker) is not started yet — sequenced after
Phase A is dogfooded per the approved plan.

## Previous status — hook E2E green run 006

Hook E2E FULLY GREEN — `hook_claude_e2e_006` PASS, 15/15 checks.

Run 006 (cc launcher, $1.50 budget, 900s timeout) is the first full-green
hook E2E — all 7 hook events recorded in correct order, all attestations,
hook-enforcement.json status=pass, validate-run rc=0, score-run merge_ready,
adapter-check Level 3 Event compatible. See
`docs/demo/real-claude-code-e2e.md` "2026-05-06 — Run 006" for the record.

The path to green required two settings.example.json fixes after the
prior session's prompt + matcher fixes (commits 48ef349, 1241eed):

1. **Coordinator events relocated** (run 005 diagnosis). The
   `team-coordinator` SubagentStop matcher block never fired in
   `claude --print` mode because the coordinator IS the main agent
   (only sub-agents spawned via `Agent('team-…')` fire SubagentStop).
   Moved coordinator.intent.opened + coordinator.plan.ready into the
   `team-implementer` SubagentStop block, and coordinator.handoff.ready
   into the `Stop` block (before validators). Kept the team-coordinator
   block for forward-compat with harnesses that spawn coordinator as a
   subagent — hook_enforcer is idempotent so duplicate records are no-ops.

2. **Multi-event hooks chained with `&&`** (run 005 → 006 fix). Claude
   Code runs all `command` entries in a single hook block **in parallel**
   (empirically: out-of-order `hook_response` events). Two
   `hook_enforcer.py` calls that both read-modify-write
   `hook-state.json` race; the second-listed event can fail its
   prerequisite check before the first-listed has written.
   Collapsed each multi-event block (team-implementer, team-reviewer,
   team-coordinator forward-compat, Stop) into a single shell command
   using `&&` so the chain runs sequentially in one process.

Files changed this session:
- `templates/default/adapters/claude-code/settings.example.json` — full
  rewrite per fixes 1 + 2; new `_architecture` note documents the
  main-agent-as-coordinator pattern + parallel-execution gotcha.
- `docs/protocol/claude-code-hooks-protocol.md` — replaced the
  "Coordinator's 1st stop" lifecycle table with the actual
  team-implementer-records-coordinator-events table; added
  "Why multi-event hooks are chained with &&" section.
- `docs/demo/real-claude-code-e2e.md` — added 2026-05-06 Run 006 record
  with full PASS output and 2-step fix narrative.
- `hook_enforcer.py`: UNCHANGED. Both the idempotent re-record path
  and the gate dual-write were already correct. The bug was entirely
  in the example settings file.

All 4 hook-related test suites still green: test_hook_enforcer (31),
test_claude_hook_demo (23), test_real_claude_e2e_scripts (85),
test_demo_harness (35) = 174 tests, 0 failures.

## Previous status (still applies)

Dogfood run (`hook_claude_e2e_001`) showed SubagentStop hooks not firing.
Root cause: two mismatches:
1. E2E prompt said "produce a bundle yourself" — model ran single-agent,
   never spawned subagents → SubagentStop never fired.
2. settings.example.json had PostToolUse with `matcher: "team-coordinator"` —
   PostToolUse matchers filter by TOOL name, not agent name, so the hook
   was inert from the start. The `Stop` hook DID fire (3 validators ran).

Three-file fix committed (48ef349):
- demos/prompts/claude-code-e2e-system.md: rewrites prompt to say "you
  ARE the team-coordinator, spawn team-implementer/tester/reviewer using
  Agent('team-xxx')". Adds explicit subagent table with exact agent names.
- src/teamkit.py _print_spawn_prompt: adds Agent() routing section with
  the exact spawn syntax (Agent('team-implementer'), etc.).
- templates/default/adapters/claude-code/settings.example.json: removes broken
  PostToolUse section; moves handoff into coordinator SubagentStop;
  adds _architecture note explaining one-SubagentStop-per-Agent-call
  lifecycle; updated _matcher_warning documenting agent name = matcher.
- docs/protocol/claude-code-hooks-protocol.md: adds "SubagentStop
  lifecycle" section with the per-call mapping table and why PostToolUse
  was wrong for handoff.

All 196 tests pass (84+27+85). hooks.json fixture unchanged — the
"Required files are checked" test depends on requiredFiles staying in
the valid fixture. hook_enforcer.py unchanged.

Outside-Claude E2E runner LANDED on top of issues #1/#2 closure.
- demos/claude_code_e2e_runner.sh: bash runner with manual/auto modes,
  --hooks, --prepare-only, --claude-prefix/--claude-cmd/--claude-suffix
  /--no-bashrc launcher overrides. Default rendered launcher (per
  user request) is exactly:
    source ~/.bashrc >/dev/null 2>&1 || true; minimax && ccsp
  (does NOT append `&& claude` after ccsp.) Tests assert this.
- demos/validate_claude_code_e2e.sh: read-only post-run validator with
  --hooks mode that distinguishes "model failure" / "hook config
  failure" / "TeamKit validator failure" in its diagnostics.
- demos/prompts/claude-code-e2e-system.md: prompt template with
  {{RUN_ID}}/{{RTK_REPO}}/{{HOOKS_NOTE}} substituted into target
  CLAUDE.md by the runner.
- docs/demo/real-claude-code-e2e.md: full user-facing doc.
- tests/test_real_claude_e2e_scripts.py: 56 tests; never invokes a
  real `claude` (uses --prepare-only + mock_harness bundles).
- README.md updated with pointer + Key Files entries.

All 16 test suites green: 817 tests, 0 failures.

Coordinator loop: GitHub issues #1 and #2 closed.
- Issue #1 (end-to-end demo) closed — added "Negative examples — what
  blocks look like" section to docs/demo/end-to-end-harness-demo.md;
  rest of the slice was already in place.
- Issue #2 (explicit team configuration) implemented — schema,
  default template, validator, `teamkit config-validate` CLI, init
  installs team.config.json, README docs, 44 new tests.

`gh issue list --state open` returns []. STOP condition reached.

Latest session — Issue #2 (team configuration as explicit contract):
- src/schema/team-config.schema.json — V0 schema (top-level
  version/team/members/cards/evidence/gates + optional heartbeat/hooks).
- templates/default/team.config.json — default 4-role team config;
  coordinator owns intent+plan+handoff (matches TEAM_PROCESS Stage 2).
- src/validate_team_config.py — stdlib validator, validates shape,
  enums, agent-template existence cross-check (when repo_root given),
  card ownership cross-check (every required card needs at least one
  enabled owner), gate strictness, heartbeat coordinatorRole,
  hooks.registry path safety.
- src/teamkit.py:
  - cmd_config_validate thin wrapper + config-validate subparser.
  - _init_plan now installs templates/default/team.config.json into
    .claude/teamkit/team.config.json with kind="config" (manifest
    schema already allowed this).
- tests/test_team_config.py — 44 tests across 9 sections, including
  end-to-end teamkit init → config-validate → break → fail.
- tests/test_teamkit_cli.py — managedFiles count updated 5 → 6 +
  explicit "manifest tracks team.config.json" check.
- tests/test_teamkit_maintenance.py — uninstall message updated 5 → 6.
- README.md — "Explicit team configuration" section added, Usage and
  Key Files lists extended.
- Agent frontmatter schema (src/schema/agent-frontmatter.json) UNCHANGED.
- ~/.claude/teams not touched.
- No new dependencies.

All 15 test suites green: 44+166+42+24+15+24+84+62+43+60+47+35+27+23
+ test_teamkit_uninstall_apply.py (passes per suite); 696 explicit
counted tests + uninstall-apply suite, 0 failures.

Previous session — Claude Code hook enforcement (the first real harness
adapter):

Latest session — Claude Code hook enforcement (the first real harness
adapter):
- docs/protocol/claude-code-hooks-protocol.md: protocol doc explaining
  why prompt/skill alone is insufficient, why Claude Code project hooks
  are the first real enforcement target, why agent frontmatter schema
  must NOT change in V0, the architecture diagram, and the dual-write
  gate strategy.
- src/schema/hook-registry.schema.json: schema for the registry
  installed at .claude/teamkit/hooks.json.
- src/hook_enforcer.py: stdlib-only enforcer.
  Reads .claude/teamkit/hooks.json, checks prereqs / requiredCards /
  requiredFiles / handlers, writes attestation + hook-state.json under
  .claude/teamkit/runtime/<runId>/, AND dual-writes the gate:
    - .agent-runs/<runId>/gates/hook-enforcement.json (standalone)
    - upserts a `teamkit-hook-enforcement` entry in
      .agent-runs/<runId>/gates/gate-results.json so existing
      validate-run / score-run see it without any new code paths.
- templates/default/adapters/claude-code/settings.example.json + README.md:
  example only; RTK does not auto-install it.
- demos/mock_claude_hook_run.py: simulates 7 hook events end-to-end.
  Supports --skip-event, --remove-file, --out-of-order failure modes
  for demonstrating "hooks catch hallucinated completion".
- tests/hook_fixtures/claude_hooks_valid/hooks.json (7-event chain) +
  claude_hooks_invalid_missing_requires/hooks.json (malformed list).
- tests/test_hook_enforcer.py: 27 tests across 9 sections.
- tests/test_claude_hook_demo.py: 23 tests across 6 sections including
  one explicit "manifest-does-not-track-.agent-runs/" guard.
- src/teamkit.py: cmd_hook_event thin wrapper + subparser + dispatch.
- README.md: "Claude Code hook enforcement demo" section added; new
  Key Files entries pointing at every artifact above.

Last session — `adapter-check` + end-to-end demo:
- src/adapter_check.py: new module — check_adapter_compatibility() and
  read-only CLI. Implements Levels 0–4 from harness-interop §4 with V0
  heuristic rules; failing gates do NOT downgrade the structural level
  (reported separately as "explainability blocked").
- src/teamkit.py: cmd_adapter_check thin wrapper + subparser + dispatch.
- tests/run_bundle_fixtures/panel_compatible_run/: Level-4 fixture
  (run.json carries panelLinks).
- tests/test_teamkit_cli.py: +22 adapter-check tests.
  test_teamkit_cli.py is now 162 passing (was 140).
- demos/mock_harness_run.py: deterministic mock harness — writes a
  full RTK-compatible bundle (run.json + 7 cards + evidence + gates +
  events.jsonl) into <target>/.agent-runs/<runId>. No agent execution.
- docs/demo/end-to-end-harness-demo.md: 5-minute copy-paste walkthrough
  showing init → spawn-prompt → mock harness → validate-run → score-run
  → adapter-check.
- tests/test_demo_harness.py: end-to-end test of the demo flow.
- README.md: Usage section + Explainable Run Bundles section updated
  with adapter-check; Key Files lists src/adapter_check.py; pointer to
  the demo doc.
- docs/protocol/harness-interop-protocol.md: §4 now lists the V0
  heuristic rules adapter-check applies; §8 marks adapter-check
  implemented; §11 records both Option B and adapter-check as done.

Existing scripts (validate_run_bundle.py, explainability_score.py,
validate.py, validate_process.py) unchanged. RTK manifest still does
not own .agent-runs/.

Previous status (v0.2.0-alpha1: uninstall --apply IMPLEMENTED + MENTOR
BLOCKERS FIXED) remains intact — no existing functionality was changed.

This session's changes (V0 run bundle protocol):
- docs/protocol/card-protocol.md: card protocol (types, fields, content shapes)
- docs/protocol/run-bundle-protocol.md: run bundle layout + validation rules
- docs/protocol/gate-protocol.md: gate result protocol
- src/schema/run-bundle.schema.json: run.json schema
- src/schema/card.schema.json: card schema
- src/schema/evidence-ref.schema.json: evidenceRef schema
- src/schema/gate-result.schema.json: gate-results.json schema
- src/validate_run_bundle.py: stdlib validator (cards + gates + cross-card)
- src/explainability_score.py: stdlib score with status suggestion
- tests/run_bundle_fixtures/valid_good_run/: full 7-card bundle + evidence + gates
- tests/run_bundle_fixtures/missing_intent_card/: fails missing intent
- tests/run_bundle_fixtures/missing_test_card/: fails missing test
- tests/run_bundle_fixtures/forbidden_file_drift/: fails via gate fail (drift)
- tests/run_bundle_fixtures/change_outside_plan/: fails cross-card scope
- tests/run_bundle_fixtures/invalid_card_schema/: fails card enum check
- tests/test_run_bundle_schema.py: 24 tests, schema sync
- tests/test_validate_run_bundle.py: 24 tests, fixture + synthetic checks
- tests/test_explainability_score.py: 15 tests, score per fixture + synthetic
- templates/default/process/TEAM_PROCESS.md: card protocol section added
- src/teamkit.py: spawn-prompt now mentions run bundle expectations
- README.md: "Explainable run bundles" section + new file pointers
- docs/memory/status.md: this update

Mentor review round 1: REQUEST CHANGES — 3 blockers found:
  1. Path traversal in _uninstall_apply (fixed: _safe_target_path helper)
  2. Backup overwrite (fixed: timestamped names + overwrite refusal)
  3. Partial deletion (fixed: preserve manifest, exit 1 on failure)

Mentor review round 1: REQUEST CHANGES — 3 blockers found:
  1. Path traversal in _uninstall_apply (fixed: _safe_target_path helper)
  2. Backup overwrite (fixed: timestamped names + overwrite refusal)
  3. Partial deletion (fixed: preserve manifest, exit 1 on failure)

v0.1.1 validation trial PASSED. Mentor approved uninstall --apply plan.
v0.1.1 tagged (ae43e76), pushed to review-origin.

v0.2.0-alpha1 changes:
- src/teamkit.py: _safe_target_path() shared helper for path validation
- src/teamkit.py: validate refactored to use _safe_target_path()
- src/teamkit.py: _uninstall_apply() with path safety, backup overwrite protection, partial failure handling
- src/teamkit.py: cmd_uninstall() dry-run reports unsafe paths
- tests/test_teamkit_uninstall_apply.py: 65 tests (was 48), all passing
- CHANGELOG.md: v0.2.0-alpha1 updated with blocker fixes
- docs/memory/status.md: updated

## Completed So Far
- Research phase complete (docs/research/10-final-report.md)
- Issue #1: schema + validator + tests + fixtures exist
- CLAUDE.md: development protocol created
- docs/product/problem-statement.md: created
- docs/product/user-flow.md: created
- docs/product/plan-v2.md: created
- docs/memory/status.md: created
- README.md: created
- docs/schema-reference.md: permissionMode fixed, validator scope
  and validation target statements added, excluded fields listed
- docs/research/11-implementation-issues.md: updated to 8-field
  narrow RTK schema, excluded fields documented
- tests/test_schema.py: all permissionMode values now covered
- templates/default/agents/team-coordinator.md: created, validates OK
- templates/default/agents/team-implementer.md: created, validates OK
- templates/default/agents/team-reviewer.md: created, validates OK
- templates/default/agents/team-tester.md: created, validates OK
- templates/default/process/TEAM_PROCESS.md: team process contract (7 stages)
- src/schema/process-evidence.schema.json: evidence artifact schema
- src/validate_process.py: dependency-free evidence checker
- tests/process_fixtures/: 5 valid + 6 invalid fixtures
- tests/test_process.py: 42 passed, 0 failed
- docs/product/plan-v2.md: Stage C.5 added
- docs/product/user-flow.md: evidence-aware flow section added
- README.md: process contract section added
- C.6: templates/default/agents/ and templates/default/process/ layout
- C.6: all TEAM_PROCESS.md path references updated
- C.6: validate command updated to --agents-dir templates/default/agents
- C.6: docs/product/user-flow.md template layout section added
- C.6: docs/product/plan-v2.md Stage C.6 added
- D: src/schema/manifest.schema.json created (JSON Schema draft 2020-12)
- D: docs/manifest-reference.md created
- D: tests/test_manifest_schema.py: 62 passed, 0 failed
- D: tests/manifest_fixtures/: valid + 2 invalid fixtures
- python3 tests/test_schema.py: 84 passed, 0 failed
- python3 src/validate.py --agents-dir templates/default/agents --all-files: all OK
- python3 tests/test_process.py: 42 passed, 0 failed
- python3 tests/test_manifest_schema.py: 62 passed, 0 failed
- E: src/teamkit.py: stdlib-only CLI (init default, validate, spawn-prompt)
- E: tests/test_teamkit_cli.py: 78 passed, 0 failed
- E: roadmap.md: project roadmap overview created
- E: README.md updated with Usage section and test commands
- E: docs/product/plan-v2.md Stage E expanded with actual deliverables
- python3 tests/test_teamkit_cli.py: 78 passed, 0 failed
- F: diff: detects MODIFIED (local edits) and UPGRADABLE (template drift) per managed file
- F: upgrade --dry-run: lists files to upgrade; warns on local modifications
- F: uninstall --dry-run: lists files and dirs to remove; warns on local modifications
- F: all maintenance commands exit 0; --apply not implemented (Stage F = dry-run only)
- F: tests/test_teamkit_maintenance.py: 43 passed, 0 failed
- F: docs/product/plan-v2.md Stage F expanded
- F: README.md updated with diff/upgrade/uninstall usage
- F: roadmap.md Stage F marked Done
- python3 tests/test_teamkit_maintenance.py: 43 passed, 0 failed
- G: init --dry-run: previews install plan without writing; lists conflicts and exits 1
- G: init conflict detection: ALL target files checked before any are copied
- G: bin/teamkit: thin sh wrapper that calls python3 src/teamkit.py from repo root
- G: docs/product/example-walkthrough.md: full plain-repo → RTK-installed-repo walkthrough
- G: docs/product/release-checklist.md: release readiness checklist with known limitations
- G: tests/test_teamkit_g.py: new tests for dry-run, conflict detection, bin wrapper
- H: cmd_validate rewritten with full 8-check installation health check
- H: validate now checks: agents dir, agent frontmatter, manifest existence,
     manifest JSON validity, manifest required fields, managedFiles non-empty,
     every managed file present on disk, sha256 drift, process contract presence
- H: path traversal safety: absolute paths and '..' in manifest paths rejected
- H: tests/test_teamkit_cli.py: updated + validate failure case sections
- H: tests/test_teamkit_validate_full.py: 47 tests (was 45; test 7 changed from pass→fail for untracked process contract)
- H-patch: validate Check 9 added: process contract must be listed in manifest.managedFiles with kind=process-contract
- H-patch: manifest is source of truth — unlisted process contract now fails with actionable ERROR
- H: cmd_upgrade --apply wording removed; now says "dry-run only" clearly
- H: README.md: --force semantics clarified; status updated to H; test list updated
- H: CHANGELOG.md: created for v0.1.0-rc1
- H: docs/product/dogfood-plan.md: created with trial protocol, metrics, success criteria
- H: roadmap.md: Stage G and H entries added; post-v0.1.0 next-steps section added
- v0.1.0-rc1: tagged and pushed to review-origin (commit a2290c8)
- Dogfood Phase 1: 3 repos tested (RTK, submit-train-mcp, deepwiki-open), all pass
- Dogfood report sent to mentor; mentor verdict: mechanical pass only, not full dogfood success
- rc2: spawn-prompt: removed docs/memory/status.md, added repo-context placeholder block,
  strengthened Agent Teams handoff constraints ("Do not read/write ~/.claude/teams")
- rc2: 7 new spawn-prompt tests in test_teamkit_cli.py (115 total, was 108)
- rc2: CHANGELOG.md updated with v0.1.0-rc2 section
- Phase 3: live Agent Teams trial — all 7 stages PASSED (5df1832)
- v0.1.0 final: CHANGELOG.md v0.1.0 section added, docs/memory/status.md updated
- v0.1.0 tagged d8884e6, pushed to review-origin
- External trial: deepwiki-open TypeScript/Next.js — all 7 stages PASSED (7c1399d)
- v0.1.1: spawn-prompt git/diff/toolchain readiness guidance added (+4 tests, 119 total)
- v0.1.1: dogfood-summary.md and live-trial-checklist.md created

## Current Allowed Scope
- V0 card-based run bundle protocol: schemas, fixtures, validator,
  explainability score, docs (this session)
- uninstall --apply: COMPLETE + BLOCKER FIXES (v0.2.0-alpha1)
Next: review on schmidtkk/repo-team-kit-review-20260505 →
mentor approval → resume v0.2.0-alpha1 mentor re-review track →
upgrade --apply.

## Current Forbidden Scope
- Run bundle runtime engine (we only validate, never run agents)
- Web UI / Agent Panel (out of scope for this repo)
- MCP server, hooks, worktrees
- Embedding-based drift detection
- Partial git apply / merge automation
- YAML cards (V0 is JSON-only)
- upgrade --apply (not yet, after uninstall --apply is validated)
- 8-role template library expansion
- Automatic tech stack detection for spawn-prompt
- Adapters, hooks, MCP, Web UI, worktrees
- GitHub Issues, PR management, workflow executor
- Agent Teams runtime management
- Any reads or writes to ~/.claude/teams
- CI integration

## Next Recommended Task
- Hook E2E is GREEN (run 006). Suggested next actions:
  - Commit the settings.example.json fix + protocol-doc update +
    docs/demo/real-claude-code-e2e.md run-006 record + this status update.
  - Dogfood with a real multi-stage task (not just one-line append) to
    verify prerequisite chain enforcement on more complex work.
  - Optionally: teamkit config-show and teamkit config-doctor (no GH
    issue yet).
- Independently, resume v0.2.0-alpha1 mentor re-review track for
  upgrade --apply.

## Decisions Made This Session
- PostToolUse "matcher" filters by TOOL NAME (Write, Bash, etc.), NOT agent name.
  Using `matcher: "team-coordinator"` in a PostToolUse hook is wrong — the
  matcher compares against the tool being used, not the agent type. This was the
  hidden bug in settings.example.json's PostToolUse section.
- SubagentStop matcher filters by the agent's NAME field from .claude/agents/<name>.md.
  This IS the correct way to route hooks per RTK role. The names must match exactly
  (team-coordinator, team-implementer, team-tester, team-reviewer).
- Claude Code Agent Teams fires SubagentStop ONCE per Agent() tool call (one fire per
  subagent lifecycle, not per role transition). RTK's 7-event chain maps across
  multiple SubagentStop firings: coordinator records intent+plan+handoff (3 events
  across 2 SubagentStop fires), implementer/tester/reviewer each record 1 event.
  Each subagent must write its card+files BEFORE returning for requiredFiles checks
  to pass when SubagentStop fires.
- V0 cards are JSON files (not YAML) — RTK is stdlib-only and PyYAML must
  not be added. YAML is reserved for a future version; documented in
  card-protocol.md.
- Validator considers a gate result with `status=fail` as a validation
  error. This lets the "forbidden file drift" fixture fail via gate
  signal, not by hardcoding path patterns in the validator.
- Cross-card check: change.content.files paths must be a subset of
  plan.content.expectedFiles when both are declared. This is the
  "change_outside_plan" failure mode.
- Explainability score classifies failing gates by id: a failing
  scope-drift / forbidden-files / merge-ready / intent-drift gate
  surfaces `blocked_by_drift`; a failing test-only gate surfaces
  `completed_partially_explained`.
- A passing gate with id `merge-ready` upgrades the suggested status
  from `review_ready` to `merge_ready`.
- Schemas use $ref strings (`rtk:evidence-ref/v1`) but the validator does
  not run a JSON-Schema engine — it enforces the rules directly to keep
  the implementation stdlib-only and inspectable.
- Cards live under .agent-runs/<runId>/, not .claude/, so RTK's existing
  manifest is unaffected.
- Existing v0.2.0-alpha1 functionality (uninstall --apply etc.) was not
  modified.
- _safe_target_path() is the shared path validation helper (rejects absolute, '..',
  and path-traversal). Used in validate, uninstall --apply, and uninstall --dry-run.
- Backup naming changed from .rtk-backup to .rtk-backup.YYYYMMDDTHHMMSS to prevent
  silent overwrite of existing backups
- Partial deletion: if any managed file cannot be removed, manifest is preserved and
  exit code is 1 (allows recovery/retry)
- Unreadable files (PermissionError on sha256 read) are caught at scan phase and
  refused before any deletion occurs
- dry-run now exits 1 and reports unsafe paths (no files modified)
- 5 new tests covering all 3 mentor-identified blockers
- uninstall --apply uses 3-tier safety: local-edit refusal, confirmation prompt, --backup mode
- Confirmation uses stdin input() — empty/EOF/'n' = abort with exit 0
- No isatty() check — allows piped stdin for testing; non-interactive callers must use --yes
- --backup creates .rtk-backup copies of locally-modified files only (not pristine files)
- Empty dir cleanup: only RTK-owned dirs (.claude/agents/, .claude/teamkit/, .claude/ if RTK-only)
- .claude/ preserved if any non-RTK content exists (files or non-RTK subdirs)
- Never touches ~/.claude/teams (verified by test)
- 48 tests covering all safety rules and edge cases
- 4 roles only for the default team (no 8-role expansion yet)
- Process contract is template-level only, not a workflow engine
- Evidence checker is dependency-free, no new dependencies
- ~/.claude/teams is permanently off-limits for RTK
- templates/default/agents/ for agent files; templates/default/process/ for process docs
- This separation prevents validate.py from attempting frontmatter parsing on process docs
- Manifest tracks only installed files, not evidence artifacts or runtime state
- sha256 required and pattern-validated in manifest schema
- managedFiles must not be empty in a valid manifest
- dry-run exits 0 on clean target, exits 1 when conflicts exist
- conflict detection checks ALL target files (not just manifest) before any write
- bin/teamkit uses SCRIPT_DIR to find repo root portably (sh, no bash required)
- example-walkthrough covers all 8 commands in sequence
- release-checklist documents all known limitations explicitly
- validate is a full installation health check (not just frontmatter); exit 0 = all green
- --apply message replaced: no false promise that apply mode exists
- --force overwrites any conflicting file; does not require prior RTK manifest
- managedFiles is fully type-validated (list, entries are dicts, path/sha256 are strings)
- validate rejects absolute paths, '..' components, and paths that escape target directory
- _template_source rejects absolute paths, '..', and paths that escape _REPO_ROOT
- Hardening regression tests added (malformed managedFiles, path traversal)

## Test Status
  python3 tests/test_schema.py — 84 passed, 0 failed
  python3 src/validate.py --agents-dir templates/default/agents --all-files — 4 OK
  python3 tests/test_process.py — 42 passed, 0 failed
  python3 tests/test_manifest_schema.py — 62 passed, 0 failed
  python3 tests/test_teamkit_cli.py — 108 passed, 0 failed
  python3 tests/test_teamkit_maintenance.py — 43 passed, 0 failed
  python3 tests/test_teamkit_g.py — 60 passed, 0 failed
  Total: 395 passed, 0 failed (Stage H + hardening patch)
