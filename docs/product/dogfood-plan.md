# RTK Dogfood Plan

## 1. Purpose

Unit tests prove that RTK's mechanics are correct.
Dogfooding proves that RTK's product value is real.

A test can verify that `teamkit validate` exits 1 when the manifest
is missing. Only a real-repo trial can reveal whether the installed
team actually works, whether the spawn prompt makes sense to a
developer, and whether the process contract prevents at least one
evidence-free agent claim.

Dogfooding answers the core product question:

> Can a developer take a plain repo, run three commands, and have a
> working agent team in under five minutes?

## 2. Repos to Test

Run the dogfood protocol on at least these three repo types:

| # | Repo type | Example |
|---|-----------|---------|
| 1 | Small Python / CLI repo | RTK itself (`teamkit`) |
| 2 | Frontend / TypeScript repo | Any TS app with a `src/` and `tests/` |
| 3 | Mixed or unfamiliar repo | A repo you did not write |

RTK itself is a valid first target because it has a CLAUDE.md,
Python source, and test suite — it is representative of the "plain
developer repo" persona.

## 3. Setup Protocol

For each target repo, follow these steps in order.

### 3a. Prepare a clean branch

```bash
git checkout -b dogfood/rtk-trial
```

Or use a temp copy if you do not want to commit the trial to the repo:

```bash
cp -r /path/to/target-repo /tmp/target-repo-trial
cd /tmp/target-repo-trial
```

### 3b. Run the dry-run preview

```bash
bin/teamkit init default --dry-run
```

Expected: lists 5 files that would be created + 1 manifest. Exits 0.

If any conflict is detected: record in the metrics table.

### 3c. Run the actual install

```bash
bin/teamkit init default
```

Expected: 5 files installed + manifest written. Exits 0.

If conflicts exist and you want to overwrite: use `--force` explicitly.
Only use `--force` after confirming those files are safe to overwrite.

### 3d. Validate the installation

```bash
bin/teamkit validate
```

Expected: all OK lines, no ERROR lines, exits 0.

If validation fails, record the failure and do not proceed to spawn-prompt.

### 3e. Generate the spawn prompt

```bash
bin/teamkit spawn-prompt
```

Read the output. Evaluate:
- Is the spawn prompt understandable without further explanation?
- Do the role descriptions match the actual task at hand?
- Would you change anything before pasting it into Claude Code?

Record your evaluation in the metrics table.

### 3f. Run diff

```bash
bin/teamkit diff
```

Expected: "All N managed file(s) match their installed state and current templates."

If MODIFIED or UPGRADABLE lines appear, record them.

### 3g. Optional: Run upgrade and uninstall dry-runs

```bash
bin/teamkit upgrade
bin/teamkit uninstall
```

Both are dry-run only. Confirm that no files are modified after each command.

## 4. Metrics

Record the following for each dogfood run:

| Metric | Description |
|--------|-------------|
| `time_to_install_minutes` | Wall-clock time from `cd target-repo` to passing `validate` |
| `files_created` | Count of files created by `init` (expect 5 + 1 manifest) |
| `conflicts_detected` | Number of conflicts reported by dry-run |
| `manual_edits_needed` | Files you edited after install before validate passed |
| `validate_result` | `pass` / `fail` / `fail-then-pass` |
| `spawn_prompt_usability_score` | Subjective 1–5: 5 = paste-ready, 1 = needs heavy rewrite |
| `role_confusion_observed` | Did any role description confuse a real agent in practice? |
| `evidence_gate_helpfulness` | Did the process contract prevent an evidence-free claim? |
| `user_friction_notes` | Any point where you had to look up docs or retry a command |

## 5. Agent Team Trial

After installing and validating RTK in the target repo:

1. Copy the spawn prompt output from `bin/teamkit spawn-prompt`.
2. Paste it into Claude Code as the initial message to start an
   Agent Team session.
3. Give the team a small, concrete task (e.g., "add a docstring to
   the main function" or "write a test for the validate command").

Observe and record:

| Check | Pass / Fail / Notes |
|-------|---------------------|
| team-coordinator creates a scope document | |
| team-implementer does not self-approve their own work | |
| team-reviewer reads actual files before reporting PASS | |
| team-tester reports the exact command output | |
| No agent claims PASS without producing an evidence artifact | |
| Process contract is referenced at least once during the session | |
| No agent reads or writes `~/.claude/teams` | |

## 6. Success Criteria

The dogfood trial is a success if all of the following are true:

- [ ] Plain repo becomes RTK-ready in **under 5 minutes** (install + validate)
- [ ] `teamkit spawn-prompt` output is usable without manual rewriting
- [ ] Process contract prevents at least **one evidence-free agent claim**
- [ ] `teamkit validate` catches a broken installation state when one is
      introduced (manually break a file, re-run validate, see ERROR)
- [ ] No RTK command reads or writes `~/.claude/teams`

## 7. Failure Criteria

The dogfood trial fails (and blocks v0.1.0 tag) if any of the following occur:

- Setup takes more than 10 minutes for a developer familiar with the docs
- Spawn prompt is confusing or requires heavy rewriting before it is usable
- Roles ignore the process contract during an Agent Team session
- `teamkit validate` misses a broken manifest or missing process contract
- Developer must manually edit more than one template before the team is usable
- Any RTK command writes to `~/.claude/teams`

## 8. Output Template

Use this table to record each dogfood run:

### Run log

| Field | Value |
|-------|-------|
| Date | |
| Tester | |
| Target repo | |
| Repo type | Python CLI / TypeScript / Other |
| RTK commit | |

### Metrics

| Metric | Value |
|--------|-------|
| time_to_install_minutes | |
| files_created | |
| conflicts_detected | |
| manual_edits_needed | |
| validate_result | |
| spawn_prompt_usability_score | |
| role_confusion_observed | |
| evidence_gate_helpfulness | |
| user_friction_notes | |

### Agent Team Trial

| Check | Result |
|-------|--------|
| coordinator creates scope | |
| implementer does not self-approve | |
| reviewer reads files before PASS | |
| tester reports command output | |
| no evidence-free PASS claims | |
| process contract referenced | |
| no ~/.claude/teams access | |

### Overall result

- [ ] Success (all success criteria met)
- [ ] Partial (note which criteria failed)
- [ ] Blocked (note blocking issue)

### Notes

(free text)

---

## Timing

Do not run the dogfood trial until:

- `teamkit validate` passes a clean install with exit code 0
- The full test suite passes (399+ tests, 0 failures)
- CHANGELOG.md is present for v0.1.0-rc1

The purpose of this plan is to define the trial protocol.
Conduct it after `v0.1.0-rc1` is tagged and reviewed.

---

## Before Live Trial

Before running any live Agent Teams trial, complete all items in:

**[docs/product/live-trial-checklist.md](live-trial-checklist.md)**

Key requirements:
- Workspace must be a git repo (for `git diff`-based evidence)
- Test and build commands must be identified before implementation work
- Dependencies must be installed or their absence explicitly documented
