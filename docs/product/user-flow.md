# User Flow: From Plain Repo to Agent-Team-Ready Repo

## 1. First-Time Setup

  teamkit init default

Installs the default 4-role team templates into the repo.

## 2. Validate Repo-Local Templates

  teamkit validate

Checks that all team-*.md frontmatter conforms to the RTK schema.

## 3. Generate Agent Teams Launch Prompt

  teamkit spawn-prompt

Produces a copy-pasteable prompt the developer pastes into
Claude Code to start an Agent Team session.

## 4. Human Handoff to Claude Agent Teams

The developer copies the spawn prompt into Claude Code.
RTK's job ends here.
RTK does not create, read, or edit ~/.claude/teams.

## 5. Maintenance Flow

  teamkit diff                 # compare local templates vs source
  teamkit upgrade --dry-run    # preview upgrades before applying
  teamkit uninstall --dry-run  # preview removal before applying

## 6. Example Default Team

  team-coordinator   — routes tasks, no direct code edits
  team-implementer   — edits code, follows spec
  team-reviewer      — read-only review, no code modifications
  team-tester        — runs and records tests

## 7. Template Package Layout

Templates are organized into two subdirectories:

  templates/default/agents/   — Claude subagent templates
    team-coordinator.md
    team-implementer.md
    team-reviewer.md
    team-tester.md

  templates/default/process/  — process contract documents
    TEAM_PROCESS.md

This separation prevents non-agent process documents from being
validated as subagent templates by `src/validate.py`.

## 8. Expected Files After Init

  .claude/agents/team-coordinator.md
  .claude/agents/team-implementer.md
  .claude/agents/team-reviewer.md
  .claude/agents/team-tester.md
  .claude/teamkit/manifest.json
  .claude/skills/teamkit/SKILL.md   (optional)

---

## Evidence-Aware Flow

RTK deploys a team process contract alongside role templates. The
evidence-aware flow works as follows:

1. **RTK deploys roles and process contract**
   `teamkit init default` installs role templates and
   `templates/default/process/TEAM_PROCESS.md` into the repo.

2. **Agent Team follows process contract**
   Each agent reads `TEAM_PROCESS.md` and produces evidence
   artifacts for their stage (scope, plan, implement, self-check,
   review, test, release-summary).

3. **Agents produce evidence artifacts**
   Evidence files are stored at:
   `.claude/teamkit/evidence/<runId>-<stage>.json`
   They conform to `src/schema/process-evidence.schema.json`.

4. **validate_process.py checks PASS claims for minimum evidence**
   Run `python3 src/validate_process.py --dir .claude/teamkit/evidence`
   to detect hollow PASS claims such as:
   - review PASS without filesRead
   - test PASS without commandsRun
   - implement PASS without filesChanged

5. **RTK does not run the workflow**
   RTK deploys the contract and the checker. The agents are
   responsible for compliance. RTK is not an executor.
