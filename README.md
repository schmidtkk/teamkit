# Repo Team Kit

## What It Is
Repo Team Kit (RTK) is a repo-local agent team template lifecycle
manager. It installs editable, versioned agent role templates into
a repository so developers can launch a Claude Agent Team without
rebuilding team setup from scratch each time.

## What Problem It Solves
A plain repo has code and a README, but no agent team structure.
RTK solves the repeated work of:
- defining team roles and responsibilities
- setting permission boundaries per role
- storing role prompts in a consistent location
- generating a spawn prompt to launch an Agent Team

## What It Does Not Do
- Does not run Agent Teams
- Does not manage ~/.claude/teams (never reads or writes this path)
- Does not replace CCPM, Superpowers, Spec Kit, or OpenSpec
- Does not manage worktrees, GitHub Issues, or PRs
- Does not include a workflow executor, MCP server, or Web UI

## Current Status
v0.1.0-rc2 release candidate. Stages A through H complete.
Protocol docs, 4-role templates, process contract, template layout
cleanup, manifest v0 schema, minimal CLI, maintenance dry-run
commands, init dry-run + conflict protection, and full install
validation are all done.

## Usage

Run the RTK CLI with Python 3 — no dependencies to install:

  # Install default team templates into this repo
  python3 src/teamkit.py init default

  # Validate installed agent templates
  python3 src/teamkit.py validate

  # Validate the explicit team configuration file
  python3 src/teamkit.py config-validate

  # Print copy-pasteable Agent Teams launch prompt
  python3 src/teamkit.py spawn-prompt

  # Show drift between installed files and current templates
  python3 src/teamkit.py diff

  # Preview which files would be upgraded (dry-run only)
  python3 src/teamkit.py upgrade

  # Preview which files would be removed (dry-run only)
  python3 src/teamkit.py uninstall

  # Actually remove managed files (with confirmation prompt)
  python3 src/teamkit.py uninstall --apply

  # Remove managed files without prompt (for scripts)
  python3 src/teamkit.py uninstall --apply --yes

  # Back up modified files before removing them
  python3 src/teamkit.py uninstall --apply --yes --backup

  # Validate an explainable run bundle (.agent-runs/<runId>/)
  python3 src/teamkit.py validate-run .agent-runs/run_001

  # Score the run bundle (suggests merge_ready / review_ready / blocked_*)
  python3 src/teamkit.py score-run .agent-runs/run_001

  # Report the highest harness compatibility level (0..4) the bundle satisfies
  python3 src/teamkit.py adapter-check .agent-runs/run_001

> **Note (v0.2.0-alpha1):** `uninstall --apply` is now available with a
> comprehensive safety model: local-edit refusal, confirmation prompt
> (bypass with `--yes`), and optional `--backup` mode. `upgrade --apply`
> remains dry-run only. Use `uninstall` (no `--apply`) to preview without
> modifying files.

Use `--target-dir DIR` to target a directory other than the current one.

Use `--force` with `init` to overwrite RTK target paths when conflicts are
detected. `--force` overwrites any conflicting file regardless of origin —
it does not check whether those files were previously installed by RTK.
Use `--force` only when you intentionally want to replace existing files.
Without `--force`, `init` is safe-by-default: it aborts if any target file
already exists.

After `init default` the following files are created in the target repo:

  .claude/agents/team-coordinator.md      — coordinator role
  .claude/agents/team-implementer.md      — implementer role
  .claude/agents/team-reviewer.md         — reviewer role
  .claude/agents/team-tester.md           — tester role
  .claude/teamkit/process/TEAM_PROCESS.md — 7-stage process contract
  .claude/teamkit/team.config.json        — explicit team configuration
  .claude/teamkit/manifest.json           — install manifest with sha256 hashes


## Deploy a team in your repo

This is the end-to-end walkthrough for a developer who wants RTK to set
up a Claude Agent Team in their **own** repository (not this one). RTK
itself never runs agents — it installs editable templates that any
Claude Code session can then pick up.

### 1. Get RTK on your machine

RTK is a single Python script with no install step and no dependencies
beyond Python 3. Clone the repo somewhere:

  git clone https://github.com/<org>/teamkit ~/code/teamkit

You will run `python3 ~/code/teamkit/src/teamkit.py …` against any
target repo. There is no `pip install`, no global PATH change, no
daemon. (A Claude Code plugin distribution is on the table — see the
"Distribution as a plugin" note at the bottom of this section.)

### 2. Initialise your repo

From inside your target repo (the one you want a team in):

  python3 ~/code/teamkit/src/teamkit.py init default --target-dir .
  python3 ~/code/teamkit/src/teamkit.py validate          --target-dir .
  python3 ~/code/teamkit/src/teamkit.py config-validate   --target-dir .

That writes the eight `.claude/...` files listed above into your repo
and verifies them. Commit those files — they are the team contract.
RTK never reads or writes `~/.claude/teams`; everything lives under
your repo's own `.claude/`.

If `init` reports a conflict, the file already exists. Either
`git mv` it out of the way or pass `--force` to overwrite it. Use
`init --dry-run` first if you want a preview.

### 3. Launch the team in Claude Code

**Prerequisites:** Claude Code with subagent support. This requires a
Claude Max plan or a valid Anthropic API key. Any Claude Code surface
works: the `claude` CLI, the VS Code / JetBrains extension, or
claude.ai/code.

**How it works:** Claude Code automatically reads every `.claude/agents/`
file in your repo and makes it available as a named subagent. After
`init default`, four subagent definitions exist:

  .claude/agents/team-coordinator.md
  .claude/agents/team-implementer.md
  .claude/agents/team-reviewer.md
  .claude/agents/team-tester.md

You do not need to register them anywhere — their presence in
`.claude/agents/` is enough. The filenames (without `.md`) are the
exact names used in `Agent('team-implementer')` calls.

**Step 1 — Generate the spawn prompt:**

  python3 ~/code/teamkit/src/teamkit.py spawn-prompt --target-dir .

Fill in the `Repository context` block at the top of the printed prompt
(project type, language, test command, current task).

**Step 2 — Start a Claude Code session in your repo:**

  # CLI (interactive)
  cd /path/to/your-repo
  claude

  # Or non-interactively (automated pipelines)
  claude --print "$(python3 ~/code/teamkit/src/teamkit.py spawn-prompt --target-dir .)"

**Step 3 — Paste (or pipe) the spawn prompt as the first message.**

The main agent becomes the `team-coordinator`. It reads the process
contract, decomposes the task, then spawns teammates in sequence:

  Agent('team-implementer')  → implements the code change
  Agent('team-tester')       → runs the test suite
  Agent('team-reviewer')     → reviews the diff and writes a verdict

Each subagent reads its own `.claude/agents/team-*.md` file for its
role boundaries and permission settings. The coordinator never edits
source files directly — it routes work to specialist agents and authors
the handoff card when the team is done.

### 4. Optional: enable Claude Code hook enforcement

If your repo runs through Claude Code (interactively or with
`claude --print`), you can wire **deterministic hooks** so the runtime
itself blocks any teammate from skipping a stage or hallucinating
completion. The hook chain has been dogfooded end-to-end and is
documented in `docs/demo/real-claude-code-e2e.md` (Run 006: 15/15
checks PASS).

To enable hooks:

  # 1. Copy the hook registry into your repo
  cp ~/code/teamkit/tests/hook_fixtures/claude_hooks_valid/hooks.json \
     .claude/teamkit/hooks.json

  # 2. Copy the example Claude Code settings, rewriting paths and
  #    substituting your run id
  python3 - <<'PY'
  import re, pathlib
  rtk = pathlib.Path("/home/<you>/code/teamkit")
  src = rtk / "templates/default/adapters/claude-code/settings.example.json"
  dst = pathlib.Path(".claude/settings.local.json")
  text = src.read_text()
  text = text.replace("python3 src/hook_enforcer.py",
                      f"python3 {rtk}/src/hook_enforcer.py")
  text = text.replace("python3 src/teamkit.py",
                      f"python3 {rtk}/src/teamkit.py")
  text = text.replace("${TEAMKIT_RUN_ID}", "my_run_001")  # or your env var
  dst.write_text(text)
  PY

After that, every `Agent('team-implementer'/'team-tester'/'team-reviewer')`
call fires `hook_enforcer.py`, which records lifecycle events,
writes attestations, and dual-writes a `teamkit-hook-enforcement` gate
that `validate-run` / `score-run` then observe. Missing prerequisites,
missing required cards, or missing evidence will **fail the hook
non-zero**, which Claude Code surfaces as a blocked run.

The shape of the registry, the matcher rules, and the parallel-execution
gotcha (multi-event hooks must be chained with `&&` — Claude Code runs
hooks within a single block in parallel) are all documented in:

  docs/protocol/claude-code-hooks-protocol.md
  templates/default/adapters/claude-code/settings.example.json

### 5. Run the loop

A typical session in your repo:

  # before opening Claude Code
  python3 ~/code/teamkit/src/teamkit.py spawn-prompt --target-dir .

  # in Claude Code: paste the prompt; the team produces an
  # .agent-runs/<runId>/ bundle as it works.

  # afterward, RTK validates the bundle
  python3 ~/code/teamkit/src/teamkit.py validate-run   .agent-runs/<runId>
  python3 ~/code/teamkit/src/teamkit.py score-run      .agent-runs/<runId>
  python3 ~/code/teamkit/src/teamkit.py adapter-check  .agent-runs/<runId>

If you want a one-shot fully automated dogfood path (renders the prompt
into `CLAUDE.md`, runs `claude --print` non-interactively, captures the
stream, and writes a PASS/FAIL report), use the runner:

  bash ~/code/teamkit/demos/claude_code_e2e_runner.sh \
       --mode auto --hooks --run-id my_run_001 \
       --claude-prefix "cc &&" --budget-usd 1.50 --target-dir /tmp/my-rtk-trial

That is the same script the maintainer used for run 006.

### Maintenance

To diff installed templates against current upstream templates, preview
an upgrade, or remove RTK from your repo:

  python3 ~/code/teamkit/src/teamkit.py diff      --target-dir .
  python3 ~/code/teamkit/src/teamkit.py upgrade   --target-dir .  # dry-run only
  python3 ~/code/teamkit/src/teamkit.py uninstall --target-dir .  # dry-run only
  python3 ~/code/teamkit/src/teamkit.py uninstall --target-dir . --apply --backup

`uninstall --apply` refuses to delete locally-modified files unless you
pass `--backup`, and asks for confirmation unless you pass `--yes`.

### Distribution as a Claude Code plugin

A Claude Code plugin lives at `plugins/teamkit-plugin/` inside this
repo. It exposes RTK's CLI as slash commands (`/teamkit:init`,
`/teamkit:enable-hooks`, `/teamkit:validate-run`, etc.) and ships two
skills (`using-teamkit`, `rtk-card-protocol`) so Claude proactively
suggests the right command in context.

Local install (developer / no marketplace needed):

```bash
claude --plugin-dir /path/to/teamkit/plugins/teamkit-plugin
```

Marketplace install:

```bash
/plugin marketplace add schmidtkk/teamkit
/plugin install teamkit@teamkit-marketplace
```

The marketplace manifest at `.claude-plugin/marketplace.json` uses the
`git-subdir` source type to point Claude Code at
`plugins/teamkit-plugin/` inside this repo — RTK source and the plugin
ship as one unit, no submodule, no second repo. The plugin invokes RTK
via `${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py`, so it works whether
you `git clone` or install via the marketplace.

The plugin's own README at `plugins/teamkit-plugin/README.md` documents
every slash command and the plugin-level boundaries. Tradeoff to be
aware of: a plugin couples this distribution path to Claude Code,
while RTK's broader value proposition is "set up the team contract
once, use any harness." The Python CLI remains the canonical
interface; the plugin is one harness-specific wrapper over it.


## Explicit team configuration

`teamkit init default` installs an inspectable team configuration file at
`.claude/teamkit/team.config.json`. This is the user-editable surface that
exposes — instead of hiding behind templates — who is on the team, what
each member owns, which cards/evidence are required, gate strictness, and
hook/heartbeat expectations.

The default 4-role team is unchanged. The config file simply *names* it:

  python3 src/teamkit.py init default
  cat .claude/teamkit/team.config.json
  python3 src/teamkit.py config-validate

`config-validate` checks:

- `version`, `team`, `members`, `cards`, `evidence`, `gates` are all
  present and well-shaped.
- Each member's `agent` resolves to an installed
  `.claude/agents/<agent>.md` (only enforced for `enabled: true` members).
- Every required card has at least one **enabled** member who owns it
  (`members[*].cardOwnership`).
- `permissionMode` is one of the values RTK already allows in agent
  frontmatter; `model` is a `sonnet|opus|haiku|inherit` shorthand or a
  full `claude-…` id.
- Gate strictness values are `fail`, `warn`, or `skip`.
- `heartbeat.coordinatorRole` matches a real member role.
- `hooks.registry` is a relative path inside the repo.

Schema:

  src/schema/team-config.schema.json

Validator:

  src/validate_team_config.py
  # or, equivalently:
  src/teamkit.py config-validate --target-dir <repo>

The agent frontmatter schema (`src/schema/agent-frontmatter.json`)
remains unchanged. `team.config.json` is a separate ownership domain
that *connects* role prompts, the process contract, the hook registry,
and the run-bundle protocol; it does not replace any of them.


## Process Contract and Hallucination Suppression

RTK deploys a team process contract (`templates/default/process/TEAM_PROCESS.md`)
alongside role templates. The process contract defines 7 stages
(scope, plan, implement, self-check, review, test, release-summary),
each with a required owner role and required evidence artifacts.

The evidence checker (`src/validate_process.py`) prevents common
agent hallucinations such as:
- Review PASS without any files read
- Test PASS without any commands run
- Implement PASS without any files changed
- Release PASS with fewer than 3 decisions documented

Run the evidence checker:

  python3 src/validate_process.py --dir .claude/teamkit/evidence

This is a template-level protocol, not a workflow engine. RTK does
not execute workflow steps or run agents. Compliance is the
responsibility of the agents following the contract.

## Explainable Run Bundles (V0)

RTK can also validate **run bundles** — repo-local artifacts that record
why an agent team did work, what it planned, what it changed, what risks
exist, how it tested, and how a human should review it.

A run bundle lives at `.agent-runs/<runId>/` and contains seven cards
(`intent`, `plan`, `change`, `decision`, `risk`, `test`, `handoff`),
referenced evidence files, and optional gate results.

Validate a bundle (preferred, via the main CLI):

  python3 src/teamkit.py validate-run .agent-runs/run_001

Or call the standalone script directly:

  python3 src/validate_run_bundle.py .agent-runs/run_001

`validate-run` checks that the bundle is structurally valid AND
explainable. A bundle whose JSON shape is fine but whose `gates/`
report a `status: "fail"` will still cause `validate-run` to exit
nonzero. That means the run is *explainability-blocked*, not
necessarily *malformed*. Future versions may add `--schema-only` /
`--strict-gates` modes.

Compute an explainability score and a suggested final status
(`review_ready`, `merge_ready`, `blocked_by_missing_cards`,
`blocked_by_drift`, `completed_partially_explained`,
`completed_unexplained`):

  python3 src/teamkit.py score-run .agent-runs/run_001

Or directly:

  python3 src/explainability_score.py .agent-runs/run_001

Report the highest harness compatibility level the bundle satisfies
(see `docs/protocol/harness-interop-protocol.md` §4):

  python3 src/teamkit.py adapter-check .agent-runs/run_001

The three commands answer different questions:

- `validate-run`  — is this run bundle valid AND explainability-pass?
- `score-run`     — what is the explainability status (e.g. merge_ready,
                    blocked_by_drift)?
- `adapter-check` — how compatible is this bundle with the RTK harness
                    interop ladder (Level 0..4)? A failing gate does not
                    downgrade the structural level; it is reported
                    separately as "explainability blocked".

V0 cards are JSON files. RTK is stdlib-only and does not require PyYAML —
YAML is reserved for a future version. See:

  docs/protocol/card-protocol.md
  docs/protocol/run-bundle-protocol.md
  docs/protocol/gate-protocol.md

RTK is the deployment / protocol layer; an external harness is the runtime
layer; a future Agent Panel is the review layer. The boundary between
these layers is documented in:

  docs/protocol/harness-interop-protocol.md

For a 5-minute copy-paste walkthrough showing RTK install → mock harness
producing `.agent-runs/...` → RTK validate-run / score-run / adapter-check,
see:

  docs/demo/end-to-end-harness-demo.md
  demos/mock_harness_run.py     (deterministic, does not run agents)

For the **real-Claude-Code** outside-Claude E2E (user-run, not part of
CI) — invoking your local `ccsp`/`claude` launcher and validating the
bundle deterministically afterward — see:

  docs/demo/real-claude-code-e2e.md
  demos/claude_code_e2e_runner.sh
  demos/validate_claude_code_e2e.sh


## Claude Code hook enforcement demo

The first **real** harness adapter targets Claude Code project-level hooks.
RTK does not run agents and does not modify Claude Code itself. Project
hooks call `src/hook_enforcer.py`, which gates lifecycle events
deterministically and writes attestations + gate results that the
existing `validate-run` / `score-run` pipeline observes.

To demonstrate the full chain end-to-end without any real Claude
runtime:

  python3 demos/mock_claude_hook_run.py \
      --target-dir /tmp/rtk-claude-hook-demo \
      --run-id demo_run_001

  python3 src/teamkit.py validate-run \
      /tmp/rtk-claude-hook-demo/.agent-runs/demo_run_001
  python3 src/teamkit.py score-run \
      /tmp/rtk-claude-hook-demo/.agent-runs/demo_run_001

To prove the chain catches missing or out-of-order steps:

  # Tester silently skipped — cascade fails:
  python3 demos/mock_claude_hook_run.py --target-dir /tmp/rtk-skip-demo \
      --run-id skip_run --skip-event tester.test.verified

  # Tester card deleted — required-cards check blocks:
  python3 demos/mock_claude_hook_run.py --target-dir /tmp/rtk-rm-demo \
      --run-id rm_run --remove-file cards/test.json

  # Reviewer runs before tester — missing-prerequisite block:
  python3 demos/mock_claude_hook_run.py --target-dir /tmp/rtk-ooo-demo \
      --run-id ooo_run --out-of-order reviewer.risk.reviewed

The protocol, the registry shape, and the attestation/gate flow are
documented in `docs/protocol/claude-code-hooks-protocol.md`. A
project-level Claude Code settings example lives at
`templates/default/adapters/claude-code/settings.example.json` —
RTK does not install it automatically; copy and adjust matchers
against your installed Claude Code version before enabling. See
"Deploy a team in your repo → 4. Optional: enable Claude Code hook
enforcement" above for the install snippet.

The hook chain has been dogfooded against a real Claude Code session
end-to-end (run 006: 15/15 checks PASS, all 7 hook events recorded in
correct order, validate-run rc=0, score-run merge_ready,
adapter-check Level 3). The mock demo above is the offline equivalent
that runs without any Claude Code installation.

RTK validates bundles. RTK does not run agents, render bundle UI, manage
worktrees, or write to `~/.claude/teams`. A future Agent Panel may
visualize these bundles, but Agent Panel is out of scope for this repo.

## Current MVP Direction
The first working loop is complete:

  teamkit init default
  teamkit validate
  teamkit spawn-prompt

## How to Run Current Tests

  python3 src/validate.py --agents-dir templates/default/agents --all-files
  python3 tests/test_schema.py
  python3 tests/test_process.py
  python3 tests/test_manifest_schema.py
  python3 tests/test_teamkit_cli.py
  python3 tests/test_teamkit_maintenance.py
  python3 tests/test_teamkit_g.py
  python3 tests/test_teamkit_validate_full.py
  python3 tests/test_run_bundle_schema.py
  python3 tests/test_validate_run_bundle.py
  python3 tests/test_explainability_score.py
  python3 tests/test_demo_harness.py
  python3 tests/test_hook_enforcer.py
  python3 tests/test_claude_hook_demo.py
  python3 tests/test_team_config.py
  python3 plugins/teamkit-plugin/tests/test_plugin.py

## Key Files

  CLAUDE.md                                    — development protocol
  docs/memory/status.md                        — current project state
  docs/product/problem-statement.md            — user problem definition
  docs/product/plan-v2.md                      — staged implementation plan
  src/schema/agent-frontmatter.json            — canonical RTK agent schema
  src/schema/process-evidence.schema.json      — evidence artifact schema
  src/schema/manifest.schema.json              — manifest v0 schema
  src/validate.py                              — dependency-free agent validator
  src/validate_process.py                      — process evidence checker
  src/schema/run-bundle.schema.json            — V0 run bundle (run.json) schema
  src/schema/team-config.schema.json           — V0 team configuration schema
  src/validate_team_config.py                  — team config validator
  templates/default/team.config.json           — default 4-role team config
  tests/test_team_config.py                    — team config tests
  src/schema/card.schema.json                  — V0 card schema
  src/schema/evidence-ref.schema.json          — V0 evidence ref schema
  src/schema/gate-result.schema.json           — V0 gate result schema
  src/validate_run_bundle.py                   — run bundle validator
  src/explainability_score.py                  — run bundle explainability score
  src/adapter_check.py                         — harness compatibility level check
  docs/protocol/card-protocol.md               — card protocol
  docs/protocol/run-bundle-protocol.md         — run bundle layout + rules
  docs/protocol/gate-protocol.md               — gate result protocol
  docs/protocol/harness-interop-protocol.md    — RTK / harness / panel boundary
  docs/demo/end-to-end-harness-demo.md         — 5-minute end-to-end walkthrough
  demos/mock_harness_run.py                    — mock harness used by the demo
  tests/test_demo_harness.py                   — end-to-end demo test
  docs/demo/real-claude-code-e2e.md            — real-Claude-Code outside-Claude E2E
  demos/claude_code_e2e_runner.sh              — real-Claude-Code E2E runner (manual + fully-auto)
  demos/validate_claude_code_e2e.sh            — real-Claude-Code post-run validator
  demos/analyze_claude_code_e2e.py             — auto analyzer (reads stream + bundle + hooks; writes report.md/.json)
  demos/prompts/claude-code-e2e-system.md      — E2E task prompt template
  tests/test_real_claude_e2e_scripts.py        — E2E script tests (no real claude)
  docs/protocol/claude-code-hooks-protocol.md  — Claude Code hook enforcement protocol
  src/hook_enforcer.py                         — Claude Code hook enforcement script
  src/schema/hook-registry.schema.json         — schema for .claude/teamkit/hooks.json
  templates/default/adapters/claude-code/      — example Claude Code settings (manual copy)
  demos/mock_claude_hook_run.py                — mock Claude hook chain demo
  tests/test_hook_enforcer.py                  — hook enforcer tests
  tests/test_claude_hook_demo.py               — Claude hook demo tests
  src/teamkit.py                               — minimal CLI (init/validate/spawn-prompt)
  tests/test_schema.py                         — schema/validator tests
  tests/test_process.py                        — process evidence tests
  tests/test_manifest_schema.py                — manifest schema tests
  tests/test_teamkit_cli.py                    — CLI integration tests
  tests/test_teamkit_maintenance.py            — maintenance dry-run tests
  tests/test_teamkit_g.py                      — init dry-run + hardening tests
  tests/test_teamkit_validate_full.py          — full install validation tests
  docs/manifest-reference.md                  — manifest format reference
  templates/default/agents/team-coordinator.md — default coordinator template
  templates/default/agents/team-implementer.md — default implementer template
  templates/default/agents/team-reviewer.md    — default reviewer template
  templates/default/agents/team-tester.md      — default tester template
  templates/default/process/TEAM_PROCESS.md    — team process contract

## Template Package Layout

  templates/default/agents/   — Claude subagent templates (validated by src/validate.py)
  templates/default/process/  — process contract documents (not subagent files)

This separation prevents non-agent process documents from being
validated as subagent templates. Manifest v0 tracks both directories
using the `kind` field (`agent-template` vs `process-contract`).

## Development Protocol
Before making any changes, read CLAUDE.md and
docs/memory/status.md. After making changes, update
docs/memory/status.md. See CLAUDE.md for full protocol.
