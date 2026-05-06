---
description: Validate an explainable run bundle directory (.agent-runs/<runId>/) for structure + cards + gates.
allowed-tools: Bash(python3:*)
argument-hint: <bundle-path>
---

If `$ARGUMENTS` is empty, ask the user which bundle to validate (typical:
`.agent-runs/<runId>/`). Otherwise run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" validate-run "$ARGUMENTS"
```

Report the stdout. Exit 0 means the bundle is structurally valid AND no gate
reports `status=fail`. Exit 1 means either malformed structure OR a gate
failed — the message will say which (look for `ERROR gate '<id>' reports
status=fail` to distinguish a gate-block from a schema error).
