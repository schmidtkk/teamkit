---
name: using-teamkit
description: Workflow guidance for setting up and operating an RTK 4-role agent team via the teamkit plugin slash commands. Loads when the user asks to set up a team, install RTK, enable hooks, or validate run bundles.
---

# Using teamkit

This skill loads when a user wants to bring up the RTK (Repo Team Kit)
4-role agent team in a repo, enforce the run-bundle protocol via Claude
Code hooks, or validate a finished run. The teamkit plugin exposes RTK's
Python CLI as slash commands; this skill tells you which command to
suggest at each step.

## When to load this skill

Trigger phrases / patterns:

- "set up a team in this repo", "install RTK", "give me an agent team"
- "enable hooks for the team", "wire up SubagentStop"
- "validate my run", "is this run merge-ready?"
- mentions of `.claude/agents/team-*.md`, `.agent-runs/<runId>/`,
  `merge_ready`, `team-coordinator`, `team-implementer`, etc.
- the user is in a repo that has a `.claude/teamkit/manifest.json` (RTK
  is already installed) and they're working on a card or evidence file

## What teamkit installs

`/teamkit:init` writes these files into the target repo:

```
.claude/agents/team-coordinator.md      coordinator role
.claude/agents/team-implementer.md      implementer role
.claude/agents/team-reviewer.md         reviewer role
.claude/agents/team-tester.md           tester role
.claude/teamkit/process/TEAM_PROCESS.md 7-stage process contract
.claude/teamkit/team.config.json        explicit team configuration
.claude/teamkit/manifest.json           install manifest with sha256
```

These are templates. They are committed to the repo and edited by the
user — RTK never reaches into `~/.claude/teams`.

## The standard deploy flow

Suggest commands in this order:

1. **`/teamkit:init`** — install templates. Default 4-role team. Use
   `--force` only if the user has reviewed conflicts; never silently.
2. **`/teamkit:validate`** — 9-check installation health check. Should
   exit 0 immediately after init.
3. **`/teamkit:config-validate`** — validate `team.config.json`. Should
   also exit 0 immediately after init.
4. **`/teamkit:enable-hooks`** *(optional but recommended)* — install
   Claude Code project hooks (`.claude/settings.local.json` +
   `.claude/teamkit/hooks.json`) so SubagentStop / Stop transitions
   run `hook_enforcer.py` deterministically. This is the path that
   blocks hallucinated completion.
5. **`/teamkit:spawn-prompt`** — print the Agent Teams launch prompt
   to copy into a fresh Claude Code session. **Do not execute the
   printed prompt inline** — it is meant to seed a separate top-level
   session.

For one-shot setup, `/teamkit:e2e-auto` chains init → enable-hooks →
spawn-prompt with `&&`.

## After the team has run

When `.agent-runs/<runId>/` exists:

- **`/teamkit:validate-run <path>`** — structural + gate validation.
  Exit 0 = valid AND no failing gate.
- **`/teamkit:score-run <path>`** — produces a final status:
  `merge_ready` / `review_ready` / `blocked_by_drift` /
  `blocked_by_missing_cards` / `completed_partially_explained` /
  `completed_unexplained`.
- **`/teamkit:adapter-check <path>`** — reports the highest harness
  compatibility level (0..4) the bundle satisfies.

`merge_ready` requires all 7 cards (`intent`, `plan`, `change`,
`decision`, `risk`, `test`, `handoff`), referenced evidence files on
disk, and a passing `merge-ready` gate.

## Maintenance

- **`/teamkit:diff`** — drift between installed and upstream templates.
- **`/teamkit:upgrade-preview`** — dry-run only in v0.1.
- **`/teamkit:uninstall`** — dry-run by default. To actually remove,
  pass `--apply --yes --backup`. Refuses to delete locally-modified
  files unless `--backup` is given.
- **`/teamkit:disable-hooks`** — remove the project hooks. Backs up to
  `.claude/.rtk-disable-backup.<ts>/`.

## Hook enforcement specifics

`/teamkit:enable-hooks` writes `.claude/settings.local.json` with these
matchers (all `SubagentStop` unless noted):

| matcher | events recorded |
|---|---|
| `team-implementer` | `coordinator.intent.opened` + `coordinator.plan.ready` + `implementer.change.applied` |
| `team-tester` | `tester.test.verified` |
| `team-reviewer` | `reviewer.risk.reviewed` + `reviewer.decision.ready` |
| `Stop` (top-level) | `coordinator.handoff.ready` + `validate-run` + `score-run` + `adapter-check` |
| `team-coordinator` | forward-compat only — never fires when coordinator is the main agent |

Multi-event hook commands are chained with `&&` in a single shell
invocation (Claude Code parallelises hooks within a block, which would
race on `hook-state.json`). Do not "tidy up" the settings file by
splitting the chains — that regression was the cause of the run-005
hook failure (run-006 PASS came after collapsing them back).

The coordinator-events-from-team-implementer pattern exists because the
coordinator runs as the **main agent** in `claude --print` mode, so its
own SubagentStop never fires. By the time `team-implementer`'s
SubagentStop runs, intent and plan cards are on disk so the
prerequisite checks pass.

## Boundaries

- The plugin never reads or writes `~/.claude/teams`.
- It does not run agents, manage worktrees, or automate GitHub PRs.
- `.claude/settings.local.json` is only written by
  `/teamkit:enable-hooks` and only with explicit user confirmation
  (or `--force`).
- All Python scripts are stdlib-only — no `pip install` is ever needed.
