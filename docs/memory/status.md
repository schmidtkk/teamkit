# RTK Project Memory

## Current Status
v0.2.0-alpha1: uninstall --apply IMPLEMENTED + MENTOR BLOCKERS FIXED.
65 tests passing, all test suites green.
Fixes committed, awaiting mentor re-review.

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
uninstall --apply: COMPLETE + BLOCKER FIXES (v0.2.0-alpha1)
Next: mentor re-review → tag v0.2.0-alpha1 → upgrade --apply

## Current Forbidden Scope
- upgrade --apply (not yet, after uninstall --apply is validated)
- 8-role template library expansion
- Automatic tech stack detection for spawn-prompt
- Adapters, hooks, MCP, Web UI, worktrees
- GitHub Issues, PR management, workflow executor
- Agent Teams runtime management
- Any reads or writes to ~/.claude/teams
- CI integration

## Next Recommended Task
Send blocker-fix report to mentor. If approved:
- Tag v0.2.0-alpha1
- Implement safe upgrade --apply
- Then packaging

## Decisions Made This Session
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
