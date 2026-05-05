# RTK Gate Protocol — V0

Gates are pass/fail checks that an external runner — a CI job, a script, or
a human operator — executes against a run bundle. RTK does **not** run
gates. RTK only defines the gate result format and validates the recorded
results against the bundle.

---

## Why Gates Exist

Cards explain *what* the team did. Gates record *whether the work passed
the team's quality bar*: tests green, no scope drift, no forbidden files
modified, etc. Without gates, a run bundle can claim "done" without proof.
Without cards, gate results have no narrative.

---

## Gate Result File

If `gates/` exists in a run bundle, it MUST contain `gate-results.json`.

```
.agent-runs/<runId>/gates/gate-results.json
```

Top-level shape:

```
{
  "runId": "<bundle runId>",
  "schemaVersion": "1.0.0",
  "results": [ <gateResult>, ... ]
}
```

Each `gateResult`:

| Field        | Description |
|--------------|-------------|
| `id`         | Stable gate identifier within this run, e.g. `"tests"`, `"merge-ready"`. |
| `name`       | Human-readable gate name. |
| `status`     | One of: `pass`, `fail`, `warn`, `skipped`. |
| `summary`    | One-line summary of the result. |
| `evidenceRefs` | Optional list of `evidenceRef` objects (same shape as cards use). |

### Status meanings

| Value      | Meaning |
|------------|---------|
| `pass`     | The gate's check completed and passed. |
| `fail`     | The gate's check completed and failed — work is not ready. |
| `warn`     | The gate completed with a non-blocking concern. |
| `skipped`  | The gate did not run (e.g. unavailable in this environment). |

### `merge-ready` gate

A gate with `id == "merge-ready"` has special meaning for the
explainability score: when `status == "pass"`, the score may upgrade the
final status to `merge_ready`.

---

## Validation Rules

The validator checks:

1. If a `gates/` directory exists, `gate-results.json` MUST exist.
2. `gate-results.json` MUST be valid JSON with `runId`, `schemaVersion`,
   and `results` (array).
3. `runId` MUST match the run bundle's `run.json#runId`.
4. Every gate result MUST have `id`, `name`, `status`, and `summary`.
5. `status` MUST be one of `pass`, `fail`, `warn`, `skipped`.
6. `evidenceRefs` (if present) MUST resolve when local.

Forbidden file drift is reported by the **risk card** *and* by a gate
result with `status == "fail"`. The validator does not pattern-match
specific paths to detect drift; that is the gate runner's job.

---

## What RTK Does NOT Do

- RTK does not run gates.
- RTK does not implement gate authoring frameworks.
- RTK does not connect to CI providers.
- RTK does not enforce gate IDs beyond the special `merge-ready` ID used
  by the explainability score.
- RTK does not block merges, push code, or take action based on gate
  results — that is the runner or human's job.
