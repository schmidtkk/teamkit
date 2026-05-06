---
name: rtk-card-protocol
description: Reference for the RTK explainable run-bundle card schema. Loads when a session is reading or writing files matching .agent-runs/*/cards/*.json or evidence under .agent-runs/*/evidence/.
---

# RTK card protocol

This skill loads when a teammate (or the human) is touching files inside
`.agent-runs/<runId>/`. It pins the V0 card schema, the seven required
cards, and the rules `validate-run` enforces — so cards get authored
correctly the first time instead of being rewritten after a validator
failure.

## When to load this skill

Trigger:

- Reading or writing any path matching `.agent-runs/*/cards/*.json`
- Reading or writing `.agent-runs/*/run.json`,
  `.agent-runs/*/gates/gate-results.json`, or files under
  `.agent-runs/*/evidence/`
- The user mentions "the run bundle", "card schema", "intent card",
  "plan card", "merge-ready gate", "scope-drift", etc.

## The seven required cards

Every valid run bundle has exactly these `cards/<type>.json` files:

| type | author role | required content |
|---|---|---|
| `intent` | coordinator | `intent.summary`, `intent.criteria` |
| `plan` | coordinator | `plan.steps`, `plan.expectedFiles` |
| `change` | implementer | `change.files` (array of {path, sha256?}), `change.summary` |
| `test` | tester | `test.command`, `test.exitCode`, `test.summary`, `evidenceRefs` |
| `risk` | reviewer | `risk.items` (array), `risk.severity` |
| `decision` | reviewer | `decision.verdict` (`pass`/`fail`), `decision.rationale` |
| `handoff` | coordinator | `handoff.summary`, `handoff.nextSteps` |

A missing card fails `validate-run` with
`required card type 'X' is missing`. A bundle without all 7 cannot be
`merge_ready`.

## Card frontmatter (top-level fields, every card)

```json
{
  "schemaVersion": "1.0.0",
  "runId": "<must match run.json runId>",
  "type": "intent",
  "status": "draft" | "confirmed" | "accepted" | "blocked" | "changed" | "stale" | "superseded",
  "authorRole": "coordinator" | "implementer" | "tester" | "reviewer" | "integrator" | "human",
  "createdAt": "<ISO 8601 UTC>",
  "evidenceRefs": [
    { "id": "diff", "kind": "file", "path": "evidence/diff.patch" }
  ],
  "content": { "...type-specific fields..." }
}
```

Common mistakes that break `validate-run`:

- Using `team-tester` / `team-implementer` as `authorRole` (those are
  agent NAMES; the role enum uses the unprefixed values above).
- Setting `status: "fail"` (not in the enum — use `blocked` instead;
  `decision.content.verdict` is where pass/fail actually lives).
- An `evidenceRef` missing the `id` field.
- A `runId` in the card that doesn't match `run.json:runId`.

## Evidence files

Cards reference evidence by relative path under
`.agent-runs/<runId>/evidence/`. Required for a complete bundle:

- `evidence/diff.patch` — produced by the implementer (`git diff`).
- `evidence/test-output.txt` — captured stdout/stderr of the test
  command from the test card.
- `evidence/git-status.txt` — `git status --porcelain` snapshot.

Other evidence (logs, screenshots, JSON traces) is allowed but
optional.

## Gates

`gates/gate-results.json` records non-deterministic checks that gate
the bundle. Standard gate ids:

- `tests` — does the test command pass? (status `pass`/`fail`/`warn`)
- `scope-drift` — did the change touch files outside the plan?
- `merge-ready` — final reviewer verdict.
- `teamkit-hook-enforcement` — written by `hook_enforcer.py` when
  `/teamkit:enable-hooks` is in effect.

A gate with `status: "fail"` causes `validate-run` to exit 1 even if
the structural checks pass — that's "explainability-blocked, not
malformed". `score-run` translates a failing gate id into a status
(`blocked_by_drift`, `blocked_by_missing_cards`, etc.).

## Authoritative protocol docs

The schemas of record (under the parent RTK repo, two levels up from
this plugin):

- `docs/protocol/card-protocol.md`
- `docs/protocol/run-bundle-protocol.md`
- `docs/protocol/gate-protocol.md`
- `docs/protocol/harness-interop-protocol.md`
- `src/schema/card.schema.json`
- `src/schema/run-bundle.schema.json`
- `src/schema/gate-result.schema.json`

If a card is being authored as part of a real session, write it once,
then run `/teamkit:validate-run <path>` immediately so structural
errors surface before the next stage. Don't let card validation slip
to the end of the run.

## Boundaries (what NOT to touch)

- `hook-state.json` and `attestations/<event>.json` under
  `.claude/teamkit/runtime/<runId>/` are RTK runtime state — never
  hand-edit them. Editing them would silently desync the
  `teamkit-hook-enforcement` gate.
- `.agent-runs/` is **not** tracked by RTK's manifest — it lives in a
  different ownership domain. Don't try to add it under
  `.claude/teamkit/`.
