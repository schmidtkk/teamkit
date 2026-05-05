# RTK End-to-End Harness Demo (5 minutes)

This demo proves that **RTK and a harness can interoperate** via the V0
explainable run-bundle protocol. It uses a *mock* harness — a small,
deterministic Python script that writes an RTK-compatible bundle without
running any real agents.

The point is to make the protocol concrete:

- **RTK** deploys team templates, the process contract, and the
  card / run-bundle protocol into a repo.
- A **harness** (real or mock) writes `.agent-runs/<runId>/` while a
  team works, capturing intent, plan, change, decision, risk, test,
  handoff cards plus evidence and gate results.
- **RTK** then validates and scores the harness's output.
- A future **Agent Panel** can visualize the same artifacts. Agent
  Panel is out of scope for this repo.

> The mock harness in `demos/mock_harness_run.py` does not run agents
> and is **not** an RTK feature. It is documentation-grade scaffolding
> used only to run this demo end-to-end.

---

## Prerequisites

- Python 3 (stdlib only — RTK has no dependencies).
- A clean writable directory at `/tmp/rtk-demo-repo` (the demo will
  recreate it).
- This repository checked out; commands below assume the working
  directory is the repo root.

---

## Run the demo (copy-paste)

```bash
# 0. Reset the demo repo
rm -rf /tmp/rtk-demo-repo
mkdir -p /tmp/rtk-demo-repo

# 1. RTK installs templates, the process contract, and the manifest
python3 src/teamkit.py init default --target-dir /tmp/rtk-demo-repo

# 2. RTK validates the install
python3 src/teamkit.py validate --target-dir /tmp/rtk-demo-repo

# 3. RTK prints the copy-pasteable Agent Teams launch prompt
python3 src/teamkit.py spawn-prompt --target-dir /tmp/rtk-demo-repo

# 4. The mock harness writes an RTK-compatible run bundle.
#    Real harnesses (Claude Agent Teams, tmux scripts, GitHub Actions,
#    third-party orchestrators) would do the same — see
#    docs/protocol/harness-interop-protocol.md for the contract.
python3 demos/mock_harness_run.py \
    --target-dir /tmp/rtk-demo-repo --run-id demo_run_001

# 5. RTK validates the run bundle: are the seven cards present, do
#    evidence refs resolve, are gate results well-formed and pass?
python3 src/teamkit.py validate-run \
    /tmp/rtk-demo-repo/.agent-runs/demo_run_001

# 6. RTK scores the run: card completeness, gate counts, suggested
#    final status (merge_ready / review_ready / blocked_*).
python3 src/teamkit.py score-run \
    /tmp/rtk-demo-repo/.agent-runs/demo_run_001

# 7. RTK reports the highest harness compatibility level (0..4)
#    the bundle satisfies. The mock harness ships events.jsonl but
#    no panel deep links, so it lands at Level 3.
python3 src/teamkit.py adapter-check \
    /tmp/rtk-demo-repo/.agent-runs/demo_run_001
```

Total wall time: ~5 minutes including reading.

---

## What the demo proves

| Step | Layer    | What was shown |
|------|----------|----------------|
| 1–3  | RTK      | Template install + validation + launch prompt all in `.claude/`. |
| 4    | Harness  | A mock harness wrote `.agent-runs/demo_run_001/` independently. |
| 5    | RTK      | The bundle is structurally valid AND explainability passes. |
| 6    | RTK      | The bundle is `merge_ready`. |
| 7    | RTK      | The bundle satisfies harness compatibility Level 3. |

The RTK manifest under `.claude/teamkit/manifest.json` is **not**
modified by step 4. Run bundles live in their own ownership domain
under `.agent-runs/`. RTK validates them but does not manage their
lifecycle (no diff, no upgrade, no uninstall).

---

## What the mock harness does

`demos/mock_harness_run.py` is a deterministic stand-in for any real
harness. It:

- creates `<target>/.agent-runs/<run_id>/run.json`,
- writes the seven required cards (intent, plan, change, decision,
  risk, test, handoff) with realistic content for the fictional task
  *"add a one-line note to README.md"*,
- writes evidence files (`diff.patch`, `test-output.txt`,
  `git-status.txt`),
- writes `gates/gate-results.json` with `tests`, `scope-drift`, and
  `merge-ready` gates all passing,
- writes a small `events.jsonl` so the bundle qualifies for
  Compatibility Level 3,
- ensures `README.md` actually contains the new line so the bundle's
  evidence matches the repo state.

It does **not**:

- spawn agents,
- call any external API or tool,
- create worktrees, branches, or PRs,
- install MCP servers,
- read or write `~/.claude/teams`,
- modify the RTK manifest or `.claude/` contents.

Its full source is small enough to read in one sitting:
`demos/mock_harness_run.py`.

---

## Substituting a real harness

Any harness that produces the same bundle layout passes the same
checks. To plug in a real harness:

1. Replace step 4 with the real harness invocation.
2. Have the real harness write `.agent-runs/<runId>/` per
   `docs/protocol/run-bundle-protocol.md` and
   `docs/protocol/card-protocol.md`.
3. Run RTK's `validate-run`, `score-run`, and `adapter-check` against
   the produced bundle.

If the bundle reports a lower compatibility level than expected,
`adapter-check`'s "To reach Level N" output lists exactly what's
missing. That output is the practical handoff to a harness author
working toward higher compatibility.

---

## Rerunning / cleanup

The demo writes only into `/tmp/rtk-demo-repo/`. Remove it with:

```bash
rm -rf /tmp/rtk-demo-repo
```

To re-run with a different `runId`, pass another value:

```bash
python3 demos/mock_harness_run.py \
    --target-dir /tmp/rtk-demo-repo --run-id demo_run_002
```

The mock harness refuses to overwrite an existing bundle without
`--force`, so reruns are safe.

---

## Negative examples — what blocks look like

The repository ships pre-built broken bundle fixtures so you can see
the failure-side output of `validate-run` / `score-run` /
`adapter-check` without breaking your own bundle:

```
tests/run_bundle_fixtures/missing_intent_card/      # required card missing
tests/run_bundle_fixtures/missing_test_card/        # required card missing
tests/run_bundle_fixtures/forbidden_file_drift/     # gate-results contains a fail
tests/run_bundle_fixtures/change_outside_plan/      # cross-card drift
tests/run_bundle_fixtures/invalid_card_schema/      # bad enum value on a card
```

Run them through the same three commands:

```bash
# Missing intent card → blocked by missing card
python3 src/teamkit.py validate-run tests/run_bundle_fixtures/missing_intent_card
python3 src/teamkit.py score-run    tests/run_bundle_fixtures/missing_intent_card

# Forbidden file drift → bundle is structurally Level 3 but a gate fails
python3 src/teamkit.py validate-run tests/run_bundle_fixtures/forbidden_file_drift
python3 src/teamkit.py score-run    tests/run_bundle_fixtures/forbidden_file_drift
python3 src/teamkit.py adapter-check tests/run_bundle_fixtures/forbidden_file_drift
```

What each command says:

| Fixture                  | `validate-run` | `score-run` (Suggested status)        |
|--------------------------|----------------|----------------------------------------|
| `missing_intent_card`    | exit 1, names the missing intent card | `blocked_by_missing_cards` |
| `missing_test_card`      | exit 1, names the missing test card   | `blocked_by_missing_cards` |
| `forbidden_file_drift`   | exit 1, reports `gate 'scope-drift' status=fail` | `blocked_by_drift` |
| `change_outside_plan`    | exit 1, reports cross-card scope drift | `merge_ready` (cards complete; structural validator catches the drift) |
| `invalid_card_schema`    | exit 1, names the bad enum value      | `merge_ready` (validator catches malformed card before scoring) |

`adapter-check` deliberately separates *level* from *explainability*:
a structurally complete bundle stays at its compatibility level even
when a gate fails. That separation is documented in
`docs/protocol/harness-interop-protocol.md` §4.

The point of the negative cases is that the human review surface
(*what is blocking?*) is always concrete: a missing path, a bad
enum, a gate id with a fail reason — never a model narrative.

---

## Boundaries (what this demo deliberately does not do)

- It does not execute any agent.
- It does not implement a workflow engine.
- It does not validate Claude runtime state.
- It does not include any web UI or Agent Panel.
- It does not require dependencies beyond Python 3 stdlib.
- It does not register the produced bundle in the RTK manifest.

These boundaries are the same boundaries that apply to RTK itself,
restated here so the demo cannot be misread as RTK growing into a
harness.
