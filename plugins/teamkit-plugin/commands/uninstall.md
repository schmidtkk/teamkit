---
description: Preview or apply RTK uninstall. Dry-run by default. Pass --apply --yes [--backup] to remove.
allowed-tools: Bash(python3:*)
argument-hint: [--apply] [--yes] [--backup]
---

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" uninstall --target-dir . $ARGUMENTS
```

Report the stdout.

Behaviour by flags:

- No flags / `--dry-run` — preview only, lists files that would be removed.
- `--apply` without `--yes` — interactive prompt; will hang in a slash-command
  context. Recommend the user pass `--yes` instead.
- `--apply --yes` — removes managed files, refuses if any are locally modified.
- `--apply --yes --backup` — removes managed files; backs up locally-modified
  files to `.rtk-backup.YYYYMMDDTHHMMSS/` first.

If the user did not pass `--apply`, this is just a preview — confirm the file
list looks right before they run with `--apply --yes --backup`.
