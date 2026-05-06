---
description: Show drift between installed RTK files and current upstream templates.
allowed-tools: Bash(python3:*)
---

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" diff --target-dir .
```

Report the stdout. The output classifies each managed file as:

- **OK** — no drift.
- **MODIFIED** — locally edited (sha256 differs from manifest).
- **UPGRADABLE** — template upstream has changed.
- **MISSING** — file removed from disk.

Tell the user `MODIFIED` is fine if intentional; `UPGRADABLE` can be previewed
with `/teamkit:upgrade-preview`; `MISSING` should be repaired with
`/teamkit:init --force` (warn that `--force` overwrites any conflicts).
