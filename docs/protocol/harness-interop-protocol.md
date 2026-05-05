# RTK Harness Interop Protocol — Design Document (V0)

Status: design, not implementation. No new runtime feature is proposed.
This document defines the boundary between three layers:

- **RTK** — repo-local deployment and protocol layer.
- **Harness** — the runtime that actually executes agents.
- **Agent Panel** — a future review/interpretation layer (out of scope for
  this repo, but the protocol must be designed so a panel can exist).

The goal is to make many harnesses able to produce **RTK-compatible
explainable run bundles** without RTK ever becoming a harness, and
without Agent Panel ever becoming a harness dashboard.

---

## 1. Problem Statement

RTK installs role templates, a process contract, and the V0 card / run
bundle protocol. RTK does not run agents. Real users will run their
agent teams through many different harnesses:

- Claude Agent Teams (prompt-only, no orchestration code in this repo)
- Codex CLI / Claude Code as a single-process tool
- Tmux scripts wrapping CLI tools
- Shell wrappers around `git`, test runners, and `gh`
- GitHub Actions / other CI orchestration
- Third-party agent orchestrators (custom or commercial)

Without an interop protocol, each harness produces ad-hoc logs and
"final summary" messages. This recreates the cognitive debt RTK is
specifically designed to reduce: the developer ends a run with code
changes and a green test bar, but no structured account of *why* those
changes happened, what was in scope, and what remains unverified. In
"vibe coding" workflows the user is then cognitively displaced: they
trust the tool's narrative and lose the ability to audit.

The interop protocol fixes this by stating exactly which artifacts a
harness must produce so that:

- RTK's validator can confirm the run is *explainable*.
- Agent Panel (or any future reviewer tool) can render the run without
  the harness having to ship its own UI.
- Different harnesses remain interchangeable from the human reviewer's
  point of view.

---

## 2. Boundary Model

Three distinct layers with non-overlapping responsibilities:

### RTK (deployment + protocol)

- Installs `.claude/agents/team-*.md`, process contract, manifest.
- Defines and documents the card / run-bundle / gate / evidence-ref
  protocol.
- Validates a run bundle (`src/validate_run_bundle.py`).
- Computes an explainability score (`src/explainability_score.py`).
- Generates a copy-pasteable spawn prompt.
- **Never executes agents. Never writes inside `.agent-runs/`. Never
  reads or writes `~/.claude/teams`.**

### Harness (runtime)

- Spawns or invokes agents using whatever runtime it owns.
- Owns the runtime lifecycle: process management, sessions, worktrees,
  branches, retries.
- Maps runtime events to cards / evidence / gate results.
- Writes `.agent-runs/<runId>/` while the run is in progress and at
  completion.
- May or may not be aware of RTK at all — a harness can be RTK-compatible
  by writing the right files even without importing RTK.
- **Must not require Agent Panel. Must not modify `.claude/teamkit/`.**

### Agent Panel (review / interpretation)

- Reads `.agent-runs/<runId>/` (and may read `.claude/` for context).
- Renders cards, evidence, gates, and drift signals for a human.
- May offer "accept / override / ask" affordances over cards.
- **Does not execute agents. Does not write into the bundle except to
  record human acceptance/override decisions, which are themselves
  cards.**

### ASCII flow

```
              +-----------------------------+
              |  RTK init / spawn-prompt    |
              |  (.claude/ + spawn prompt)  |
              +--------------+--------------+
                             |
                             v
              +-----------------------------+
              |  Harness executes the team  |
              |  (any runtime, anywhere)    |
              +--------------+--------------+
                             |
                             v
              +-----------------------------+
              |  .agent-runs/<runId>/       |
              |  run.json | cards | evidence|
              |  gates    | events.jsonl    |
              +-------+--------------+------+
                      |              |
                      v              v
        +-----------------------+  +-------------------+
        |  RTK validator +      |  |  Agent Panel      |
        |  explainability score |  |  (future)         |
        +-----------------------+  +-------------------+
```

The bundle is the **only** required interface between layers. Anything
RTK or a panel needs about a run must be in the bundle. Anything a
harness needs from RTK (templates, prompts) is read from `.claude/`.

---

## 3. Deployment Protocol vs Runtime Protocol

RTK and a harness write to **different ownership domains**. Mixing them
produces drift, duplicate truth, and fragile validators.

### RTK deploys (deployment domain)

| Path | Purpose |
|------|---------|
| `.claude/agents/team-*.md` | Repo-local role templates. |
| `.claude/teamkit/process/TEAM_PROCESS.md` | 7-stage process contract. |
| `.claude/teamkit/manifest.json` | Manifest with sha256 of installed files. |
| (future) `.claude/teamkit/cards/*.json` | Optional card templates. |
| stdout (spawn-prompt) | Copy-pasteable launch prompt. |

Properties:
- Version-stable across runs.
- Tracked by the RTK manifest.
- Diffed / upgraded / uninstalled by RTK.

### Harness creates at runtime (runtime domain)

| Path | Purpose |
|------|---------|
| `.agent-runs/<runId>/run.json` | Run-level manifest. |
| `.agent-runs/<runId>/cards/*.json` | The seven required cards. |
| `.agent-runs/<runId>/evidence/...` | Diffs, logs, command output. |
| `.agent-runs/<runId>/gates/gate-results.json` | Optional gate results. |
| `.agent-runs/<runId>/events.jsonl` | Optional structured event log. |

Properties:
- One per run. Many runs may coexist under `.agent-runs/`.
- Self-contained: nothing inside `.agent-runs/<runId>/` should reference
  files *outside* the bundle except via well-formed evidence refs (URLs
  for remote evidence, repo-relative paths for things like `git diff` of
  files that no longer exist as a snapshot).
- **Not tracked by the RTK manifest.** The RTK manifest must never list
  `.agent-runs/` paths under `managedFiles`. Run bundles are runtime
  artifacts, not RTK template state.

### Why the separation matters

If RTK's manifest tracked run bundles, then `teamkit uninstall` would
remove run history, and `teamkit upgrade` would attempt to reconcile
runtime artifacts against template versions. Both would be wrong. Run
bundles are owned by whichever harness produced them and reviewed by
whoever wants to read them.

The RTK CLI may *validate* and *score* a run bundle, but it must not
*manage its lifecycle*. Bundle pruning, archival, and retention are out
of scope for RTK.

---

## 4. Harness Compatibility Levels

Compatibility is a ladder. The bottom rung requires no harness changes;
each higher rung lets RTK and Agent Panel offer more.

### Level 0 — Manual compatible

- A human, or an agent operating manually, creates the bundle by hand
  after the run.
- RTK validates the bundle and computes a score.
- Suitable for: ad-hoc Claude Code sessions, one-off CLI runs.
- Cost to harness: **zero**. RTK does not need to know about the
  harness.

### Level 1 — Prompt compatible

- The harness can ingest the RTK spawn prompt. The prompt instructs
  the agent team to maintain the seven cards during the run.
- The bundle is still produced by the agents, not by harness code.
- Suitable for: Claude Agent Teams, Codex CLI, any prompt-driven
  runtime.
- Cost to harness: **prompt forwarding only**.

### Level 2 — Artifact compatible

- The harness *itself* writes `.agent-runs/<runId>/run.json`, populates
  required card files (or skeletons), and attaches evidence captured
  from runtime hooks (`git diff`, test output, etc.).
- Suitable for: tmux/shell wrappers, GitHub Actions jobs, any harness
  that can execute steps deterministically.
- Cost to harness: a small adapter that knows the RTK schema.

### Level 3 — Event compatible

- The harness emits an `events.jsonl` stream of structured events
  during the run. Cards can be updated progressively as events arrive,
  rather than only at the end.
- Suitable for: long-running orchestrators, multi-session harnesses.
- Cost to harness: an event emitter that writes append-only JSONL.

### Level 4 — Panel compatible

- The harness exposes deep links / metadata in cards and evidence
  so Agent Panel can jump to a specific commit, log line, session, or
  diff hunk in the runtime's native UI.
- Suitable for: harnesses that already have rich UIs (CI, IDEs).
- Cost to harness: a small metadata extension on `evidenceRef`.

### Recommended order

RTK should target **Level 0/1 first** (which V0 already supports). Levels
2/3/4 are *adapter targets* — RTK can ship adapter recipes/docs but
should not bundle adapter code for specific harnesses in this repo.

Importantly: levels are additive. A Level 3 bundle is also a Level 0
bundle. The validator accepts the lowest viable bundle and the score
escalates with completeness.

### V0 heuristic rules used by `teamkit adapter-check`

| Level | Rule (V0) |
|------:|-----------|
| 0 | `run.json` parses, `cards/` exists, at least one of the seven required cards parses and has the required top-level fields. |
| 1 | All seven required cards exist, each has every required top-level field, `status` is in the allowed set, `authorRole` is in the allowed set, and `runId` matches `run.json#runId`. |
| 2 | Level 1 holds, `evidence/` exists, `gates/gate-results.json` exists and parses (with matching `runId`), and every local `evidenceRef` resolves to an existing file. **A failing gate does not downgrade the level**; it is reported separately as "explainability blocked". |
| 3 | Level 2 holds, `events.jsonl` exists, is non-empty, and contains at least one parseable JSON-object line. |
| 4 | Level 3 holds, and either `run.json` carries one of `links` / `sourceLinks` / `panelLinks` (non-empty) or any `evidenceRef.uri` uses a panel-style scheme (`https://`, `http://`, `vscode://`, `vscode-insiders://`, `jetbrains://`, `cursor://`, `tws://`). |

---

## 5. Minimal Harness Adapter Contract

Any harness that claims RTK compatibility MUST produce, at run end:

### Required files

```
.agent-runs/<runId>/
  run.json
  cards/
    intent.json
    plan.json
    change.json
    decision.json
    risk.json
    test.json
    handoff.json
```

### Required evidence refs

Cards SHOULD reference at least:

- A `diff` evidence ref (or an explicit `unverified` note in the test
  card if no diff exists).
- A `test` evidence ref (or an explicit `unverified` entry if tests
  cannot be run in this environment).
- A `terminal` or `log` evidence ref capturing `git status` if the
  repo is a git repo.

When evidence cannot be produced (no git, no test command), the test
card MUST list the gap under `content.unverified`. This is the
mechanism by which a low-fidelity harness still produces an
*explainable* bundle: it tells the truth about what it could not
verify.

### Recommended: gate results or explainability status

A harness MAY write `gates/gate-results.json` with at minimum:

- `tests` — pass/fail of the test command.
- `merge-ready` — only `pass` if cards are complete, tests pass, and
  no scope drift was detected.

If the harness cannot evaluate a gate, it should either omit the gate
entirely or record `status: "skipped"`. Recording fabricated `pass`
results is a contract violation.

### Recommended event types (Level 3+)

Append-only `events.jsonl`. Each line is a single JSON object. RTK V0
does not parse this file. Recommended event names:

| Event                       | Meaning |
|-----------------------------|---------|
| `harness.run.created`       | Bundle directory created, run.json written. |
| `harness.run.started`       | Agents are now executing. |
| `harness.card.updated`      | A card moved between status values. |
| `harness.evidence.attached` | An evidence file was written and referenced. |
| `harness.gate.evaluated`    | A gate produced a result. |
| `harness.run.completed`     | Run ended cleanly; bundle is final. |
| `harness.run.blocked`       | Run halted on a card with `status: "blocked"`. |

V0 stays **file-based first**. We deliberately do not require event
streaming. A harness that only writes the seven cards and run.json is
compliant.

---

## 6. Role-to-Card Responsibility Mapping

This mapping is the link between RTK's role templates and the card
protocol. It is the mechanism that prevents a vibe-coding user from
being cognitively displaced.

| Role          | Cards owned                              | Required evidence direction |
|---------------|-------------------------------------------|-----------------------------|
| `coordinator` | `intent`, `handoff`                       | references intent + plan + outcomes |
| `implementer` | `change`                                  | attaches `diff` evidence |
| `reviewer`    | `risk`, decision-review pass on `decision`| reads files, no edits |
| `tester`      | `test`                                    | attaches test command output / unverified items |
| `human`       | accepts/overrides any card                | final merge decision |

Decisions made along the way may be authored by any role; the
reviewer's role on the `decision` card is to **confirm**, not to
re-author. A reviewer who rewrites the decision card is acting outside
the contract.

If the harness cannot determine which agent wrote a particular file,
the safest default is `authorRole: "implementer"` for change-side
artifacts and `authorRole: "coordinator"` for intent/handoff. Mis-
attribution is recoverable; *missing* a card is not.

---

## 7. Cognitive Debt Control Mechanism

The protocol reduces cognitive debt by forcing the run to be
*describable* as a small set of cards instead of a transcript:

| Card       | Question it answers |
|------------|---------------------|
| `intent`   | What did we agree to do, and what did we agree NOT to do? |
| `plan`     | What changes did we expect this to require? |
| `change`   | What actually changed and why? |
| `decision` | Why did we make the design choices we made? |
| `risk`     | What might be wrong, off-intent, or underspecified? |
| `test`     | What evidence do we have, and what could we not verify? |
| `handoff`  | What should the human review next? Merge? Ask? |

### The reviewability rule

> A run is **not** "done" just because code changed and tests passed.
> A run is **review-ready** only when explanation artifacts are
> complete enough for a human to take over without re-deriving the
> agents' reasoning.

This is the line `src/explainability_score.py` enforces:

- All seven cards present, no fail gates → `review_ready`.
- All seven cards present, `merge-ready` gate passes → `merge_ready`.
- A required card missing → `blocked_by_missing_cards`.
- A drift-class gate fails → `blocked_by_drift`.

A harness that produces "tests pass" but no cards yields
`completed_unexplained`. That is the exact failure mode the protocol
exists to detect.

---

## 8. RTK CLI Implications

These are **proposals**, not commitments. Each is sized to fit the
RTK boundary (validation, never execution).

| Command                                      | Status     | Notes |
|---------------------------------------------|------------|-------|
| `teamkit init default`                       | exists     | unchanged. |
| `teamkit validate`                           | exists     | validates `.claude/` install. |
| `teamkit spawn-prompt`                       | exists     | already mentions cards (this branch). |
| `teamkit validate-run .agent-runs/<runId>`   | **implemented** | thin wrapper over `src/validate_run_bundle.py`. |
| `teamkit score-run .agent-runs/<runId>`      | **implemented** | thin wrapper over `src/explainability_score.py`. |
| `teamkit adapter-check .agent-runs/<runId>`  | **implemented** | reports the highest compatibility level the bundle satisfies (0–4); see `src/adapter_check.py`. A failing gate does not downgrade the level — explainability blockage is reported separately. |
| `teamkit spawn-prompt --explainable-run`     | proposed   | makes card production explicit in the prompt. |

`adapter-check` is the most novel proposal. Its design sketch:

- Level 0: bundle passes structural validation.
- Level 1: spawn-prompt-style intent text is present in `intent.content.goal`.
- Level 2: at least one evidence ref of `kind in {diff, test, terminal}`
  resolves to a real file inside the bundle.
- Level 3: `events.jsonl` exists with at least one of the recommended
  event names.
- Level 4: `evidenceRef` objects expose a `panelHints` extension
  (TBD field) for deep linking.

Note: `validate-run` and `score-run` would simply re-export existing
modules. They are sugar; the underlying scripts already work today.

---

## 9. Adapter Examples

### A. Claude Agent Teams (prompt-only)

- RTK `spawn-prompt` produces a launch prompt. The coordinator is told
  to maintain the seven cards as the run proceeds.
- The bundle is created by the agents (typically the coordinator)
  writing card files.
- Compatibility: Level 0–1.
- Adapter code required: **none**. The harness is just Claude Code.

### B. Shell / tmux harness

- A wrapper script:
  - generates `runId` (e.g. `run_$(date -u +%Y%m%dT%H%M%SZ)`),
  - creates `.agent-runs/<runId>/run.json` with the run-level fields,
  - captures `git status` and `git diff` into `evidence/`,
  - runs the chosen test command and captures output,
  - asks the agent team (via Claude / another tool) to fill the seven
    cards.
- Compatibility: Level 1–2.
- Adapter code: ~100 lines of shell, RTK provides the schema + validator.

### C. GitHub Actions harness

- A CI job:
  - runs the agent team via a CLI,
  - uploads `.agent-runs/<runId>/` as an artifact,
  - runs `python3 src/validate_run_bundle.py` and
    `python3 src/explainability_score.py` as job steps,
  - posts a summary comment on the PR linking to the artifact and the
    suggested status.
- Compatibility: Level 2–3.
- Adapter code: a workflow YAML + reusable composite action.

### D. Third-party harness

- The harness chooses any internal representation, then exports an RTK
  bundle as part of its result.
- The harness MUST NOT depend on RTK internals. RTK promises stability
  only for: bundle layout, card schema, gate result schema, evidence
  ref schema.
- The harness MAY add fields to cards as long as the required fields
  are present. RTK validator currently allows extra fields on cards
  (`additionalProperties: true`).

---

## 10. Open Questions

The following are deliberately left open. Each will become a small,
focused change later.

1. **Should RTK provide card templates installed into
   `.claude/teamkit/cards/`?**
   Pro: gives every team a canonical starting card shape. Con: another
   thing to upgrade and diff. Lean: ship templates as documentation
   only first; promote to installed templates if Level 2 adapters need
   them.

2. **Should cards be manually written or generated by harness adapters?**
   The protocol allows both. The product question is which path is
   primary. Lean: manual at Level 0–1, generated at Level 2+.

3. **Should gate failures make `validate-run` exit nonzero, or only
   `score-run`?** Currently `validate_run_bundle.py` treats `fail`
   gates as errors. This is correct for "is this bundle ready" but is
   stricter than pure schema validation. Open question: do we want a
   `--schema-only` flag that ignores gate fails?

4. **Should `events.jsonl` be optional forever?** V0 says yes. If we
   add streaming features, we may want to require it for Level 3.

5. **How much should `spawn-prompt` enforce card generation?** Today it
   mentions cards. A future `--explainable-run` flag could require
   them more strictly. Risk: making the prompt brittle if Claude Code
   model changes affect compliance.

6. **How should humans accept/override cards?** Likely: append a
   `human` card or set `status: "accepted"` with `authorRole: "human"`.
   Needs a small spec before Agent Panel ships.

7. **How should multiple runs in the same session be linked?**
   `run.json` could grow a `parentRunId` field. Out of scope for V0.

8. **Where does the run summary live — handoff card content or a
   dedicated summary card?** Currently the handoff card carries
   `summary`. Lean: keep it there; do not introduce an eighth card.

---

## 11. Recommended Next Milestone

Three concrete options after this design:

- **Option A — `spawn-prompt --explainable-run`**: makes the existing
  prompt path more explicit. Small, useful, but not load-bearing —
  the prompt already mentions cards on this branch.

- **Option B — `teamkit validate-run` / `teamkit score-run` wrappers**:
  thin CLI wrappers over `src/validate_run_bundle.py` and
  `src/explainability_score.py`. Discoverability only; no new logic.

- **Option C — `templates/default/cards/*.json` skeletons**: gives
  agents a starting shape for each card. Cheapest path to Level 2
  adapter compatibility.

### Recommendation: **Option B** first.

Reasoning:

- It costs almost nothing — both modules already exist with stable
  signatures and exit codes.
- It establishes the *user-facing* commands the rest of the design
  depends on (`adapter-check`, `--explainable-run`) without committing
  to their internals yet.
- It is the only option that improves discoverability for *every*
  compatibility level (0–4). Options A and C only help Level 1 and
  Level 2 respectively.
- It makes Option C and Option A trivial follow-ups: `--explainable-run`
  becomes a small spawn-prompt edit, and card skeletons become
  fixtures referenced by `validate-run`.

> **Status:** Option B is now **implemented**. `teamkit validate-run`
> and `teamkit score-run` ship as thin wrappers over
> `src/validate_run_bundle.py` and `src/explainability_score.py`. The
> standalone scripts continue to work unchanged.

> **Status:** `teamkit adapter-check` (the immediate follow-up to
> Option B) is also **implemented**, backed by `src/adapter_check.py`.
> It operationalizes Section 4's compatibility ladder using the V0
> heuristic rules listed there.

Options A (`--explainable-run`) and C (card skeletons under
`templates/default/cards/`) remain open and are small additions on
top of the wrappers that just landed.

---

## Constraints Re-Stated

This design holds RTK to the same boundaries it has always had:

- No runtime harness in this repo.
- No Web UI, no MCP server, no daemon.
- No worktree management, no GitHub Issues/PR management.
- No reads/writes to `~/.claude/teams`.
- No new dependencies — RTK stays stdlib-only.
- Default team stays at four roles.

Anything that requires breaking these constraints is **not** part of
this design and belongs in a separate product proposal.
