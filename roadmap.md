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
