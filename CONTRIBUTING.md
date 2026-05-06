# Contributing to Repo Team Kit

## Development Protocol

Read `CLAUDE.md` for the full development protocol. Before making changes, also read `docs/memory/status.md` to understand the current stage and what is in/out of scope. Update `docs/memory/status.md` after every session.

## Running Tests

```bash
python3 src/validate.py --agents-dir templates/default/agents --all-files
python3 tests/test_schema.py
python3 tests/test_process.py
python3 tests/test_manifest_schema.py
python3 tests/test_teamkit_cli.py
python3 tests/test_teamkit_maintenance.py
python3 tests/test_teamkit_g.py
python3 tests/test_teamkit_validate_full.py
python3 tests/test_run_bundle_schema.py
python3 tests/test_validate_run_bundle.py
python3 tests/test_explainability_score.py
python3 tests/test_demo_harness.py
python3 tests/test_hook_enforcer.py
python3 tests/test_claude_hook_demo.py
python3 tests/test_team_config.py
python3 plugins/teamkit-plugin/tests/test_plugin.py
```

No feature is complete without a test command, a pass/fail result, and documented known limitations.

## Key Files

| File | Purpose |
|------|---------|
| `CLAUDE.md` | Development protocol |
| `docs/memory/status.md` | Current project state and next task |
| `docs/product/problem-statement.md` | User problem definition |
| `docs/product/plan-v2.md` | Staged implementation plan |
| `src/teamkit.py` | Main CLI (init / validate / spawn-prompt / maintenance) |
| `src/validate.py` | Dependency-free agent frontmatter validator |
| `src/validate_process.py` | Process evidence checker |
| `src/validate_team_config.py` | Team config validator |
| `src/validate_run_bundle.py` | Run bundle validator |
| `src/explainability_score.py` | Run bundle explainability score |
| `src/adapter_check.py` | Harness compatibility level check |
| `src/hook_enforcer.py` | Claude Code hook enforcement script |
| `src/schema/agent-frontmatter.json` | Canonical RTK agent schema |
| `src/schema/manifest.schema.json` | Manifest v0 schema |
| `src/schema/team-config.schema.json` | Team configuration schema |
| `src/schema/run-bundle.schema.json` | Run bundle (run.json) schema |
| `src/schema/card.schema.json` | Card schema |
| `src/schema/hook-registry.schema.json` | Hook registry schema |
| `templates/default/agents/` | Default 4-role agent templates |
| `templates/default/process/TEAM_PROCESS.md` | 7-stage team process contract |
| `templates/default/team.config.json` | Default team configuration |
| `templates/default/adapters/claude-code/` | Example Claude Code settings (manual copy) |
| `plugins/teamkit-plugin/` | Claude Code plugin (slash commands + skills) |
| `docs/protocol/claude-code-hooks-protocol.md` | Hook enforcement protocol |
| `docs/protocol/card-protocol.md` | Card protocol |
| `docs/protocol/run-bundle-protocol.md` | Run bundle layout + rules |
| `docs/protocol/harness-interop-protocol.md` | RTK / harness / panel boundary |
| `docs/demo/end-to-end-harness-demo.md` | 5-minute end-to-end walkthrough |
| `docs/demo/real-claude-code-e2e.md` | Real Claude Code E2E (Run 006 record) |
| `demos/mock_harness_run.py` | Deterministic mock harness |
| `demos/mock_claude_hook_run.py` | Mock Claude hook chain demo |
| `demos/claude_code_e2e_runner.sh` | Real Claude Code E2E runner |

## Template Package Layout

```
templates/default/agents/   — Claude subagent templates (validated by src/validate.py)
templates/default/process/  — process contract documents (not subagent files)
```

This separation prevents non-agent process documents from being validated as subagent templates. The manifest tracks both using the `kind` field (`agent-template` vs `process-contract`).

## Safety Protocol

Never commit: `.env`, `.env.*`, tokens, API keys, SSH keys, `node_modules`, large build artifacts, temp files.

Never modify: `~/.claude/teams`
