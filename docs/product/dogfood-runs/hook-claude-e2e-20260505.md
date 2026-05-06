# Dogfood run — real Claude Code E2E (with hooks), 2026-05-05

Acceptance run for `demos/claude_code_e2e_runner.sh --mode manual --hooks` +
`demos/validate_claude_code_e2e.sh ... --hooks`.

Run id: `hook_claude_e2e_001`
Target dir: `/tmp/rtk-claude-e2e-hook_claude_e2e_001`

This record is the hook variant of `real-claude-e2e-20260505.md`.
Read that file first for the shared environment notes, the
in-agent-vs-on-terminal constraint, and the doc correction.

---

## Status: PARTIAL — outside-Claude steps deferred to user terminal

Same reason as the no-hook run: this dogfood was assembled from
inside an active Claude Code agent session, where the runner's
"outside-Claude only" boundary cannot be honestly satisfied. Steps 1
and 4 (prep + validator-pre baseline) ran cleanly here; steps 2–3
need your real terminal to launch `ccsp` and paste the prompt.

---

## Step 1 — Runner (`--mode manual --hooks`)

```bash
bash demos/claude_code_e2e_runner.sh --mode manual --hooks \
  --run-id hook_claude_e2e_001
```

Result: **rc=0**. Beyond what the no-hook run does, this also:

- Installed the canonical hook registry at
  `.claude/teamkit/hooks.json` (copied from
  `tests/hook_fixtures/claude_hooks_valid/hooks.json`).
- Installed `.claude/settings.local.json`, rewritten so:
  - `python3 src/hook_enforcer.py` →
    `python3 /home/weidongguo/workspace/teamkit/src/hook_enforcer.py`
    (7 occurrences in the rewritten file)
  - `python3 src/teamkit.py` →
    `python3 /home/weidongguo/workspace/teamkit/src/teamkit.py`
    (3 occurrences)
  - `${TEAMKIT_RUN_ID}` → `hook_claude_e2e_001` (11 occurrences)
  - **0** unsubstituted `${TEAMKIT_RUN_ID}` placeholders remain.
- Wrote `CLAUDE.md` with the `## Hooks are enabled for this run`
  section appended via the `{{HOOKS_NOTE}}` substitution.

Rendered launcher line (default):

```bash
source ~/.bashrc >/dev/null 2>&1 || true; minimax && ccsp
```

Validator command printed by the runner:

```bash
bash /home/weidongguo/workspace/teamkit/demos/validate_claude_code_e2e.sh \
  "/tmp/rtk-claude-e2e-hook_claude_e2e_001" "hook_claude_e2e_001" --hooks
```

---

## Steps 2–3 — Launch ccsp + paste prompt

Deferred to your interactive terminal. Same launch line as the
no-hook variant; the only difference is that with hooks installed,
each subagent transition will trigger
`python3 .../src/hook_enforcer.py --run-id hook_claude_e2e_001 …`.

Important matcher caveat (already noted in the runner output):

> matchers were copied verbatim from settings.example.json — verify
> matcher names against your installed Claude Code version if hooks
> do not appear to fire.

If the validator's `--hooks` mode reports
`hook-state.json missing` after a successful Claude run, the
validator's diagnosis line says exactly:

```text
diagnosis: Claude Code hooks did not fire.
  → check that .claude/settings.local.json was loaded by your Claude Code
  → verify SubagentStop / PostToolUse / Stop matcher names against your version
  → this is a hook configuration failure, NOT a TeamKit validator failure
```

That is the correct read: hook absence with `claude 2.1.123` likely
means the example matcher names need a tweak for this Claude Code
version, not a TeamKit bug.

---

## Step 4 — Validator (`--hooks`, baseline before claude ran)

```bash
bash demos/validate_claude_code_e2e.sh \
  /tmp/rtk-claude-e2e-hook_claude_e2e_001 hook_claude_e2e_001 --hooks
```

Result before any claude session ran: **rc=1**.

```text
RTK repo:    /home/weidongguo/workspace/teamkit
Target dir:  /tmp/rtk-claude-e2e-hook_claude_e2e_001
Run id:      hook_claude_e2e_001
Bundle dir:  /tmp/rtk-claude-e2e-hook_claude_e2e_001/.agent-runs/hook_claude_e2e_001
Hooks:       yes

--- bundle structure ---
  FAIL  bundle directory missing: …/.agent-runs/hook_claude_e2e_001
  FAIL    diagnosis: model did not produce a bundle, OR Claude wrote it under a different run id

RESULT  FAIL (2 failures)
```

This is the expected baseline. Once you run steps 2–3 on your real
terminal and Claude Code exits, re-run the same command. A
successful hook E2E should produce:

```text
…--- teamkit validate-run ---     PASS
…--- teamkit score-run ---        Suggested status: merge_ready (or review_ready)
…--- teamkit adapter-check ---    Compatibility: Level 3 Event compatible
                                  Explainability status: not blocked by gates
…--- hook artifacts (--hooks) ---
  PASS  hook-state.json present: …/.claude/teamkit/runtime/hook_claude_e2e_001/hook-state.json
  PASS  N attestation file(s) under …/attestations
  PASS  hook-enforcement.json status=pass
  PASS  gate-results.json contains teamkit-hook-enforcement entry
RESULT  PASS
```

If you instead see `RESULT  FAIL` with hook-state.json missing while
the bundle itself is fine, that's a hook *matcher* mismatch — not a
TeamKit failure. Fix it in `.claude/settings.local.json` and re-run
Claude (no need to re-prep the repo).

---

## Outcome

| Step | Status |
|---|---|
| 1 — `--mode manual --hooks` runner prep | ✅ rc=0 |
| 1.a — `.claude/settings.local.json` rewrites | ✅ absolute paths + run id substituted |
| 1.b — `.claude/teamkit/hooks.json` installed | ✅ |
| 1.c — `CLAUDE.md` includes the hook note | ✅ |
| 2 — launch `minimax && ccsp` | ⚠️ deferred to your terminal |
| 3 — paste prompt | ⚠️ deferred to your terminal |
| 4 — validator post-claude | ⚠️ deferred; baseline pre-claude rc=1 with the expected diagnosis |

---

## Reproduction commands (copy-paste)

```bash
# 1. Prep (any shell, including this one)
bash demos/claude_code_e2e_runner.sh --mode manual --hooks \
  --run-id hook_claude_e2e_001

# 2-3. From a normal terminal:
cd /tmp/rtk-claude-e2e-hook_claude_e2e_001
source ~/.bashrc >/dev/null 2>&1 || true; minimax && ccsp
# paste the printed prompt; let Claude finish; exit.

# 4. Verify (any shell):
bash demos/validate_claude_code_e2e.sh \
  /tmp/rtk-claude-e2e-hook_claude_e2e_001 hook_claude_e2e_001 --hooks
```
