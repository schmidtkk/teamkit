# Real Claude Code E2E

This is the **outside-Claude** end-to-end test for RTK. It verifies
that a real local `claude` CLI session can consume the installed
TeamKit process and produce an RTK-compatible run bundle.

It is deliberately **not** a unit test. It does not run in CI. It is
intended to be run by the user from a normal terminal.

> Why outside Claude? An agent running inside a Claude Code session
> cannot reliably launch another Claude Code session against itself
> as a self-test — that creates a self-referential verification loop
> and may fail because of nested-session runtime behaviour. The
> external runner sidesteps that.

---

## Do I need an API key?

| Layer | Needs an API key? |
|---|---|
| TeamKit itself (init, validate, validate-run, score-run, adapter-check, hook_enforcer, mock demos) | **No.** RTK is stdlib-only and never authenticates anywhere. |
| Real Claude Code E2E | Your **local `claude` launcher** must already be logged in / configured. |

In this user's environment, the launcher is **`ccsp`**, set up by
`minimax` from `~/.bashrc`. The runner therefore renders the launch
command exactly as:

```bash
source ~/.bashrc >/dev/null 2>&1 || true; minimax && ccsp
```

If your environment is different, override with the launcher flags
(see "Customising the launcher" below). RTK never asks for or stores
secrets.

---

## What the runner does

`demos/claude_code_e2e_runner.sh` is a small bash script. Given a run
id, it:

1. Resolves the RTK repo path (defaults to the repo this script ships
   in).
2. Materialises `/tmp/rtk-claude-e2e-<run-id>` as a clean git repo.
3. Runs `teamkit init default` + `teamkit validate` +
   `teamkit config-validate` against that target dir.
4. Renders the E2E task description into the target's `CLAUDE.md`
   from `demos/prompts/claude-code-e2e-system.md`, substituting
   `{{RUN_ID}}`, `{{RTK_REPO}}`, and (when `--hooks`) a hook note.
5. **(Manual mode, the default)** Prints the exact command to run +
   the prompt to paste + the post-run validation command.
6. **(Auto mode, optional)** If your launcher's `--help` advertises a
   `--print` or `-p` flag, runs that non-interactively. If not, falls
   back to manual.
7. **(With `--hooks`)** Also installs a Claude Code project-hook
   settings file at `.claude/settings.local.json` and the hook
   registry at `.claude/teamkit/hooks.json`.

The runner never invokes Claude in `--prepare-only` mode — that's the
mode the test suite uses to verify file outputs.

---

## `--mode auto` is fully automated

`--mode auto` is the hands-off path: one command, one PASS/FAIL exit
code, one report on disk. Claude Code is invoked non-interactively
via `claude --print` (the runner ignores the `ccsp` alias here
because aliases don't expand in non-interactive `bash -c`).

What auto mode collects, all under `<target>/.e2e/`:

| File | Contents |
|---|---|
| `claude-stream.jsonl` | `claude --print --output-format stream-json --include-hook-events` line-delimited event stream |
| `claude-stderr.log` | claude's stderr |
| `claude-rc` | claude's exit code |
| `claude-cmd` | the rendered command line for reproducibility |
| `validate.log` | output of the file-level `validate_claude_code_e2e.sh` validator |
| `report.md` | the analyzer's human-readable verdict |
| `report.json` | the analyzer's structured verdict |

The analyzer (`demos/analyze_claude_code_e2e.py`) re-runs
`validate-run` / `score-run` / `adapter-check` itself, then walks the
bundle and (in `--hooks` mode) the runtime/attestations directory.
The runner's exit code mirrors the analyzer:

- exit 0 = `E2E AUTO RESULT: PASS`
- exit 1 = `E2E AUTO RESULT: FAIL` — see `report.md` for the per-check
  diagnosis (which layer failed: model / hooks / TeamKit validator)

Cost and time controls (only used in auto mode):

- `--budget-usd <amount>` — passed through to `claude --max-budget-usd`.
  Default `1.00`. claude exits when the cap is hit.
- `--timeout-seconds <n>` — wall-clock cap on the claude invocation.
  Default `600` (10 min). On timeout the runner records `claude-rc=124`
  and continues with whatever bundle the model produced.

What auto mode does **not** do:

- It does NOT use `ccsp` (interactive). It uses bare `claude --print`.
  The launcher `prefix` is still applied (`minimax &&` by default), so
  proxy/env setup still happens.
- It does NOT depend on Claude Code matchers being correct for
  `--hooks`. If the `.claude/settings.local.json` matchers are wrong
  for your installed Claude Code version, the analyzer will report
  `hook-state.json missing — Claude Code hooks did not fire …` rather
  than misclassifying it as a TeamKit validator failure.
- It does NOT block on user interaction.

## What `--hooks` adds

Without `--hooks`:
- Claude is asked to produce the bundle.
- RTK validates the bundle deterministically afterward.

With `--hooks`:
- `.claude/settings.local.json` is installed and re-written to use
  absolute paths to **this RTK repo**:
  - `python3 src/hook_enforcer.py` → `python3 /abs/.../src/hook_enforcer.py`
  - `python3 src/teamkit.py` → `python3 /abs/.../src/teamkit.py`
  - `${TEAMKIT_RUN_ID}` → the actual run id (no env-var dependency)
- `.claude/teamkit/hooks.json` is the canonical 7-event registry.
- Each subagent transition becomes a hook call into
  `src/hook_enforcer.py`, which writes:
  - `.claude/teamkit/runtime/<runId>/hook-state.json`
  - `.claude/teamkit/runtime/<runId>/attestations/<event>.json`
  - `.agent-runs/<runId>/gates/hook-enforcement.json`
  - upserts `id="teamkit-hook-enforcement"` into
    `.agent-runs/<runId>/gates/gate-results.json`

The post-run validator checks all four artifacts when called with
`--hooks`.

---

## Files that prove things worked

| File | What it proves |
|---|---|
| `.agent-runs/<runId>/run.json` + 7 cards + evidence/ + gates/ | Claude wrote an RTK-shaped bundle |
| `validate-run` exits 0 | Bundle is structurally valid AND not gate-blocked |
| `score-run` reports `merge_ready` or `review_ready` | Cards complete; no drift |
| `adapter-check` reports Level ≥ 2 | Bundle has evidence + gates resolvable |
| `.claude/teamkit/runtime/<runId>/hook-state.json` | Claude Code project hooks fired |
| `gate-results.json` contains `teamkit-hook-enforcement` | hook_enforcer.py was actually invoked |

---

## Failure-mode triage

| Symptom | What it means | What to fix |
|---|---|---|
| Validator reports `bundle directory missing` | Claude did not write `.agent-runs/<runId>/` at all | Re-prompt; possibly Claude wrote under a different run id (check the run id in `CLAUDE.md`) |
| Validator reports `cards/test.json missing` (or similar) | Model produced a partial bundle | Model failure — re-prompt with explicit "produce all 7 cards" |
| `validate-run` exit 1 with `gate 'X' status=fail` | Bundle is structurally valid but a gate failed | **Explainability-blocked, not malformed.** Fix the underlying issue (drift, missing evidence) the gate is reporting. |
| `score-run` says `blocked_by_drift` or `blocked_by_missing_cards` | Same as above; just a different lens | See validator's specific ERROR lines |
| With `--hooks`: bundle is fine but hook-state.json missing | Hooks did not fire | **Configuration failure, not validator failure.** Verify Claude Code loaded `.claude/settings.local.json` and that the matcher names match your installed version |
| `--mode auto` says "no supported non-interactive flag detected" | Your `claude` doesn't advertise `--print` or `-p` | Use `--mode manual` instead |

The validator distinguishes these cases in its diagnostics so you
know whether to re-prompt the model, re-configure hooks, or file a
TeamKit bug.

---

## Dogfood records

These records are kept by the RTK maintainer after running `--mode auto`
from their local terminal. They prove the pipeline works end-to-end in a
real environment. The two reported runs are the ones listed below.

> **If you're reading this as a new user:** you do not need to reproduce
> these runs. Run the commands in "Quickstart commands" above instead.

### 2026-05-06 — Two auto runs (no-hooks + hooks)

**Run 1: no-hooks, auto, `$0.50` budget**

```
Target   : /tmp/rtk-claude-e2e-real_claude_e2e_001
Mode     : --mode auto (no hooks)
Budget   : --budget-usd 0.50
Timeout  : 600s
Command  : bash demos/claude_code_e2e_runner.sh --mode auto
            --run-id real_claude_e2e_001
```

**Result: PARTIAL PASS — bundle complete and valid; cost cap hit**

```
E2E ANALYSIS: FAIL  (1 failure(s) of 9 checks)
  FAIL   claude session: rc=1; budget exceeded (cost $0.527 > $0.50)
  PASS   bundle exists
  PASS   all 7 cards present (7/7)
  PASS   card runIds match run.json
  PASS   required evidence files present
  PASS   gate-results.json runId matches
  PASS   teamkit validate-run: rc=0
  PASS   teamkit score-run: suggested status: merge_ready
  PASS   teamkit adapter-check: Level 2 Artifact compatible
```

The only failure is the cost cap. The model successfully produced a
complete, valid bundle then got cut off at `$0.527 / $0.50`. All 7 cards,
all evidence, all 3 gates passing, `merge_ready`. **Fix: raise budget to
`$1.00` or remove the cap.** The model was three tool calls from finishing
(`score-run` output was already in its buffer when the cap hit).

**Run 2: with hooks, auto, `$1.00` budget**

```
Target   : /tmp/rtk-claude-e2e-hook_claude_e2e_001
Mode     : --mode auto --hooks
Budget   : --budget-usd 1.00
Timeout  : 600s
Command  : bash demos/claude_code_e2e_runner.sh --mode auto --hooks
            --run-id hook_claude_e2e_001
```

**Result: PARTIAL PASS — bundle complete and valid; hooks didn't fire**

```
E2E ANALYSIS: FAIL  (5 failure(s) of 15 checks)
  PASS   claude session: rc=0; 101 valid stream events
  PASS   bundle exists
  PASS   all 7 cards present (7/7)
  PASS   card runIds match run.json
  PASS   required evidence files present
  PASS   gate-results.json runId matches
  PASS   teamkit validate-run: rc=0
  PASS   teamkit score-run: suggested status: merge_ready
  PASS   teamkit adapter-check: Level 3 Event compatible
  FAIL   hook-state.json present: MISSING — hooks did not fire
  FAIL   all 7 hook events recorded in hook-state: got: []
  FAIL   attestations directory has 7 entries: 0 files
  FAIL   hook-enforcement.json status: missing
  FAIL   gate-results.json contains teamkit-hook-enforcement: missing
  PASS   stream-json contains hook lifecycle events: named hookEvents=1
```

The bundle is perfect (Level 3, `merge_ready`). The `hook_enforcer.py`
itself works correctly — running it manually against the same repo
writes the expected `hook-state.json` and attestations. The problem is
that Claude Code's SubagentStop / PostToolUse / Stop hook matchers
(`"team-coordinator"`, `"team-implementer"`, etc.) don't match the actual
subagent names that the MiniMax model used internally. The stream shows
`hook_started / hook_response` events fired for Stop, but the hook
*commands* did not run — the matchers silently failed to match.

**Action items:**
1. `hook_enforcer.py` is working — no code changes needed.
2. Hook matchers need to be updated for the MiniMax/M2.7 subagent name
   format — `docs/protocol/claude-code-hooks-protocol.md` has guidance.
3. The `$0.50` budget cap is too tight for a full run; default should be
   `$1.00` (already the default in the runner). Set `--budget-usd 1.00`
   for real runs.

### 2026-05-06 — Run 006 — full hook chain green

**With hooks, auto, `$1.50` budget, `cc` launcher**

```
Target   : /tmp/rtk-claude-e2e-hook_claude_e2e_006
Mode     : --mode auto --hooks
Budget   : --budget-usd 1.50
Timeout  : 900s
Launcher : cc && claude (Anthropic claude via ccswitch)
Command  : bash demos/claude_code_e2e_runner.sh --mode auto --hooks
            --run-id hook_claude_e2e_006 --claude-prefix "cc &&"
            --budget-usd 1.50 --timeout-seconds 900
```

**Result: PASS — all 15 checks green**

```
E2E ANALYSIS: PASS  (15 checks, 0 failures)
  PASS   claude session: rc=0; 188 valid stream events
  PASS   bundle exists
  PASS   all 7 cards present (7/7)
  PASS   card runIds match run.json
  PASS   required evidence files present
  PASS   gate-results.json runId matches
  PASS   teamkit validate-run: rc=0
  PASS   teamkit score-run: suggested status: merge_ready
  PASS   teamkit adapter-check: Level 3 Event compatible
  PASS   hook-state.json present
  PASS   all 7 hook events recorded in hook-state: in correct order
  PASS   attestations directory has 7 entries
  PASS   hook-enforcement.json status: pass
  PASS   gate-results.json contains teamkit-hook-enforcement
  PASS   stream-json contains hook lifecycle events
```

This is the first full-green hook E2E. Two fixes had to land between
runs 002–005 and 006:

1. **Coordinator events relocated.** The original
   `templates/default/adapters/claude-code/settings.example.json` recorded
   coordinator events from a `SubagentStop` block with `matcher:
   "team-coordinator"`. That matcher never fires when the coordinator runs
   as the **main** agent (the `claude --print` case) — only sub-agents
   spawned via `Agent('team-…')` fire SubagentStop. The fix records
   `coordinator.intent.opened` and `coordinator.plan.ready` from the
   first `team-implementer` SubagentStop (intent + plan cards exist by
   then), and `coordinator.handoff.ready` from the `Stop` hook before the
   validators run. The `team-coordinator` block is kept as forward-compat
   for harnesses that DO spawn the coordinator as a subagent —
   `hook_enforcer` is idempotent so duplicate fires are no-ops.

2. **Multi-event hooks chained with `&&`.** Run 005 uncovered that
   Claude Code runs all `command` entries in a single hook block **in
   parallel** (out-of-order `hook_response` events). Two
   `hook_enforcer.py` calls that both read-modify-write
   `hook-state.json` race: the second-listed event can check
   prerequisites before the first-listed has written. The reviewer's
   two-command block hit this race in run 005
   (`reviewer.decision.ready` blocked because `reviewer.risk.reviewed`
   wasn't yet recorded). The fix collapses each multi-event block into a
   single shell command using `&&`, so the chain runs sequentially in
   one process.

`hook_enforcer.py` itself was unchanged across these fixes — both the
idempotent re-record path and the gate dual-write were already correct.
The bug was entirely in the example settings file.

### Earlier records

- `751c729 docs(dogfood): record real Claude Code E2E acceptance — partial,
  deferred to user terminal` — initial manual-mode acceptance, hook
  config not yet written.

---

## Quickstart commands

### Manual, no hooks

```bash
bash demos/claude_code_e2e_runner.sh --mode manual --run-id real_claude_e2e_001
# follow the printed instructions, paste the prompt into Claude Code, exit when done
bash demos/validate_claude_code_e2e.sh /tmp/rtk-claude-e2e-real_claude_e2e_001 real_claude_e2e_001
```

### Manual, with hooks

```bash
bash demos/claude_code_e2e_runner.sh --mode manual --hooks --run-id hook_claude_e2e_001
# follow the printed instructions
bash demos/validate_claude_code_e2e.sh /tmp/rtk-claude-e2e-hook_claude_e2e_001 hook_claude_e2e_001 --hooks
```

### Auto, no hooks (one command, full report)

```bash
bash demos/claude_code_e2e_runner.sh --mode auto --run-id real_claude_e2e_001
# read /tmp/rtk-claude-e2e-real_claude_e2e_001/.e2e/report.md
```

### Auto, with hooks (one command, full report incl. hook artifacts)

```bash
bash demos/claude_code_e2e_runner.sh --mode auto --hooks --run-id hook_claude_e2e_001
# read /tmp/rtk-claude-e2e-hook_claude_e2e_001/.e2e/report.md
```

### Auto with budget + timeout knobs

```bash
bash demos/claude_code_e2e_runner.sh --mode auto --hooks \
  --run-id hook_e2e_002 \
  --budget-usd 0.50 \
  --timeout-seconds 300
```

---

## Customising the launcher

The default rendered launch line is:

```bash
source ~/.bashrc >/dev/null 2>&1 || true; minimax && ccsp
```

That matches this user's setup, where `ccsp` directly launches Claude
Code (no need to append `&& claude`). If you have a different
launcher, override with these flags:

```bash
# Bare claude
bash demos/claude_code_e2e_runner.sh --mode manual \
  --claude-prefix "" --claude-cmd "claude"

# A `cc` wrapper
bash demos/claude_code_e2e_runner.sh --mode manual \
  --claude-prefix "" --claude-cmd "cc"

# Proxy + bare claude
bash demos/claude_code_e2e_runner.sh --mode manual \
  --claude-prefix "ccproxy &&" --claude-cmd "claude"

# Don't source ~/.bashrc at all
bash demos/claude_code_e2e_runner.sh --mode manual --no-bashrc
```

`--claude-prefix` is appended before `--claude-cmd` with a single
space. If empty, only `--claude-cmd` is rendered. `--claude-suffix`
appends after the launcher (rarely needed).

---

## Boundaries

This demo upholds RTK's standing boundaries:

- No agent runtime is added to RTK.
- No worktree management.
- No GitHub PR / Issue automation.
- No MCP server, no Web UI, no Agent Panel.
- No reads or writes to `~/.claude/teams`.
- No new dependencies — RTK is still stdlib-only.
- No nested Claude-inside-Claude self-testing.
- The mock demos remain untouched and continue to work without any
  Claude Code installation.
