---
description: Preview which RTK files would be upgraded (dry-run only — there is no apply mode in v0.1).
allowed-tools: Bash(python3:*)
---

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" upgrade --target-dir .
```

Report the stdout. RTK's `upgrade` command is dry-run only in v0.1 — no
`--apply` mode exists yet. Tell the user that to actually upgrade, they must
either re-run `/teamkit:init --force` (overwrites everything) or hand-merge the
specific files listed.
