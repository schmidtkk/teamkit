# RTK Release Readiness Checklist

This checklist must pass before any tagged release or public announcement of
Repo Team Kit.

## Automated Tests

- [x] `python3 tests/test_schema.py` — 84 passed, 0 failed
- [x] `python3 tests/test_process.py` — 42 passed, 0 failed
- [x] `python3 tests/test_manifest_schema.py` — 62 passed, 0 failed
- [x] `python3 tests/test_teamkit_cli.py` — 78 passed, 0 failed
- [x] `python3 tests/test_teamkit_maintenance.py` — 43 passed, 0 failed
- [x] `python3 src/validate.py --agents-dir templates/default/agents --all-files`

## Safety

- [x] `init default` checks ALL target files before copying (not only manifest)
- [x] `init default --dry-run` previews all files and exits without writing
- [x] Dry-run detects conflicts and exits 1 when install would be blocked
- [x] `--force` is required to overwrite any existing file
- [x] `upgrade` is dry-run only — no `--apply` implemented
- [x] `uninstall` is dry-run only — no `--apply` implemented
- [x] No command reads or writes `~/.claude/teams` (verified by code inspection)
- [x] No command deletes user files that were not installed by RTK

## Correctness

- [x] `bin/teamkit init default` and `python3 src/teamkit.py init default` produce identical results
- [x] `validate` correctly rejects corrupted frontmatter (exit 1)
- [x] `spawn-prompt` output mentions all 4 agent names
- [x] `spawn-prompt` output contains process contract path
- [x] `diff` correctly identifies MODIFIED, UPGRADABLE, and MISSING states
- [x] `manifest.json` sha256 values match installed file content after `init`

## Documentation

- [x] README.md usage section matches actual `bin/teamkit` commands
- [x] `docs/product/example-walkthrough.md` exists and covers full loop
- [x] `docs/product/plan-v2.md` Stage F expanded with actual deliverables
- [x] `docs/memory/status.md` up to date with current stage and next task
- [x] `docs/manifest-reference.md` documents all manifest fields
- [x] Known limitations documented (see below)

## Security

- [ ] Run: `find . -maxdepth 4 \( -name ".env*" -o -name "*token*" -o -name "*secret*" -o -name "id_rsa*" -o -name "*.pem" \) -not -path "*/node_modules/*" -print`
      → must return no results
- [x] No hardcoded credentials, tokens, or API keys in any source file
- [x] No subprocess calls with unsanitized user input
- [x] No writes outside the target `.claude/` directory

## Repo Hygiene

- [x] `.gitignore` or equivalent prevents committing temp files
- [x] `research-sandbox/` not added to main tracked files
- [x] No `TODO` without a stage or issue reference in src/ files

## Known Limitations (must be documented before release)

1. **`upgrade --apply` not implemented.** Files can be upgraded only by
   re-running `init default --force`. Stage G is dry-run only.

2. **`uninstall --apply` not implemented.** To uninstall, manually remove
   `.claude/agents/team-*.md`, `.claude/teamkit/`, and `.claude/teamkit/manifest.json`.

3. **Only one template (`default`) is supported.** No custom templates yet.

4. **`bin/teamkit` requires Python 3 to be on PATH as `python3`.**
   On Windows the wrapper is a shell script and may require WSL or Git Bash.

5. **No upgrade history.** The manifest records the sha256 at install time
   but does not record previous versions or upgrade history.

6. **Process evidence checker is a template-level protocol, not a runtime gate.**
   Agents that do not follow the process contract are not automatically blocked.

## Pre-Release Command

Run the following to verify no secrets are present:

```bash
find . -maxdepth 4 \( -name ".env*" -o -name "*token*" -o -name "*secret*" -o -name "id_rsa*" -o -name "*.pem" \) \
  -not -path "*/node_modules/*" \
  -not -path "*/.git/*" \
  -print
```

Expected output: no files listed.
