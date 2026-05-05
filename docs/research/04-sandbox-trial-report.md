# Sandbox Trial Report

**Research Date**: 2025  
**Status**: Complete — Source inspection trials executed  
**Sandbox location**: `/tmp/rtk-sandbox/`  
**Trial method**: Cloned each repo into sandbox; read install scripts, agent files, and plugin manifests without running install scripts against a live environment. No live Claude Code session involved.

---

## Pre-Trial Conditions

- [x] Sandbox directory created: `/tmp/rtk-sandbox/`
- [x] No existing `.claude/` directory in sandbox before trials
- [x] No Claude Code session running during trials
- [x] No files written to `~/.claude/` or `~/.claude/teams/` (RTK never does this)
- [x] No git push, no PR, no merge operations
- [x] repos cloned with `--depth=1` (shallow clone, read-only inspection)

---

## Trial 1: cc-sdd — Source Inspection (Executed)

**Repo**: `https://github.com/pdoronila/cc-sdd`  
**Clone command**: `git clone --depth=1 https://github.com/pdoronila/cc-sdd.git /tmp/rtk-sandbox/cc-sdd-src`  
**Trial type**: Source inspection — read install script and actual agent files

### Files observed in cloned repo

```
cc-sdd-src/
├── .claude/
│   ├── WORKFLOW_CONTEXT.md
│   ├── settings.local.json
│   ├── PROJECT_STATE.md
│   ├── agents/
│   │   ├── requirements-specialist.md
│   │   ├── task-planner.md
│   │   └── design-architect.md
│   └── commands/
│       └── cc-sdd/
│           ├── design.md
│           ├── spec.md
│           ├── start-task.md
│           ├── task.md
│           └── requirements.md
├── quick-install.sh
├── .gitignore
└── DEPLOYMENT.md
```

### Install script behavior (read — not executed)

`quick-install.sh` performs in sequence:
1. `mkdir -p .claude/commands/cc-sdd specs`
2. Downloads 5 command files to `.claude/commands/cc-sdd/` via curl
3. `mkdir -p .claude/agents`
4. Downloads 3 agent files to `.claude/agents/` via curl
5. Downloads/merges `.claude/settings.local.json` (uses `jq` if available for smart-merge; preserves existing settings with backup)
6. Preserves existing CLAUDE.md

**No rollback mechanism.** No manifest file created. Files are orphaned from upstream immediately after install.

### Actual agent frontmatter (from file read)

**requirements-specialist.md**:
```yaml
---
name: requirements-specialist
description: Expert in creating EARS-format software requirements. Use for requirements gathering, analysis, and documentation.
tools: Read, Grep, Glob, Write, WebSearch
color: Blue
---
```

**task-planner.md**:
```yaml
---
name: task-planner
description: Development task breakdown specialist. Creates actionable tasks from requirements and design.
tools: Read, Grep, Glob, Write, Bash(git:*)
color: Yellow
---
```

**design-architect.md**: similar pattern (name + description + tools + color)

### Actual settings.local.json (from file read)

```json
{
  "permissions": {
    "allow": ["spec-init", "spec-validate", "spec-work", "spec-done", "spec-feat", "Bash(ls:*)"],
    "deny": []
  },
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write",
        "hooks": [
          {"type": "command", "command": "echo 'File updated: $CLAUDE_FILE_PATHS' >> .claude/activity.log"}
        ]
      }
    ]
  }
}
```

### Trial findings

| Finding | Detail |
|---|---|
| Writes `.claude/agents/` | ✅ Yes — 3 agent files |
| Writes `.claude/commands/` | ✅ Yes — 5 command files |
| Writes `.claude/settings.local.json` | ✅ Yes — merges with backup |
| Creates PostToolUse hook | ✅ Yes (despite "hook-free" claim) |
| Creates manifest / version tracking | ❌ No |
| Creates upgrade path | ❌ No |
| Creates uninstall command | ❌ No |
| GitHub dependency | ❌ None |
| Supports `diff` vs. upstream | ❌ No |
| Solves team template injection | ⚠️ Partial — installs 3 spec-workflow agents; not general team roles |
| Solves lifecycle (diff/upgrade/uninstall) | ❌ No |

### RTK implication

cc-sdd demonstrates that the `.claude/agents/` + `.claude/commands/` install pattern is viable. RTK should adopt this file placement. RTK's differentiator is the lifecycle management (diff, upgrade, uninstall) that cc-sdd omits entirely.

---

## Trial 2: Superpowers — Source Inspection (Executed)

**Repo**: `https://github.com/obra/superpowers`  
**Clone command**: `git clone --depth=1 https://github.com/obra/superpowers.git /tmp/rtk-sandbox/superpowers-src`  
**Trial type**: Source inspection — read plugin.json and skills directory structure

### Files observed in cloned repo

```
superpowers-src/
├── .claude-plugin/
│   ├── plugin.json             # ← manifest file
│   └── marketplace.json
├── .cursor-plugin/plugin.json
├── .codex/INSTALL.md
├── .opencode/
│   ├── INSTALL.md
│   └── plugins/superpowers.js
├── CLAUDE.md
├── GEMINI.md
├── assets/
│   ├── app-icon.png
│   └── superpowers-small.svg
├── docs/
├── skills/                     # 14 skill directories
│   ├── brainstorming/
│   ├── dispatching-parallel-agents/
│   ├── executing-plans/
│   ├── finishing-a-development-branch/
│   ├── receiving-code-review/
│   ├── requesting-code-review/
│   ├── subagent-driven-development/
│   ├── systematic-debugging/
│   ├── test-driven-development/
│   ├── using-git-worktrees/
│   ├── using-superpowers/
│   ├── verification-before-completion/
│   ├── writing-plans/
│   └── writing-skills/
└── tests/
```

### Actual plugin.json (from file read)

```json
{
  "name": "superpowers",
  "description": "Core skills library for Claude Code: TDD, debugging, collaboration patterns, and proven techniques",
  "version": "5.0.7",
  "author": {
    "name": "Jesse Vincent",
    "email": "jesse@fsck.com"
  },
  "homepage": "https://github.com/obra/superpowers",
  "repository": "https://github.com/obra/superpowers",
  "license": "MIT",
  "keywords": ["skills", "tdd", "debugging", "collaboration", "best-practices", "workflows"]
}
```

### Trial findings

| Finding | Detail |
|---|---|
| Writes `.claude/agents/` | ❌ No — skills only, no agent files |
| Writes `.claude/commands/` | ❌ No |
| Writes to project repo | ❌ No — plugin-level isolation |
| Plugin system used | ✅ Yes — official `.claude-plugin/plugin.json` |
| Skill count | 14 skills (brainstorming, TDD, debugging, etc.) |
| Multi-harness | ✅ Yes — 8 harnesses (CC, Codex, Cursor, Gemini, Copilot CLI, OpenCode, Codex App, OpenCode) |
| Has upgrade | ✅ `/plugin update` |
| Has uninstall | ✅ plugin management |
| Solves team template injection | ❌ No — teaches skills, not role identities |
| Solves lifecycle (diff/upgrade/uninstall) | ⚠️ Partial — plugin-level only |
| GitHub dependency | ❌ None |

### RTK implication

Superpowers is the gold standard for Claude Code plugin distribution. Its zero-project-impact design (nothing written to the target repo) is the cleanest possible install model. RTK's plugin packaging should mirror this structure. Superpowers does not address the role template problem RTK solves.

---

## Trial 3: CCPM — Source Inspection (Executed)

**Repo**: `https://github.com/automazeio/ccpm`  
**Clone command**: `git clone --depth=1 https://github.com/automazeio/ccpm.git /tmp/rtk-sandbox/ccpm-src`  
**Trial type**: Source inspection — read SKILL.md and references directory

### Files observed in cloned repo

```
ccpm-src/
└── skill/
    └── ccpm/
        ├── SKILL.md                  # entry point (name=ccpm)
        └── references/
            ├── plan.md
            ├── track.md
            ├── conventions.md
            ├── execute.md
            ├── sync.md
            ├── structure.md
            └── scripts/
                ├── in-progress.sh
                ├── init.sh
                ├── validate.sh
                ├── epic-list.sh
                ├── standup.sh
                ├── epic-status.sh
                ├── search.sh
                ├── epic-show.sh
                ├── status.sh
                ├── blocked.sh
                ├── prd-status.sh
                ├── next.sh
                ├── prd-list.sh
                └── help.sh
```

### SKILL.md frontmatter (from file read)

```yaml
---
name: ccpm
description: "CCPM - spec-driven project management: PRD → Epic → GitHub Issues → parallel agents → shipped code. Use this skill for anything in the software delivery lifecycle..."
---
```

### Install method observed

```bash
# Primary install (from README):
ln -s /path/to/ccpm/skill/ccpm .claude/skills/ccpm
```

No curl-to-bash. CCPM is a symlinked skill directory — the upstream repo IS the install.

### Trial findings

| Finding | Detail |
|---|---|
| Writes `.claude/agents/` | ❌ No |
| Writes `.claude/commands/` | ❌ No |
| Writes `.claude/skills/` | ✅ Yes (via symlink) |
| GitHub dependency | ✅ Yes — hard dependency on `gh` CLI |
| Generates project files | ✅ `.claude/prds/`, `.claude/epics/` (at runtime) |
| Has manifest | ❌ No (symlink IS the version management) |
| Solves team template injection | ❌ No — PM workflow, not role template management |
| Solves lifecycle (diff/upgrade/uninstall) | ⚠️ via symlink (upgrade = pull upstream repo) |

---

## Trial 4: OpenSpec — Source-Only Review

**Review method**: README + openspec.dev fetch (no local clone)

### Install method (from docs)

```bash
npm install -g @fission-ai/openspec@latest
openspec init        # initializes in project root
openspec update      # updates agent instructions
```

### Generated files (from docs)

```
openspec/
└── changes/
    └── <feature-name>/
        ├── proposal.md
        ├── specs/
        ├── design.md
        └── tasks.md
```

### Trial findings

| Finding | Detail |
|---|---|
| Writes `.claude/agents/` | ❌ No |
| Writes `.claude/commands/` | ❌ No |
| Writes `openspec/` directory | ✅ Yes |
| GitHub dependency | ❌ None |
| Runtime deps | npm (Node.js) |
| Solves team template injection | ❌ No — spec workflow, not agent roles |
| Solves lifecycle (diff/upgrade/uninstall) | ⚠️ `openspec update` handles agent instruction updates |

---

## Trial 5: Spec Kit — Source-Only Review

**Review method**: README fetch (no local clone)

### Install method (from docs)

```bash
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@v0.8.5
specify init . --integration copilot
```

### Generated files (from docs)

```
.specify/
├── templates/
├── extensions/templates/
└── presets/templates/
```

Plus `.claude/commands/<ext-name>/` when extensions are installed.

### Trial findings

| Finding | Detail |
|---|---|
| Writes `.claude/agents/` | ❌ No |
| Writes `.claude/commands/` | ✅ Yes (via extension install) |
| Writes `.specify/` directory | ✅ Yes |
| GitHub dependency | ❌ None |
| Runtime deps | Python 3.11+, uv/pipx |
| Has upgrade | ✅ `uv tool install --force` |
| Has uninstall | ✅ `uv tool uninstall` |
| Has validate | ✅ `specify check` |
| Solves team template injection | ❌ No — spec workflow + extension ecosystem |
| Solves lifecycle (diff/upgrade/uninstall) | ⚠️ Partial (CLI-level, not agent-file-level) |

---

## Cross-Trial Decision Table

| Tool | Trial type | Generated files observed | Solves execution | Solves team template injection | Solves diff/upgrade/uninstall | Classification |
|---|---|---|---|---|---|---|
| CCPM | source inspection (executed) | `.claude/skills/ccpm/` (symlink), `.claude/prds/`, `.claude/epics/` at runtime | ⚠️ (GitHub only) | ❌ | ⚠️ (via symlink pull) | Reference |
| Superpowers | source inspection (executed) | None in project repo | ✅ (plugin skills) | ❌ | ✅ (plugin mgmt) | Reference (distribution model) |
| cc-sdd | source inspection (executed) | `.claude/agents/` (3 files), `.claude/commands/cc-sdd/` (5 files), `.claude/settings.local.json` | ✅ | ⚠️ (spec roles only) | ❌ | Reference (file layout) |
| BMAD-METHOD | source-only | `.claude-plugin/`, agents/, commands/ | ✅ | ✅ (12+ personas) | ⚠️ (reinstall = overwrite) | Reference (product-market fit) |
| claude-code-harness | source-only | `.claude-plugin/`, skills/, optional agents | ✅ (runtime safety) | ⚠️ | ✅ (plugin mgmt) | Reference (doctor UX, schema) |
| OpenSpec | source-only | `openspec/changes/<feature>/` | ⚠️ (spec workflow) | ❌ | ⚠️ (`openspec update`) | Reference |
| Spec Kit | source-only | `.specify/`, `.claude/commands/` via ext | ✅ (spec workflow) | ❌ | ✅ (uv tool mgmt) | Reference |

---

## Summary

No reviewed tool fully addresses RTK's three core capabilities:
1. **Team template injection**: Curated library of `.claude/agents/team-*.md` files representing common software team roles
2. **Lifecycle management**: diff installed vs. upstream, upgrade with edit preservation, uninstall scope-limited to RTK-managed files
3. **Repo-local + git-provider-agnostic**: works without GitHub dependency, fully committed to the repo

BMAD-METHOD comes closest on #1 (12+ persona templates) but has no lifecycle management (#2) and requires Node.js + uv. cc-sdd comes closest on the file placement pattern but installs only 3 spec-specific agents with no lifecycle management.

**Conclusion**: RTK MVP is warranted. All three capabilities are gaps that the reviewed tools collectively do not fill.
