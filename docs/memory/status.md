# RTK Project Memory

## Current Status
Stages A through E complete.
Protocol docs, memory docs, Issue #1 cleanup, 4-role default
templates, process contract, evidence checker, template package
layout cleanup, manifest v0 schema, and minimal CLI are done.
First complete user loop (init → validate → spawn-prompt) is working.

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

## Current Allowed Scope
The next stage is Stage F:
- Implement `teamkit diff --dry-run`: compare installed files against templates
- Implement `teamkit upgrade --dry-run`: preview what would be upgraded
- Implement `teamkit uninstall --dry-run`: preview what would be removed
- Maintenance commands are safe to implement now that the init loop is validated

## Current Forbidden Scope
- Diff / upgrade / uninstall with --apply (write-mode) until dry-run is validated
- 8-role template library expansion
- Adapters, hooks, MCP, Web UI, worktrees
- GitHub Issues, PR management, workflow executor
- Agent Teams runtime management
- Any reads or writes to ~/.claude/teams

## Next Recommended Task
Stage F — maintenance dry-run commands:
- `teamkit diff`: compare .claude/agents/* and .claude/teamkit/process/* against templates
- `teamkit upgrade --dry-run`: show which files would be upgraded
- `teamkit uninstall --dry-run`: show which files would be removed
- Add tests for each dry-run command
- Do NOT implement --apply mode in Stage F

## Decisions Made This Session
- 4 roles only for the default team (no 8-role expansion yet)
- Process contract is template-level only, not a workflow engine
- Evidence checker is dependency-free, no new dependencies
- ~/.claude/teams is permanently off-limits for RTK
- templates/default/agents/ for agent files; templates/default/process/ for process docs
- This separation prevents validate.py from attempting frontmatter parsing on process docs
- Manifest tracks only installed files, not evidence artifacts or runtime state
- sha256 required and pattern-validated in manifest schema
- managedFiles must not be empty in a valid manifest
- CLI is a single stdlib-only Python file (src/teamkit.py); no setup.py or pip needed
- validate_process.py dynamically imported via importlib to avoid code duplication
- init refuses second run without --force to prevent accidental overwrites
- spawn-prompt never outputs ~/.claude/teams references (permanent boundary)
- roadmap.md is a user-facing file, not a developer-internal document
- plan-v2 stage order is fixed: templates → C.5 → C.6 → manifest → CLI → maintenance

## Test Status
  python3 tests/test_schema.py — 84 passed, 0 failed
  python3 src/validate.py --agents-dir templates/default/agents --all-files — 4 OK
  python3 tests/test_process.py — 42 passed, 0 failed
  python3 tests/test_manifest_schema.py — 62 passed, 0 failed
  python3 tests/test_teamkit_cli.py — 78 passed, 0 failed
