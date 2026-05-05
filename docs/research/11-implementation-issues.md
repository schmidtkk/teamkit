# Implementation Issues

**Research Date**: 2025  
**Status**: Complete  
**Prerequisite**: All research docs (01–10) complete; shadow run (`05-shadow-run-report.md`) validates the approach

---

## Overview

These GitHub Issues represent the complete MVP implementation backlog. Issues are ordered by dependency. Each issue is self-contained and small enough to complete in one focused session.

Create these issues at: `https://github.com/<owner>/repo-team-kit/issues/new`

---

## Stage 1: Role Template Library

---

### Issue #1: Define Claude Code agent frontmatter schema baseline

**Title**: `[research] Document validated Claude Code agent frontmatter schema`  
**Labels**: `research`, `documentation`, `stage-1`  
**Priority**: P0 — blocks all role template work

**Description**:

Before writing role templates, document the exact frontmatter schema that Claude Code recognizes for `.claude/agents/*.md` files. This must be derived from official docs, not assumptions.

**Acceptance Criteria**:
- [ ] RTK 8-field narrow schema documented — Required: `name`, `description`, `tools`
- [ ] Optional fields documented: `disallowedTools`, `model`, `permissionMode`, `role`, `templateVersion`
- [ ] The following runtime-heavy fields are explicitly excluded: `maxTurns`, `skills`, `mcpServers`, `hooks`, `memory`, `background`, `effort`, `isolation`, `color`, `initialPrompt`
- [ ] For each field: type, valid values, default, and whether required or optional
- [ ] Valid `tools` values listed (exact tool names as Claude Code recognizes them)
- [ ] Valid `model` values listed (model IDs that Claude Code accepts)
- [ ] Valid `permissionMode` values listed: `default`, `plan`, `acceptEdits`, `auto`, `dontAsk`, `bypassPermissions`
- [ ] Schema saved as `src/schema/agent-frontmatter.json` (JSON Schema format)
- [ ] `additionalProperties: false` — any field not in the 8-field list is a validation error

**Notes**:
- Source: `01-official-claude-primitives.md` (already researched)
- Cross-check with shadow run in `05-shadow-run-report.md`

---

### Issue #2: Write team-orchestrator role template

**Title**: `[feat] Role template: team-orchestrator`  
**Labels**: `role-template`, `stage-1`  
**Depends on**: #1  

**Description**:

Write the `team-orchestrator.md` role template — the central coordinator for a Claude Code Agent Team.

**Acceptance Criteria**:
- [ ] File at `templates/team-orchestrator.md`
- [ ] Valid frontmatter (passes schema from #1)
- [ ] Role purpose: coordinates team, breaks work into subtasks, routes to specialist agents
- [ ] Tools: `Agent`, `Read`, `Write`, `Bash`
- [ ] System prompt includes: primary purpose, what it does, what it does NOT do, coordination protocol
- [ ] Model: `claude-opus-4-5` (highest reasoning for coordination)
- [ ] Frontmatter must not include excluded fields (`effort`, `maxTurns`, `color`, etc.)
- [ ] `teamkit validate` passes on this file

---

### Issue #3: Write team-implementer role template

**Title**: `[feat] Role template: team-implementer`  
**Labels**: `role-template`, `stage-1`  
**Depends on**: #1

**Description**:

Write the `team-implementer.md` role template — focused on implementing features from specs.

**Acceptance Criteria**:
- [ ] File at `templates/team-implementer.md`
- [ ] Valid frontmatter
- [ ] Role: implements features from specs; no architecture decisions; no reviewing others' code
- [ ] Tools: `Read`, `Write`, `Edit`, `Bash`
- [ ] `disallowedTools`: `Agent` (no spawning subagents), `WebSearch` (implementation only)
- [ ] System prompt: what to implement, what NOT to decide, when to ask for clarification
- [ ] Frontmatter must not include excluded fields (`effort`, `maxTurns`, `color`, etc.)
- [ ] `teamkit validate` passes

---

### Issue #4: Write team-reviewer role template

**Title**: `[feat] Role template: team-reviewer`  
**Labels**: `role-template`, `stage-1`  
**Depends on**: #1

**Description**:

Write the `team-reviewer.md` role template — code review specialist.

**Acceptance Criteria**:
- [ ] File at `templates/team-reviewer.md`
- [ ] Valid frontmatter
- [ ] Role: reviews code for quality, correctness, security; does NOT implement
- [ ] Tools: `Read`, `Bash`, `WebSearch`
- [ ] `disallowedTools`: `Write`, `Edit` (reviewer must not modify code)
- [ ] System prompt: 4 review dimensions (quality, correctness, security, maintainability), output format (PASS/WARN/FAIL with reasons)
- [ ] Frontmatter must not include excluded fields (`effort`, `maxTurns`, `color`, etc.)
- [ ] `teamkit validate` passes

---

### Issue #5: Write remaining 5 role templates

**Title**: `[feat] Role templates: spec-writer, security-auditor, qa-engineer, architect, debug-specialist`  
**Labels**: `role-template`, `stage-1`  
**Depends on**: #1

**Description**:

Write the remaining 5 role templates to complete the MVP role set.

**Acceptance Criteria** (for each of the 5):
- [ ] File at `templates/team-<role>.md`
- [ ] Valid frontmatter (passes schema from #1)
- [ ] Role-appropriate `disallowedTools` (e.g., `team-security-auditor` should disallow `Write` to prevent inadvertent file modification)
- [ ] Frontmatter must not include excluded fields (`effort`, `maxTurns`, `color`, etc.)
- [ ] `teamkit validate` passes

**Roles**:
- `team-spec-writer.md`: Writes CLAUDE.md, REQUIREMENTS.md, DESIGN.md; tools: Read, Write, WebSearch
- `team-security-auditor.md`: OWASP focus; tools: Read, Bash; disallowedTools: Write, Edit
- `team-qa-engineer.md`: Writes and runs tests; tools: Read, Write, Edit, Bash
- `team-architect.md`: Architecture decisions only; tools: Read, WebSearch; disallowedTools: Write, Edit
- `team-debug-specialist.md`: Root cause analysis; tools: Read, Bash; disallowedTools: Write, Edit

---

## Stage 2: Manifest File Format

---

### Issue #6: Define and implement manifest file format

**Title**: `[feat] Implement .claude/teamkit/manifest.json format`  
**Labels**: `infrastructure`, `stage-2`  
**Depends on**: #1

**Description**:

Define the manifest file format that `teamkit` uses to track which role files it installed, at what version, with what local edits.

**Acceptance Criteria**:
- [ ] Manifest schema defined at `src/schema/manifest.schema.json` (JSON Schema)
- [ ] `manifest.json` created by `teamkit init` at `.claude/teamkit/manifest.json`
- [ ] Manifest records: `rtk-version`, `installed-at`, per-role: `name`, `template`, `version`, `installed-at`, `file`, `local-edits`
- [ ] Manifest updated by `teamkit upgrade` and `teamkit uninstall`
- [ ] `teamkit validate` reads manifest to know which files to check
- [ ] `teamkit uninstall` uses manifest to scope removal to RTK-managed files only (never removes files not in manifest)

---

## Stage 3: teamkit CLI — Core Commands

---

### Issue #7: Implement `teamkit init`

**Title**: `[feat] teamkit init — install role templates into project`  
**Labels**: `cli`, `stage-3`  
**Depends on**: #2–#6

**Description**:

Implement the `teamkit init` command that copies selected role templates into `.claude/agents/`.

**Acceptance Criteria**:
- [ ] `teamkit init` without args: interactive role selection (or defaults to `fullstack` template)
- [ ] `teamkit init --template minimal`: installs orchestrator + reviewer only
- [ ] `teamkit init --template fullstack`: installs all 8 roles
- [ ] `teamkit init --roles team-reviewer,team-implementer`: installs specific roles
- [ ] `teamkit init --dry-run`: shows what would be installed, no changes
- [ ] Does NOT overwrite existing files (error with advice to use `--force` or `upgrade`)
- [ ] Creates `.claude/teamkit/manifest.json` after install
- [ ] Exit code: 0 on success, 1 on error

---

### Issue #8: Implement `teamkit list` and `teamkit status`

**Title**: `[feat] teamkit list + teamkit status — show installed roles`  
**Labels**: `cli`, `stage-3`  
**Depends on**: #6, #7

**Description**:

Implement `teamkit list` (shows installed roles) and `teamkit status` (shows summary counts).

**Acceptance Criteria**:
- [ ] `teamkit list`: outputs one line per installed role with name, template version, drift indicator
- [ ] `teamkit status`: shows count of installed roles, count with drift, count with upstream updates available
- [ ] Drift indicator: `[MODIFIED]` if local file differs from what manifest recorded at install time
- [ ] Both commands read from manifest for managed files; also scan `.claude/agents/team-*.md` for unmanaged team files

---

### Issue #9: Implement `teamkit validate`

**Title**: `[feat] teamkit validate — check frontmatter against schema`  
**Labels**: `cli`, `stage-3`  
**Depends on**: #1, #6

**Description**:

Implement frontmatter YAML validation against the Claude Code agent schema.

**Acceptance Criteria**:
- [ ] `teamkit validate` (no args): validates all files in manifest
- [ ] `teamkit validate team-reviewer`: validates a specific file
- [ ] Validates: required fields present (name, description), tool names valid, model values valid, permissionMode values valid, effort values valid
- [ ] Output format: `OK   .claude/agents/team-reviewer.md` or `ERROR   .claude/agents/team-reviewer.md: model 'invalid-model' not recognized`
- [ ] Exit code: 0 = all valid, 1 = one or more errors
- [ ] Warning (not error): `permissionMode: bypassPermissions` — dangerous value, show advisory

---

### Issue #10: Implement `teamkit diff`

**Title**: `[feat] teamkit diff — compare installed vs. registry version`  
**Labels**: `cli`, `stage-3`  
**Depends on**: #6, #7

**Description**:

Implement diff between installed role files and the bundled registry versions.

**Acceptance Criteria**:
- [ ] `teamkit diff` (no args): shows diff for all installed files that diverge from registry
- [ ] `teamkit diff team-reviewer`: shows diff for one file
- [ ] Output: standard unified diff format (`diff -u`)
- [ ] No output + exit 0 when files are identical
- [ ] Registry versions bundled at `src/registry/` alongside the CLI

---

## Stage 4: teamkit CLI — Lifecycle Commands

---

### Issue #11: Implement `teamkit upgrade`

**Title**: `[feat] teamkit upgrade — update installed roles from registry`  
**Labels**: `cli`, `stage-4`  
**Depends on**: #6, #10

**Description**:

Implement upgrade of installed role files from the registry, with optional edit preservation.

**Acceptance Criteria**:
- [ ] `teamkit upgrade` (no args): upgrades all installed roles to latest registry versions
- [ ] `teamkit upgrade team-reviewer`: upgrades one role
- [ ] `teamkit upgrade --preserve-edits`: reads `local-edits` from manifest; re-applies after upgrade
- [ ] Reports: which files updated, which fields were preserved
- [ ] `--dry-run`: shows what would change, no actual writes
- [ ] After upgrade: updates manifest with new version and timestamp

---

### Issue #12: Implement `teamkit uninstall`

**Title**: `[feat] teamkit uninstall — remove RTK-managed files`  
**Labels**: `cli`, `stage-4`  
**Depends on**: #6

**Description**:

Implement uninstall scoped to RTK-managed files only.

**Acceptance Criteria**:
- [ ] `teamkit uninstall` (no args): removes all files in manifest
- [ ] `teamkit uninstall team-reviewer`: removes one role
- [ ] `--dry-run`: shows what would be removed, no actual deletes
- [ ] `--confirm`: skips interactive confirmation prompt
- [ ] Never removes files NOT in manifest (user-created agents are safe)
- [ ] Removes `.claude/teamkit/manifest.json` on full uninstall (leaves `.claude/teamkit/` if other files exist)
- [ ] Exit code: 0 on success

---

### Issue #13: Implement `teamkit spawn-prompt`

**Title**: `[feat] teamkit spawn-prompt — generate Agent Teams invocation prompt`  
**Labels**: `cli`, `stage-4`  
**Depends on**: #7

**Description**:

Implement spawn-prompt generator that creates a copy-pasteable team invocation text from installed roles.

**Acceptance Criteria**:
- [ ] `teamkit spawn-prompt`: generates prompt for all installed roles
- [ ] `teamkit spawn-prompt --roles team-orchestrator,team-reviewer,team-implementer`: generates for specific subset
- [ ] Output: plain text, structured as: intro + one line per role (name + description + invocation hint)
- [ ] Output goes to stdout (user copies and pastes into Claude Code session)
- [ ] **Does NOT write to `~/.claude/teams/`** — this is a text generator only
- [ ] Reads role descriptions from actual installed files (not hardcoded)

---

## Stage 5: Optional Distribution Enhancements

---

### Issue #14: teamkit Skill wrapper

**Title**: `[feat] teamkit SKILL.md — Claude Code skill for in-session CLI access`  
**Labels**: `distribution`, `stage-5`

**Description**:

Provide an optional Claude Code skill that wraps the `teamkit` CLI commands.

**Acceptance Criteria**:
- [ ] File at `skills/teamkit/SKILL.md`
- [ ] Supports: `/teamkit validate`, `/teamkit diff`, `/teamkit status`, `/teamkit spawn-prompt`
- [ ] Uses `context: fork` to run in subagent (keeps main session clean)
- [ ] `disable-model-invocation: false` (Claude interprets results)
- [ ] Not installed by default; user adds manually or via `--with-skill` flag

---

### Issue #15: Plugin packaging for marketplace distribution

**Title**: `[feat] Package RTK as Claude Code plugin`  
**Labels**: `distribution`, `stage-5`

**Description**:

Package RTK as a Claude Code plugin for one-command install.

**Acceptance Criteria**:
- [ ] `.claude-plugin/plugin.json` with correct schema (name, description, version, author)
- [ ] `agents/` directory: bundled role templates
- [ ] `skills/teamkit/SKILL.md` bundled
- [ ] `hooks/hooks.json`: optional validation hook snippet (not auto-applied)
- [ ] `bin/teamkit` bundled
- [ ] `/plugin install teamkit@marketplace` works (after marketplace submission)
- [ ] Plugin-bundled subagents limitation documented (no `hooks`, `mcpServers`, `permissionMode` in plugin-bundled agents)

---

## Issue Dependency Graph

```
#1 (schema) → #2–#5 (templates) → #7 (init) → #8 (list/status)
                                              → #10 (diff) → #11 (upgrade)
#6 (manifest) → #7 (init) → #9 (validate) → #12 (uninstall)
              → #13 (spawn-prompt)
#7 + #13 → #14 (skill)
#2–#7 + #14 → #15 (plugin)
```

---

## Implementation Order

**Recommended sequence**:
1. #1 (schema baseline)
2. #2–#5 (role templates) — can be parallelized
3. #6 (manifest format)
4. #7 (init), #8 (list/status), #9 (validate) — can be parallelized after #6
5. #10 (diff)
6. #11 (upgrade), #12 (uninstall) — can be parallelized after #10
7. #13 (spawn-prompt)
8. #14–#15 (optional distribution)

**Hard dependencies**: No stage can begin until all issues in the preceding stage are complete.
