# RTK Run Bundle Protocol — V0

A **run bundle** is a self-contained, repo-local artifact that records why
an agent team did work, what it planned, what it changed, what risks
remain, how it tested, and how a human should review it.

RTK validates run bundles. RTK does not produce them at runtime — the agent
team produces them while working, and RTK validates them on demand.

---

## Layout

A run bundle lives under `.agent-runs/<runId>/`:

```
.agent-runs/
  run_example_good/
    run.json
    cards/
      intent.json
      plan.json
      change.json
      decision.json
      risk.json
      test.json
      handoff.json
    evidence/
      diff.patch
      test-output.txt
      git-status.txt
    gates/
      gate-results.json
    events.jsonl
```

`<runId>` is a stable, repo-local identifier (e.g. `run_2026-05-05_001`,
`run_example_good`). It must match the `runId` recorded inside `run.json`
and inside every card.

### `run.json`

`run.json` is the bundle manifest. It records the bundle-level fields:

| Field           | Description |
|-----------------|-------------|
| `runId`         | Bundle identifier; must match the directory name. |
| `schemaVersion` | Run-bundle schema version, e.g. `"1.0.0"`. |
| `createdAt`     | ISO-8601 timestamp. |
| `updatedAt`     | ISO-8601 timestamp. |
| `status`        | One of: `in-progress`, `complete`, `aborted`. |
| `team`          | Free-form object describing the team that ran. |
| `intentSummary` | One-line summary mirroring the Intent Card. |

### `cards/`

Card files (see `card-protocol.md`). V0 requires exactly one of each of:

```
intent  plan  change  decision  risk  test  handoff
```

V0 uses `.json` files (stdlib-only). YAML is reserved for a future version.

### `evidence/`

Concrete artifacts that cards reference: diffs, command outputs, git
status, screenshots, etc. Cards reference these via `evidenceRefs`.

Allowed `evidenceRef.kind` values:

```
diff  commit  test  log  file  screenshot  issue  pr  terminal  manual-note
```

For local kinds (`file`, `diff`, `test`, `log`, `terminal`, `manual-note`),
`evidenceRef.uri` is a path **relative to the run bundle directory**, e.g.
`evidence/diff.patch`. The validator checks that local files exist.

For remote kinds (`commit`, `issue`, `pr`, `screenshot`), `uri` may be a
URL or external reference; the validator does not attempt to fetch them.

### `gates/gate-results.json`

If a gate runner has been executed, the results are recorded here. See
`gate-protocol.md`.

### `events.jsonl`

Optional append-only event log produced by the team while the run is in
progress. RTK does not parse `events.jsonl` in V0. It is reserved for
future Agent Panel use.

---

## Validation Rules

V0 validation, implemented by `src/validate_run_bundle.py`, checks:

1. `run.json` exists, parses as JSON, and has the required fields.
2. `cards/` directory exists.
3. Every required card file exists.
4. Every card has the required top-level fields and valid enum values.
5. Every card's `runId` matches `run.json#runId`.
6. Each required card type appears exactly once.
7. `evidenceRefs` resolve when `kind` is local and `uri` is relative —
   the file at `<bundle>/<uri>` must exist.
8. If `gates/` exists, `gates/gate-results.json` must exist and parse.
9. Each gate result references the bundle's `runId`.
10. Forbidden file drift is reported via the **risk card** and **gate
    results**, not via path-name pattern matching in the validator.

These rules are intentionally narrow. They guarantee the bundle is
**explainable** without claiming to detect every form of drift.

---

## Run Bundle Lifecycle

1. **Open** — coordinator writes `run.json` and an `intent` card with
   `status: "draft"`.
2. **Plan** — coordinator or implementer writes `plan` card.
3. **Implement** — implementer writes `change` and `decision` cards as
   files actually change.
4. **Self-check** — implementer's own concerns may be added to `risk`.
5. **Review** — reviewer reads files, completes `risk` card, may also
   contribute to `decision` card review.
6. **Test** — tester runs commands, writes `test` card with command
   results.
7. **Handoff** — coordinator finalizes `handoff` card. All seven cards
   should now have `status: "confirmed"` (or `"accepted"` if a human has
   confirmed them).
8. **Validate** — RTK validates the bundle and computes an
   explainability score.

The lifecycle is advisory. RTK's validator only checks the resulting
state, not the order of card creation.

---

## What RTK Owns

- Card schemas
- Run bundle layout
- Validation
- Explainability scoring

## What RTK Does Not Own

- Agent runtime
- Worktree management
- GitHub Issues / PRs / merge automation
- Web UI / dashboard / MCP server
- Embedding-based drift detection
- Partial git apply / merge automation
- Any reads or writes to `~/.claude/teams`

A future Agent Panel may consume RTK-compatible run bundles, but Agent
Panel is **out of scope for this repo**.
