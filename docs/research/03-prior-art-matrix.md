# Prior Art Matrix

**Purpose**: Side-by-side comparison of all reviewed tools against the dimensions RTK cares about. Use this to make the final wheel-selection decision in `07-recommended-wheel-stack.md`.

**Scoring**: ✅ = yes / covered, ⚠️ = partial, ❌ = no / absent, N/A = not applicable

---

## Matrix

| Dimension | CCPM | Superpowers | cc-sdd | BMAD-METHOD | cc-harness | OpenSpec | Spec Kit |
|---|---|---|---|---|---|---|---|
| **Review method** | source-only | source inspection | source inspection | source-only | source-only | source-only | source-only |
| **Language** | Shell | Multi | Shell | JS/Py/Shell | Shell/Go/JS/TS | TypeScript | Python |
| **Installs `.claude/agents/`** | ❌ | ❌ | ✅ (3 agents) | ✅ (12+ personas) | ⚠️ optional | ❌ | ❌ |
| **Installs `.claude/commands/`** | ❌ | ❌ | ✅ (5 cmds) | ✅ (34+ templates) | ✅ | ❌ | ✅ via ext |
| **Installs `.claude/skills/`** | ✅ (1 SKILL.md) | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ |
| **Writes `openspec/`** | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ |
| **Writes `.specify/`** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |
| **Claude Code plugin** | ❌ | ✅ official | ❌ | ✅ official | ✅ official | ❌ | ❌ |
| **GitHub required** | ✅ hard dep | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Runtime deps** | git, gh | none (plugin) | curl, bash | Node 20+, Python 3.10+, uv | Go binary | npm | Python 3.11+, uv/pipx |
| **Zero-dep install** | ❌ (gh required) | ✅ (plugin) | ⚠️ (curl) | ❌ (npm) | ✅ (plugin) | ⚠️ (npm) | ❌ (uv) |
| **Has install command** | symlink | `/plugin install` | curl \| bash | `npx bmad-method install` | `/plugin install` | `npm install -g` | `uv tool install` |
| **Has uninstall** | ❌ | ✅ plugin mgmt | ❌ | ❌ (reinstall) | ✅ plugin mgmt | ❌ | `uv tool uninstall` |
| **Has upgrade** | follow upstream | ✅ plugin update | ❌ | ❌ (reinstall) | ✅ plugin update | `openspec update` | `uv tool install --force` |
| **Has diff** | ❌ | ❌ | ❌ | ❌ | `harness doctor` | ❌ | ❌ |
| **Has validate** | ❌ | ❌ | ❌ | ❌ | ✅ (guardrails) | ❌ | `specify check` |
| **Has manifest file** | ❌ | ❌ | ❌ | ❌ | `harness.config.json` | ❌ | `.specify/` dir |
| **Hook-free** | ✅ | ✅ (plugin) | ⚠️ (claims but installs PostToolUse) | unknown | ❌ (uses hooks) | ✅ | ✅ |
| **Scope: role templates** | ❌ PM workflow | ❌ skill injection | ❌ spec workflow | ✅ 12+ personas | ⚠️ partial | ❌ spec workflow | ❌ spec workflow |
| **Scope: spec-driven dev** | ❌ | ❌ | ✅ | ⚠️ partial | ❌ | ✅ | ✅ |
| **Scope: project mgmt** | ✅ | ❌ | ❌ | ⚠️ | ❌ | ❌ | ❌ |
| **Scope: runtime safety** | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ❌ |
| **Community extensions** | ❌ | ❌ | ❌ | ⚠️ (modules) | ❌ | ❌ | ✅ 60+ extensions |
| **Multi-agent support** | ✅ (worktrees) | ✅ (dispatching skill) | ⚠️ (3 agents coord) | ✅ (12+ personas) | ✅ (lifecycle mgmt) | ❌ | ⚠️ (via extensions) |

---

## RTK Gap Columns

The following columns specifically assess whether each tool addresses what RTK intends to provide:

| RTK Capability | CCPM | Superpowers | cc-sdd | BMAD | harness | OpenSpec | Spec Kit |
|---|---|---|---|---|---|---|---|
| Curated role template library (`.claude/agents/`) | ❌ | ❌ | ⚠️ (3 spec roles) | ✅ (12+) | ⚠️ | ❌ | ❌ |
| Install selected roles into project | ❌ | ❌ | ⚠️ (all or nothing) | ⚠️ (all or nothing) | ❌ | ❌ | ❌ |
| Version-tracked manifest for installed roles | ❌ | N/A | ❌ | ❌ | ⚠️ config | ❌ | ❌ |
| diff installed vs. upstream | ❌ | N/A | ❌ | ❌ | ⚠️ internal | ❌ | ❌ |
| upgrade with edit preservation | ❌ | N/A | ❌ | ❌ | ❌ | ❌ | ❌ |
| uninstall managed files only | ❌ | N/A | ❌ | ❌ | N/A | N/A | N/A |
| Validate frontmatter schema | ❌ | N/A | ❌ | ❌ | ⚠️ (runtime) | ❌ | ❌ |
| spawn-prompt generation | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| git-provider agnostic | ❌ (GitHub) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Shell-only runtime deps | ⚠️ (needs gh) | ✅ | ✅ | ❌ | ✅ | ❌ | ❌ |

**Score (RTK Gap filled)**: CCPM 0/10, Superpowers 0/10, cc-sdd 2/10, BMAD 2/10, harness 1/10, OpenSpec 0/10, Spec Kit 0/10

---

## Classification Summary

| Tool | RTK Decision | Rationale |
|---|---|---|
| **CCPM** | Reference | Worktree agent pattern; do NOT adopt GitHub dependency |
| **Superpowers** | Reference (distribution model) | Plugin distribution + zero-dep philosophy |
| **cc-sdd** | Reference (file layout) | Proves `.claude/agents/` pattern; RTK adds lifecycle |
| **BMAD-METHOD** | Reference (product-market fit) | Evidence curated personas solve a real problem |
| **claude-code-harness** | Reference (doctor command, schema) | Diagnostic UX reference; don't build a guardrail engine |
| **OpenSpec** | Reference | Orthogonal to RTK; workspace separation principle |
| **Spec Kit** | Reference | Python CLI pattern; complementary, not competing |

---

## Claude Code Primitives — Summary

| Primitive | RTK Classification | RTK role |
|---|---|---|
| **Subagents** | Foundation | Core RTK output: manages `.claude/agents/*.md` |
| **Skills** | Adapter | One `/teamkit` skill as CLI wrapper |
| **Hooks** | Adapter (optional) | Optional validation hook; never silent injection |
| **Plugins** | Adapter (v2+ distribution) | Plugin packaging for marketplace |
| **Agent Teams** | Foundation/runtime target | RTK generates spawn prompts; never edits `~/.claude/teams` |

---

*All data from README source reviews and source inspection trials. Star counts included for scale reference only.*
