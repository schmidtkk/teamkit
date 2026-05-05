# RTK Project Memory

## Current Status
Stages A, B, C, C.5, C.6, and D complete.
Protocol docs, memory docs, Issue #1 cleanup, 4-role default
templates, process contract, evidence checker, template package
layout cleanup, and manifest v0 schema are done.
No CLI commands implemented.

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

## Current Allowed Scope
The next stage is Stage E:
- Implement minimal `teamkit init default` CLI
- Implement minimal `teamkit validate` CLI
- Implement `teamkit spawn-prompt`
- First complete user loop: init → validate → spawn-prompt

## Current Forbidden Scope
- teamkit init / validate / spawn-prompt CLI
- Diff / upgrade / uninstall implementation
- 8-role template library expansion
- Adapters, hooks, MCP, Web UI, worktrees
- GitHub Issues, PR management, workflow executor
- Agent Teams runtime management
- Any reads or writes to ~/.claude/teams

## Next Recommended Task
Stage E — minimal init / validate / spawn-prompt:
- `teamkit init default`: copy templates/default/agents/* to .claude/agents/,
  copy templates/default/process/* to .claude/teamkit/process/,
  write .claude/teamkit/manifest.json
- `teamkit validate`: run src/validate.py against .claude/agents/
- `teamkit spawn-prompt`: print copy-pasteable Agent Teams launch prompt
- Must work end-to-end before anything else is added

Do not implement diff, upgrade, or uninstall in the same session.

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
- plan-v2 stage order is fixed: templates → C.5 → C.6 → manifest → CLI → maintenance

## Test Status
  python3 tests/test_schema.py — 84 passed, 0 failed
  python3 src/validate.py --agents-dir templates/default/agents --all-files — 4 OK
  python3 tests/test_process.py — 42 passed, 0 failed
  python3 tests/test_manifest_schema.py — 62 passed, 0 failed
