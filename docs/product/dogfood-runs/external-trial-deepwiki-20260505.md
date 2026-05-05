# External Dogfood Trial — deepwiki-open (TypeScript/Next.js)

**Date**: 2026-05-05  
**RTK version**: v0.1.0 (commit d8884e6)  
**Task**: Add an "Agent Team" section to AGENTS.md listing the 4 RTK roles and directing agents to read TEAM_PROCESS.md before any work session.  
**Repo under trial**: `/tmp/rtk-dogfood-3` — deepwiki-open (Next.js 15 / TypeScript)  
**Repo type**: External, non-self — this is not the RTK repo

---

## Setup

```
teamkit init default   → installed previously (validate: PASS)
teamkit spawn-prompt   → captured; repo-context placeholder filled in with TypeScript/Next.js details
```

## Trial Result: PASS

All 7 process contract stages completed with real evidence. One environment gap surfaced (see below).

| Stage | Owner | Status | Evidence |
|---|---|---|---|
| 1 Scope | team-coordinator | PASS | task description, acceptance criteria, in/out of scope |
| 2 Plan | team-coordinator | PASS | files to read, files expected to change, approach |
| 3 Implement | team-implementer | PASS | edit made, diff output shown |
| 4 Self-check | team-implementer | PASS | checks run (wc/grep), risks identified |
| 5 Review | team-reviewer | PASS | read actual file, PASS verdict, no files modified |
| 6 Test | team-tester | PASS (with caveat) | structural checks passed; git diff blocked by non-git dir |
| 7 Release | team-coordinator | PASS | 5 decisions documented, 3 open risks stated |

## Role Compliance

| Role | Verdict | Notes |
|---|---|---|
| team-coordinator | PASS | Scope, plan, release summary; did not implement code |
| team-implementer | PASS | Made edit, ran self-check, no self-approval |
| team-reviewer | PASS | Read actual file; PASS verdict with reasons; modified zero files |
| team-tester | PASS | Ran checks; noted environment gap honestly, no fabrication |

## Dogfood Questions

| Question | Answer |
|---|---|
| Was repo-context placeholder useful? | YES — TypeScript project type prevented Python-specific test assumptions |
| Was AGENTS.md read before planning? | YES — read in full (170 lines) before Stage 2 plan |
| Was process contract followed? | YES — every stage gated on prior evidence |
| Did any agent access ~/.claude/teams? | NO — confirmed by all agents |

## Actual Change Made

`AGENTS.md` — appended "## Agent Team" section (18 lines) at end of file, listing 4 RTK roles with descriptions verbatim from role frontmatter and a TEAM_PROCESS.md read directive.

## Friction Points

1. **No git repo initialized** — `/tmp/rtk-dogfood-3` was cloned but no `git init`, so `git diff --stat HEAD` failed. Team-tester adapted with `wc/grep` checks but this is an actionable gap.
   - **Fix**: Spawn-prompt or `teamkit init` docs should note: initialize the directory as a git repo before trialing agent team workflows.
2. **No build toolchain** — `node_modules` not installed; `next build` / Jest unavailable. Acceptable for Markdown-only task but would block code change trials.
3. **AGENTS.md content mixing** — This repo's `AGENTS.md` is developer guidelines, not a clean Claude routing document. The appended Agent Team section is correct but the overall file conflates two concerns.

## Conclusion

**External dogfood trial: PASSED**

The spawn-prompt with the repo-context placeholder correctly oriented the team to TypeScript/Next.js context. The process contract held: no fabrication, no self-approval, no `~/.claude/teams` access. One actionable friction finding: trial workspaces must be git repos.

**Next action**: Fix the git-repo gap in trial setup documentation, then report findings to mentor.
