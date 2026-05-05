# RTK Dogfood Summary — v0.1.0

This document summarizes all dogfood validation completed for RTK v0.1.0.

---

## Phase 1 — Mechanical Install (3 repos)

**Verdict**: PASSED

| Repo | Type | Install time | Validate | spawn-prompt usability |
|---|---|---|---|---|
| RTK itself | Python CLI | 1s | PASS | 4/5 |
| submit-train-mcp | Python MCP server | 1s | PASS | 4/5 |
| deepwiki-open | Next.js / TypeScript | 6s | PASS | 3/5 (generic) |

**Friction found**: spawn-prompt contained `docs/memory/status.md` (RTK-internal path), and was too generic for TypeScript repos.

---

## Phase 2 — Spawn Prompt UX Patch (v0.1.0-rc2)

**Verdict**: PATCHED

Changes applied in rc2:
- Removed `docs/memory/status.md` from spawn-prompt output
- Added generic repo instructions: `CLAUDE.md`, `AGENTS.md`, `README.md`
- Added editable **Repository context** placeholder block
- Strengthened Agent Teams handoff constraints

---

## Phase 3 — Live Agent Teams Trial (RTK self, v0.1.0-rc2)

**Verdict**: PASSED

- Repo: RTK itself (`/home/weidongguo/workspace/teamkit`)
- Task: Add v0.1.0-rc2 release candidate note to README.md
- All 7 process contract stages completed with real evidence
- No fabrication, no self-approval, no `~/.claude/teams` access
- Tests: 115 passed, 0 failed
- Trial record: [phase3-live-trial-20260505.md](dogfood-runs/phase3-live-trial-20260505.md)

---

## External Trial — deepwiki-open (TypeScript/Next.js, v0.1.0)

**Verdict**: PASSED

- Repo: deepwiki-open (Next.js 15 / TypeScript, non-self external repo)
- Task: Add "Agent Team" section to AGENTS.md with role list and TEAM_PROCESS.md directive
- All 7 process contract stages completed with real evidence
- No fabrication, no self-approval, no `~/.claude/teams` access
- Repo-context placeholder prevented Python-specific test assumptions
- AGENTS.md read before planning
- Trial record: [external-trial-deepwiki-20260505.md](dogfood-runs/external-trial-deepwiki-20260505.md)

### Key Finding: repo-context placeholder works

The placeholder correctly oriented the agent to TypeScript/Next.js context:
- No `pytest` or `python` commands were attempted
- Toolchain gap (`node_modules` not installed) was noted explicitly rather than ignored
- Tester adapted evidence to available commands rather than fabricating output

---

## Friction Inventory

| # | Finding | Severity | Status |
|---|---|---|---|
| 1 | spawn-prompt: `docs/memory/status.md` RTK-internal leak | High | Fixed in rc2 |
| 2 | spawn-prompt: too generic for TypeScript repos | Medium | Mitigated in rc2 (context placeholder) |
| 3 | Trial workspace not a git repo → `git diff` fails | Medium | Addressed in v0.1.1 (spawn-prompt guidance) |
| 4 | `node_modules` not installed → Jest/Next.js tests unavailable | Low | Documented (manual setup required) |
| 5 | `AGENTS.md` can mix developer guidelines with RTK routing | Low | Documented (user concern, not RTK bug) |

---

## Product Conclusion

RTK v0.1.0 is validated:

- **5-minute onboarding** works across Python CLI, Python MCP, and TypeScript/Next.js repos
- **Process contract** holds across self and external trials — no evidence-free stages, no self-approval, no `~/.claude/teams` access
- **spawn-prompt** with repo-context placeholder is usable across different stack types
- **git readiness guidance** added in v0.1.1 to address the one remaining friction

### Next milestone: v0.1.1 Dogfood Findings → Product Hardening

After v0.1.1, run one more external trial on a properly initialized git repo, then decide between:
- A. Safe `uninstall --apply`
- B. Safe `upgrade --apply`
- C. Packaging
- D. Optional template expansion

Mentor recommendation: safe `uninstall --apply` before `upgrade --apply`.
