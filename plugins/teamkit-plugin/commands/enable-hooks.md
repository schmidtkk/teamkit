---
description: Install Claude Code project hooks (.claude/settings.local.json + hooks.json) for RTK enforcement.
allowed-tools: Bash(python3:*)
argument-hint: [--run-id <id>] [--force]
---

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/enable_hooks.py" --target-dir . $ARGUMENTS
```

This writes:

- `.claude/settings.local.json` — Claude Code project hooks with absolute paths
  to RTK's `hook_enforcer.py` and `teamkit.py`. The multi-event hook commands
  are `&&`-chained inside single shell strings (Claude Code parallelises hooks
  within a block — see commit 504450c for the fix).
- `.claude/teamkit/hooks.json` — the 7-event hook registry that `hook_enforcer`
  consults at each transition.

By default, `${TEAMKIT_RUN_ID}` is left in place so the user can set the env
var per-session. To bake a fixed run id into the settings, pass
`--run-id <id>`.

If `.claude/settings.local.json` already exists, the helper refuses without
`--force`. With `--force` it backs up the existing file as `.bak.<UTC-timestamp>`
before overwriting.

Report the helper's stdout. After this completes, every `Agent('team-…')`
call in this repo will fire `hook_enforcer.py`, which records lifecycle events,
writes attestations, and dual-writes the `teamkit-hook-enforcement` gate.
