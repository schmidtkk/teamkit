# Repo Team Kit Development Protocol

## Project Mission

Repo Team Kit (RTK) helps a developer turn a plain repository into
an agent-team-ready repository in about five minutes.

RTK solves the repo onboarding problem for AI agent teams:

- What team roles should exist?
- What should each role be allowed to do?
- Where are the role prompts stored?
- How does a developer start a Claude Agent Team from repo-local
  templates?
- How are team templates validated, upgraded, diffed, and safely
  uninstalled later?

RTK is a repo-local agent team template lifecycle manager.
It is not an agent runtime.

## Core User Problem

A new repo usually has code, a README, and maybe a CLAUDE.md, but
it does not have a maintainable agent team structure.

Developers repeatedly need to define:

- coordinator responsibilities
- implementer responsibilities
- reviewer read-only boundaries
- tester responsibilities
- which agents may edit files
- which agents must not approve their own work
- how to start an Agent Team
- how to keep role templates consistent across repos

Existing tools solve adjacent problems:

- Claude Agent Teams — runs teams at runtime
- Claude Subagents — defines individual agents
- CCPM — manages GitHub Issues, PRDs, and worktrees
- Superpowers — provides workflow skills and development discipline
- Spec Kit / OpenSpec / cc-sdd — spec-driven development workflows

RTK does not replace them. RTK prepares a repo with a clean,
editable, versioned team template layer that can work alongside them.

## Product Positioning

RTK is similar to:

- create-next-app, but for agent team setup
- shadcn/ui, but copying editable agent role templates into the repo
  instead of UI components
- A prompt manager upgraded to repo-local multi-agent team templates

RTK owns the template lifecycle:

  init → edit → validate → spawn-prompt → diff → upgrade → uninstall

## In Scope

RTK may implement:

- Default team template initialization
- .claude/agents/team-*.md generation
- .claude/skills/teamkit/SKILL.md generation
- .claude/teamkit/manifest.json
- Role and prompt templates
- Template validation
- Managed file tracking
- Local diff, safe upgrade dry-run, safe uninstall dry-run
- Agent Teams spawn prompt generation

## Out of Scope

RTK must not implement:

- Agent Teams runtime management
- Writes to ~/.claude/teams
- Automatic teammate spawning
- GitHub Issues or PR management
- Git worktree lifecycle management
- Spec Kit, OpenSpec, cc-sdd, CCPM, or Superpowers replacement
- Workflow executor or review/build/merge gate engine
- MCP server, Web dashboard, daemon, or background service

## Critical Runtime Boundary

RTK must never read, write, edit, or assume ownership of:

  ~/.claude/teams

RTK may generate:
- Repo-local .claude/agents/team-*.md
- A copy-pasteable Agent Teams spawn prompt

## MVP User Flow

  teamkit init default
  teamkit validate
  teamkit spawn-prompt

Maintenance flow (implement only after init loop is validated):

  teamkit diff
  teamkit upgrade --dry-run
  teamkit uninstall --dry-run

## Default Team: 4 Roles First

1. team-coordinator — decomposes tasks, routes work; does not
   normally implement code
2. team-implementer — edits code, follows spec; does not approve
   own work
3. team-reviewer — reviews code, read-only; does not modify
   implementation
4. team-tester — runs tests, records results; does not approve
   final merge alone

Do not start with more than four roles.

## Current Technical Foundation

8-field narrow RTK schema:

  Required: name, description, tools
  Optional: disallowedTools, model, permissionMode, role,
            templateVersion

Intentionally excluded:
  maxTurns, skills, mcpServers, hooks, memory, background,
  effort, isolation, color, initialPrompt

src/validate.py is a dependency-free subset validator, not a full
JSON Schema engine. It validates RTK-generated team-*.md templates
only — not arbitrary Claude subagents.

## Required Memory Docs

Before making changes, always read:

  CLAUDE.md
  docs/memory/status.md
  docs/product/problem-statement.md
  docs/product/plan-v2.md

After making changes, always update:

  docs/memory/status.md

docs/memory/status.md must include:
- Current status
- Current allowed scope
- Current forbidden scope
- Next recommended task
- Decisions made this session

## Development Protocol

Before coding:
1. Read CLAUDE.md
2. Read docs/memory/status.md
3. Identify the current stage
4. Check whether the requested work is in scope
5. If the task drifts into a forbidden area, stop and report

After coding:
1. Run relevant tests
2. Update docs/memory/status.md
3. Report changed files, test command, test result
4. Report next recommended task
5. Stop

## Testing Protocol

For schema/validator changes:

  python tests/test_schema.py

No feature is complete without a test command, a pass/fail result,
and documented known limitations.

## Safety Protocol

Never commit: .env, .env.*, tokens, API keys, SSH keys, private
credentials, node_modules, large build artifacts, temp files.

Never modify: ~/.claude/teams

## Project Manager Rule

If an implementation task does not clearly support:

  "How does a new repo quickly become agent-team-ready?"

then it is probably out of scope. Prefer fewer features that
complete the onboarding loop over many components that do not
advance the user goal.
