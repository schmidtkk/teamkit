# teamkit — Claude Code plugin

A Claude Code plugin that wraps [Repo Team Kit (RTK)](../../README.md) as
slash commands and skills. Install once, then use `/teamkit:init`,
`/teamkit:enable-hooks`, `/teamkit:validate-run`, etc. against any repo —
no Python invocation by hand.

This plugin lives inside the RTK source repository so it can call into
RTK's Python CLI directly via a relative path. The RTK CLI itself is
unchanged — every slash command shells out to
`python3 ${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py`.

## What you get

- **`/teamkit:init`** — install the 4-role team (`team-coordinator`,
  `team-implementer`, `team-tester`, `team-reviewer`), the team process
  contract, the team config, and the install manifest into your repo's
  `.claude/`.
- **`/teamkit:enable-hooks`** — wire up Claude Code project hooks that
  enforce the 7-event RTK lifecycle (intent → plan → change → test →
  risk → decision → handoff). Verified end-to-end: see
  `docs/demo/real-claude-code-e2e.md` Run 006 (15/15 PASS).
- **`/teamkit:validate-run`**, **`/teamkit:score-run`**,
  **`/teamkit:adapter-check`** — validate explainable run bundles
  emitted by the team.
- **`/teamkit:diff`**, **`/teamkit:upgrade-preview`**,
  **`/teamkit:uninstall`** — maintenance commands (mostly dry-run by
  default; uninstall has explicit `--apply --yes --backup` flags).
- A **`using-teamkit`** skill so Claude proactively suggests the right
  command when you describe what you want ("set up a team in this repo",
  "validate this run").
- A **`rtk-card-protocol`** skill that loads when files matching
  `.agent-runs/*/cards/*.json` are touched, so teammates have the card
  schema and protocol nearby.

## Install

### Local development

```bash
claude --plugin-dir /home/weidongguo/workspace/teamkit/plugins/teamkit-plugin
```

### Via marketplace (planned)

A `marketplace.json` entry will be added at the RTK repo root once
sub-path support is verified. Watch this directory.

## Layout

```
.claude-plugin/plugin.json     plugin manifest
commands/                      slash commands (one .md per command)
skills/                        auto-loaded skills
hooks/hooks.json               SessionStart ready-banner only
scripts/                       Python helpers (enable_hooks.py etc.)
tests/                         self-tests + smoke E2E
README.md                      this file
```

## How RTK is resolved

Plugin commands invoke RTK at `${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py`,
which resolves to the parent RTK repo when the plugin is installed via
its in-repo path or via a marketplace fetch of the whole repo. There is
no submodule and no clone-on-first-run — RTK lives in this repo already.

## Boundaries (inherited from RTK)

- The plugin never reads or writes `~/.claude/teams`.
- It does not run agents, manage worktrees, or automate GitHub PRs.
- It introduces no new pip dependencies; everything is Python stdlib.
- `.claude/settings.local.json` is only written by `/teamkit:enable-hooks`
  and only with explicit user confirmation (or `--force`).
