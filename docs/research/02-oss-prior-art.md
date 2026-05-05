# OSS Prior Art — Narrative Review

**Purpose**: Describe each OSS project functionally adjacent to RTK. For each: what it is, how it installs, what it generates, where its state lives, GitHub dependency, Claude Code native status, and RTK overlap verdict.

**Evidence method**: All entries are **source-only reviews** except where marked "source inspection trial (executed)". READMEs were fetched from GitHub via browser tool; source inspection trials cloned the repo and read actual file content. No projects were fully installed against a live Claude Code session.

---

## 1. CCPM — Claude Code Project Manager

**GitHub**: `https://github.com/automazeio/ccpm`  
**Language**: Shell 100%  
**License**: MIT  
**Standard**: agentskills.io  
**Review method**: Source-only review (README + directory listing)

### What it is

CCPM is a project-management Agent Skill for Claude Code that leverages GitHub Issues and Git worktrees to orchestrate parallel agent execution. It implements the `agentskills.io` open standard and installs as a Claude Code skill (not a plugin).

The skill runs a 5-phase workflow:
1. Product Requirements Document creation (guided brainstorming → `.claude/prds/<name>.md`)
2. Epic planning (`.claude/epics/<feature>/epic.md`)
3. Issue management (GitHub Issues — hard requirement)
4. Implementation in isolated Git worktrees (parallel agents)
5. PR creation and merge

### Install method

```bash
# Symlink the skill directory into the project's .claude/skills/
ln -s /path/to/ccpm/skill/ccpm .claude/skills/ccpm

# Or: Factory/Droid
ln -s /path/to/ccpm/skill/ccpm ~/.factory/skills/ccpm
```

No curl-to-bash install script. CCPM is cloned and symlinked — the skill directory IS the install artifact.

### Observed skill structure (source inspection)

```
skill/ccpm/
├── SKILL.md                  # entry point; frontmatter name=ccpm
└── references/
    ├── plan.md               # PRD writing + parsing to epic
    ├── structure.md          # epic decomposition into tasks
    ├── sync.md               # GitHub sync, progress comments, close, merge
    ├── execute.md            # issue analysis + parallel agent launch
    ├── track.md              # status, standup, search, next, blocked
    ├── conventions.md        # file formats, frontmatter schemas, git rules
    └── scripts/              # 14 bash scripts (status.sh, standup.sh, etc.)
```

### Generated project files

- `.claude/prds/` — Product Requirements Documents
- `.claude/epics/<feature>/` — Epic + task files
- GitHub Issues — created via `gh` CLI

### State location

- **Repo-local**: `.claude/prds/`, `.claude/epics/`
- **GitHub**: Issues, PRs (requires `gh` CLI and GitHub repo)

### GitHub dependency

**Yes — hard dependency**. CCPM requires `gh` CLI installed and authenticated, and the repo must be on GitHub. This is not configurable.

### Claude Code native

**Partial**. CCPM is an Agent Skill (agentskills.io). It does NOT use the Plugin system or commit subagents to `.claude/agents/`. One SKILL.md orchestrates everything.

### RTK overlap

**Medium overlap**. Both manage `.claude/` structure. Key differences:
- CCPM is GitHub-native; RTK is git-provider-agnostic
- CCPM's scope is project management (PRDs, issues, epics); RTK's scope is agent role templates
- CCPM does not manage `.claude/agents/` files — it uses a single skill to orchestrate

**Verdict**: Reference for skill-based orchestration and worktree agent patterns. RTK must NOT duplicate CCPM's issue/epic management or add a GitHub dependency.

---

## 2. Superpowers

**GitHub**: `https://github.com/obra/superpowers`  
**Language**: Multi-harness (JavaScript, Shell, Python per target)  
**License**: MIT (plugin.json confirmed)  
**Review method**: Source inspection trial (executed — cloned repo, read plugin.json and skills directory)

### What it is

Superpowers is an official Claude Code marketplace plugin that extends Claude Code with 15+ named skills across multiple AI coding harnesses. It is listed on the official Claude Code plugin marketplace.

Its primary value proposition is skill injection — each skill teaches Claude how to perform a specific workflow.

### Install method

```bash
# Via official Claude Code marketplace (primary path)
/plugin install superpowers@claude-plugins-official

# Also available for: Codex CLI, Cursor, OpenCode, GitHub Copilot CLI, Gemini CLI
```

### Observed plugin structure (source inspection — executed)

```
superpowers/
├── .claude-plugin/
│   └── plugin.json          # name=superpowers, version=5.0.7, author=Jesse Vincent
├── .cursor-plugin/plugin.json
├── .codex/INSTALL.md
├── .opencode/
├── CLAUDE.md
├── GEMINI.md
├── skills/                  # 14 skill directories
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

**plugin.json frontmatter** (observed):
```json
{
  "name": "superpowers",
  "description": "Core skills library for Claude Code: TDD, debugging, collaboration patterns...",
  "version": "5.0.7",
  "author": {"name": "Jesse Vincent", "email": "jesse@fsck.com"}
}
```

### Named skills (15 confirmed from README)

`test-driven-development`, `systematic-debugging`, `verification-before-completion`, `brainstorming`, `writing-plans`, `executing-plans`, `dispatching-parallel-agents`, `requesting-code-review`, `receiving-code-review`, `using-git-worktrees`, `finishing-a-development-branch`, `subagent-driven-development`, `writing-skills`, `using-superpowers` (+ 1 unlisted in README)

### Generated files

- No persistent state files generated in the target project
- No `.claude/agents/` files created — skills only
- Plugin state lives at the user-level plugin installation directory, not in the project repo

### State location

Skills loaded from plugin installation directory (user-level, not repo-level). No `.claude/` project-directory modifications.

### GitHub dependency

**No**. Superpowers does not require `gh` CLI or GitHub-specific APIs.

### Claude Code native

**Yes — fully native**. Listed on official Claude Code plugin marketplace. `.claude-plugin/plugin.json` confirmed.

### RTK overlap

**Low-medium overlap**. Superpowers teaches Claude skills (how to review code, write tests); RTK pre-authors agent role identities (who is the reviewer, who is the implementer). They are **complementary**, not competing.

**Verdict**: Superpowers is the reference implementation for official plugin distribution and zero-dep philosophy. RTK should follow the same `/plugin install teamkit@marketplace` distribution model. Superpowers does NOT solve the role template management problem RTK addresses.

---

## 3. cc-sdd — Spec-Driven Development for Claude Code

**GitHub**: `https://github.com/pdoronila/cc-sdd`  
**Language**: Shell 100%  
**License**: No explicit license ("adapt and modify freely")  
**Review method**: Source inspection trial (executed — cloned repo, read install script and agent files)

### What it is

cc-sdd is a spec-driven development workflow tool that installs 3 specialised agents and 5 slash commands into a project's `.claude/` directory. It is explicitly **hook-free** by design — prevents interference with other developers' workflows.

The workflow implements EARS-format (Easy Approach to Requirements Syntax) requirements generation through a 5-command cycle:
1. `/cc-sdd/spec` — master orchestrator (runs all phases)
2. `/cc-sdd/requirements` — EARS-format requirements generation
3. `/cc-sdd/design` — technical architecture document
4. `/cc-sdd/task` — development task breakdown
5. `/cc-sdd/start-task` — integrate specs into todo planning

### Install method

```bash
# One-line install (requires internet access at install time)
curl -sSL https://raw.githubusercontent.com/pdoronila/cc-sdd/refs/heads/main/quick-install.sh | bash
```

### Observed install behavior (source inspection — executed)

The `quick-install.sh` (full content read) performs:
1. Creates `mkdir -p .claude/commands/cc-sdd specs`
2. Downloads 5 command files to `.claude/commands/cc-sdd/`
3. Creates `mkdir -p .claude/agents`
4. Downloads 3 agent files to `.claude/agents/`
5. Downloads/merges `.claude/settings.local.json` (merges permissions if `jq` available, otherwise overwrites)
6. Preserves existing CLAUDE.md if present

**No rollback, no manifest, no version tracking.** Files are orphaned from upstream immediately after install.

### Observed agent frontmatter (executed)

```yaml
# requirements-specialist.md
---
name: requirements-specialist
description: Expert in creating EARS-format software requirements. Use for requirements gathering, analysis, and documentation.
tools: Read, Grep, Glob, Write, WebSearch
color: Blue
---
```

```yaml
# task-planner.md
---
name: task-planner
description: Development task breakdown specialist. Creates actionable tasks from requirements and design.
tools: Read, Grep, Glob, Write, Bash(git:*)
color: Yellow
---
```

### Observed settings.local.json (executed)

```json
{
  "permissions": {
    "allow": ["spec-init", "spec-validate", "spec-work", "spec-done", "spec-feat", "Bash(ls:*)"],
    "deny": []
  },
  "hooks": {
    "PostToolUse": [
      {"matcher": "Write", "hooks": [{"type": "command", "command": "echo 'File updated: $CLAUDE_FILE_PATHS' >> .claude/activity.log"}]}
    ]
  }
}
```

**Note**: Despite marketing itself as "hook-free", cc-sdd DOES install a PostToolUse hook via settings.local.json.

### Generated project files

```
.claude/
├── PROJECT_STATE.md          # workflow status tracking
├── WORKFLOW_CONTEXT.md       # agent coordination context
├── agents/
│   ├── requirements-specialist.md
│   ├── design-architect.md
│   └── task-planner.md
├── commands/cc-sdd/
│   ├── spec.md, requirements.md, design.md, task.md, start-task.md
└── settings.local.json
specs/
├── REQUIREMENTS.md
├── DESIGN.md
└── TASK.md
CLAUDE.md
```

### State location

- **Repo-local**: `.claude/PROJECT_STATE.md`, `.claude/WORKFLOW_CONTEXT.md`, `specs/`
- **No external services required**

### GitHub dependency

**No**. cc-sdd uses git for commit operations but does not require `gh` CLI.

### Claude Code native

**Partial**. Installs into `.claude/agents/` and `.claude/commands/` (Claude Code native locations), but does not use the Plugin system.

### RTK overlap

**High overlap on agent file management**. cc-sdd is the closest existing project to RTK:
- Installs agent files into `.claude/agents/` ✅
- Installs command files into `.claude/commands/` ✅
- Has a clear install script ✅

Key differences:
- cc-sdd's scope is spec-driven development (requirements → design → tasks); RTK's scope is agent role templates (reviewer, implementer, orchestrator, etc.)
- cc-sdd has no upgrade, diff, or uninstall lifecycle — files are orphaned at install
- cc-sdd's hook-free claim is contradicted by its observed settings.local.json

**Verdict**: cc-sdd proves the `.claude/agents/` + `.claude/commands/` install pattern is viable and team-friendly. RTK should adopt this same file placement strategy. RTK adds what cc-sdd lacks: versioned upgrades, diffs, and uninstall.

---

## 4. BMAD-METHOD

**GitHub**: `https://github.com/bmad-code-org/BMAD-METHOD`  
**Language**: JavaScript 88.4%, Python 4.6%, Shell 1.1%  
**License**: MIT  
**Review method**: Source-only review (README + directory listing)

### What it is

BMAD-METHOD ("Build More Architect Dreams") is a comprehensive AI-driven agile development framework. It provides 12+ specialised agent personas (PM, Architect, Developer, UX, etc.), 34+ workflow templates, and 5 optional modules. It is listed on the official Claude Code plugin marketplace.

### Install method

```bash
# Interactive install (requires Node.js 20+ + Python 3.10+ + uv)
npx bmad-method install

# Non-interactive (CI/CD):
npx bmad-method install --directory /path/to/project --modules bmm --tools claude-code --yes
```

### Generated files

Based on repo directory listing (`.claude-plugin/` directory present):
- `.claude-plugin/` — plugin manifest
- Agent files for 12+ personas
- Workflow template files (34+)
- Module-specific configuration

### State location

- **Repo-local**: installed into project directory (paths depend on module selection)
- **NPM**: distributed as `bmad-method` npm package

### GitHub dependency

**No**. Works with any git repository.

### Claude Code native

**Yes — fully native**. `.claude-plugin/` directory present. Listed on official Claude Code plugin marketplace.

### RTK overlap

**Medium overlap**. BMAD does what RTK proposes — installs curated agent personas — but at far greater scale and complexity:
- BMAD requires Node.js 20+ + Python 3.10+ + uv; RTK targets shell-only
- BMAD is a full development methodology; RTK is a minimal template injector
- BMAD's `--set key=value` CLI pattern is a useful reference for RTK's CLI design
- BMAD has no explicit diff/upgrade CLI (reinstall = overwrite)

**Verdict**: BMAD-METHOD is the strongest evidence that curated agent persona bundles have product-market fit. RTK should be the minimal tool that lets teams define and manage their own persona sets without adopting the full BMAD methodology.

---

## 5. claude-code-harness

**GitHub**: `https://github.com/Chachamaru127/claude-code-harness`  
**Language**: Shell 37.5%, Go 34.8%, JavaScript 16.3%, TypeScript 9.9%  
**License**: MIT  
**Review method**: Source-only review

### What it is

claude-code-harness (Hokage v4) is a development lifecycle harness with a Go-native guardrail engine. Its core value is runtime safety enforcement — a Go binary intercepts every tool call Claude makes and applies 13 declarative guardrail rules (R01–R13) with sub-10ms response time.

The harness implements a 5-verb workflow: Setup → Plan → Work → Review → Release, delivered via Claude Code skills.

### Install method

```bash
# Via Claude Code plugin marketplace
/plugin install claude-code-harness@marketplace
```

### Generated files

- `.claude-plugin/` — plugin manifest
- Plugin-bundled skills for each workflow verb
- Optional project-level agent files

### State location

- Plugin-level: skills run from plugin install directory
- Project-level: agent files optionally committed

### GitHub dependency

**No**. Works with any git repository.

### Claude Code native

**Yes — fully native**. Listed on official Claude Code plugin marketplace.

### RTK overlap

**Low overlap**. The harness is a runtime safety system; RTK is static template management. Their "validate" steps address different concerns:
- Harness `validate`: intercept and block unsafe tool calls at runtime
- RTK `validate`: check frontmatter YAML against the official subagent schema at author time

**Verdict**: Reference for the doctor/diagnostic command pattern and JSON schema design. RTK should NOT build a guardrail engine — that's a solved problem.

---

## 6. OpenSpec

**GitHub**: `https://github.com/Fission-AI/OpenSpec` (canonical)  
**Website**: `https://openspec.dev`  
**Package**: `npm install -g @fission-ai/openspec@latest`  
**Language**: TypeScript 98.9%  
**License**: Open source (MIT per openspec.dev)  
**Review method**: Source-only review (README + openspec.dev)

### What it is

OpenSpec is a lightweight spec-driven development framework by Fission AI. It is language-agnostic, requires no API keys, and has no MCP dependency. It supports 25+ AI coding tools including Claude Code.

The OpenSpec workflow:
1. `/opsx:propose` — create a new change proposal
2. `/opsx:apply` — apply the spec to implementation
3. `/opsx:archive` — archive completed changes
4. `/opsx:onboard` — onboard the agent to the project
5. Additional: `/opsx:new`, `/opsx:continue`, `/opsx:ff`, `/opsx:verify`, `/opsx:bulk-archive`

### Install method

```bash
npm install -g @fission-ai/openspec@latest
# Then in project root:
openspec init
# To update agent instructions:
openspec update
```

### Generated files

```
openspec/
└── changes/
    └── <feature-name>/
        ├── proposal.md         # change proposal
        ├── specs/              # requirement specs
        ├── design.md           # technical design
        └── tasks.md            # task breakdown
    └── archive/                # archived completed changes
```

**OpenSpec does NOT write to `.claude/` directory** — all state lives under `openspec/`.

### State location

- **Repo-local**: `openspec/changes/<feature>/` — version-controllable
- **No external services required**

### GitHub dependency

**No**.

### Claude Code native

**Partial**. Claude Code is listed as a supported tool (`/opsx:*` slash commands work in Claude Code). However, OpenSpec does not use the `.claude-plugin/` or `.claude/agents/` native format — it operates at the project-file level.

### RTK overlap

**Low overlap**. OpenSpec is a spec-driven workflow tool (what to build, captured in `openspec/` files). RTK is an agent role template manager (who is doing the building, defined in `.claude/agents/` files). They address orthogonal concerns and can coexist.

**Verdict**: Reference for the workspace-separation principle (keep project state out of `.claude/`). RTK should follow a similar convention. No conflict with OpenSpec's workflow.

---

## 7. Spec Kit

**GitHub**: `https://github.com/github/spec-kit` (canonical, maintained by GitHub)  
**CLI**: `specify` (installed via uv or pipx)  
**Language**: Python 92.2%, Shell 4.1%, PowerShell 3.7%  
**License**: MIT  
**Latest release**: v0.8.5 (as of research session)  
**Review method**: Source-only review (README + extension catalog)

### What it is

Spec Kit is an open-source toolkit by GitHub (the company) for Spec-Driven Development. It provides a `specify` CLI that generates a `.specify/` directory in the project, installs slash commands for the development lifecycle, and supports 30+ AI coding agent integrations including Claude Code.

Core commands: `/speckit.constitution`, `/speckit.specify`, `/speckit.plan`, `/speckit.tasks`, `/speckit.implement`, `/speckit.clarify`, `/speckit.analyze`, `/speckit.checklist`

### Install method

```bash
# Option 1: Persistent install (recommended)
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@v0.8.5

# Option 2: One-time run
uvx --from git+https://github.com/github/spec-kit.git@v0.8.5 specify init . --integration copilot

# Initialize in project:
specify init . --integration copilot
# Upgrade:
uv tool install specify-cli --force --from git+https://github.com/github/spec-kit.git@v0.8.5
```

**Prerequisites**: Python 3.11+, uv or pipx, git.

### Generated files

```
.specify/
├── templates/                  # SDD workflow templates
├── extensions/
│   └── templates/              # extension templates (added via specify extension add)
├── presets/
│   └── templates/              # preset templates (added via specify preset add)
└── templates/overrides/        # project-local overrides
```

**Extension/preset writes to `.claude/commands/`**: When running `specify extension add <name>`, command files are written into agent directories (e.g., `.claude/commands/`). This is the mechanism by which Spec Kit injects Claude Code slash commands.

### Generated `.claude/` content (via extension install)

```bash
specify extension add spec-kit-squad      # installs Squad Bridge extension
# → writes command files to .claude/commands/spec-kit-squad/
specify extension add superpowers-bridge  # Superpowers integration
# → writes command files to .claude/commands/superpowers-bridge/
```

### State location

- **Repo-local**: `.specify/` — version-controllable
- **No external services required** (by default)

### GitHub dependency

**No** (by default). Some extensions integrate with GitHub Issues, but the core tool is git-agnostic.

### Claude Code native

**Partial**. Spec Kit uses the `specify` CLI (not a CC plugin), but it writes to `.claude/commands/` when extensions are installed. Has its own AGENTS.md for Copilot agent mode.

### Community extension ecosystem

60+ community extensions available via `specify extension search`. Notable extensions relevant to RTK:
- `spec-kit-squad` — Squad Bridge (team agent workflow)
- `spec-kit-worktree` — Worktree Isolation
- `spec-kit-maqa-ext` — Coordinator → feature → QA agent workflow
- `superpowers-bridge` — integrates obra/superpowers skills

### RTK overlap

**Low-medium overlap**. Spec Kit manages the specification lifecycle (what to build). RTK manages agent role templates (who builds it). They are complementary. The main overlap is that Spec Kit extensions can write to `.claude/commands/` — RTK writes to `.claude/agents/`. Different directories, no conflict.

**Verdict**: Reference for the Python CLI approach (uv-based install, versioned releases). Spec Kit's extension ecosystem demonstrates the community demand for composable tooling around AI development workflows. RTK is a different tool addressing a different problem.

---

## Evidence Summary

All reviews conducted via GitHub README fetch and/or source inspection. No projects were installed into a live Claude Code session.

| Project | Review method | Writes `.claude/agents/`? | Writes `.claude/commands/`? | External service required? |
|---|---|---|---|---|
| CCPM | Source-only | ❌ | ❌ | GitHub (gh CLI) |
| Superpowers | Source inspection (executed) | ❌ | ❌ | None |
| cc-sdd | Source inspection (executed) | ✅ (3 agents) | ✅ (5 commands) | None |
| BMAD-METHOD | Source-only | ✅ (12+ personas) | ✅ | None |
| claude-code-harness | Source-only | ✅ (optional) | ✅ | None |
| OpenSpec | Source-only | ❌ | ❌ | None |
| Spec Kit | Source-only | ❌ | ✅ (via ext install) | None |

*All star counts collected during research session — included for scale reference only, not as decision criteria.*
