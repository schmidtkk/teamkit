# Default Team Process Contract

This contract governs how the default RTK agent team operates. All agents must
follow it. This is a protocol, not a workflow engine. RTK does not execute
workflows or run agents — it deploys this contract alongside role templates so
agents have enforceable process expectations.

---

## Core Principles

- **No evidence, no pass.**
- **No scope, no implementation.**
- **No plan, no edit.**
- **No implementation evidence, no review.**
- **No review evidence, no approval.**
- **No test command output, no verified.**
- **No implementer self-approval.**
- **Never read, write, or edit `~/.claude/teams`.**

---

## Process Stages

### Stage 1 — Scope

| | |
|---|---|
| **Owner** | `team-coordinator` |
| **Required evidence** | A written scope statement listing: task description, acceptance criteria, files or areas in scope, files or areas explicitly out of scope |
| **Pass condition** | Scope document exists and was reviewed by the user or coordinator before implementation starts |
| **Blocked condition** | Implementation begins before scope is confirmed; scope is vague or missing acceptance criteria |

The coordinator must produce a scope evidence artifact before any implementation
task is routed. Scope evidence must be available as a reference throughout the
session.

---

### Stage 2 — Plan

| | |
|---|---|
| **Owner** | `team-coordinator` or `team-implementer` |
| **Required evidence** | A written plan listing: files to read, files expected to change, approach summary, risks identified |
| **Pass condition** | Plan exists and references the scope from Stage 1 |
| **Blocked condition** | Editing begins before a plan exists; plan does not reference scope; plan contradicts scope |

The plan is a short technical proposal, not a full design document. It must be
produced before any file is edited.

---

### Stage 3 — Implement

| | |
|---|---|
| **Owner** | `team-implementer` |
| **Required evidence** | Implementation evidence listing: every file changed (with description of change), test command run, test result output |
| **Pass condition** | All three evidence items (files changed, test command, test result) are present; tests pass |
| **Blocked condition** | No files-changed list; no test command run; test result is missing or fabricated; implementer claims pass without running tests |

The implementer must produce evidence even for small changes. "I changed X and
it should work" is not evidence. Evidence means the actual command was run and
the output is shown.

---

### Stage 4 — Self-check

| | |
|---|---|
| **Owner** | `team-implementer` |
| **Required evidence** | Self-check record listing: commands or checks run, risks identified, any open concerns |
| **Pass condition** | At least one check was run; risks are explicitly stated (even if "none identified") |
| **Blocked condition** | Self-check is skipped; self-check claims no risks without running any verification |

The implementer may not approve their own work. Self-check is a separate step
from implementation. It produces a risk statement, not an approval.

---

### Stage 5 — Review

| | |
|---|---|
| **Owner** | `team-reviewer` |
| **Required evidence** | Review evidence listing: files read (not summaries), verdict (PASS / WARN / FAIL), reasons |
| **Pass condition** | filesRead is non-empty; verdict is PASS or WARN with reasons; reviewer did not modify any files |
| **Blocked condition** | Review passes without filesRead evidence; reviewer modified source files; reviewer approved based on implementer summary only |

The reviewer must read the actual files and diff, not only the implementer's
summary. A review PASS without filesRead evidence is invalid.

---

### Stage 6 — Test / Verify

| | |
|---|---|
| **Owner** | `team-tester` |
| **Required evidence** | Test evidence listing: commands run, test output, pass/fail counts, classification (regression vs pre-existing) |
| **Pass condition** | commandsRun or testsRun is non-empty; test output is shown; counts are accurate |
| **Blocked condition** | Tester claims verified without running a command; test output is missing; counts are fabricated |

The tester must run the actual test commands and show the output. Claiming
"tests pass" without running a command is not evidence.

---

### Stage 7 — Release Summary

| | |
|---|---|
| **Owner** | `team-coordinator` |
| **Required evidence** | Release summary listing: what changed (files), what was verified (test results), decisions made (at least 3), any open risks |
| **Pass condition** | All prior stages have evidence artifacts; at least 3 decisions are documented; open risks are stated |
| **Blocked condition** | Release summary is produced without prior stage evidence; decisions list has fewer than 3 entries; open risks are not stated |

The coordinator produces the release summary only after implementation, review,
and test evidence all exist. The coordinator must not approve on behalf of roles
that have not produced evidence.

---

## Evidence Artifact Location

Process evidence artifacts are stored at:

```
.claude/teamkit/evidence/<runId>-<stage>.json
```

Evidence files conform to `src/schema/process-evidence.schema.json` and are
validated by `src/validate_process.py`.

---

## Explainability Cards (V0)

Agent teams should also maintain a small set of **cards** during a run. Cards
are a higher-level explanation layer on top of process evidence and live in
a per-run bundle at `.agent-runs/<runId>/cards/*.json`. See
`docs/protocol/card-protocol.md` and `docs/protocol/run-bundle-protocol.md`.

Required card types: `intent`, `plan`, `change`, `decision`, `risk`, `test`,
`handoff`.

Role ownership:

- `team-coordinator` owns the `intent` and `handoff` cards.
- `team-implementer` owns the `change` card.
- `team-reviewer` owns the `risk` card and the decision-review pass on the
  `decision` card.
- `team-tester` owns the `test` card.
- A human may confirm or override any card.

`src/validate_run_bundle.py` validates a run bundle's structural and
cross-card rules. `src/explainability_score.py` reports a suggested final
status (e.g. `review_ready`, `merge_ready`, `blocked_by_missing_cards`,
`blocked_by_drift`).

Cards do not replace process evidence. Evidence files in
`.claude/teamkit/evidence/` remain the record of *what was done*; cards are
the record of *what it meant*.

---

## What RTK Does NOT Own

RTK deploys this contract as a template. RTK does not:
- Execute workflow steps or run agents
- Enforce stage gates at runtime
- Write to `~/.claude/teams`
- Manage GitHub Issues, PRs, or worktrees
- Replace any existing harness tool

Compliance with this contract is the responsibility of the agents following it.
