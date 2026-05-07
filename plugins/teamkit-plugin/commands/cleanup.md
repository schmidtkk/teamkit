---
description: Bundled TeamKit cleanup. Plans (and optionally applies) removal of hook artifacts, installed templates, and orphan run bundles in one pass.
allowed-tools: Bash(python3:*)
argument-hint: [--apply] [--yes] [--backup] [--remove-runs]
---

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cleanup.py" --target-dir . $ARGUMENTS
```

Report the helper's stdout.

Behaviour by flags:

- No flags / dry-run — preview only. Lists every hook artifact, every
  manifest-tracked template, and (if `--remove-runs` is also passed) every
  `.agent-runs/<runId>/` bundle whose `run.json#teamId` matches the installed
  team config. No files modified.
- `--apply` without `--yes` — interactive prompt; will hang in a slash-command
  context. Recommend the user pass `--yes` instead.
- `--apply --yes` — removes hook artifacts and templates. Without `--remove-runs`,
  run bundles are left in place (they may be valuable history).
- `--apply --yes --backup` — same removal, but copies every removed file into
  a single `.claude/.rtk-cleanup-backup.<UTC-timestamp>/` directory first.
  `hooks/`, `templates/`, and `runs/` subdirs preserve original layout.
- `--apply --yes --remove-runs` — also removes matching `.agent-runs/<runId>/`
  bundles. A bundle matches when its `run.json#teamId` (or `run.json#team`)
  equals the installed `team.config.json#team.name`. Bundles without a teamId
  are matched only when no team config is installed (and the bundle still
  has the TeamKit-shaped `cards/` + `gates/` layout).

If the user did not pass `--apply`, this is just a preview — confirm the
plan looks right before they run with `--apply --yes --backup [--remove-runs]`.

This command bundles the work of `/teamkit:disable-hooks` + `/teamkit:uninstall`
plus the run-bundle cleanup that neither covers. Use the fine-grained commands
when you only want to remove one category; use this when you want TeamKit
fully out of the repo.
