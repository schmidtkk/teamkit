# Changelog

All notable changes to Repo Team Kit are documented here.

## [Unreleased] — v0.2.0-alpha1

### Added

- **Safe `uninstall --apply`** — removes managed files with comprehensive
  safety model:
  - Local-edit refusal: refuses if any managed file's sha256 has changed
    since install (unless `--backup`)
  - `--yes` flag skips confirmation prompt for scripted use
  - `--backup` flag creates timestamped `.rtk-backup.YYYYMMDDTHHMMSS` copies
    of modified files before removal (refuses if backup already exists)
  - Confirmation prompt required by default when stdin is available
  - Managed-file-only deletion — never removes unmanaged files in `.claude/`
  - Empty RTK-owned directory cleanup (`.claude/agents/`,
    `.claude/teamkit/`, `.claude/` only if RTK-only)
  - Never touches `~/.claude/teams`
  - Path traversal protection via `_safe_target_path()` — rejects absolute
    paths, `..` components, and paths resolving outside the target directory
  - Partial deletion failure: preserves manifest if any file cannot be
    removed; exits 1 with diagnostic listing

### Changed

- **`validate` command**: path safety checks now use the shared
  `_safe_target_path()` helper (consistent with uninstall)
- **`uninstall --dry-run`**: now reports unsafe manifest paths and exits 1
  if any are found (no files modified)
- **Backup naming**: changed from `<file>.rtk-backup` to
  `<file>.rtk-backup.YYYYMMDDTHHMMSS` to prevent overwrite of existing
  backups

### Tests

- 65 tests in `tests/test_teamkit_uninstall_apply.py` (17 new):
  - Clean install removal with `--yes`
  - Confirmation prompt abort (`n`) and proceed (`y`)
  - Local-edit refusal (exit 1)
  - `--backup` creates timestamped backup then removes
  - Unmanaged file preservation
  - Empty directory pruning
  - Non-RTK file preservation in `.claude/`
  - Dry-run unchanged (no `--apply`)
  - Missing manifest error
  - Missing managed file on disk (skip + warn)
  - Combined `--apply --yes --backup`
  - Empty stdin abort
  - `~/.claude/teams` safety boundary
  - **Blocker 1a**: `../outside.txt` path traversal rejected, outside file
    preserved
  - **Blocker 1b**: absolute path `/tmp/file` rejected
  - **Blocker 2**: `--backup` refuses when backup already exists
  - **Blocker 3**: manifest preserved on partial failure (unreadable file)
  - **Dry-run unsafe**: reports unsafe paths, exits 1, no files modified

## [Unreleased] — v0.1.1

### Added

- **Workspace readiness guidance in `spawn-prompt`** — new section in the
  generated prompt instructs teams to confirm the workspace is a git repo
  before using diff-based evidence, identify test/build commands before
  implementation, and document dependency gaps rather than silently skipping
  verification (addresses external dogfood friction finding)

- **`docs/product/live-trial-checklist.md`** — pre-trial checklist covering
  git initialization, test/build command identification, dependency status,
  repository instruction reading, RTK validation, and safety boundaries

- **`docs/product/dogfood-summary.md`** — comprehensive summary of all v0.1.0
  dogfood phases: mechanical install (3 repos), spawn-prompt UX patch, live
  RTK self trial, external TypeScript/Next.js trial, and friction inventory

- **`docs/product/dogfood-plan.md`** — added "Before live trial" section
  pointing to live-trial-checklist.md with key readiness requirements

### Tests

- 4 new spawn-prompt assertions in `tests/test_teamkit_cli.py` (119 total):
  - output includes "git repo"
  - output includes "diff-based evidence"
  - output includes "test/build commands"
  - output includes "dependencies"

---

## v0.1.0 — 2026-05-05

This is the first stable release of Repo Team Kit.

v0.1.0 includes all rc1 and rc2 changes, plus the successful completion of
all three dogfood phases. See `docs/product/dogfood-runs/` for trial records.

### Dogfood Validation

- **Phase 1 (Mechanical install)**: PASSED — 3 repos (RTK, Python MCP server,
  Next.js TypeScript) each installed in under 10 seconds, all `validate` OK
- **Phase 2 (Spawn prompt UX)**: PATCHED in rc2 — docs/memory/status.md removed,
  repo-context placeholder added, Agent Teams handoff strengthened
- **Phase 3 (Live Agent Teams trial)**: PASSED — commit 5df1832 records full
  trial; all 7 process stages completed with real evidence; no fabrication,
  no self-approval, no `~/.claude/teams` access

### Known Limitations

- `upgrade --apply` is not implemented — upgrade is dry-run preview only
- `uninstall --apply` is not implemented — uninstall is dry-run preview only
- No package installer (pip/brew/npm) — run directly from the cloned repo
- No CI integration
- No adapters for specific frameworks
- No automatic Agent Teams runtime management

---

## v0.1.0-rc2 — 2026-05-05

### Changed

- **spawn-prompt UX patch** — direct dogfood feedback from Phase 1 installs:
  - Removed RTK-internal `docs/memory/status.md` wording; replaced with
    repo-generic: "Read CLAUDE.md, AGENTS.md, README.md if present"
  - Added editable **Repository context** placeholder block so users can
    fill in project type, language/framework, test command, build command,
    important directories, and current task before handing off to Claude
  - Strengthened Agent Teams handoff constraints: explicitly states RTK does
    not create or manage Claude Agent Teams runtime state, do not read/write
    `~/.claude/teams`, use repo-local `.claude/agents/` only,
    "No evidence, no pass. No review, no approval. No test output, no verified."

### Tests

- 7 new spawn-prompt assertions in `tests/test_teamkit_cli.py`:
  - output does not include `docs/memory/status.md`
  - output includes `CLAUDE.md`, `AGENTS.md`, `README.md`
  - output includes "Repository context to fill in"
  - output includes "Main language/framework" and "Test command"

### Status

- **Dogfood Phase 1 (Mechanical install)**: PASSED — 3 repos in under 10s
- **Dogfood Phase 2 (Spawn prompt UX)**: Patched in this release
- **Dogfood Phase 3 (Live Agent Teams trial)**: Not yet done — blocks v0.1.0 final

---

## v0.1.0-rc1 — 2026-05-05

### Added

- **4-role default team templates**
  - `team-coordinator` — decomposes tasks, routes work; does not implement code
  - `team-implementer` — edits code, follows spec; does not approve own work
  - `team-reviewer` — reviews code, read-only; does not modify implementation
  - `team-tester` — runs tests, records results; does not approve final merge alone

- **7-stage team process contract** (`TEAM_PROCESS.md`) installed at
  `.claude/teamkit/process/TEAM_PROCESS.md`

- **Evidence artifact schema** (`src/schema/process-evidence.schema.json`) and
  standalone checker (`src/validate_process.py`)

- **Manifest v0 schema** (`src/schema/manifest.schema.json`) with sha256
  file-integrity tracking, validated with JSON Schema draft 2020-12

- **CLI: `teamkit init default`**
  - `--dry-run` — preview install without writing files
  - `--force` — overwrite conflicting files (see [Safety](#safety))
  - Atomic: aborts before copying anything if conflicts exist and `--force` is
    not set

- **CLI: `teamkit validate`** — full RTK installation health check:
  - Agent frontmatter validates against the 8-field RTK schema
  - Manifest exists and is valid JSON with all required fields
  - Every managed file is present on disk
  - Every managed file sha256 matches the manifest record
  - Process contract file exists

- **CLI: `teamkit spawn-prompt`** — prints a copy-pasteable Agent Teams
  launch prompt that includes all installed role descriptions

- **CLI: `teamkit diff`** — shows per-file drift status:
  `MODIFIED` (local edit), `UPGRADABLE` (new template version), `MISSING`

- **CLI: `teamkit upgrade`** — dry-run preview of upgradable files
  (`--apply` not implemented in v0.1.0)

- **CLI: `teamkit uninstall`** — dry-run preview of files to remove
  (`--apply` not implemented in v0.1.0)

- **`bin/teamkit`** — POSIX shell wrapper; install on PATH or run directly
  from the cloned repo

- **Dogfood walkthrough** (`docs/product/example-walkthrough.md`) — plain
  repo → RTK-ready in one session

- **Release readiness checklist** (`docs/product/release-checklist.md`)

### Safety

- RTK **never reads or writes `~/.claude/teams`** — by design; verified in
  tests
- `init` is **atomic**: checks all target paths for conflicts before copying
  any file; no partial installs
- `upgrade` and `uninstall` are **dry-run only** — no destructive write mode
  in v0.1.0
- `--force` prints a WARNING for each overwritten file and requires explicit
  opt-in

### Known Limitations

- `upgrade --apply` not implemented (dry-run preview only)
- `uninstall --apply` not implemented (dry-run preview only)
- Only one team template (`default`) is supported
- No package installer — run via `python3 src/teamkit.py` or `bin/teamkit`
- No CI integration or automated release workflow
- No MCP server, hooks, adapters, Web dashboard, or background service
