# RTK Card Protocol — V0

This document defines the **card protocol** that RTK-managed agent teams use
to make their work auditable and explainable. It is a protocol, not a
runtime. RTK validates run bundles produced by an agent team. RTK does not
run agents, manage worktrees, manage GitHub Issues/PRs, or provide a UI.

> Team Harness / RTK enforces the workflow.
> Agent Panel explains the workflow.
> Cards are the protocol between them.

A future Agent Panel may visualize cards. RTK does not provide that UI and
does not depend on it.

---

## Why Cards Exist

Agent runs accumulate **cognitive debt**: by the time the run finishes, the
human reviewer no longer knows what the original intent was, what was in
scope, what changed, or what risk remained. "Vibe coding" makes this worse:
small wins are demoed, but the surrounding scope drift is not.

A card is a small structured artifact that records one piece of that
context. Cards are designed to:

- **Reduce cognitive debt** — the run becomes a small set of cards instead
  of a long transcript.
- **Reduce intent drift** — the Intent Card is the reference any later card
  is checked against.
- **Make hand-offs explicit** — the Handoff Card states what the human is
  expected to review next.

A run bundle is **not complete** when an agent says "done". It is complete
when the seven cards exist, the evidence resolves, and gates have run.

---

## Required Card Types

| Card type   | Purpose |
|-------------|---------|
| `intent`    | Original goal, non-goals, allowed/forbidden scope, acceptance criteria. |
| `plan`      | Files expected to change, steps, risk level, rollback plan. |
| `change`    | Files that actually changed and why each change happened. |
| `decision`  | Key design choices, alternatives considered, consequences. |
| `risk`      | Risks, drift signals, mitigations referencing evidence. |
| `test`      | Commands run, status, any unverified work. |
| `handoff`   | Reviewer focus areas, merge recommendation, blocking questions. |

V0 requires **exactly one** of each card type per run bundle. Multiple
cards of the same type are forbidden in V0 — supersession is via the
`status: "superseded"` value, but the most recent active card is still
identified by file name.

---

## Shared Card Fields

Every card MUST include these top-level fields:

| Field           | Type    | Description |
|-----------------|---------|-------------|
| `id`            | string  | Stable card identifier within this run bundle. |
| `runId`         | string  | Run bundle identifier. Must match `run.json#runId`. |
| `type`          | string  | One of the seven required types. |
| `status`        | string  | One of: `draft`, `confirmed`, `changed`, `stale`, `superseded`, `blocked`, `accepted`. |
| `authorRole`    | string  | One of: `coordinator`, `implementer`, `reviewer`, `tester`, `integrator`, `human`. |
| `schemaVersion` | string  | Card schema version, e.g. `"1.0.0"`. |
| `createdAt`     | string  | ISO-8601 timestamp. |
| `updatedAt`     | string  | ISO-8601 timestamp. |
| `content`       | object  | Card-type-specific fields (see below). |
| `evidenceRefs`  | array   | List of `evidenceRef` objects supporting this card. May be empty. |

`content` shapes per card type are documented below. They are intentionally
not strictly enforced in V0 — we want to learn from real usage before
locking the shape.

### Allowed `status` values

| Value         | Meaning |
|---------------|---------|
| `draft`       | The card was started but is not yet committed to. |
| `confirmed`   | The card is the source of truth for this run. |
| `changed`     | The card was updated mid-run; previous content was overwritten. |
| `stale`       | The card no longer matches reality but has not been re-confirmed. |
| `superseded`  | This card was replaced by another card. |
| `blocked`     | The card cannot progress until something is unblocked. |
| `accepted`    | The card has been accepted by the human reviewer. |

### Allowed `authorRole` values

`coordinator`, `implementer`, `reviewer`, `tester`, `integrator`, `human`.

The default RTK team has four roles (coordinator, implementer, reviewer,
tester). `integrator` is allowed for teams that introduce a merge step.
`human` is reserved for cards confirmed or overridden by a human reviewer.

---

## Role Ownership

| Role          | Owns these cards                       |
|---------------|----------------------------------------|
| `coordinator` | `intent`, `handoff`                    |
| `implementer` | `change`                               |
| `reviewer`    | `risk`, plus the decision review pass  |
| `tester`      | `test`                                 |
| Any role      | `decision` (decisions made along the way) |
| `human`       | May confirm or override any card       |

The role ownership map is advisory — V0 validation only checks `authorRole`
is in the allowed set. Future versions may enforce per-card ownership.

---

## Card Content Shapes (suggested)

These are guidelines. V0 does not strictly enforce these shapes; only the
shared top-level fields are validated.

### Intent card content

```
goal             : string — single sentence task goal
issueRef         : string — optional external reference (issue/PR)
nonGoals         : array of strings
allowedScope     : array of strings (paths or areas)
forbiddenScope   : array of strings (paths or areas)
invariants       : array of strings
acceptanceCriteria: array of strings
```

### Plan card content

```
steps         : array of strings
expectedFiles : array of strings (paths)
riskLevel     : "low" | "medium" | "high"
rollbackPlan  : string
```

### Change card content

```
files: array of objects
  - path        : string
    reason      : string
    intentMatch : "yes" | "no" | "partial"
    flags       : array of strings (drift/scope flags)
```

### Decision card content

```
decisions: array of objects
  - decision    : string
    alternatives: array of strings
    rationale   : string
    consequence : string
```

### Risk card content

```
risks: array of objects
  - item       : string
    severity   : "low" | "medium" | "high"
    mitigation : string

driftSignals: array of objects
  - signal     : string
    severity   : "low" | "medium" | "high"
    evidenceRef: string (id of an evidenceRef in this card)
```

### Test card content

```
commands: array of objects
  - command : string
    status  : "pass" | "fail" | "warn" | "skipped"
    summary : string

manualVerification : array of strings
unverified         : array of strings
```

### Handoff card content

```
summary             : string
reviewFocus         : array of strings
mergeRecommendation : "merge" | "do-not-merge" | "needs-human"
blockingQuestions   : array of strings
knownLimitations    : array of strings
```

---

## V0 Format: JSON, not YAML

RTK is stdlib-only and must not add dependencies. Python's stdlib does not
include a YAML parser. To stay dependency-free, **V0 cards are JSON files**.
Future versions may add YAML support if a stdlib-safe path appears or RTK's
no-dependency policy changes.

Card files therefore live as:

```
.agent-runs/<runId>/cards/intent.json
.agent-runs/<runId>/cards/plan.json
.agent-runs/<runId>/cards/change.json
.agent-runs/<runId>/cards/decision.json
.agent-runs/<runId>/cards/risk.json
.agent-runs/<runId>/cards/test.json
.agent-runs/<runId>/cards/handoff.json
```

---

## Relationship to Process Evidence

RTK already ships a process-evidence schema for the 7-stage process
contract. Cards are at a higher level of abstraction:

- **Evidence** is *what was done* (commands, files read, files changed).
- **Cards** are *what it meant* (intent, plan, change, decision, risk).

Cards reference evidence via `evidenceRefs`. Evidence itself can still be
captured under `.claude/teamkit/evidence/` — but cards point at concrete
evidence files inside `.agent-runs/<runId>/evidence/`.

---

## Relationship to Future Agent Panel

Agent Panel is a separate product idea that may render run bundles as a
human-friendly explanation surface. Agent Panel is **out of scope for this
repository**. RTK only:

- Defines the card schema.
- Defines the run bundle layout.
- Validates run bundles.
- Computes a basic explainability score.

If Agent Panel ships later, it will read the same files RTK validates.

---

## What This Protocol Does NOT Do

- Does not run agents.
- Does not enforce role ownership at runtime.
- Does not detect drift via embeddings.
- Does not auto-apply diffs.
- Does not write to `~/.claude/teams`.
- Does not depend on a network service or MCP server.
