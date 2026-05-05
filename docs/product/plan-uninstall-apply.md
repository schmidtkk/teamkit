# v0.2.0-alpha1 — Safe Uninstall Apply Plan

## Milestone Goal

Add `teamkit uninstall --apply` as the first write-mode maintenance command.

This completes the RTK lifecycle loop:

  init → validate → spawn-prompt → diff → uninstall

## Why uninstall --apply Before upgrade --apply

`uninstall --apply` has one safety rule:

> Remove only manifest-managed files, and refuse if any managed file has local edits.

`upgrade --apply` must reconcile three states: old template, installed file, locally edited file, new template.
Uninstall is the simpler path. Complete it first.

## Command Signatures

```
teamkit uninstall               # dry-run (no change to current behavior)
teamkit uninstall --dry-run     # explicit dry-run (same as above)
teamkit uninstall --apply       # write mode — requires confirmation prompt
teamkit uninstall --apply --yes # write mode — skip confirmation prompt
teamkit uninstall --apply --backup  # write mode — backup modified files before remove
```

## Safety Model

### Rule 1: Dry-run default
`uninstall` without `--apply` must not modify any file. Current behavior preserved.

### Rule 2: Explicit apply
`--apply` must print what will be removed and ask:
```
Remove 5 managed file(s)? [y/N]
```
`--yes` skips this prompt (for scripted use).

### Rule 3: Managed-file-only deletion
Only files listed in `manifest.json` under `managedFiles` may be removed.
Any file not in the manifest must not be touched.

### Rule 4: Local-edit refusal
Before removing any file, compare its sha256 to the manifest record.
If sha256 differs (local edit detected), refuse and print:
```
ERROR: <file> has local edits. Use --backup to back up before removing, or restore the file first.
```
Exit 1 without removing any file.

### Rule 5: --backup mode
If `--backup` is given, copy each modified file to `<file>.rtk-backup` before removing.
After backup, proceed with removal.

### Rule 6: Never remove unmanaged .claude files
Even if `.claude/agents/` exists, never remove agent files not in the manifest.
Never remove user-created content.

### Rule 7: Never touch ~/.claude/teams
RTK must never read, write, or delete anything under `~/.claude/teams`.

### Rule 8: Remove empty RTK-owned directories after removal
After all managed files are removed, check if these RTK-owned directories are empty:
- `.claude/agents/`
- `.claude/teamkit/`
- `.claude/teamkit/process/`
- `.claude/`

Remove only if empty and only if they were exclusively used by RTK.
Do not remove `.claude/` if it contains any non-RTK files.

## Confirmation Behavior

Default (`--apply` only):
```
teamkit uninstall --apply

The following managed files will be removed:
  .claude/agents/team-coordinator.md
  .claude/agents/team-implementer.md
  .claude/agents/team-reviewer.md
  .claude/agents/team-tester.md
  .claude/teamkit/process/TEAM_PROCESS.md
  .claude/teamkit/manifest.json

Remove 6 file(s)? [y/N]
```
Accepts `y` or `yes` (case-insensitive). Any other input = abort.

With `--yes`:
```
teamkit uninstall --apply --yes
Removing .claude/agents/team-coordinator.md
...
Done. 6 file(s) removed.
```

## Backup Behavior

With `--backup`:
```
teamkit uninstall --apply --backup
Backing up .claude/agents/team-coordinator.md -> .claude/agents/team-coordinator.md.rtk-backup
...
Removing .claude/agents/team-coordinator.md
...
Done. 6 file(s) removed. 2 backup(s) created.
```

Backups are created for files that have local edits (sha256 mismatch).
Files with no local edits are removed without backup.

## Local-Edit Refusal Behavior

Without `--backup`, if any managed file has local edits:
```
teamkit uninstall --apply

ERROR: The following managed files have local edits:
  .claude/agents/team-coordinator.md (sha256 mismatch)

Refusing to remove files with local edits.
Use --backup to create backups before removing, or restore the files first.
```
Exit 1. No files removed.

## Implementation Steps

1. Add `_uninstall_apply()` function in `src/teamkit.py`
   - Reads manifest
   - Checks sha256 for each managed file
   - Collects local-edit list
   - Refuses if local edits and no --backup
   - Prints plan + confirmation prompt (unless --yes)
   - Copies backups if --backup
   - Removes files
   - Removes empty RTK-owned dirs

2. Update `cmd_uninstall()` to call `_uninstall_apply()` when `--apply` flag present
   - Current behavior: exits with "dry-run only" message → remove that exit

3. No changes to `cmd_diff()`, `cmd_validate()`, `cmd_init()`, `cmd_spawn_prompt()`

## Tests Needed

New test file: `tests/test_teamkit_uninstall_apply.py`

| Test | Expected result |
|---|---|
| `uninstall --apply` on clean install + `--yes` | all 6 files removed, exit 0 |
| `uninstall --apply` on clean install | confirmation prompt shown, 'n' aborts |
| `uninstall --apply` with 1 locally-edited file | refusal, exit 1, no files removed |
| `uninstall --apply --backup` with edited file | backup created, file removed |
| `uninstall --apply` with unmanaged file in .claude | unmanaged file untouched |
| `uninstall --apply` empty RTK dirs removed | .claude/agents/ removed after last agent |
| `uninstall --apply` .claude/ not removed if non-RTK files present | .claude/ kept |
| `uninstall` (no --apply) still dry-run only | no files removed |
| `uninstall --dry-run` still dry-run only | no files removed |
| `uninstall --apply` with missing manifest | clear error, exit 1 |
| `uninstall --apply` with missing managed file on disk | skip + warn, continue |
| `uninstall --apply --yes --backup` combined flags | backup + remove + no prompt |

## Docs Needed

1. Update `README.md`: `uninstall --apply` usage
2. Update `CHANGELOG.md`: v0.2.0-alpha1 section
3. Update `docs/memory/status.md`: current milestone
4. No new doc files required

## Success Criteria

- `teamkit uninstall --apply` removes all 6 managed files on a clean install
- Refuses on local edits without --backup
- Creates backups with --backup, then removes
- Never touches unmanaged files
- Never touches ~/.claude/teams
- All existing tests still pass (457 baseline)
- New tests cover all behaviors above
- README updated

## Out of Scope for This Milestone

- `upgrade --apply`
- 8-role template library
- CI, adapters, hooks, MCP, Web UI
- worktree, GitHub Issues, Agent Teams runtime
- Any reads or writes to `~/.claude/teams`

## Status

NOT STARTED — awaiting PM plan approval before implementation.
