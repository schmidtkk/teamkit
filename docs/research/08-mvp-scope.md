# MVP Scope: Repo Team Kit

**Research Date**: 2025  
**Status**: Complete  
**Input**: Gap Analysis (`06-gap-analysis.md`) + Developer Pain Validation (`09-developer-pain-validation.md`) + Recommended Wheel Stack (`07-recommended-wheel-stack.md`)

---

## MVP Definition

The Minimum Viable Product for Repo Team Kit is the **smallest set of components that solves the core pain** (no team role template library, no lifecycle management) **without overlapping with existing tools** (CCPM, Superpowers, cc-sdd, claude-code-harness, OpenSpec, Spec Kit).

---

## MVP Scope Statement

> Repo Team Kit MVP = **a curated library of `.claude/agents/team-*.md` role templates** + **a CLI (`teamkit`) that handles init, list, validate, diff, upgrade, and uninstall** + **a schema validator hook**.

**Explicitly NOT in MVP**:
- Spec generation (cc-sdd / OpenSpec / Spec Kit do this)
- PM workflow (CCPM does this)
- TDD enforcement (Superpowers does this)
- Delivery loop (claude-code-harness does this)
- Cross-session memory
- Agent runtime configuration
- Custom harness engine
- Replacing or wrapping Claude Code Agent Teams

---

## MVP Components

### Component 1: Role Template Library

**What it is**: A set of pre-authored `.claude/agents/team-*.md` files that represent common software team roles.

**MVP Role Set (8 roles)**:

| Role File | Purpose | Key Tools | Effort |
|-----------|---------|-----------|--------|
| `team-orchestrator.md` | Coordinates team, breaks work into tasks, routes to specialists | Agent, Read, Write | high |
| `team-implementer.md` | Implements features from specs; no architecture decisions | Read, Write, Edit, Bash | medium |
| `team-reviewer.md` | Reviews code quality, correctness, security; no implementation | Read, Bash, WebSearch | high |
| `team-spec-writer.md` | Writes CLAUDE.md, REQUIREMENTS.md, DESIGN.md | Read, Write, WebSearch | medium |
| `team-security-auditor.md` | Finds security vulnerabilities; OWASP focus | Read, Bash | high |
| `team-qa-engineer.md` | Writes and runs tests; enforces coverage | Read, Write, Edit, Bash | medium |
| `team-architect.md` | Makes architectural decisions; no implementation | Read, WebSearch | high |
| `team-debug-specialist.md` | Root cause analysis; systematic debugging methodology | Read, Bash | high |

**Template structure** (each file):
```markdown
---
name: team-orchestrator
description: "Team coordinator: breaks work into tasks, routes to specialists, tracks progress"
tools:
  - Agent
  - Read
  - Write
  - Bash
disallowedTools:
  - WebSearch
model: claude-opus-4-5
effort: high
permissionMode: default
maxTurns: 30
color: blue
---

# Team Orchestrator

You are the team orchestrator for this project. Your role is to...

## Responsibilities
...

## What You Do NOT Do
...

## Coordination Protocol
...
```

**Not in MVP role library**:
- Domain-specific roles (game dev, ML, mobile) — add in v1.1
- Custom roles beyond the 8 — user can extend

---

### Component 2: teamkit CLI (Shell Script)

**What it is**: A shell script (`teamkit`) that manages the role template lifecycle. Invokable directly or via a Claude Code skill.

**MVP Commands**:

```bash
teamkit init [--template NAME] [--roles ROLE1,ROLE2,...] [--dry-run]
teamkit list
teamkit validate [ROLE_NAME]
teamkit diff [ROLE_NAME]
teamkit upgrade [ROLE_NAME] [--preserve-edits]
teamkit uninstall [ROLE_NAME] [--confirm] [--dry-run]
teamkit status
teamkit spawn-prompt [--roles ROLE1,ROLE2,...]
```

**Command details**:

#### `teamkit init`
- Copies selected role templates into `.claude/agents/`
- Creates `.claude/teamkit/manifest.json` tracking which files were installed, at what version
- Does NOT overwrite existing files (safety default)
- `--dry-run`: shows what would be done, no changes
- Templates: `minimal` (orchestrator+reviewer), `fullstack` (all 8 roles), `backend`, `frontend`

#### `teamkit list`
- Shows currently installed team roles
- Reads from `.claude/agents/team-*.md`
- Shows: name, role, version (from manifest), drift indicator (if local edits since install)

#### `teamkit validate [ROLE_NAME]`
- Validates frontmatter YAML against Claude Code agent schema
- Checks: required fields (name, description), valid tool names, valid model names, valid permissionMode values
- Output: `OK` or `ERROR: <field> <reason>` per file
- Exit code: 0 = all valid, 1 = validation failures found

#### `teamkit diff [ROLE_NAME]`
- Compares installed file against registry version
- Output: unified diff (`diff -u` format) or "No changes" if identical
- Reads from `.claude/teamkit/registry/` (bundled with RTK install)

#### `teamkit upgrade [ROLE_NAME] [--preserve-edits]`
- Default: overwrites installed file with registry version
- `--preserve-edits`: reads manifest for recorded local edits (model, maxTurns, etc.), applies registry update, re-applies local overrides
- Reports: which fields were updated, which were preserved

#### `teamkit uninstall [ROLE_NAME] [--confirm] [--dry-run]`
- Removes only files tracked in `.claude/teamkit/manifest.json`
- Never removes user-created agent files not tracked by RTK
- `--dry-run`: shows what would be removed
- `--confirm`: skips the "Are you sure?" prompt

#### `teamkit status`
- Shows count of installed roles
- Shows count of roles with drift (local edits)
- Shows count of roles with upstream updates available

#### `teamkit spawn-prompt [--roles ROLE1,ROLE2,...]`
- Generates a copy-pasteable team invocation prompt
- Reads role descriptions from installed files
- Outputs plain text that the user pastes into their Claude Code session
- **Does NOT write to `~/.claude/teams/`** — spawn-prompt is a text generator only

---

### Component 3: Manifest File

**What it is**: `.claude/teamkit/manifest.json` — tracks the installed state.

```json
{
  "rtk-version": "1.0.0",
  "installed-at": "2025-01-01T00:00:00Z",
  "roles": [
    {
      "name": "team-reviewer",
      "template": "reviewer",
      "version": "v1.0.0",
      "installed-at": "2025-01-01T00:00:00Z",
      "file": ".claude/agents/team-reviewer.md",
      "local-edits": {
        "model": "claude-sonnet-4-5",
        "maxTurns": 15
      }
    }
  ]
}
```

This manifest enables:
- `diff`: compare installed vs. registry version
- `upgrade --preserve-edits`: re-apply local edits after upgrading
- `uninstall`: scope removal to RTK-managed files only

---

### Component 4: teamkit Skill (Optional)

**What it is**: `.claude/skills/teamkit/SKILL.md` — a Claude Code skill that wraps the CLI.

**Invocation**: `/teamkit validate`, `/teamkit diff`, `/teamkit upgrade`, `/teamkit spawn-prompt`

**When to provide**: Bundled as an optional component. Users who want Claude-native access to teamkit can install the skill.

---

## MVP Non-Goals (Confirmed)

| Feature | Why excluded |
|---|---|
| Web UI | Shell CLI is sufficient; no web infra |
| GitHub Actions integration | Out of v1 scope |
| Cross-repo propagation | v2+ feature |
| Custom role authoring wizard | v2+ feature |
| BMAD-style full methodology | RTK is a template injector, not a methodology |
| OpenSpec / Spec Kit integration | Orthogonal concerns; those tools manage specs, RTK manages roles |
| Hooks auto-injection | Explicit opt-in only (`--with-hooks`) |
| Runtime Agent Teams management | Never — `~/.claude/teams/` is runtime-only |

---

## MVP Success Criteria

1. `teamkit init --template fullstack` installs 8 role files in under 5 seconds with no external dependencies
2. `teamkit validate` catches all invalid frontmatter fields with descriptive error messages
3. `teamkit diff` shows exactly what changed between installed and registry versions
4. `teamkit upgrade --preserve-edits` applies upstream changes while preserving user-set `model` and `maxTurns` fields
5. `teamkit uninstall` removes only RTK-managed files; leaves user-created agents untouched
6. `teamkit spawn-prompt` generates a valid team invocation prompt without touching `~/.claude/teams/`
7. All 8 role files pass `teamkit validate` with no errors
8. All operations are idempotent — running twice produces the same result

---

## Implementation Dependency Order

1. Role template library (prerequisite for all CLI testing)
2. Manifest file format (prerequisite for diff/upgrade/uninstall)
3. `teamkit init` + `teamkit list` (core install path)
4. `teamkit validate` (quality gate)
5. `teamkit diff` (visibility into drift)
6. `teamkit upgrade` (lifecycle management)
7. `teamkit uninstall` (cleanup)
8. `teamkit spawn-prompt` (Agent Teams bridge)
9. `teamkit` skill wrapper (optional distribution enhancement)
