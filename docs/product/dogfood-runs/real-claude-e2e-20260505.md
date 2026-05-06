# Dogfood run — real Claude Code E2E (no hooks), 2026-05-05

Acceptance run for `demos/claude_code_e2e_runner.sh --mode manual` +
`demos/validate_claude_code_e2e.sh` against `f022ccd`+working-tree
(commit not yet made for this dogfood record).

Run id: `real_claude_e2e_001`
Target dir: `/tmp/rtk-claude-e2e-real_claude_e2e_001`

---

## Status: PARTIAL — outside-Claude steps deferred to user terminal

### Why partial

This dogfood record was assembled from inside an active Claude Code
agent session. The runner's design (`docs/demo/real-claude-code-e2e.md`)
explicitly warns:

> Why outside Claude? An agent running inside a Claude Code session
> cannot reliably launch another Claude Code session against itself
> as a self-test — that creates a self-referential verification loop
> and may fail because of nested-session runtime behaviour. The
> external runner sidesteps that.

In addition, two environment realities discovered during this
acceptance attempt make in-agent execution non-equivalent to the real
flow:

1. `ccsp` is defined in `~/.bashrc` as an **alias**:

   ```
   alias ccsp='gtz && claude --dangerously-skip-permissions'
   ```

   Bash aliases do not expand inside `bash -c "..."` (non-interactive)
   unless `shopt -s expand_aliases` is set. The runner's auto path
   uses non-interactive `bash -c`, so a literal `ccsp` would fail to
   resolve from inside this agent's shell.

2. `minimax` is **not** in this user's `~/.bashrc` and not on this
   agent shell's `PATH`. Whatever `minimax` does in your real
   terminal (login wrapper, env setup) is happening in your
   interactive session, not here.

Both observations are environmental, not bugs in the runner. The
runner's manual mode prints the launch line `source ~/.bashrc … ; minimax && ccsp`
verbatim for you to run on your real terminal, where alias expansion
and login wrappers behave normally.

### What this dogfood record proves on its own

Steps 1 (prep) and 4 (validator-pre) ran cleanly from inside the
agent session and gave a usable baseline. The remaining steps (launch
ccsp + paste prompt + claude produces bundle + claude exits) need a
real user terminal. After you complete those, re-running step 4
should flip from FAIL to PASS.

---

## Environment

```text
Date         : 2026-05-05
RTK repo     : /home/weidongguo/workspace/teamkit
Target dir   : /tmp/rtk-claude-e2e-real_claude_e2e_001
Run id       : real_claude_e2e_001
claude       : 2.1.123 (Claude Code) — present on PATH
ccsp         : alias in ~/.bashrc — `gtz && claude --dangerously-skip-permissions`
minimax      : NOT in ~/.bashrc and NOT on PATH in this shell
python3      : /usr/bin/python3
```

---

## Step 1 — Runner (`--mode manual`, no `--hooks`)

```bash
bash demos/claude_code_e2e_runner.sh --mode manual --run-id real_claude_e2e_001
```

Result: **rc=0**. The runner installed RTK into the target dir,
wrote the substituted `CLAUDE.md`, and printed the launch
instructions.

Manifest after init (6 managed files):

```text
agent-template       .claude/agents/team-coordinator.md
agent-template       .claude/agents/team-implementer.md
agent-template       .claude/agents/team-reviewer.md
agent-template       .claude/agents/team-tester.md
process-contract     .claude/teamkit/process/TEAM_PROCESS.md
config               .claude/teamkit/team.config.json
```

Files in the target dir root:

```text
CLAUDE.md
README.md
.claude/...
```

The rendered launcher line printed by the runner:

```bash
source ~/.bashrc >/dev/null 2>&1 || true; minimax && ccsp
```

(Default — no trailing `&& claude`. Use the runner's
`--claude-prefix`/`--claude-cmd` overrides if your environment is
different.)

The substituted prompt block printed by the runner:

```text
Use the installed RTK team process.

Run id:
real_claude_e2e_001

Read CLAUDE.md in this repo. It contains the full task, including
the strict acceptance criteria and the post-run validation commands.
Produce a complete `.agent-runs/real_claude_e2e_001/` bundle and run the three
validation commands at the end of CLAUDE.md before claiming completion.
```

`CLAUDE.md` was rendered cleanly: `0` unsubstituted `{{` placeholders;
the run id appears 18 times throughout the task description.

### Doc correction made during this run

The earlier prompt template carried a developer-facing meta-block
listing the placeholders (`{{RUN_ID}}` etc.). Because those
placeholders themselves got substituted during render, the agent
would have read `real_claude_e2e_001` → the `--run-id` flag instead
of an explanatory note. The minimal correction (kept under "minimal
doc correction" per the task scope) was to remove the meta-block
from `demos/prompts/claude-code-e2e-system.md`. The runner's
behaviour is documented in `docs/demo/real-claude-code-e2e.md` and
the runner's own `--help`, so no information was lost.

---

## Steps 2–3 — Launch ccsp + paste prompt

**Deferred to the user's interactive terminal.** From a normal shell:

```bash
cd /tmp/rtk-claude-e2e-real_claude_e2e_001
source ~/.bashrc >/dev/null 2>&1 || true; minimax && ccsp
# in the resulting Claude Code session, paste the prompt block above.
```

When Claude Code exits, run step 4 below.

---

## Step 4 — Validator (run BEFORE claude, captured here as a baseline)

```bash
bash demos/validate_claude_code_e2e.sh \
  /tmp/rtk-claude-e2e-real_claude_e2e_001 real_claude_e2e_001
```

Result before any claude session ran: **rc=1** with this output:

```text
RTK repo:    /home/weidongguo/workspace/teamkit
Target dir:  /tmp/rtk-claude-e2e-real_claude_e2e_001
Run id:      real_claude_e2e_001
Bundle dir:  /tmp/rtk-claude-e2e-real_claude_e2e_001/.agent-runs/real_claude_e2e_001
Hooks:       no

--- bundle structure ---
  FAIL  bundle directory missing: …/.agent-runs/real_claude_e2e_001
  FAIL    diagnosis: model did not produce a bundle, OR Claude wrote it under a different run id

RESULT  FAIL (2 failures)
```

This is the **expected** baseline before a real Claude Code session
produces the bundle. The diagnosis line is exactly the actionable
message the validator is supposed to surface in this case.

After you run steps 2–3, re-run the validator. The expected outcome
on a successful real-Claude run is `RESULT  PASS` with `validate-run`
green and `score-run` reporting `Suggested status: merge_ready` or
`review_ready`.

---

## Outcome

| Step | Status |
|---|---|
| 1 — `--mode manual` runner prep | ✅ rc=0 |
| 2 — launch `minimax && ccsp` | ⚠️ deferred to your terminal |
| 3 — paste prompt | ⚠️ deferred to your terminal |
| 4 — validator post-claude | ⚠️ deferred (baseline pre-claude was rc=1 as expected) |
| Doc correction | ✅ removed developer meta-block from prompt template |

**No regression in any code path.** Tests run clean (see commit msg
of the dogfood-records commit for the full table).

---

## Reproduction commands (copy-paste)

```bash
# 1. Prep (you may run this from any shell, including this one)
bash demos/claude_code_e2e_runner.sh --mode manual --run-id real_claude_e2e_001

# 2-3. From a normal terminal (NOT inside Claude Code):
cd /tmp/rtk-claude-e2e-real_claude_e2e_001
source ~/.bashrc >/dev/null 2>&1 || true; minimax && ccsp
# paste the prompt block printed by step 1, let Claude do the work, then exit.

# 4. Verify (any shell):
bash demos/validate_claude_code_e2e.sh \
  /tmp/rtk-claude-e2e-real_claude_e2e_001 real_claude_e2e_001
```
