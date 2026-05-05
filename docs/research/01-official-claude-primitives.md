# Official Claude Code Primitives

**Purpose**: Document each Claude Code primitive — what it solves, what it doesn't, schema/file structure, storage location, and how RTK should or should not reuse it.

**Evidence sources**: Official docs fetched from `code.claude.com` during this research session. URLs inline per primitive.

---

## 1. Subagents

**Official doc**: `https://code.claude.com/docs/en/sub-agents`

### What it solves

Subagents let you pre-author a specialised Claude instance as a Markdown file. Claude Code will automatically surface it when the description matches the user's intent, or you can invoke it explicitly. The file body becomes the system prompt; YAML frontmatter controls everything else.

### What it does NOT solve

- No lifecycle management — there is no `init`, `upgrade`, or `uninstall` command built in.
- No per-repo injection — if you want a subagent in every clone of a repo, you must commit `.claude/agents/` yourself or script distribution. There is no project-level "install from template" mechanism.
- No dependency validation — nothing checks that required tools (`gh`, `docker`, etc.) are present before the agent runs.
- No team manifest — you cannot declare "this project uses agents A, B, and C" in a single authoritative file.

### File structure

Files live at one of the following (searched in priority order):

| Location | Scope |
|---|---|
| Managed settings (enterprise) | Workspace-wide, admin-controlled |
| `--agents` CLI flag path | Session-specific override |
| `.claude/agents/*.md` | Project-local (committed to repo) |
| `~/.claude/agents/*.md` | User-global |
| `<plugin>/agents/*.md` | Plugin-bundled |

Plugin-bundled subagents do **not** support `hooks`, `mcpServers`, or `permissionMode`.

### YAML frontmatter schema (all fields)

```yaml
---
name: my-agent          # required; identifier used for explicit invocation
description: "..."      # required; used for auto-routing; supports dynamic context
tools: [Bash, Read]     # optional; restrict available tools
disallowedTools: [...]  # optional; blacklist specific tools
model: sonnet           # optional; sonnet|opus|haiku|<full-model-id>|inherit
permissionMode: default # optional; default|acceptEdits|auto|dontAsk|bypassPermissions|plan
maxTurns: 10            # optional; integer; cap autonomous run length
skills: [skill-a]       # optional; list of skills to load
mcpServers:             # optional; MCP server overrides
hooks:                  # optional; agent-specific hook configuration
memory:                 # optional; user|project|local → memory directories
background: false       # optional; run as background service
effort: medium          # optional; low|medium|high
isolation: worktree     # optional; run in isolated git worktree
color: "#ff6b6b"        # optional; UI colour
initialPrompt: "..."    # optional; pre-populated first turn
---
```

The file body (below the frontmatter) is the system prompt.

### How RTK should reuse this

RTK is fundamentally a subagent template manager. The `.claude/agents/*.md` mechanism is the core RTK output. RTK's role is:

1. **init**: copy curated role files (reviewer, implementer, etc.) into `.claude/agents/`
2. **edit**: modify frontmatter fields (model, maxTurns, permissionMode) in existing files
3. **validate**: parse YAML frontmatter against the schema above, check for required fields
4. **diff**: compare the installed files against the upstream template versions
5. **upgrade**: overwrite body + frontmatter while preserving user edits to designated fields
6. **uninstall**: remove managed files from `.claude/agents/`

RTK does NOT define when agents run or how they communicate — that's Claude Code's job.

---

## 2. Skills

**Official doc**: `https://code.claude.com/docs/en/skills`

### What it solves

Skills are reusable, slash-command-invokable units of system prompt + tool configuration. They follow the `agentskills.io` open standard. A skill lives in a `<skill-name>/SKILL.md` file and is invoked with `/skill-name`. Skills can pre-process dynamic context via backtick-command syntax **at load time**, not at inference time.

### What it does NOT solve

- No lifecycle management (same as subagents).
- No dependency checking.
- Skills are **not** agents — they inject context and tool lists, but do not spawn separate context windows.

### File structure

| Location | Scope |
|---|---|
| Enterprise config | Workspace-wide |
| `~/.claude/skills/<name>/SKILL.md` | User-global |
| `.claude/skills/<name>/SKILL.md` | Project-local |
| `<plugin>/skills/<name>/SKILL.md` | Plugin-bundled (namespaced as `/plugin-name:skill-name`) |

### YAML frontmatter schema

```yaml
---
name: skill-name                    # required
description: "..."                  # required
disable-model-invocation: false     # true = zero-cost CLI, no context load
user-invocable: true                # whether users can invoke directly
allowed-tools: [Bash, Read]         # restrict tools for this skill
model: inherit                      # model override
effort: medium                      # low|medium|high
context: fork                       # fork = runs in a subagent context window
agent: agent-name                   # use a specific agent for this skill
hooks:                              # skill-specific hooks
paths: [src/]                       # auto-include file paths
shell: bash                         # shell for backtick commands
argument-hint: "<arg>"              # hint shown in autocomplete
arguments:                          # argument schema
when_to_use: "..."                  # guidance for auto-invocation
---
```

Dynamic context injection (backtick syntax, preprocessing only):
```
`cat CLAUDE.md`           # injects file content at load time
`git log --oneline -5`    # injects recent commits
```

### How RTK should reuse this

RTK's `spawn-prompt` lifecycle step can be implemented as a skill (e.g., a `teamkit` skill that generates the system prompt for a given role). The skill approach is preferable to a standalone subagent for short one-shot generation tasks because it doesn't consume a full context window.

For RTK distribution, bundling the skill inside a plugin (see §4) is the recommended path.

---

## 3. Hooks

**Official doc**: `https://code.claude.com/docs/en/hooks`

### What it solves

Hooks let you run arbitrary code (shell, HTTP, MCP tool, prompt, or agent) in response to Claude Code lifecycle events. They are defined in `.claude/settings.json` (project) or `~/.claude/settings.json` (user). Exit code 2 blocks the operation that triggered the hook.

### What it does NOT solve

- Hooks are **not** committed as standalone files — they're embedded in `settings.json` JSON.
- No template or installer support — hooks must be manually added to settings.
- Plugin-bundled subagents cannot use hooks (only the top-level plugin `hooks/hooks.json` can).

### All 30+ hook events (as of documentation fetch)

| Category | Events |
|---|---|
| Session | SessionStart, Setup, InstructionsLoaded, SessionEnd |
| User input | UserPromptSubmit, UserPromptExpansion |
| Tool execution | PreToolUse, PermissionRequest, PostToolUse, PostToolUseFailure, PostToolBatch, PermissionDenied |
| Notifications | Notification |
| Subagents | SubagentStart, SubagentStop |
| Tasks | TaskCreated, TaskCompleted |
| Stop | Stop, StopFailure |
| Teammates | TeammateIdle |
| Config | ConfigChange, CwdChanged, FileChanged |
| Worktrees | WorktreeCreate, WorktreeRemove |
| Compaction | PreCompact, PostCompact |
| Elicitation | Elicitation, ElicitationResult |

### Handler types

| Type | Use case |
|---|---|
| `command` | Run a shell command |
| `http` | POST to an HTTP endpoint |
| `mcp_tool` | Call an MCP tool |
| `prompt` | Inject additional prompt context |
| `agent` | Spawn a subagent |

### Settings.json structure

```json
{
  "hooks": {
    "SessionStart": [
      {
        "type": "command",
        "command": "bash $CLAUDE_PROJECT_DIR/.claude/teamkit/bin/validate-roles.sh"
      }
    ],
    "PreToolUse": [
      {
        "type": "command",
        "command": "/usr/local/bin/harness-guardrail",
        "matcher": { "tool_name": "Bash" }
      }
    ]
  }
}
```

`$CLAUDE_PROJECT_DIR` — environment variable pointing to the repo root, usable in hook commands.

### How RTK should reuse this

RTK's `validate` lifecycle step can be triggered via a `SessionStart` hook that runs the role-validator script. However, RTK should NOT inject hooks automatically — hooks live in `settings.json`, which users may already have customised. The recommended approach is to print the hook snippet and let the user add it manually, or to provide it as an optional `--with-hooks` flag during `init`.

---

## 4. Plugins

**Official doc**: `https://code.claude.com/docs/en/plugins`

### What it solves

Plugins are distributable bundles of skills, agents, commands, hooks, MCP servers, and settings. They install via `/plugin install name@marketplace`. A plugin manifest (`plugin.json`) declares metadata; the actual components sit at the plugin root directory (NOT inside `.claude-plugin/`).

### What it does NOT solve

- Plugins are marketplace-distributed — there is no "local repo plugin" install path by default (though `--plugin-dir ./my-plugin` works for development).
- Plugin-bundled subagents lose `hooks`, `mcpServers`, and `permissionMode` support.
- No per-plugin version pinning from the marketplace (you get latest).

### Directory structure

```
my-plugin/
├── .claude-plugin/
│   └── plugin.json          # manifest (name, description, version, author)
├── skills/                  # skills (namespaced as /plugin-name:skill-name)
├── agents/                  # subagent files
├── commands/                # slash commands
├── hooks/
│   └── hooks.json           # hook configuration
├── .mcp.json                # MCP server definitions
├── .lsp.json                # LSP server definitions
├── monitors/
│   └── monitors.json        # monitor configuration
├── bin/                     # binary executables
└── settings.json            # default settings
```

### plugin.json schema

```json
{
  "name": "my-plugin",
  "description": "What this plugin does",
  "version": "1.0.0",
  "author": "Your Name"
}
```

### Install methods

| Method | Use case |
|---|---|
| `/plugin install name@marketplace` | Production install from marketplace |
| `--plugin-dir ./my-plugin` | Development/local use |

### Namespace

Skills in plugins are accessed as `/plugin-name:skill-name`.

### How RTK should reuse this

If RTK is to be distributed widely, packaging it as a plugin is the most user-friendly approach (single `/plugin install teamkit@marketplace` command). The plugin would bundle:
- `agents/` — the curated role templates
- `skills/teamkit/SKILL.md` — the team kit management skill
- `hooks/hooks.json` — optional validation hooks
- `bin/teamkit` — the lifecycle CLI (if compiled)

For repo-local use only, a simpler copy-to-`.claude/agents/` approach (no plugin) is viable and removes the marketplace dependency.

---

## 5. Agent Teams

**Official doc**: `https://code.claude.com/docs/en/agent-teams`

### What it solves

Agent Teams is an **experimental** feature (requires `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` env var) that enables a team lead + teammates model with a shared task list and mailbox. Each teammate runs in its own context window. Communication happens via the `SendMessage` tool and shared task list.

### What it does NOT solve

**CRITICAL**: "There is no project-level equivalent of the team config... a file like `.claude/teams/teams.json` in your project directory is not recognized as configuration."

Teams are **runtime-only** — the team config is auto-generated and overwritten on every state update. You cannot commit a team configuration to a repo and have it auto-loaded.

### Runtime state locations

| Path | Contents |
|---|---|
| `~/.claude/teams/{team-name}/config.json` | Team configuration (runtime-only; do NOT hand-edit) |
| `~/.claude/tasks/{team-name}/` | Shared task list |

These paths are user-home-relative, not repo-relative. This means teams do not travel with the repo.

### Architecture constraints

- Team lead = orchestrates and delegates
- Teammates = each has its own full context window (cost implications)
- Communication: `SendMessage` tool + mailbox + shared task list
- Teammates do NOT inherit `skills` or `mcpServers` from the spawning agent's frontmatter — they load skills from project/user settings normally
- No project-level team file: `.claude/teams/teams.json` is **NOT** recognized

### Quality gates via hooks (for teams)

| Hook | Can block | Use for |
|---|---|---|
| `TeammateIdle` | Yes (exit 2 = keep working) | Keep teammate working |
| `TaskCreated` | Yes (exit 2 = block creation) | Enforce task naming/format |
| `TaskCompleted` | Yes (exit 2 = block completion) | Enforce tests pass before closing |

### How RTK relates to Agent Teams

**RTK is a Foundation/runtime target for Agent Teams — not a replacement.**

The connection:
- RTK manages `.claude/agents/*.md` files (pre-authored, repo-committed, version-controlled)
- When a user launches an Agent Team, they reference those subagent definitions by name
- RTK's curated role files (reviewer, implementer, orchestrator, etc.) become the building blocks for runtime teams
- RTK's `spawn-prompt` command generates the runtime invocation prompt for a team composition

**What RTK does NOT do**: Edit `~/.claude/teams/` runtime config. That path is managed entirely by the Claude Code runtime. RTK operates only on repo-local `.claude/agents/` files.

---

## Summary Table

| Primitive | File location | Lifecycle mgmt | Repo-committable | RTK relevance |
|---|---|---|---|---|
| **Subagents** | `.claude/agents/*.md` | None | ✅ Yes | **Core output** — RTK manages these files |
| **Skills** | `.claude/skills/<name>/SKILL.md` | None | ✅ Yes | **Distribution** — RTK skill for `teamkit` management |
| **Hooks** | `.claude/settings.json` | None | ✅ Yes (in settings) | **Optional** — validation hook on SessionStart |
| **Plugins** | `.claude-plugin/plugin.json` + components | `/plugin install` | ✅ Yes | **Distribution** — bundle RTK as a plugin |
| **Agent Teams** | `~/.claude/teams/` (runtime) | Runtime-only | ❌ No | **Foundation/runtime target** — RTK generates spawn prompts; never edits `~/.claude/teams` |

---

*Research collected: official docs pages fetched 2025. All field names verified against fetched HTML.*
