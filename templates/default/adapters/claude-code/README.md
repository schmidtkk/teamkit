# Claude Code Adapter (V0)

This directory contains an **example** Claude Code project-level
settings file showing how to call `src/hook_enforcer.py` from
project hooks. RTK does not install this file automatically.

To wire it up in a target repo:

1. Copy `settings.example.json` to `.claude/settings.json` (or
   `.claude/settings.local.json` if you do not want it tracked by
   git).
2. Set `TEAMKIT_RUN_ID` in your shell or a startup script so that the
   `${TEAMKIT_RUN_ID}` placeholders resolve at hook time.
3. Verify the matcher names against the installed Claude Code
   version. Hook event names and matcher schemas may change between
   releases.
4. Commit `.claude/teamkit/hooks.json` containing the events you want
   enforced. See `docs/protocol/claude-code-hooks-protocol.md`.

## What it does at a glance

| Claude Code event       | Calls                                                |
|-------------------------|------------------------------------------------------|
| `SubagentStop` per role | `hook_enforcer.py` for each lifecycle event         |
| `PostToolUse` (coord)   | `hook_enforcer.py` for `coordinator.handoff.ready`  |
| `Stop`                  | `teamkit validate-run` / `score-run` / `adapter-check` |

## What it deliberately does NOT do

- Spawn agents.
- Manage worktrees.
- Touch `~/.claude/teams`.
- Modify the RTK manifest.
- Install MCP servers.
- Add new dependencies.
