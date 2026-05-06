---
description: Print the copy-pasteable Agent Teams launch prompt for this repo's installed team.
allowed-tools: Bash(python3:*)
---

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" spawn-prompt --target-dir .
```

Print the entire stdout to the user, then tell them: "Copy the block above and
paste it into a fresh Claude Code session opened in this repo. The team will
work from `.claude/agents/team-*.md` and the process contract."

Do NOT execute the printed prompt yourself in this session — it is meant to
seed a separate top-level Claude Code session, not to be acted on inline.
