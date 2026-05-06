---
description: Install RTK templates (.claude/agents, process, team config, manifest) into this repo.
allowed-tools: Bash(python3:*)
argument-hint: [--force] [--dry-run]
---

Run this in a single Bash call:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" init default --target-dir . $ARGUMENTS
```

Report the stdout exactly. If the exit code is 0, the install succeeded — tell
the user to commit the new `.claude/` files and to run `/teamkit:enable-hooks`
next if they want runtime enforcement of the team process.

If the exit code is non-zero and the message mentions a conflict, suggest
either moving the conflicting file out of the way or re-running with `--force`.
Never use `--force` without checking with the user first.
