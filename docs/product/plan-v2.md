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
- `src/teamkit.py`: stdlib-only CLI, no external dependencies
- `teamkit init default [--target-dir DIR] [--force]`
  - copies templates/default/agents/*.md → .claude/agents/
  - copies templates/default/process/*.md → .claude/teamkit/process/
  - computes sha256 of each installed file
  - writes .claude/teamkit/manifest.json conforming to manifest.schema.json
- `teamkit validate [--target-dir DIR]`
  - validates .claude/agents/team-*.md against agent-frontmatter.json schema
  - exits 0 = all OK, 1 = errors found
- `teamkit spawn-prompt [--target-dir DIR]`
  - reads manifest and installed agent descriptions
  - prints copy-pasteable Agent Teams launch prompt block
- `tests/test_teamkit_cli.py`: 78 stdlib-only tests (subprocess-based)
- `roadmap.md`: project roadmap overview

## Stage F — Diff / Upgrade / Uninstall Dry-Run
- `teamkit diff [--target-dir DIR]`
  - compares each installed file sha256 against manifest record (detects local edits)
  - also checks whether the template source has changed since install (detects upgradable files)
  - exits 0; outputs UNCHANGED / MODIFIED / UPGRADABLE / MISSING per file
- `teamkit upgrade [--dry-run] [--target-dir DIR]`
  - preview-only: shows which files would be upgraded from current templates
  - warns when locally modified files would have edits overwritten
  - exits 0; --apply not implemented (Stage F is dry-run only)
- `teamkit uninstall [--dry-run] [--target-dir DIR]`
  - preview-only: shows which managed files and directories would be removed
  - warns when locally modified files would be lost
  - exits 0; --apply not implemented (Stage F is dry-run only)
- `tests/test_teamkit_maintenance.py`: 43 stdlib-only tests (subprocess-based)

## Deliberately Postponed
- 8-role template library
- Adapters and hooks
- Plugin packaging
- MCP server
- Web UI or dashboard
- Worktree management
- GitHub Issues management
- Workflow executor
