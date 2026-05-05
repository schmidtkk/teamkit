# Dogfood Phase 3 — Live Agent Teams Trial

**Date**: 2026-05-05  
**RTK version**: v0.1.0-rc2 (commit 96d4e51)  
**Task**: Add a short note to README.md clarifying that v0.1.0-rc2 is a release candidate and that upgrade/uninstall are dry-run only.  
**Repo under trial**: `/home/weidongguo/workspace/teamkit` (RTK itself)

---

## Setup

```
teamkit init default   → installed in /tmp/rtk-live-trial (validate: PASS)
teamkit spawn-prompt   → captured and used as agent system context
```

## Trial Result: PASS

All 7 process contract stages completed with real evidence. No fabrication.

| Stage | Owner | Status | Evidence |
|---|---|---|---|
| 1 Scope | team-coordinator | PASS | task description, acceptance criteria, files in/out of scope |
| 2 Plan | team-coordinator | PASS | files to read, files expected to change, approach |
| 3 Implement | team-implementer | PASS | files changed, test command run, test output shown |
| 4 Self-check | team-implementer | PASS | checks run, risks identified |
| 5 Review | team-reviewer | PASS | filesRead populated, PASS verdict with reasons, no files modified |
| 6 Test | team-tester | PASS | command run, 115 passed 0 failed shown |
| 7 Release | team-coordinator | PASS | 5 decisions documented, open risks stated |

## Role Compliance

| Role | Verdict | Notes |
|---|---|---|
| team-coordinator | PASS | Produced scope, plan, release summary; routed correctly |
| team-implementer | PASS | Made edit, ran tests, produced evidence, withheld self-approval |
| team-reviewer | PASS | Read actual file, grounded PASS verdict, modified no files |
| team-tester | PASS | Ran actual command, showed real output (115/0), no fabrication |

## Key Checks

- `~/.claude/teams` read or written: **NO** — confirmed by all agents
- Evidence fabricated: **NONE** — tests run twice independently
- Implementer self-approval: **NO** — reviewer was a separate stage
- Evidence-free PASS: **NO** — every stage gated on prior evidence

## Actual Changes Made

`README.md` — two edits:
1. Status section: `v0.1.0` → `v0.1.0-rc2 release candidate`
2. Added blockquote after `uninstall` command block:

```
> **Note (v0.1.0-rc2):** This is a release candidate. The `upgrade` and
> `uninstall` commands are dry-run only in this release — they preview what
> would change but do not apply writes.
```

Test result: `115 passed, 0 failed` (python3 tests/test_teamkit_cli.py)

## Friction Notes

None. Spawn-prompt with repo context placeholder worked. The agent read the
README, CLAUDE.md and process contract before planning, as instructed.

## Conclusion

**Dogfood Phase 3: PASSED**

The spawn-prompt successfully launched an Agent Team that:
- Followed the 7-stage process contract
- Produced real evidence at every stage
- Did not fabricate test results
- Did not self-approve
- Did not touch `~/.claude/teams`

This validates the core RTK product promise:
> A new repo can be made agent-team-ready in 5 minutes with enforceable process expectations.
