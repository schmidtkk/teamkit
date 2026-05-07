# RTK Real Claude Code E2E Task

## Your role: team-coordinator

You are **the team-coordinator** for this RTK end-to-end validation run.
RTK has been installed into this repo by the runner. Your job is to
produce a complete RTK run bundle by coordinating specialist subagents
using the `Agent` tool — NOT by doing all the work yourself.

Claude Code Agent Teams is enabled on this system. Use it.

## How to use subagents

This repo has four RTK role agents defined in `.claude/agents/`:

| Agent name | Role | Can write files? |
|---|---|---|
| `team-coordinator` | Coordinates, writes cards | Read + Bash only |
| `team-implementer` | Edits code, produces evidence | Yes |
| `team-tester` | Runs tests, records results | No (Bash only) |
| `team-reviewer` | Reviews changes, read-only | No |

Spawn each agent using the `Agent` tool:

```
Agent('team-coordinator')  ← NOT valid; you ARE the coordinator
Agent('team-implementer') ← spawn the implementer
Agent('team-tester')      ← spawn the tester
Agent('team-reviewer')    ← spawn the reviewer
```

The `name` field in each `.claude/agents/team-*.md` file (e.g. `name: team-implementer`)
is the agent type that Claude Code uses for `SubagentStop` hook matching.
**Always use the exact agent names above** — do not rename them.

## Strict boundaries

- Do NOT touch `~/.claude/teams`.
- Do NOT install dependencies. Use Python 3 stdlib only.
- Do NOT create branches, PRs, or push to remotes.
- Do NOT run real network calls.
- Do NOT modify any file under `.claude/agents/`,
  `.claude/teamkit/process/`, or `.claude/teamkit/team.config.json`
  (these are RTK template files; they are read-only for this task).
- Do NOT use `Write` or `Edit` yourself — delegate all file changes
  to `team-implementer`. Your role as coordinator is to route, not implement.

## Run identifier

Use this exact run id for every artifact:

    {{RUN_ID}}

## Task

### The work item

Append exactly this one line to `README.md`:

    RTK real Claude Code E2E smoke test completed.

### How to do it with subagents

1. **Coordinator**: Write the `intent` and `plan` cards yourself
   (you have Read + Bash). Read the task definition from `CLAUDE.md`
   to understand what RTK expects.

2. **Coordinator → spawn `team-implementer`**: Ask it to append the
   one line to `README.md` and produce `evidence/diff.patch`.

3. **Coordinator → spawn `team-tester`**: After implementer returns,
   spawn the tester to run `python3 tests/test_schema.py` and produce
   `evidence/test-output.txt`.

4. **Coordinator → spawn `team-reviewer`**: After tester returns,
   spawn the reviewer to read the diff and produce the `decision` and
   `risk` cards.

5. **Coordinator**: After reviewer returns, write the `handoff` card.
   Produce `evidence/git-status.txt` with `git status`.

6. **Coordinator**: Write `gates/gate-results.json` with all gates passing.

## Run bundle layout

Produce the bundle at:

    .agent-runs/{{RUN_ID}}/

Required files:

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

    python3 {{RTK_REPO}}/plugins/teamkit-plugin/src/teamkit.py validate-run \
        .agent-runs/{{RUN_ID}}

    python3 {{RTK_REPO}}/plugins/teamkit-plugin/src/teamkit.py score-run \
        .agent-runs/{{RUN_ID}}

    python3 {{RTK_REPO}}/plugins/teamkit-plugin/src/teamkit.py adapter-check \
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
