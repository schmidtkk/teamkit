---
description: Validate .claude/teamkit/team.config.json (shape, enums, agent-template existence, card ownership).
allowed-tools: Bash(python3:*)
---

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" config-validate --target-dir .
```

Report the stdout. Exit 0 means the team config is well-formed and every
enabled member's `agent` resolves to an installed
`.claude/agents/<name>.md`, every required card has at least one enabled
owner, and gate strictness / heartbeat / hooks fields all type-check.

Exit 1 means a validation error — relay the first ERROR line and recommend
the fix the validator suggests.
