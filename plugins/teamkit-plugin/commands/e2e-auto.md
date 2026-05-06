---
description: One-shot setup — install RTK templates, enable Claude Code hooks, then print the spawn prompt.
allowed-tools: Bash(python3:*)
argument-hint: [--run-id <id>]
---

This is the convenience orchestrator for setting up a fresh repo end-to-end.
It runs three steps in sequence, stopping on first failure:

1. `/teamkit:init` — install templates.
2. `/teamkit:enable-hooks` — install `.claude/settings.local.json` with
   absolute paths and the `&&`-chained hook commands.
3. `/teamkit:spawn-prompt` — print the launch prompt to copy into a fresh
   Claude session.

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" init default --target-dir . \
  && python3 "${CLAUDE_PLUGIN_ROOT}/scripts/enable_hooks.py" --target-dir . --rtk-root "${CLAUDE_PLUGIN_ROOT}/../.." $ARGUMENTS \
  && python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" spawn-prompt --target-dir .
```

Report the stdout. If any step fails, surface the failing step's stderr and
suggest the user run that step manually (with `/teamkit:init`,
`/teamkit:enable-hooks`, `/teamkit:spawn-prompt`) so they can iterate.
