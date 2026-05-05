# Plan v2: Problem-Driven MVP

## Why Plan v2 Exists
The original plan was too implementation-issue-driven. It risked
overbuilding schema tooling, CLI structure, and plugin packaging
before the core onboarding loop was validated.
Plan v2 is strictly ordered by user value.

## Stage A — Protocol & Memory Docs (current session)
- Create CLAUDE.md
- Create docs/product/* and docs/memory/status.md
- Create README.md

## Stage B — Issue #1 Cleanup
- Fix permissionMode in docs/schema-reference.md
- Update docs/research/11-implementation-issues.md to 8-field schema
- Add missing permissionMode test coverage

## Stage C — 4-Role Default Team Templates
- team-coordinator, team-implementer, team-reviewer, team-tester
- No other roles until these are validated

## Stage C.5 — Team Process Contract + Evidence Gate Protocol
- Add `templates/default/process/TEAM_PROCESS.md`: 7-stage process contract
- Add `src/schema/process-evidence.schema.json`: evidence artifact schema
- Add `src/validate_process.py`: dependency-free evidence checker
- Add process fixture files and `tests/test_process.py`
- Update all four role templates to reference the process contract

Rationale: role templates alone are not sufficient — a team with no
enforced process will hallucinate completion, skip review, and
self-approve unsafe work. Stage C.5 adds a lightweight protocol and
a checker that prevents evidence-free PASS claims. This is a
template-level protocol only, not a workflow engine or executor.
Approach draws lessons from CCPM (managed file tracking),
Superpowers (discipline protocol), cc-sdd (structured handoffs),
claude-code-harness (doctor UX, validation), and Spec Kit/OpenSpec
(acceptance criteria discipline). RTK remains a lifecycle manager,
not a harness or runtime.

## Stage C.6 — Template Package Layout Cleanup
- Move `templates/default/team-*.md` → `templates/default/agents/`
- Move `templates/default/TEAM_PROCESS.md` → `templates/default/process/`
- Update all path references in role templates, docs, and validate commands
- Validate with: `python3 src/validate.py --agents-dir templates/default/agents --all-files`

Rationale: co-locating agent templates and process documents in the same
directory caused `validate.py --all-files` to attempt frontmatter validation
on `TEAM_PROCESS.md`, which has no frontmatter. Separating agents/ and
process/ disambiguates the two file types before manifest v0 freezes the
structure.

## Stage D — Manifest v0
- Define `src/schema/manifest.schema.json` (JSON Schema draft 2020-12)
- Create `docs/manifest-reference.md`: human-readable manifest reference
- Create `tests/test_manifest_schema.py`: 62 stdlib-only tests
- Create fixture files: valid manifest + 2 invalid fixtures
- Track: agent templates, process contracts, skills, config, documentation
- Does NOT track: runtime state, evidence artifacts, ~/.claude/teams
- Required fields: schemaVersion, rtkVersion, template, installedAt, managedFiles
- Each managed file: path, kind, sourceTemplate, templateVersion, sha256, installedAt
- sha256 required and pattern-validated (^[0-9a-f]{64}$)

## Stage E — Minimal init / validate / spawn-prompt
- First complete user loop
- Must work end-to-end before anything else is added

## Stage F — Diff / Upgrade / Uninstall Dry-Run
- Maintenance flow, only after Stage E is validated

## Deliberately Postponed
- 8-role template library
- Adapters and hooks
- Plugin packaging
- MCP server
- Web UI or dashboard
- Worktree management
- GitHub Issues management
- Workflow executor
