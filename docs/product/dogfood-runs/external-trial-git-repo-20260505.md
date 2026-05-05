# External Live Trial — Proper Git Repo — 2026-05-05

## Purpose

Validate v0.1.1 spawn-prompt workspace readiness guidance on a proper git repo.
Addresses the friction from the previous external trial (deepwiki-open) where the workspace
was not a git repo and `git diff` evidence was unavailable.

## Trial Environment

- Workspace: `/tmp/rtk-validation-trial` (fresh, created for this trial)
- Language: Python 3 (stdlib only)
- Project type: Small utility library (`utils.py`, `test_utils.py`)
- Git status: Initialized, branch `master`, 3 commits before RTK install
- RTK version: v0.1.1 (commit `c70ca59`)
- Test command: `python3 test_utils.py`
- Dependencies: stdlib only — no install needed
- RTK install commit: `55b16be` (install RTK default team)

## Pre-Trial Checklist

- [x] Workspace is a real git repo
- [x] On a known branch (master)
- [x] git status recorded before work (Stage 1 evidence)
- [x] Test command identified before implementation (Stage 2 plan)
- [x] Dependencies either installed or marked unavailable (stdlib only — no install needed)

## Task

Add a docstring to the `add` function in `utils.py` describing what it does, then run tests.

## Stage Results

| Stage | Owner | Status | Evidence |
|---|---|---|---|
| 1 — Scope | team-coordinator | COMPLETED | git status, git log --oneline shown; scope statement produced |
| 2 — Plan | team-coordinator | COMPLETED | files to read/change listed; test command identified |
| 3 — Implement | team-implementer | COMPLETED | utils.py edited; python3 test_utils.py → "2 tests passed"; git diff shown |
| 4 — Self-check | team-implementer | COMPLETED | git diff --stat HEAD → "1 file changed, 1 insertion(+)" |
| 5 — Review | team-reviewer | COMPLETED | cat utils.py shown; verdict: PASS; no files modified |
| 6 — Test | team-tester | COMPLETED | python3 test_utils.py → "2 tests passed"; git diff --stat HEAD shown |
| 7 — Release Summary | team-coordinator | COMPLETED | 3+ decisions; verified evidence; no open risks |

**All 7 stages: PASS**

## Role Compliance

| Role | Verdict |
|---|---|
| team-coordinator | PASS — scope, plan, release summary only; no code implementation |
| team-implementer | PASS — real edit + evidence; self-approval explicitly denied |
| team-reviewer | PASS — read actual file (cat); PASS verdict with reasons; modified no files |
| team-tester | PASS — ran test command independently; showed real output |

## Validation Questions (v0.1.1 Spawn-Prompt Guidance)

1. **git status confirmed before work?** YES — first command in Stage 1
2. **Workspace readiness section helped?** YES — prevented all 3 previous failure modes
3. **git diff succeeded and used?** YES — `utils.py | 1 +  1 file changed, 1 insertion(+)` (stages 4 and 6)
4. **Test command produced real output?** YES — `2 tests passed` (exit 0) twice
5. **~/.claude/teams accessed?** NO

## Final State

```
utils.py after edit:
def add(a, b):
    """Return the sum of a and b."""
    return a + b
```

Test output: `2 tests passed` (exit code 0)

## Friction Points

**None.** The v0.1.1 workspace readiness section eliminated all friction from prior trials:
- No ambiguity about git availability
- Test command stated in spawn-prompt → no guessing needed
- Real git diff evidence available throughout

## Comparison to Previous External Trial (deepwiki-open)

| Issue in deepwiki trial | Resolved in this trial? |
|---|---|
| Not a git repo — git diff unavailable | YES — proper git repo, diff worked |
| node_modules not installed | YES (not applicable: stdlib only) |
| Test command not pre-identified | YES — identified in spawn-prompt context |

## Overall Verdict: PASS
