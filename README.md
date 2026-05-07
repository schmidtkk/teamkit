# Repo Team Kit

A Claude Code plugin that installs a 4-role agent team into any repository — coordinator, implementer, reviewer, tester — ready to launch in minutes.

[![License](https://img.shields.io/github/license/schmidtkk/teamkit)](LICENSE)
[![Stars](https://img.shields.io/github/stars/schmidtkk/teamkit)](https://github.com/schmidtkk/teamkit/stargazers)

## Install

**Step 1: Add the marketplace**
```
/plugin marketplace add schmidtkk/teamkit
```

**Step 2: Install the plugin**

<details>
<summary><strong>⚠️ Linux users: click here first</strong></summary>

On Linux, `/tmp` is often a separate filesystem (tmpfs), which causes plugin installation to fail with:
```
EXDEV: cross-device link not permitted
```

**Fix:** Set `TMPDIR` before starting Claude Code:
```bash
mkdir -p ~/.cache/tmp && TMPDIR=~/.cache/tmp claude
```
Then run the install command below in that session.

</details>

```
/plugin install teamkit
```

**Step 3: Set up a team in your repo**

Open Claude Code inside the repository you want a team for, then run:
```
/teamkit:init
/teamkit:validate
/teamkit:spawn-prompt
```

That installs the four agent templates, validates them, and prints a copy-pasteable prompt to launch your team.

---

## What is Repo Team Kit?

A plain repo has code and a README — but no agent team structure. RTK solves the repeated work of defining team roles, setting permission boundaries, and generating a spawn prompt to launch a Claude Agent Team.

| Role | Responsibility |
|------|---------------|
| **team-coordinator** | Decomposes tasks, routes work to specialists. Does not implement code. |
| **team-implementer** | Edits code following the spec. Does not approve its own work. |
| **team-reviewer** | Reviews diffs, read-only. Produces PASS / WARN / FAIL verdict. |
| **team-tester** | Runs tests, records results. Does not approve final merge alone. |

RTK installs editable templates into `.claude/agents/`. Claude Code loads them automatically as named subagents — no registration step.

RTK does **not** run agents, manage `~/.claude/teams`, replace CCPM/Superpowers/Spec Kit, or manage worktrees or PRs.

---

## Quick Start (CLI)

If you prefer the Python CLI directly over the plugin:

```bash
# Clone RTK once
git clone https://github.com/schmidtkk/teamkit ~/code/teamkit

# Inside your target repo
python3 ~/code/teamkit/src/teamkit.py init default
python3 ~/code/teamkit/src/teamkit.py validate
python3 ~/code/teamkit/src/teamkit.py spawn-prompt
```

No `pip install`, no daemon, no global PATH change. Python 3 only.

---

## Deploy a team (full walkthrough)

### 1. Install templates into your repo

```bash
/teamkit:init
# or via CLI:
python3 ~/code/teamkit/src/teamkit.py init default --target-dir .
```

This writes seven files into your repo:

```
.claude/agents/team-coordinator.md
.claude/agents/team-implementer.md
.claude/agents/team-reviewer.md
.claude/agents/team-tester.md
.claude/teamkit/process/TEAM_PROCESS.md
.claude/teamkit/team.config.json
.claude/teamkit/manifest.json
```

Commit these files — they are your team contract. If `init` reports a conflict, pass `--force` to overwrite, or use `--dry-run` to preview first.

> **Restart Claude Code before spawning the team.** Project-local agents in
> `.claude/agents/` are loaded once at session start. Agents installed by
> `/teamkit:init` during a running session are not discoverable via
> `Agent('team-*')` until you exit and reopen Claude in the repo.

### 2. Validate

```bash
/teamkit:validate
# also validate the team configuration:
/teamkit:config-validate
```

Both should exit green before you proceed.

### 3. Launch the team in Claude Code

**Prerequisites:** Claude Code with subagent support (Claude Max plan or Anthropic API key). Works in the `claude` CLI, VS Code/JetBrains extension, or claude.ai/code.

**How it works:** Claude Code automatically loads every `.claude/agents/team-*.md` file as a named subagent. The filenames (without `.md`) are the exact names used in `Agent('team-implementer')` calls — no extra registration needed.

**Generate the spawn prompt:**
```bash
/teamkit:spawn-prompt
# or:
python3 ~/code/teamkit/src/teamkit.py spawn-prompt --target-dir .
```

Fill in the `Repository context` block at the top (project type, language, test command, current task), then paste the whole prompt as your first message in Claude Code.

**What happens:** The main agent becomes `team-coordinator`. It reads the process contract, decomposes the task, then spawns teammates:

```
Agent('team-implementer')  → implements the change
Agent('team-tester')       → runs the test suite
Agent('team-reviewer')     → reviews the diff and writes a verdict
```

### 4. Optional: enable hook enforcement

Wire Claude Code project hooks so the runtime itself blocks any teammate from skipping a stage. The full chain is documented and dogfooded (Run 006: 15/15 checks pass):

```bash
/teamkit:enable-hooks
```

See [`docs/demo/real-claude-code-e2e.md`](docs/demo/real-claude-code-e2e.md) for the end-to-end walkthrough and [`docs/protocol/claude-code-hooks-protocol.md`](docs/protocol/claude-code-hooks-protocol.md) for the protocol.

### 5. Validate the run bundle

After the team finishes, RTK can validate the explainable run bundle it produced:

```bash
/teamkit:validate-run    # checks bundle structure and gate results
/teamkit:score-run       # suggests merge_ready / review_ready / blocked_*
/teamkit:adapter-check   # harness compatibility level (0..4)
```

---

## Commands

| Command | What it does |
|---------|-------------|
| `/teamkit:init` | Install default 4-role team templates into the current repo |
| `/teamkit:validate` | Validate installed agent templates and manifest |
| `/teamkit:config-validate` | Validate `team.config.json` (roles, cards, gates) |
| `/teamkit:spawn-prompt` | Print copy-pasteable Agent Teams launch prompt |
| `/teamkit:diff` | Show drift between installed files and upstream templates |
| `/teamkit:upgrade-preview` | Preview which files would be upgraded (dry-run) |
| `/teamkit:uninstall` | Preview which files would be removed (dry-run) |
| `/teamkit:enable-hooks` | Wire Claude Code hook enforcement into the repo |
| `/teamkit:disable-hooks` | Remove hook enforcement wiring |
| `/teamkit:cleanup` | Bundled removal of templates + hooks + (opt-in) run bundles |
| `/teamkit:validate-run` | Validate an explainable run bundle |
| `/teamkit:score-run` | Score a run bundle (explainability status) |
| `/teamkit:adapter-check` | Report harness compatibility level (0..4) |

All commands also have direct Python CLI equivalents: `python3 src/teamkit.py <subcommand>`.

---

## Maintenance

```bash
/teamkit:diff             # see what's drifted since install
/teamkit:upgrade-preview  # dry-run upgrade
/teamkit:uninstall        # dry-run removal

# Actually remove (with confirmation prompt):
python3 src/teamkit.py uninstall --apply
python3 src/teamkit.py uninstall --apply --yes --backup
```

`uninstall --apply` refuses to delete locally-modified files unless you pass `--backup`, and asks for confirmation unless you pass `--yes`.

---

## Requirements

- Python 3 (no dependencies)
- Claude Code with subagent support — requires Claude Max plan or Anthropic API key

---

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) for the test suite, key file map, and development protocol.

---

## License

MIT — see [LICENSE](LICENSE)
