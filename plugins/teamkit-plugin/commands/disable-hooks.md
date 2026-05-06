---
description: Remove the Claude Code project hooks installed by /teamkit:enable-hooks. Refuses on local edits unless --force.
allowed-tools: Bash(python3:*)
argument-hint: [--force] [--keep-registry]
---

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/disable_hooks.py" --target-dir . $ARGUMENTS
```

By default, this removes:

- `.claude/settings.local.json`
- `.claude/teamkit/hooks.json`

Both are backed up to `.claude/.rtk-disable-backup.<UTC-timestamp>/` before
deletion, so the operation is recoverable.

The helper refuses if either file looks locally modified (the registry must
be byte-identical to the RTK fixture, and the settings file must reference
`hook_enforcer.py`). Pass `--force` to override. Pass `--keep-registry` if you
want to disable Claude Code hook firing but keep the RTK hook registry on
disk for the next enable.

Report the helper's stdout. After this completes, Claude Code will no longer
fire `hook_enforcer.py` in this repo, but the RTK templates (.claude/agents,
.claude/teamkit/process, etc.) remain installed — use `/teamkit:uninstall`
to remove those.
