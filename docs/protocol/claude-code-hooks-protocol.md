# RTK Claude Code Hooks Protocol — V0

This is the first **real** harness adapter for RTK. It targets a single
runtime — Claude Code — and shows how RTK can enforce the explainable
run-bundle protocol against a live coding agent without RTK ever
becoming a runtime itself.

It is also a deliberate vertical slice. The goal is not to support
every harness; it is to prove that *one* harness, namely Claude Code,
can be enforced end-to-end through deterministic hooks instead of
trusting model self-report.

> Skill tells the agent what to do.
> Claude Code hooks trigger deterministic checks.
> RTK scripts prove whether the workflow happened.
> Run-bundle files remember the state.
> `validate-run` / `score-run` decide whether the run is review-ready.

---

## 1. Why prompt or skill alone is not enough

Earlier versions of RTK relied on the spawn prompt and a Skill text to
remind teammate agents to maintain cards, write evidence, and refuse
self-approval. In live runs that is necessary but **not sufficient**:

- A confident model may declare a step "done" without actually doing it.
- A coordinator can author a `handoff` card before the test card exists.
- A reviewer card may pass without reading any file.
- Cascade across cards is invisible: there is no enforced order.

Reading the agent's own narrative cannot detect any of those. The
narrative is exactly what the protocol exists to distrust.

What is needed is a deterministic check at the moments the runtime
actually transitions: when a teammate hands off, when a stage is
declared complete, when a session stops. Those moments need to invoke
a script that does not depend on the model and that fails loudly if
the required artifact is not on disk.

## 2. Why Claude Code project-level hooks are the first real target

Claude Code already supports project-level hooks: shell commands the
runtime invokes at well-known lifecycle moments (e.g. when a subagent
finishes a step or when the top-level session stops). The hooks run
locally with full access to the repo. They can read files, run scripts,
and gate progress without depending on the model.

For RTK this is the simplest place to attach enforcement:

- It is repo-local — fits RTK's deployment domain.
- It does not require RTK to spawn agents.
- It does not require modifying Claude Code itself.
- It is text-and-files only — fits RTK's stdlib-only constraint.
- A failure surfaces immediately: the hook exits non-zero and the
  user sees the block in the runtime UI.

Other harnesses (Codex, tmux scripts, Actions) can later reuse the
same `hook_enforcer.py` script the same way Claude Code does. RTK does
not promise per-harness adapter code in this repo; it promises the
file contract that any harness can drive.

## 3. Why RTK does not add `hooks:` to teammate agent frontmatter in V0

`src/schema/agent-frontmatter.json` is the narrow safe-subset schema
RTK promises to keep stable. It uses
`"additionalProperties": false`, by design. Any unknown field — including
`hooks:` — would fail validation in the existing validator pipeline.

V0 therefore puts hook configuration in a **separate, repo-local
registry**:

```
.claude/teamkit/hooks.json
```

This file is loaded by `src/hook_enforcer.py`. It is not validated by
`src/validate.py` (the agent frontmatter validator) and is never read
or written under `~/.claude/teams`. Adding `hooks:` to the agent
frontmatter is a future option once the registry has soaked.

## 4. How Claude Code hooks call RTK deterministic scripts

A project-level Claude Code hook entry calls `src/hook_enforcer.py`
with a fixed event name. An installable example lives in:

```
templates/default/adapters/claude-code/settings.example.json
```

(an example only — RTK does not auto-install Claude Code settings.)

### SubagentStop lifecycle — one fire per Agent() call

Claude Code Agent Teams fires `SubagentStop` **once per `Agent()` tool call**,
not once per role transition. Critically, in `claude --print` mode the
coordinator IS the main agent — it is not spawned via `Agent()` — so its
own `SubagentStop` **does not fire**. Only sub-agents spawned via
`Agent('team-...')` fire `SubagentStop`.

RTK's 7-event lifecycle is recorded across these firings:

| Hook fire | What to record |
|---|---|
| 1st SubagentStop (matcher `team-implementer`) | `coordinator.intent.opened` + `coordinator.plan.ready` + `implementer.change.applied` |
| SubagentStop (matcher `team-tester`) | `tester.test.verified` |
| SubagentStop (matcher `team-reviewer`) | `reviewer.risk.reviewed` + `reviewer.decision.ready` |
| Stop (top-level main agent stops) | `coordinator.handoff.ready` (then validate-run / score-run / adapter-check) |

The first three coordinator events are recorded as **side effects** of the
implementer's `SubagentStop`: by the time the coordinator spawns the
implementer, intent and plan cards must already exist on disk, so the
`requiredCards` checks for `coordinator.intent.opened` and
`coordinator.plan.ready` pass. The handoff event is recorded by the `Stop`
hook (after all subagents have returned) **before** the validators run, so
`validate-run` observes a passing `teamkit-hook-enforcement` gate.

**Each subagent must write its result card AND any required evidence files
before returning.** When `SubagentStop` fires, all files are already on disk
and the `requiredFiles` check in `hook_enforcer.py` passes.

The `team-coordinator` `SubagentStop` matcher block in
`settings.example.json` is kept for forward-compat with harnesses that DO
spawn the coordinator as a subagent (e.g. nested Agent Teams). Because
`hook_enforcer` is idempotent, those duplicate records are no-ops in the
main-agent case.

### Why multi-event hooks are chained with `&&`

Claude Code runs all `command` entries inside a single hook block **in
parallel** — empirically observed in the auto-run stream as out-of-order
`hook_response` events. Two `hook_enforcer.py` calls that both
read-modify-write `hook-state.json` will race: the second-listed event
can check prerequisites before the first-listed has written them, and
fail with `missing prerequisite hooks: …`.

The example settings therefore combine multi-event hook entries into a
single chained shell command using `&&`:

```
python3 src/hook_enforcer.py … --event A &&
python3 src/hook_enforcer.py … --event B &&
python3 src/hook_enforcer.py … --event C
```

The shell runs the chain sequentially in one process, so each
`hook_enforcer` invocation sees the state that the previous one wrote.
Failure short-circuits — if `A` fails, `B` and `C` are skipped, which is
the intended gating behaviour.

### Why PostToolUse is not used for handoff

Early versions of this adapter used `PostToolUse` with `matcher: "team-coordinator"`
to record `coordinator.handoff.ready`. This does not work:
`PostToolUse` matchers filter by **tool name**, not agent name. The
matcher would need to match the name of the tool the coordinator used
(not its own agent name). Use `SubagentStop` for the coordinator's
handoff event instead.

When the runtime fires the hook, the enforcer:

1. reads `<repo>/.claude/teamkit/hooks.json` (the registry),
2. looks up the rule for the event,
3. checks that prerequisite events are recorded,
4. checks `requiredCards` files inside the run bundle,
5. checks `requiredFiles` paths inside the run bundle,
6. runs any `handlers` (additional shell checks),
7. on success: appends to hook state and writes an attestation,
8. on success or failure: writes a gate result.

The script exits 0 only when all checks pass. A non-zero exit is the
signal Claude Code uses to surface the block to the user.

## 5. How hooks produce attestations and gate results

Two ownership domains:

| Path                                                          | Domain         | Purpose |
|---------------------------------------------------------------|----------------|---------|
| `.claude/teamkit/runtime/<runId>/hook-state.json`             | RTK runtime    | Append-only event log used to enforce ordering across hook calls. |
| `.claude/teamkit/runtime/<runId>/attestations/<event>.json`   | RTK runtime    | One attestation per accepted event. |
| `.agent-runs/<runId>/gates/hook-enforcement.json`             | Run bundle     | Standalone hook-enforcement gate result. |
| `.agent-runs/<runId>/gates/gate-results.json`                 | Run bundle     | Standard RTK gate file with `id="teamkit-hook-enforcement"` upserted. |

`hook-state.json` lives **outside** the run bundle. The bundle is the
artifact a future Agent Panel consumes; the runtime state is internal
to RTK's enforcement and would clutter the bundle if mixed in.

The gate is **dual-written**:

- `hook-enforcement.json` is a small, standalone, human-friendly file.
- The same outcome is upserted as one entry in `gate-results.json`
  with `id: "teamkit-hook-enforcement"` so existing tooling
  (`teamkit validate-run`, `teamkit score-run`) sees the failure
  without any new code paths.

Other gate entries (`tests`, `scope-drift`, `merge-ready`, …) in
`gate-results.json` are owned by the harness or test runner and are
never modified by the enforcer.

## 6. Gate result shapes

Standalone hook gate file (`gates/hook-enforcement.json`):

```json
{
  "gateId": "teamkit-hook-enforcement",
  "status": "pass",
  "reason": "event recorded: tester.test.verified",
  "updatedAt": "2026-05-06T09:05:00Z"
}
```

Failure case:

```json
{
  "gateId": "teamkit-hook-enforcement",
  "status": "fail",
  "reason": "missing prerequisite hooks: implementer.change.applied",
  "updatedAt": "2026-05-06T09:05:00Z"
}
```

Attestation file (`<runtime>/attestations/<event>.json`):

```json
{
  "event": "tester.test.verified",
  "role": "tester",
  "stage": "test",
  "time": "2026-05-06T09:05:00Z",
  "runId": "demo_run_001"
}
```

## 7. How `validate-run` / `score-run` remain the source of truth

The hook enforcer never tells the user "the run is fine". That is the
job of:

- `teamkit validate-run` — reads `gate-results.json`. If any gate has
  `status: "fail"` (including the `teamkit-hook-enforcement` entry the
  enforcer upserted), validation fails.
- `teamkit score-run` — same input; reports a final suggested status
  (`merge_ready`, `review_ready`, `blocked_by_drift`, etc.).

This is why the enforcer dual-writes. `validate-run` and `score-run`
do not need to learn about hooks; they just observe the outcome
through the existing gate channel.

## 8. Architecture diagram

```
   Claude Code teammate / subagent lifecycle
                    |
                    v
        project-level Claude Code hook
                    |
                    v
            src/hook_enforcer.py
                    |
                    v
  hook-state.json + attestations + gate results
                    |
                    v
            .agent-runs/<runId>/
                    |
                    v
   teamkit validate-run / score-run / adapter-check
                    |
                    v
           review-ready  or  blocked
```

Every arrow is a file write or a script invocation. Nothing depends
on a network, a model self-report, or a daemon.

## 9. How this prevents hallucinated completion

Concrete failure modes the enforcer catches:

| Failure mode                                | What hook_enforcer does |
|---------------------------------------------|--------------------------|
| Coordinator writes `handoff` first.         | `coordinator.handoff.ready` requires the chain back to `coordinator.intent.opened`; missing prereq is rejected. |
| Tester claims pass without writing a card.  | `tester.test.verified` has `requiredCards: ["test"]`; absence is rejected. |
| Tester runs no test command.                | `requiredFiles: ["evidence/test-output.txt"]` is checked; absence is rejected. |
| Reviewer runs before tester.                | Reviewer's `requires` includes `tester.test.verified`; the prereq fails. |
| Hook is silently skipped.                   | The next event's `requires` references the skipped one; cascade fails. |
| Card or evidence is deleted after the fact. | A subsequent hook re-checks `requiredCards`/`requiredFiles`; deletion is detected. |

Because the enforcer is the only producer of `teamkit-hook-enforcement`
in `gate-results.json`, the existing `validate-run` pipeline becomes
the user-visible signal that the hook chain held.

## 10. Boundaries

What this protocol does **not** do:

- Does not run agents.
- Does not modify `~/.claude/teams`.
- Does not change `src/schema/agent-frontmatter.json`.
- Does not include `.agent-runs/` in the RTK manifest.
- Does not install Claude Code project settings automatically; the
  settings file in `templates/default/adapters/claude-code/` is an
  example.
- Does not depend on Claude Code being installed; the enforcer can be
  driven by any caller (the mock demo proves this).
- Does not add adapters for Codex, OpenCode, Dexto, tmux, or Actions —
  those are intentionally out of scope.
