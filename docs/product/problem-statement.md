# Problem Statement: Repo Team Kit

## The User
A developer using Claude Code or coding agents who wants a
repo-local agent team setup without rebuilding it from scratch
for every new project.

## The Pain
- Repeatedly writing team prompts from scratch per repo
- Unclear role boundaries (who can edit code? who can approve?)
- Repo-to-repo drift: each repo ends up with a different team setup
- Repeatedly re-explaining how to launch an Agent Team to Claude

## Why Existing Tools Are Not Enough
- Claude Agent Teams — runtime only, does not install repo templates
- Claude Subagents — individual role files, no team lifecycle
- CCPM — GitHub Issues, PRDs, worktrees; not template management
- Superpowers — workflow methodology, not template installer
- Spec Kit / OpenSpec / cc-sdd — spec workflows, not team setup

None provides repo-local agent team template lifecycle management.

## RTK's Minimal Value
RTK makes a plain repo agent-team-ready by:
1. Installing editable role templates into the repo
2. Validating those templates
3. Generating a copy-pasteable Agent Teams spawn prompt

## Five-Minute Onboarding Definition
A user can run:

  teamkit init default
  teamkit validate
  teamkit spawn-prompt

and immediately understand how to launch an Agent Team from
repo-local roles. No runtime config. No ~/.claude/teams writes.

## Success Criteria
- Clear 4-role default team installed
- Generated templates are editable by the developer
- Validation catches broken frontmatter
- Spawn prompt is copy-pasteable into Claude Code
- No writes to ~/.claude/teams
- No replacement of existing harness tools

## Non-Success Criteria
Building any of the following is out of scope:
- Workflow executor
- Worktree manager
- GitHub Issues manager
- Spec Kit replacement
- Agent Teams runtime manager
