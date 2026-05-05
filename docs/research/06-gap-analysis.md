# Gap Analysis

**Purpose**: Identify what existing tools already cover well, what RTK must NOT duplicate, and what genuine gaps remain. Answer the question: is RTK still needed?

---

## What Existing Tools Cover Well

### 1. Runtime skill injection — Superpowers, CCPM

**Covered**: Both tools teach Claude how to perform specific workflows via skill context injection. Superpowers covers 15+ workflows (code review, test-first, documentation, etc.). CCPM covers project management (PRD → epic → issue → worktree → PR).

**RTK should NOT**: Build another skill injection layer. The market has two high-quality implementations. RTK adding a third would be redundant.

### 2. Full agile development methodology — BMAD-METHOD

**Covered**: BMAD provides a complete, opinionated dev workflow with 12+ personas, 34+ workflow templates, and 5 optional modules. It is the most comprehensive tool reviewed.

**RTK should NOT**: Build a full dev methodology. BMAD owns that space. RTK building a methodology layer would compete directly with BMAD at a fraction of the scale.

### 3. Runtime guardrails and safety enforcement — claude-code-harness

**Covered**: The harness ships a Go-native guardrail engine with 13 declarative rules that intercept every tool call with sub-10ms response. This is a purpose-built safety system.

**RTK should NOT**: Build a guardrail engine. RTK's `validate` step (static frontmatter validation) is a different concern — checking file schema correctness, not runtime behaviour.

### 4. Spec-driven requirements workflow — cc-sdd, OpenSpec, Spec Kit

**Covered**: Three tools cover the spec-driven development space:
- **cc-sdd**: EARS-format requirements pipeline (3 agents + 5 commands) — repo-local, hook-free
- **OpenSpec**: Lightweight spec framework (`openspec/changes/` directory) — language-agnostic, npm-based
- **Spec Kit**: Python CLI with 30+ AI agent integrations, 60+ community extensions — by GitHub itself

**RTK should NOT**: Build a requirements generation pipeline. RTK's role is agent template management, not software requirements elicitation. All three spec tools coexist with RTK (different directories, different concerns).

### 5. Plugin distribution mechanism — Superpowers, BMAD, harness

**Covered**: Three projects (all official marketplace plugins) demonstrate the correct distribution path: `.claude-plugin/plugin.json` + `/plugin install`. This is well-understood.

**RTK should**: Follow the same distribution model without reinventing it.

### 6. File-level agent installation — cc-sdd, BMAD

**Partially covered**: Both install files into `.claude/agents/`. The pattern is proven.

**RTK adds**: Version tracking, `diff` between installed vs. upstream, `upgrade` with edit preservation, `uninstall` scope-limited to RTK-managed files.

---

## What Is Explicitly OUT of RTK Scope

These boundaries prevent scope creep and avoid duplicating existing tools:

| Out of scope | Reason |
|---|---|
| New harness engine | There are already 3+ harness implementations; RTK is a template manager, not a harness |
| Replacing Claude Code Agent Teams | Agent Teams is an Anthropic runtime feature; RTK generates spawn prompts FOR Agent Teams, not a replacement |
| Replacing Superpowers | Superpowers is the dominant skill-injection tool; RTK is a template manager |
| Replacing CCPM | CCPM is a GitHub-native project management workflow; RTK is git-provider-agnostic |
| Replacing cc-sdd | cc-sdd is a spec-driven workflow; RTK installs role templates |
| Replacing BMAD-METHOD | BMAD is a full methodology; RTK is a minimal template injector |
| Replacing claude-code-harness | harness is a runtime safety system; RTK is static template management |
| Replacing OpenSpec | OpenSpec is a spec planning framework; RTK manages agent roles |
| Replacing Spec Kit | Spec Kit is a spec-driven dev toolkit; RTK manages agent roles |
| Runtime guardrail enforcement | That's the harness's job |
| Workflow orchestration | That's what agents themselves do |
| EARS requirements generation | That's cc-sdd's job |
| Multi-harness support (Cursor, Codex, Gemini) | That's Superpowers' differentiation |
| Full CI/CD pipeline integration | Out of scope for v1 |

---

## What Is Genuinely Missing (RTK's Actual Gap)

After reviewing all OSS projects (CCPM, Superpowers, cc-sdd, BMAD, harness, OpenSpec, Spec Kit), three gaps remain unaddressed by any single tool or any combination:

### Gap 1: Versioned role template lifecycle

**The problem**: Every existing tool that installs agent files does so with an all-or-nothing approach. They either:
- Overwrite everything on reinstall (BMAD: `npx bmad-method install` again)
- Provide no upgrade path at all (cc-sdd: must re-curl and manually reconcile)
- Only upgrade via plugin update which replaces the whole plugin (harness/Superpowers: `/plugin update` overwrites plugin files, not project-level agent customisations)

**What's missing**: A tool that can:
1. Know which agent files it installed (a manifest)
2. Show what changed upstream since install (`diff`)
3. Upgrade the system prompt and metadata while preserving user-added frontmatter fields (`upgrade --preserve-edits`)
4. Remove only the files it managed without touching user-created agents (`uninstall`)

**Evidence**: None of the reviewed tools' READMEs mention a manifest file, diff command, or partial upgrade. The closest is harness's `harness doctor` which detects stale internal references, but this is internal consistency checking, not template versioning against an upstream registry.

### Gap 2: Repo-local role template set declaration

**The problem**: There is no way in Claude Code to declare "this repo expects these agent roles" in a machine-readable, version-controlled file. Agent Teams config (`~/.claude/teams/`) is runtime-only and user-home-scoped. Subagent files in `.claude/agents/` are a file convention, not a declaration.

**What's missing**: A `.claude/teamkit.yaml` (or similar) manifest file that declares:
```yaml
rtk-version: "1.0"
roles:
  - name: team-reviewer
    template: reviewer@v2.1
    model: sonnet
    maxTurns: 15
  - name: team-implementer
    template: implementer@v2.1
    model: opus
```

This manifest makes team composition auditable, diffable in PRs, and reproducible across clones.

### Gap 3: Spawn-prompt generation for Agent Teams

**The problem**: Agent Teams (experimental) have no project-level configuration. Every time a user wants to assemble a team, they must describe each member's role from scratch in their session prompt.

**What's missing**: A command that reads the installed role set and generates a copy-pasteable spawn prompt for common team compositions:
```
teamkit spawn-prompt --roles orchestrator,reviewer,implementer
→ outputs: "You are coordinating a team of 3 agents: @team-orchestrator [role], @team-reviewer [role], @team-implementer [role]..."
```

**Note**: RTK generates the spawn prompt text. RTK never writes to `~/.claude/teams/` — that is Claude Code runtime state managed by the runtime, not by RTK.

---

## Gap Severity Assessment

| Gap | Teams affected | Frequency | Current workaround | Effort to fix |
|---|---|---|---|---|
| No versioned role lifecycle | All teams using role files | Every upgrade cycle | Manual file inspection + copy | Low (shell script + manifest JSON) |
| No repo-local team declaration | Multi-repo teams | Every new repo | Copy-paste from another repo | Low (YAML manifest format) |
| No spawn-prompt generation | All Agent Teams users | Every new team session | Write from scratch each time | Low (template substitution) |

---

## Conclusion: RTK Is Still Needed

All seven OSS tools reviewed address orthogonal problems. None — individually or combined — provides:
- A curated library of **general-purpose** team role templates (not spec-workflow-specific)
- A **lifecycle CLI** (init, validate, diff, upgrade, uninstall) for role files
- A **repo-local manifest** tracking which templates are installed at which version
- A **spawn-prompt generator** that bridges static role files and runtime Agent Teams

RTK is not a replacement for any existing tool. It is the missing layer between "raw subagent files" and "a team that works reliably across all project clones."

---

*Gap assessment based on source-only reviews and source inspection trials documented in `02-oss-prior-art.md` and `04-sandbox-trial-report.md`.*
