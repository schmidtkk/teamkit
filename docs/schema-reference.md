# RTK Agent Frontmatter Schema Reference

The RTK agent frontmatter schema (`src/schema/agent-frontmatter.json`) defines the
**Claude Code-loadable subset** of fields that Repo Team Kit generates into
`.claude/agents/team-*.md` template files.

The schema is intentionally restricted to the four fields Claude Code's
project-local subagent loader actually accepts. Anything else — including RTK
protocol metadata such as `disallowedTools`, `permissionMode`, `role` — would
either be ignored or cause silent rejection of the agent file. RTK's protocol
metadata lives in the `.claude/teamkit/team.config.json` sidecar instead. See
[GitHub issue #1](https://github.com/schmidtkk/teamkit/issues/1) for the full
context behind this restriction.

`src/validate.py` implements only the subset of JSON Schema validation required
by the current RTK schema. It is not a general-purpose JSON Schema engine.

Validation is designed for RTK-generated `team-*.md` templates. It is not
intended to validate arbitrary user-authored Claude subagents.

---

## Supported Fields

| Field | Type | Required | Description |
|---|---|---|---|
| `name` | string | **yes** | Agent identifier. Must match the filename stem (`team-<name>.md`). Follow the `team-*` naming convention. |
| `description` | string | **yes** | One-sentence description shown in agent selection. |
| `tools` | string \| string[] | **yes** | Tools this agent may use. RTK templates emit the canonical comma-separated string form (`tools: Read, Write, Bash`); the YAML list form is also accepted. |
| `model` | string | no | Model shorthand (`sonnet`, `opus`, `haiku`, `inherit`) or full `claude-*` model ID. |

---

## Required Fields

All three of the following **must** be present and non-empty:

- `name` — must be a non-empty string
- `description` — must be a non-empty string
- `tools` — must contain at least one tool

---

## Validation Behaviour

The validator (`src/validate.py`) applies the following rules:

1. **Required field check** — Missing or blank `name`, `description`, or `tools` is an error.
2. **Non-empty tools list** — `tools: []` (empty list) or `tools:` (empty value) is an error. At least one tool is required.
3. **Unknown field check** — Any field not listed in the table above is an **error** (`additionalProperties: false`). This includes the previously-recognised `disallowedTools`, `permissionMode`, `role`, and `templateVersion` fields, which now live in `.claude/teamkit/team.config.json`.
4. **Tool name validation** — Every entry in `tools` (whether parsed from the CSV string or the YAML list) must be one of the 17 recognised Claude Code tool names:
   `Agent`, `Bash`, `Computer`, `Edit`, `Glob`, `Grep`, `LS`, `MultiEdit`, `NotebookEdit`, `NotebookRead`, `Read`, `Task`, `TodoRead`, `TodoWrite`, `WebFetch`, `WebSearch`, `Write`
5. **Model validation** — `model` must be one of the shorthand aliases (`sonnet`, `opus`, `haiku`, `inherit`) or a string beginning with `claude-`.
6. **Name/filename convention** — The `name` field must match the filename stem. If a file named `team-reviewer.md` declares `name: team-qa`, that is an error.

### Error Message Format

Error messages use the following formats to make them easy to grep and parse:

```
Missing required field: name
Missing required field: tools (must be a non-empty list)
Unknown frontmatter field: permissionMode
Invalid tools[0]: 'FakeTool' — expected one of [...]
Invalid model: 'gpt-5-turbo' — expected one of [sonnet, opus, haiku, inherit] OR matches /^claude-/
Filename/name mismatch: file team-reviewer.md declares name: team-qa (file should be named team-qa.md)
```

---

## Why the Schema Is So Narrow

Issue #1 reported that Claude Code's project-local subagent loader rejected
RTK-installed `team-*.md` files even after a clean `/teamkit:init` +
`/teamkit:validate` PASS. Two causes were identified:

1. **`tools:` as a YAML list** — Some Claude Code versions accept the list form;
   others don't. The comma-separated string form (`tools: Read, Write, Bash`)
   is universal.
2. **Extra fields** — `disallowedTools`, `permissionMode`, `role`, and
   `templateVersion` were either ignored by Claude Code or caused silent
   rejection of the file. The agent didn't appear under `subagent_type` when
   any of these fields were present.

The fix is to keep the agent file restricted to the four fields Claude Code
recognises and to express RTK protocol metadata elsewhere. The
`.claude/teamkit/team.config.json` sidecar carries `disallowedTools`,
`permissionMode`, `model`, and per-member responsibilities; RTK enforces those
out-of-band (e.g., via project hooks).

---

## Intentionally Excluded Fields

The following runtime-heavy fields are intentionally excluded from the RTK
schema and **never appear** in RTK-generated frontmatter:

  `maxTurns`, `skills`, `mcpServers`, `hooks`, `memory`, `background`,
  `effort`, `isolation`, `color`, `initialPrompt`

These belong to the Claude Agent Teams runtime layer, not to repo-local
template definitions.

Additionally, the following fields **moved out of the schema** in the issue #1
fix and are now expressed in the team.config.json sidecar:

  `disallowedTools`, `permissionMode`, `role`, `templateVersion`

| Field | New home | Why moved |
|---|---|---|
| `disallowedTools` | `team.config.json#members[*].disallowedTools` | Claude Code's loader rejects/ignores it; RTK enforces via hooks |
| `permissionMode` | `team.config.json#members[*].permissionMode` | Same — not honoured by the loader |
| `role` | `team.config.json#members[*].role` | Already lived there; agent-file copy was redundant |
| `templateVersion` | manifest sha256 (precise) | sha256 in `.claude/teamkit/manifest.json` already tracks file identity |

If an RTK-generated frontmatter file contains any excluded or moved field, the
validator rejects it with an "Unknown frontmatter field" error. This is
intentional: it forces protocol metadata into the canonical sidecar where
RTK's enforcement layer can find it.

---

## Relationship to Claude Subagents

RTK-generated `team-*.md` files are Claude Code subagent templates. When Claude
Code reads a `.claude/agents/` directory, it loads the YAML frontmatter to
configure the subagent (`name`, `description`, `tools`, `model`) and uses the
markdown body as the system prompt.

The RTK schema covers only the four fields Claude Code's loader recognises.
The full Claude Code agent spec may support additional fields, but those are
either out of scope for RTK templates or live in the sidecar.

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
