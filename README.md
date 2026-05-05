# Repo Team Kit

## What It Is
Repo Team Kit (RTK) is a repo-local agent team template lifecycle
manager. It installs editable, versioned agent role templates into
a repository so developers can launch a Claude Agent Team without
rebuilding team setup from scratch each time.

## What Problem It Solves
A plain repo has code and a README, but no agent team structure.
RTK solves the repeated work of:
- defining team roles and responsibilities
- setting permission boundaries per role
- storing role prompts in a consistent location
- generating a spawn prompt to launch an Agent Team

## What It Does Not Do
- Does not run Agent Teams
- Does not manage ~/.claude/teams (never reads or writes this path)
- Does not replace CCPM, Superpowers, Spec Kit, or OpenSpec
- Does not manage worktrees, GitHub Issues, or PRs
- Does not include a workflow executor, MCP server, or Web UI

## Current Status
v0.1.0-rc2 release candidate. Stages A through H complete.
Protocol docs, 4-role templates, process contract, template layout
cleanup, manifest v0 schema, minimal CLI, maintenance dry-run
commands, init dry-run + conflict protection, and full install
validation are all done.

## Usage

Run the RTK CLI with Python 3 — no dependencies to install:

  # Install default team templates into this repo
  python3 src/teamkit.py init default

  # Validate installed agent templates
  python3 src/teamkit.py validate

  # Print copy-pasteable Agent Teams launch prompt
  python3 src/teamkit.py spawn-prompt

  # Show drift between installed files and current templates
  python3 src/teamkit.py diff

  # Preview which files would be upgraded (dry-run only)
  python3 src/teamkit.py upgrade

  # Preview which files would be removed (dry-run only)
  python3 src/teamkit.py uninstall

  # Actually remove managed files (with confirmation prompt)
  python3 src/teamkit.py uninstall --apply

  # Remove managed files without prompt (for scripts)
  python3 src/teamkit.py uninstall --apply --yes

  # Back up modified files before removing them
  python3 src/teamkit.py uninstall --apply --yes --backup

> **Note (v0.2.0-alpha1):** `uninstall --apply` is now available with a
> comprehensive safety model: local-edit refusal, confirmation prompt
> (bypass with `--yes`), and optional `--backup` mode. `upgrade --apply`
> remains dry-run only. Use `uninstall` (no `--apply`) to preview without
> modifying files.

Use `--target-dir DIR` to target a directory other than the current one.

Use `--force` with `init` to overwrite RTK target paths when conflicts are
detected. `--force` overwrites any conflicting file regardless of origin —
it does not check whether those files were previously installed by RTK.
Use `--force` only when you intentionally want to replace existing files.
Without `--force`, `init` is safe-by-default: it aborts if any target file
already exists.

After `init default` the following files are created in the target repo:

  .claude/agents/team-coordinator.md      — coordinator role
  .claude/agents/team-implementer.md      — implementer role
  .claude/agents/team-reviewer.md         — reviewer role
  .claude/agents/team-tester.md           — tester role
  .claude/teamkit/process/TEAM_PROCESS.md — 7-stage process contract
  .claude/teamkit/manifest.json           — install manifest with sha256 hashes


## Process Contract and Hallucination Suppression

RTK deploys a team process contract (`templates/default/process/TEAM_PROCESS.md`)
alongside role templates. The process contract defines 7 stages
(scope, plan, implement, self-check, review, test, release-summary),
each with a required owner role and required evidence artifacts.

The evidence checker (`src/validate_process.py`) prevents common
agent hallucinations such as:
- Review PASS without any files read
- Test PASS without any commands run
- Implement PASS without any files changed
- Release PASS with fewer than 3 decisions documented

Run the evidence checker:

  python3 src/validate_process.py --dir .claude/teamkit/evidence

This is a template-level protocol, not a workflow engine. RTK does
not execute workflow steps or run agents. Compliance is the
responsibility of the agents following the contract.

## Current MVP Direction
The first working loop is complete:

  teamkit init default
  teamkit validate
  teamkit spawn-prompt

## How to Run Current Tests

  python3 src/validate.py --agents-dir templates/default/agents --all-files
  python3 tests/test_schema.py
  python3 tests/test_process.py
  python3 tests/test_manifest_schema.py
  python3 tests/test_teamkit_cli.py
  python3 tests/test_teamkit_maintenance.py
  python3 tests/test_teamkit_g.py
  python3 tests/test_teamkit_validate_full.py

## Key Files

  CLAUDE.md                                    — development protocol
  docs/memory/status.md                        — current project state
  docs/product/problem-statement.md            — user problem definition
  docs/product/plan-v2.md                      — staged implementation plan
  src/schema/agent-frontmatter.json            — canonical RTK agent schema
  src/schema/process-evidence.schema.json      — evidence artifact schema
  src/schema/manifest.schema.json              — manifest v0 schema
  src/validate.py                              — dependency-free agent validator
  src/validate_process.py                      — process evidence checker
  src/teamkit.py                               — minimal CLI (init/validate/spawn-prompt)
  tests/test_schema.py                         — schema/validator tests
  tests/test_process.py                        — process evidence tests
  tests/test_manifest_schema.py                — manifest schema tests
  tests/test_teamkit_cli.py                    — CLI integration tests
  tests/test_teamkit_maintenance.py            — maintenance dry-run tests
  tests/test_teamkit_g.py                      — init dry-run + hardening tests
  tests/test_teamkit_validate_full.py          — full install validation tests
  docs/manifest-reference.md                  — manifest format reference
  templates/default/agents/team-coordinator.md — default coordinator template
  templates/default/agents/team-implementer.md — default implementer template
  templates/default/agents/team-reviewer.md    — default reviewer template
  templates/default/agents/team-tester.md      — default tester template
  templates/default/process/TEAM_PROCESS.md    — team process contract

## Template Package Layout

  templates/default/agents/   — Claude subagent templates (validated by src/validate.py)
  templates/default/process/  — process contract documents (not subagent files)

This separation prevents non-agent process documents from being
validated as subagent templates. Manifest v0 tracks both directories
using the `kind` field (`agent-template` vs `process-contract`).

## Development Protocol
Before making any changes, read CLAUDE.md and
docs/memory/status.md. After making changes, update
docs/memory/status.md. See CLAUDE.md for full protocol.
