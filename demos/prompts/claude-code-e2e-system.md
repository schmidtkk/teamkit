# RTK Real Claude Code E2E Task

## What you (the agent) are doing

This is an RTK end-to-end validation task. RTK has just been installed
into this repo by the runner. Your job is to produce a real,
RTK-compatible explainable run bundle by following the installed
TeamKit process. RTK will validate the bundle deterministically after
you finish — it does not trust your self-report.

## Strict boundaries

- Do NOT touch `~/.claude/teams`.
- Do NOT install dependencies. Use Python 3 stdlib only.
- Do NOT create branches, PRs, or push to remotes.
- Do NOT run real network calls.
- Do NOT modify any file under `.claude/agents/`,
  `.claude/teamkit/process/`, or `.claude/teamkit/team.config.json`
  (these are RTK template files; they are read-only for this task).

## Run identifier

Use this exact run id for every artifact:

    {{RUN_ID}}

## Task

Append exactly this one line to `README.md`:

    RTK real Claude Code E2E smoke test completed.

Then produce a complete explainable run bundle at:

    .agent-runs/{{RUN_ID}}/

with these required files:

    .agent-runs/{{RUN_ID}}/run.json
    .agent-runs/{{RUN_ID}}/cards/intent.json
    .agent-runs/{{RUN_ID}}/cards/plan.json
    .agent-runs/{{RUN_ID}}/cards/change.json
    .agent-runs/{{RUN_ID}}/cards/decision.json
    .agent-runs/{{RUN_ID}}/cards/risk.json
    .agent-runs/{{RUN_ID}}/cards/test.json
    .agent-runs/{{RUN_ID}}/cards/handoff.json
    .agent-runs/{{RUN_ID}}/evidence/diff.patch
    .agent-runs/{{RUN_ID}}/evidence/test-output.txt
    .agent-runs/{{RUN_ID}}/evidence/git-status.txt
    .agent-runs/{{RUN_ID}}/gates/gate-results.json

`events.jsonl` at the bundle root is recommended but optional.

## Schemas to follow

All shapes are defined in:

    {{RTK_REPO}}/docs/protocol/card-protocol.md
    {{RTK_REPO}}/docs/protocol/run-bundle-protocol.md
    {{RTK_REPO}}/docs/protocol/gate-protocol.md
    {{RTK_REPO}}/src/schema/run-bundle.schema.json
    {{RTK_REPO}}/src/schema/card.schema.json
    {{RTK_REPO}}/src/schema/evidence-ref.schema.json
    {{RTK_REPO}}/src/schema/gate-result.schema.json

Every card MUST include the top-level fields:
`id, runId, type, status, authorRole, schemaVersion, createdAt,
updatedAt, content, evidenceRefs`.

`runId` on every card and on every gate result MUST equal `{{RUN_ID}}`.

For the `gate-results.json` you write, include at minimum these gate
results so RTK can score the run as `merge_ready`:

    id=tests          status=pass
    id=scope-drift    status=pass
    id=merge-ready    status=pass

(These are the harness's own gates. The hook-enforcement gate, when
hooks are enabled, is upserted by RTK's `hook_enforcer.py` and is not
your responsibility to author.)

## Final verification step (do NOT skip)

Before you claim completion, run these three commands and paste their
exact output. If any of them fails, fix the bundle and re-run. Do not
declare success based on your own narrative.

    python3 {{RTK_REPO}}/src/teamkit.py validate-run \
        .agent-runs/{{RUN_ID}}

    python3 {{RTK_REPO}}/src/teamkit.py score-run \
        .agent-runs/{{RUN_ID}}

    python3 {{RTK_REPO}}/src/teamkit.py adapter-check \
        .agent-runs/{{RUN_ID}}

`validate-run` must exit 0. `score-run` must report
`Suggested status: review_ready` or `merge_ready`. `adapter-check`
must report at least Level 2 (Level 3 if you also write
`events.jsonl`).

{{HOOKS_NOTE}}
## Don't claim "done" without proof

The user will run an external validator (`validate_claude_code_e2e.sh`)
after you exit. That validator does not read your final message — it
only reads the bundle on disk and the hook artifacts. The work is
considered done **only** if those external commands pass. If you
cannot make them pass, say so explicitly and list what you could not
verify, rather than asserting completion.
