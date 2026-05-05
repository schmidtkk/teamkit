# Repo Team Kit — Project Roadmap

## Goal

Turn a plain repository into an agent-team-ready repository in about
five minutes.

## Stages

| Stage | Name                              | Status    |
|-------|-----------------------------------|-----------|
| A     | Protocol & Memory Docs            | ✅ Done   |
| B     | Issue #1 Cleanup                  | ✅ Done   |
| C     | 4-Role Default Team Templates     | ✅ Done   |
| C.5   | Process Contract + Evidence Gate  | ✅ Done   |
| C.6   | Template Package Layout Cleanup   | ✅ Done   |
| D     | Manifest v0 Schema                | ✅ Done   |
| E     | Minimal init / validate / spawn   | ✅ Done   |
| F     | Diff / Upgrade / Uninstall Dry-Run| ✅ Done   |
| G     | MVP Hardening + Init Dry-Run      | ✅ Done   |
| H     | v0.1.0 Release Candidate          | ✅ Done   |

## Stage E: Minimal CLI (complete)

First complete end-to-end user loop is working:

  python3 src/teamkit.py init default
  python3 src/teamkit.py validate
  python3 src/teamkit.py spawn-prompt

`init default`   — copies templates to .claude/, writes manifest.json
`validate`        — validates installed .claude/agents/team-*.md
`spawn-prompt`    — prints copy-pasteable Agent Teams launch prompt

All commands support `--target-dir DIR` to target a different directory.
78 integration tests passing (tests/test_teamkit_cli.py).

## Stage F: Maintenance (complete)

  python3 src/teamkit.py diff
  python3 src/teamkit.py upgrade     # always dry-run; --apply not yet supported
  python3 src/teamkit.py uninstall   # always dry-run; --apply not yet supported

`diff`        — detects local edits (MODIFIED) and available template upgrades (UPGRADABLE)
`upgrade`     — preview which installed files would be overwritten by current templates
`uninstall`   — preview which managed files and dirs would be removed

43 maintenance tests passing (tests/test_teamkit_maintenance.py).

## Stage G: MVP Hardening + Init Dry-Run (complete)

  bin/teamkit init default --dry-run   # preview without writing
  bin/teamkit init default --force     # overwrite conflicts

`init --dry-run`  — previews install plan; lists conflicts and exits 1 if blocked
`init --force`    — overwrites existing RTK target paths (use deliberately)
`bin/teamkit`     — thin POSIX shell wrapper; run from repo root or add to PATH

60 hardening tests passing (tests/test_teamkit_g.py).
Walkthrough: docs/product/example-walkthrough.md

## Stage H: v0.1.0 Release Candidate (complete)

`teamkit validate` is now a full RTK installation health check:
- Agent frontmatter validates against the 8-field RTK schema
- Manifest exists and is valid JSON with all required fields
- Every managed file is present on disk
- Every managed file sha256 matches the manifest record
- Process contract file exists
- Path traversal protections for manifest-listed paths

45 full-validate tests passing (tests/test_teamkit_validate_full.py).

CHANGELOG.md and docs/product/dogfood-plan.md created.
upgrade and uninstall clearly documented as dry-run only in v0.1.0.

## Next Steps (post v0.1.0-rc1 review)

1. **Tag v0.1.0** — if review passes
2. **Run dogfood plan** on at least 3 real repos (see docs/product/dogfood-plan.md)
3. **Decide what comes next** based on dogfood findings:
   - `upgrade --apply` and `uninstall --apply` (Stage I)
   - 8-role template library expansion
   - CI integration / automated checks
   - Adapter documentation for specific repo types

**Do not add new scope before dogfood results are in.**

## Out of Scope (forever)

- ~/.claude/teams — never read, written, or managed by RTK
- Workflow executor / agent runtime
- GitHub Issues / PR management
- Worktree lifecycle management
- MCP server, Web UI, daemon
- CCPM / Superpowers / Spec Kit replacement

## Key Files

  src/teamkit.py                          — RTK CLI
  src/validate.py                         — agent frontmatter validator
  src/validate_process.py                 — process evidence checker
  src/schema/agent-frontmatter.json       — RTK agent schema
  src/schema/manifest.schema.json         — manifest v0 schema
  src/schema/process-evidence.schema.json — evidence artifact schema
  templates/default/agents/              — 4 default agent templates
  templates/default/process/             — process contract
  docs/manifest-reference.md             — manifest format reference
  docs/schema-reference.md               — agent schema reference
