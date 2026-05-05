# Changelog

All notable changes to Repo Team Kit are documented here.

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
