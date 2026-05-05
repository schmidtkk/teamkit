# Final Report: RTK Wheel Selection Study

**Research Date**: 2025  
**Status**: Complete  
**Prerequisite docs**: 01 through 09

---

## Executive Summary

This research evaluated 7 OSS tools and 5 Claude Code primitives to determine the RTK "wheel selection" — which existing components to build on vs. which gaps to fill with new code. The conclusion: RTK has a clear, non-overlapping niche that existing tools do not fill. Implementation may proceed.

---

## Research Scope Boundary (Verbatim)

> "We are NOT doing a new harness engine. We are NOT replacing Claude Code Agent Teams. We are NOT replacing CCPM, Superpowers, cc-sdd, Spec Kit, OpenSpec, git worktree manager."

All decisions in this report are bounded by this constraint.

---

## Corrected Facts From Prior Research Drafts

The following facts were incorrect in earlier draft documents and are corrected here as the canonical record:

### Correction 1: OpenSpec has a canonical GitHub repo

**Prior claim**: "OpenSpec appears to be a spec-driven development convention or standard... No RTK overlap assessment possible."

**Correction**: `Fission-AI/OpenSpec` IS the canonical repo. Evidence:
- GitHub: `https://github.com/Fission-AI/OpenSpec`
- Website: `https://openspec.dev`
- npm package: `@fission-ai/openspec@latest`
- Language: TypeScript 98.9%
- Install: `npm install -g @fission-ai/openspec@latest && openspec init`
- Generates: `openspec/changes/<feature>/` directory (does NOT write to `.claude/agents/`)

### Correction 2: Spec Kit has a canonical GitHub repo

**Prior claim**: "Spec Kit is either an informal term or a very low-visibility project."

**Correction**: `github/spec-kit` IS the canonical repo, maintained by GitHub itself. Evidence:
- GitHub: `https://github.com/github/spec-kit`
- Language: Python 92.2%
- Install: `uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@v0.8.5`
- Generates: `.specify/` directory
- Extension installs CAN write to `.claude/commands/` (not `.claude/agents/`)

### Correction 3: Agent Teams classification is "Foundation/runtime target" not "Avoid"

**Prior claim**: "Agent Teams: Avoid — RTK should not depend on Agent Teams."

**Correction** (per user instruction): Agent Teams is a **Foundation/runtime target** for RTK. RTK pre-authors the `.claude/agents/` role files that become Agent Teams building blocks. RTK generates spawn prompts for Agent Teams. RTK never edits `~/.claude/teams/` runtime config — that boundary is respected.

---

## Final Decision Table

| Tool | Trial type | Generated files observed | Solves execution | Solves team template injection | Solves diff/upgrade/uninstall | Classification |
|---|---|---|---|---|---|---|
| **CCPM** | source inspection (executed) | `.claude/skills/ccpm/` (symlink), `.claude/prds/`, `.claude/epics/` at runtime | ⚠️ GitHub-only | ❌ No | ⚠️ symlink pull | Reference |
| **Superpowers** | source inspection (executed) | None in project repo | ✅ (skill injection) | ❌ No | ✅ plugin mgmt | Reference (distribution model) |
| **cc-sdd** | source inspection (executed) | `.claude/agents/` (3 files), `.claude/commands/cc-sdd/` (5 files), `.claude/settings.local.json` | ✅ (spec workflow) | ⚠️ spec roles only | ❌ No | Reference (file layout) |
| **BMAD-METHOD** | source-only | `.claude-plugin/`, `agents/` (12+), `commands/` | ✅ (full workflow) | ✅ 12+ personas | ⚠️ reinstall=overwrite | Reference (product-market fit) |
| **claude-code-harness** | source-only | `.claude-plugin/`, `skills/`, optional `agents/` | ✅ (runtime safety) | ⚠️ partial | ✅ plugin mgmt | Reference (doctor UX, schema) |
| **OpenSpec** | source-only | `openspec/changes/<feature>/` | ⚠️ spec workflow | ❌ No | ⚠️ openspec update | Reference |
| **Spec Kit** | source-only | `.specify/`, `.claude/commands/` via ext install | ✅ (spec workflow) | ❌ No | ✅ uv tool mgmt | Reference |

---

## Claude Code Primitives Decision Table

| Primitive | File location | RTK classification | RTK action |
|---|---|---|---|
| **Subagents** | `.claude/agents/*.md` | Foundation | RTK's core output — manages these files |
| **Skills** | `.claude/skills/<name>/SKILL.md` | Adapter | One `/teamkit` skill as CLI wrapper |
| **Hooks** | `.claude/settings.json` | Adapter (optional) | Optional validation hook; never silent injection |
| **Plugins** | `.claude-plugin/plugin.json` | Adapter (v2+) | Plugin packaging for marketplace distribution |
| **Agent Teams** | `~/.claude/teams/` (runtime) | Foundation/runtime target | Pre-authors role files; generates spawn prompts; never writes `~/.claude/teams/` |

---

## RTK's Niche (What No Existing Tool Covers)

After reviewing all 7 OSS projects, three genuine gaps remain:

| Gap | Existing coverage | RTK fills |
|---|---|---|
| Curated general-purpose role template library | BMAD has 12+ but inside a heavy framework; cc-sdd has 3 spec-specific roles | Yes — 8 general-purpose team roles (orchestrator, implementer, reviewer, spec-writer, security-auditor, qa-engineer, architect, debug-specialist) |
| Lifecycle CLI for role files (diff, upgrade, uninstall) | No tool provides this | Yes — `teamkit` CLI with manifest-tracked operations |
| Repo-local team manifest + spawn-prompt for Agent Teams | No tool bridges static files and runtime teams | Yes — `.claude/teamkit/manifest.json` + `teamkit spawn-prompt` |

---

## Corrected Conclusions (Replacing All Prior Drafts)

| Question | Answer |
|---|---|
| Does OpenSpec have a canonical repo? | **Yes** — `Fission-AI/OpenSpec`, npm `@fission-ai/openspec@latest` |
| Does Spec Kit have a canonical repo? | **Yes** — `github/spec-kit`, Python `specify` CLI |
| Does OpenSpec conflict with RTK? | **No** — OpenSpec writes to `openspec/`; RTK writes to `.claude/agents/`; orthogonal |
| Does Spec Kit conflict with RTK? | **No** — Spec Kit manages specs in `.specify/`; RTK manages agent roles in `.claude/agents/`; orthogonal |
| Should RTK avoid Agent Teams? | **No** — Agent Teams is RTK's runtime target; RTK pre-authors building blocks |
| Does RTK need a harness engine? | **No** — harness is a different solved problem |
| Is RTK still needed after reviewing all OSS tools? | **Yes** — no single tool or combination fills all three RTK gaps |
| What trial type was performed? | Source inspection trials (cc-sdd, Superpowers, CCPM executed; others source-only) |

---

## Implementation Decision

**May implementation proceed?** **Yes.**

All research acceptance criteria met:
- [x] All docs canonicalized to 11-doc numbered scheme (01–11)
- [x] Factual errors corrected (OpenSpec canonical repo confirmed, Spec Kit canonical repo confirmed)
- [x] Agent Teams reclassified as Foundation/runtime target (not Avoid)
- [x] Minimal sandbox trials executed (cc-sdd, Superpowers, CCPM source inspection)
- [x] Final decision table present with required columns
- [x] No overlap with CCPM, Superpowers, cc-sdd, Spec Kit, OpenSpec, git worktree manager

**RTK scope confirmed**:
- **IN scope**: 8 role templates, `teamkit` CLI (init/edit/validate/diff/upgrade/uninstall/spawn-prompt), manifest file, optional skill wrapper, optional hook snippet
- **OUT of scope**: harness engine, Agent Teams runtime, CCPM replacement, Superpowers replacement, cc-sdd replacement, OpenSpec replacement, Spec Kit replacement

---

## Recommended Next Step

Create `IMPLEMENTATION_PLAN.md` with 5 stages:
1. Role template library (8 `.claude/agents/team-*.md` files)
2. Manifest file format + schema validation
3. `teamkit` CLI (init, list, validate, diff)
4. `teamkit` CLI (upgrade, uninstall, spawn-prompt)
5. Optional: skill wrapper + plugin packaging

Each stage should be self-contained, testable, and committable.

---

*Research complete. All source reviews documented in `02-oss-prior-art.md`. All trial results in `04-sandbox-trial-report.md`. Shadow run results in `05-shadow-run-report.md`.*
