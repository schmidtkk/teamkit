# RTK Example Walkthrough

This walkthrough shows how a plain repository becomes an
agent-team-ready repository using Repo Team Kit.

## Prerequisites

- Python 3.9 or later (no pip installs needed)
- The RTK repository cloned locally (or added as a sibling)

All commands below are run from the **root of the target repo** you want
to set up, pointing at the RTK source via `bin/teamkit` or
`python3 path/to/src/teamkit.py`.

For brevity the walkthrough uses `bin/teamkit` (the thin shell wrapper).

---

## Step 1 — Start with a plain repo

```
my-repo/
  README.md
  src/
  tests/
```

No agent setup, no `.claude/` directory.

---

## Step 2 — Preview what init would do (dry-run)

```bash
cd my-repo
bin/teamkit init default --dry-run
```

Expected output:

```
[dry-run] Files that would be installed:
  CREATE  .claude/agents/team-coordinator.md
  CREATE  .claude/agents/team-implementer.md
  CREATE  .claude/agents/team-reviewer.md
  CREATE  .claude/agents/team-tester.md
  CREATE  .claude/teamkit/process/TEAM_PROCESS.md
  CREATE  .claude/teamkit/manifest.json

[dry-run] 5 file(s) would be installed + 1 manifest.
This is a dry-run. No files were modified.
```

Nothing is written. Exit code is 0.

If any target file already exists, dry-run lists the conflicts and exits 1:

```
[dry-run] The following target files already exist (init would be blocked):
  CONFLICT  .claude/agents/team-coordinator.md
  ...
[dry-run] Run with --force to overwrite, or remove these files first.
This is a dry-run. No files were modified.
```

---

## Step 3 — Install the default team templates

```bash
bin/teamkit init default
```

Expected output:

```
  installed  .claude/agents/team-coordinator.md
  installed  .claude/agents/team-implementer.md
  installed  .claude/agents/team-reviewer.md
  installed  .claude/agents/team-tester.md
  installed  .claude/teamkit/process/TEAM_PROCESS.md
  manifest   .claude/teamkit/manifest.json

Done. 5 file(s) installed.

Next steps:
  bin/teamkit validate
  bin/teamkit spawn-prompt
```

The installed files are:

```
my-repo/
  .claude/
    agents/
      team-coordinator.md      — coordinator role template
      team-implementer.md      — implementer role template
      team-reviewer.md         — reviewer role template (read-only)
      team-tester.md           — tester role template
    teamkit/
      process/
        TEAM_PROCESS.md        — 7-stage process contract
      manifest.json            — install manifest with sha256 hashes
```

If any target file already exists, init is blocked:

```
ERROR  The following target files already exist:
  .claude/agents/team-coordinator.md
       Use --force to overwrite, or remove these files first.
```

Use `--force` to overwrite:

```bash
bin/teamkit init default --force
```

---

## Step 4 — Validate the installed templates

```bash
bin/teamkit validate
```

Expected output:

```
  OK     .claude/agents/team-coordinator.md
  OK     .claude/agents/team-implementer.md
  OK     .claude/agents/team-reviewer.md
  OK     .claude/agents/team-tester.md

4 file(s) valid.
```

Exit code 0 = all valid. Exit code 1 = errors found.

---

## Step 5 — Generate the Agent Teams spawn prompt

```bash
bin/teamkit spawn-prompt
```

This prints a copy-pasteable block you paste into Claude Code to start
your Agent Team:

```
────────────────────────────────────────────────────────────────────────
  RTK Agent Teams Spawn Prompt — template: default v1.0.0
────────────────────────────────────────────────────────────────────────

Copy and paste the following block into Claude Code to start your Agent Team:

────────────────────────────────────────────────────────────────────────
You are starting a Claude Agent Team for this repository.

Your team is defined in .claude/agents/ and consists of:
  - team-coordinator: Decomposes tasks, routes work to specialist agents...
  - team-implementer: Implements scoped code changes...
  - team-reviewer: Reviews code for correctness, maintainability...
  - team-tester: Runs tests and records results...

Team process contract:
  .claude/teamkit/process/TEAM_PROCESS.md
...
────────────────────────────────────────────────────────────────────────
```

**Important:**
- RTK does not start or run Agent Teams. You copy this prompt manually.
- RTK never reads or writes `~/.claude/teams`.

---

## Step 6 — Check for drift

```bash
bin/teamkit diff
```

After a clean install with no edits:

```
All 5 managed file(s) match their installed state and current templates.
```

After local edits to an installed file:

```
  UNCHANGED  (4 file(s))
  MODIFIED   .claude/agents/team-coordinator.md  (installed file differs from manifest sha256 — local edits)

Summary: 1 drifted of 5 managed file(s).
```

After an RTK template source is updated:

```
  UPGRADABLE .claude/agents/team-coordinator.md  (template has changed since install — run upgrade)
```

---

## Step 7 — Preview an upgrade (dry-run only)

```bash
bin/teamkit upgrade
```

When all files are current:

```
All managed files are already up to date. Nothing to upgrade.
```

When a template has been updated:

```
[dry-run] The following files would be upgraded:
  UPGRADE  .claude/agents/team-coordinator.md
           source: templates/default/agents/team-coordinator.md

[dry-run] 1 file(s) would be upgraded.
This was a dry-run. No files were modified.
```

No files are ever written by `upgrade` (--apply is not yet implemented).

---

## Step 8 — Preview an uninstall (dry-run only)

```bash
bin/teamkit uninstall
```

```
[dry-run] The following files would be removed:
  REMOVE  .claude/agents/team-coordinator.md
  REMOVE  .claude/agents/team-implementer.md
  REMOVE  .claude/agents/team-reviewer.md
  REMOVE  .claude/agents/team-tester.md
  REMOVE  .claude/teamkit/process/TEAM_PROCESS.md

[dry-run] Manifest would be removed: .claude/teamkit/manifest.json
[dry-run] Empty directories that would be pruned:
  PRUNE  .claude/agents  (if empty after removal)
  PRUNE  .claude/teamkit  (if empty after removal)
  PRUNE  .claude/teamkit/process  (if empty after removal)

[dry-run] 5 file(s) would be removed.
This was a dry-run. No files were modified.
```

No files are ever written or removed by `uninstall` (--apply is not yet implemented).

---

## Key Facts

| Fact | Value |
|------|-------|
| All commands are dry-run safe (except `init default` without `--dry-run`) | ✅ |
| RTK never reads or writes `~/.claude/teams` | ✅ |
| RTK does not run Agent Teams | ✅ |
| RTK does not manage GitHub Issues, PRs, or worktrees | ✅ |
| Agent files are editable after install | ✅ |
| Process contract suppresses evidence-free PASS claims | ✅ |
| No external dependencies — stdlib only | ✅ |
| upgrade --apply not yet implemented (dry-run only) | ⚠️ |
| uninstall --apply not yet implemented (dry-run only) | ⚠️ |

---

## What RTK Does Not Do

- Does not start, run, or manage Agent Teams at runtime
- Does not write to `~/.claude/teams` (never, by design)
- Does not replace CCPM, Superpowers, Spec Kit, or OpenSpec
- Does not manage worktrees, GitHub Issues, or PRs
- Does not include a workflow executor, MCP server, or Web UI
- Does not automatically apply upgrades or uninstalls (dry-run only)
