# RTK Live Trial Readiness Checklist

Use this checklist before running a live Claude Code Agent Teams trial in any repository.

---

## Git and Version Control

- [ ] This directory is initialized as a git repository (`git status` returns without error)
- [ ] Current branch is known
- [ ] Working tree status is known (`git status` — no untracked surprises)
- [ ] Base commit is known (for `git diff`-based evidence)

If not a git repo: state explicitly in evidence that `git diff` is unavailable and use alternative verification (file existence, `wc -l`, grep) instead.

---

## Test and Build Commands

- [ ] Test command is identified and documented (e.g., `pytest`, `npm test`, `jest`)
- [ ] Build/typecheck command is identified if applicable (e.g., `npm run build`, `tsc --noEmit`)
- [ ] Dependencies are installed, or their absence is explicitly documented before any implementation work

If dependencies are not installed: state this in the scope evidence artifact. Do not claim verification without running the actual command.

---

## Repository Instructions

- [ ] `CLAUDE.md` read if present
- [ ] `AGENTS.md` read if present
- [ ] `README.md` read if present
- [ ] `.claude/teamkit/process/TEAM_PROCESS.md` read — **required**

---

## RTK Installation

- [ ] `teamkit validate` passes (no errors)
- [ ] `.claude/agents/` contains the expected role files
- [ ] `.claude/teamkit/manifest.json` exists and tracks all managed files

---

## Process Contract Requirements

- [ ] All agents have read the process contract before starting
- [ ] Scope evidence will be produced before any implementation begins
- [ ] Plan evidence will reference the scope
- [ ] Implementation evidence will include: files changed, test command run, test output
- [ ] Review evidence will include: files actually read (not summaries), verdict with reasons
- [ ] Test evidence will include: command run, actual output shown
- [ ] Release summary will include: at least 3 decisions, open risks

---

## Safety Boundaries

- [ ] No agent will read, write, or edit `~/.claude/teams`
- [ ] `team-reviewer` will not modify source files
- [ ] `team-implementer` will not self-approve their own work
- [ ] RTK does not create or manage Claude Agent Teams runtime state

---

## Quick Check Command

Run this before starting the trial to confirm RTK installation is valid:

```bash
teamkit validate
```

Expected output:
```
RTK installation valid: 4 agent(s), manifest OK, process contract OK.
```
