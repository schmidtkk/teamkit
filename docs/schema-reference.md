# RTK Agent Frontmatter Schema Reference

The RTK agent frontmatter schema (`src/schema/agent-frontmatter.json`) defines the
minimum-safe-subset of fields that Repo Team Kit generates into `.claude/agents/team-*.md`
template files.

`src/validate.py` implements only the subset of JSON Schema validation required by the
current RTK schema. It is not a general-purpose JSON Schema engine.

Validation is designed for RTK-generated `team-*.md` templates. It is not intended to
validate arbitrary user-authored Claude subagents.

---

## Supported Fields

| Field | Type | Required | Description |
|---|---|---|---|
| `name` | string | **yes** | Agent identifier. Must match the filename stem (`team-<name>.md`). Follow the `team-*` naming convention. |
| `description` | string | **yes** | One-sentence description shown in agent selection. |
| `tools` | string[] | **yes** | Non-empty list of tools this agent may use. |
| `disallowedTools` | string[] | no | Tools explicitly blocked for this agent. |
| `model` | string | no | Model shorthand (`sonnet`, `opus`, `haiku`, `inherit`) or full `claude-*` model ID. |
| `permissionMode` | string | no | One of `default`, `plan`, `acceptEdits`, `auto`, `dontAsk`, `bypassPermissions`. See table below. |
| `role` | string | no | Human-readable role label (e.g. `coordinator`, `reviewer`, `implementer`). Free string — no enum. |
| `templateVersion` | string | no | Semver string of the RTK template that generated this file (e.g. `1.0.0`). |

---

## Required Fields

All three of the following **must** be present and non-empty:

- `name` — must be non-empty string
- `description` — must be non-empty string
- `tools` — must be a list with at least one item

---

## Validation Behaviour

The validator (`src/validate.py`) applies the following rules:

1. **Required field check** — Missing or blank `name`, `description`, or `tools` is an error.
2. **Non-empty tools list** — `tools: []` (empty list) is an error. At least one tool is required.
3. **Unknown field check** — Any field not listed in the table above is an **error** (`additionalProperties: false`). This guards against stale fields from the full Claude Code spec (e.g. `maxTurns`, `effort`, `color`, `background`) leaking into RTK-managed templates.
4. **Tool name validation** — Every entry in `tools` and `disallowedTools` must be one of the 17 recognised Claude Code tool names:
   `Agent`, `Bash`, `Computer`, `Edit`, `Glob`, `Grep`, `LS`, `MultiEdit`, `NotebookEdit`, `NotebookRead`, `Read`, `Task`, `TodoRead`, `TodoWrite`, `WebFetch`, `WebSearch`, `Write`
5. **Model validation** — `model` must be one of the shorthand aliases (`sonnet`, `opus`, `haiku`, `inherit`) or a string beginning with `claude-`.
6. **`permissionMode` validation** — Must be one of the six supported values:

   | Value              | Category         |
   |--------------------|------------------|
   | `default`          | common / safe    |
   | `plan`             | common / safe    |
   | `acceptEdits`      | semi-automatic   |
   | `auto`             | semi-automatic   |
   | `dontAsk`          | semi-automatic   |
   | `bypassPermissions`| dangerous        |

   An unrecognised value is an error.

7. **`permissionMode: bypassPermissions` advisory** — Not an error, but the validator emits a **warning**. `bypassPermissions` skips all confirmation prompts. Only use it in explicitly sandboxed environments where you accept full responsibility for automated actions.
8. **`templateVersion` format** — Must match semver pattern `\d+\.\d+\.\d+`. E.g. `1.0.0` passes; `v1.0` fails.
9. **Name/filename convention** — The `name` field must match the filename stem. If a file named `team-reviewer.md` declares `name: team-qa`, that is an error.

### Error Message Format

Error messages use the following formats to make them easy to grep and parse:

```
Missing required field: name
Missing required field: tools (must be a non-empty list)
Unknown frontmatter field: effort
Invalid tools[0]: 'FakeTool' — expected one of [...]
Invalid model: 'gpt-5-turbo' — expected one of [sonnet, opus, haiku, inherit] OR matches /^claude-/
Filename/name mismatch: file team-reviewer.md declares name: team-qa (file should be named team-qa.md)
```

---

## Intentionally Excluded Fields

The RTK schema is a deliberate **minimum-safe-subset**, not a full copy of the
Claude Code agent specification.

The following runtime-heavy fields are intentionally excluded from the RTK schema:

  `maxTurns`, `skills`, `mcpServers`, `hooks`, `memory`, `background`,
  `effort`, `isolation`, `color`, `initialPrompt`

These fields belong to the Claude Agent Teams runtime layer, not to repo-local
team template definitions.

Full exclusion table:

| Field | Reason excluded |
|---|---|
| `maxTurns` | Runtime behaviour — not a template concern |
| `effort` | Runtime behaviour — not a template concern |
| `color` | UI display preference — not needed in generated templates |
| `background` | Runtime toggle — managed by the Claude Code runtime, not RTK |
| `isolation` | Runtime toggle — managed by the Claude Code runtime, not RTK |
| `initialPrompt` | System-prompt content belongs in the markdown body, not frontmatter |
| `skills` | Repo-local skills path — injected at install time, not template time |
| `mcpServers` | MCP server config — managed outside RTK scope |
| `hooks` | Lifecycle hook config — managed outside RTK scope |
| `memory` | Memory settings — managed outside RTK scope |

If a frontmatter file produced by RTK contains any of these fields, the validator
will reject it with an "Unknown frontmatter field" error. This is intentional: it
prevents RTK from silently propagating fields that require runtime configuration
decisions outside its scope.

---

## Relationship to Claude Subagents

RTK-generated `team-*.md` files are Claude Code subagent templates. When Claude
Code reads a `.claude/agents/` directory, it loads the YAML frontmatter to
configure the subagent (tools, model, permissionMode) and uses the markdown body
as the system prompt.

The RTK schema covers only the fields that RTK can safely generate from a template
without knowing the runtime environment. The full Claude Code agent spec supports
additional fields for advanced runtime configuration — those fields are out of scope
for RTK.

---

## Why RTK Does Not Manage Agent Teams Runtime Config

Claude Code has a separate concept called "Agent Teams" stored at `~/.claude/teams`.
Agent Teams are runtime configuration that wire subagents together into orchestration
workflows. **RTK never reads or writes `~/.claude/teams`.**

RTK's scope is limited to:
- Template initialisation (generating `.claude/agents/team-*.md` files)
- Template validation (checking those files against this schema)
- Manifest tracking (recording which files RTK manages)
- Upgrade and uninstall dry-runs (diffing templates against newer versions)

Any Agent Teams runtime setup is the responsibility of the developer or a separate
tool. RTK makes no assumptions about which runtime orchestration pattern will be
used with the templates it generates.
