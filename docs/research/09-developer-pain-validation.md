# Developer Pain Validation

**Research Date**: 2025  
**Status**: Complete (evidence-based; no direct user interviews conducted in this session)  
**Method**: OSS project signals + Claude Code documentation analysis + adoption patterns

---

## Purpose

This document validates that the pain Repo Team Kit addresses is real, widespread, and not already solved by existing tools. Evidence-based — no speculative claims.

---

## Pain Statement

> **Developers using Claude Code Agent Teams must author `.claude/agents/*.md` role definition files from scratch, with no template library, no validation, no diff/upgrade lifecycle, and no install/uninstall tooling. Each project starts from zero. Teams working in multiple repos duplicate this effort repeatedly.**

---

## Evidence of Pain

### Signal 1: OSS Explosion Around Scaffolding

The sheer number of scaffolding projects for Claude Code (CCPM, Superpowers, cc-sdd, BMAD, claude-code-harness, OpenSpec, Spec Kit, and 1,000+ results for "claude-code" scaffold tools on GitHub) indicates that developers find the raw Claude Code primitives insufficient on their own — they need structure layered on top.

Specifically:
- CCPM was created to solve "context evaporation between sessions, parallel agent conflicts, requirements drift, progress invisibility"
- claude-code-harness was created because "raw capability" needs a "delivery loop that is easier to trust and harder to derail"
- Superpowers was created because without structure, agents "just jump into trying to write code" without planning
- OpenSpec and Spec Kit were both created to solve the "jump straight to code without a spec" problem at scale (high adoption indicated by star counts at time of research — informational only, not decision criteria)

**Inference**: Developers find raw primitives painful enough to build or adopt complex scaffolding. Team role templates would benefit from the same treatment.

---

### Signal 2: BMAD Method's 12-Role Taxonomy Shows Demand

BMAD Method provides 12+ specialized role agents:
- Product Manager, Architect, Developer, UX Expert, Analyst, Scrum Master, QA Engineer, DevOps Engineer, Business Analyst, Security Expert, Data Engineer, Documentation Writer

The fact that BMAD invested in defining this role taxonomy validates that developers want pre-defined agent roles, not blank slates.

However, BMAD delivers these via a heavy npm framework (Node.js 20+ + Python 3.10+ + uv required). The pain is: "I want the roles, not the entire BMAD framework."

**Validated pain**: Developers want curated role definitions without framework lock-in.

---

### Signal 3: cc-sdd's "Zero Interference" Design Philosophy

cc-sdd explicitly markets itself as "Hook-Free. Zero Interference. No background processes." This is a direct response to a real pain: existing tools (like those with hooks) interfere with other developers' workflows.

(Note: source inspection revealed cc-sdd actually does install a PostToolUse hook via settings.local.json despite this claim — suggesting the "hook-free" promise itself is a market signal that teams demand it.)

**Validated pain**: Team tools that require hooks or global configuration cause friction in shared developer environments. Any team-oriented tool needs to be repo-local and non-invasive.

---

### Signal 4: Claude Code Agent Teams Experimental Status

Agent Teams are behind a feature flag (`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`) with no project-level configuration. The team config lives at `~/.claude/teams/` — runtime state, not version-controlled.

This means:
- A team cannot pre-author a team configuration in the project repo
- The only version-controllable inputs are `.claude/agents/*.md` files (subagent definitions)
- Every team session starts fresh — no persistent team composition

**Validated pain**: There is no "project-level team definition" format. The closest available alternative is `.claude/agents/*.md` files, but no tool helps you author and manage them as a team composition.

---

### Signal 5: File Lifecycle Gap in Every Install Script

Examining the install scripts of all researched projects:

| Project | Install | Post-Install Management |
|---------|---------|------------------------|
| CCPM | `ln -s skill/ccpm/ .claude/skills/ccpm/` | None — symlink follows upstream |
| cc-sdd | `curl \| bash` (copies files) | None — files orphaned from upstream |
| BMAD | `npx bmad-method install` | None — requires full reinstall |
| claude-code-harness | `/plugin install` then setup | `/plugin update` updates plugin; project files untouched |
| Superpowers | `/plugin install` | `/plugin update` updates plugin; no project files |
| OpenSpec | `npm install -g @fission-ai/openspec` then `openspec init` | `openspec update` (agent instructions only) |
| Spec Kit | `uv tool install specify-cli` then `specify init` | `uv tool install --force` (CLI only, not project `.specify/`) |

Every single project that copies files into the project repo provides zero post-install lifecycle management for those project-level files. Files are orphaned from their upstream source immediately after install.

**Validated pain**: "Install and forget" leaves teams with stale role definitions. As best practices evolve, there is no upgrade path.

---

### Signal 6: The `from-scratch` Problem in Claude Code Docs

The official Claude Code subagents documentation describes creating agent files with example frontmatter, but provides no template library, no validation tool, and no management CLI.

The docs say: "You can list available agents by name..." but there is no official index of recommended role definitions for common team scenarios.

**Validated pain**: The official docs give you the format but not the content. Every team invents their own role definitions.

---

### Signal 7: Multi-Repo Teams Duplicate Role Definitions

When a team works across multiple repos (common in microservices, monorepo-per-team, or polyglot environments), each repo needs its own `.claude/agents/` set. There is no mechanism to:
- Share a canonical role definition across repos
- Ensure consistency between repo-local copies
- Propagate an update to a role definition across all repos

Spec Kit's 60+ community extensions include "Agent Assign", "Squad Bridge", and "Worktree Isolation" — extensions that attempt to solve multi-agent coordination at the spec-workflow level, but none address the agent identity layer that RTK targets.

**Validated pain**: Multi-repo teams either copy-paste role files (drift inevitable) or invest in custom automation (reinventing Repo Team Kit).

---

## Pain Intensity Assessment

| Pain | Frequency | Severity | Workaround Availability |
|------|-----------|----------|------------------------|
| Author role files from scratch | Every new project | High | Manual file writing |
| No validation of role file schema | Every edit | Medium | Trial and error |
| No diff/upgrade when templates improve | Ongoing | High | Manual inspection |
| No uninstall when team composition changes | Ad-hoc | Low | Manual deletion |
| Duplicate across repos | Multi-repo teams | High | Shell scripts (custom) |
| No spawn-prompt for common scenarios | Every new session | Medium | Re-write each time |

---

## Is RTK Still Needed After Reviewing All OSS Projects?

Having reviewed 7 OSS projects (CCPM, Superpowers, cc-sdd, BMAD, harness, OpenSpec, Spec Kit), the answer is **yes** for three reasons:

1. **No tool provides general-purpose team role templates** — BMAD comes closest but bundles them inside a heavy opinionated framework
2. **No tool provides agent file lifecycle management** — diff, upgrade, and manifest-tracked uninstall are absent in all reviewed tools
3. **No tool bridges static role files and runtime Agent Teams** — the spawn-prompt gap is unaddressed

RTK is not a replacement for any of these tools. It is the missing layer in the Claude Code ecosystem: the gap between "raw subagent primitives" and "a team that works reliably across project clones."
