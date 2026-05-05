# Implementation Plan — Repo Team Kit

**Status**: Stage 0 (Research) COMPLETE → Ready for Stage 1  
**Research docs**: `docs/research/`  
**Sandbox prototype**: `research-sandbox/`  
**Decision**: BUILD — see `docs/research/09-final-report.md`

---

## Stage 1: Schema + Role Templates
**Goal**: 8 production-quality role template files + schema spec  
**Status**: In Progress (sandbox prototypes exist in `research-sandbox/.claude/agents/`)

### Success Criteria
- [ ] JSON Schema file at `schema/agent-role.schema.json` 
- [ ] 8 role files at `roles/team-*.md` passing schema validation
- [ ] Python validator updated to use JSON Schema (not hand-rolled parser)
- [ ] All 8 roles have comprehensive `initialPrompt` sections

### Roles
| Role | Priority | Notes |
|------|----------|-------|
| team-orchestrator | P0 | Routes work to specialists; tools: Agent, Task, Read, Write, Bash |
| team-implementer | P0 | Writes code; tools: Read, Write, Edit, Bash |
| team-reviewer | P0 | Reviews only; disallowed: Write, Edit, Agent |
| team-spec-writer | P1 | Spec/ticket author; disallowed: Write, Edit, Bash |
| team-security-auditor | P1 | OWASP reviews; disallowed: Write, Edit |
| team-qa-engineer | P1 | Test coverage; tools: Read, Write, Edit, Bash |
| team-architect | P2 | System design; disallowed: Write, Edit, Bash |
| team-debug-specialist | P2 | Diagnosis only; disallowed: Write, Edit |

### Tests
- Validator parses all 8 role files with 0 errors
- Schema rejects invalid tool names, missing required fields, mismatched name/filename

### Reference
- `docs/research/10-implementation-issues.md` Issues #1-6
- Sandbox prototypes: `research-sandbox/.claude/agents/`

---

## Stage 2: teamkit CLI + Management Skill
**Goal**: `teamkit init`, `list`, `status`, `validate` commands + SKILL.md  
**Status**: Not Started (sandbox CLI at `research-sandbox/.claude/teamkit/bin/teamkit` is prototype quality)

### Success Criteria
- [ ] `teamkit init <path>` installs roles and writes manifest
- [ ] `teamkit list` shows installed roles with version + description
- [ ] `teamkit validate` validates all `team-*.md` files
- [ ] `teamkit status` shows tracked vs untracked vs orphaned roles
- [ ] `teamkit manifest` shows manifest JSON
- [ ] Management skill SKILL.md documents all commands
- [ ] Unit tests for each CLI command

### Key Design Decisions
- Manifest at `.claude/teamkit/manifest.json` (JSON, not YAML)
- Registry cache at `.claude/teamkit/registry/`
- Installer writes manifest entries with: installedAt, registryVersion, registryHash, localModified
- `localModified: false` set on install; future: hash comparison to detect drift

### Tests
- `tests/test_teamkit_cli.sh` (21 tests — extend from sandbox prototype)
- Each command tested: exits 0 on success, exits 1 on validation fail, exits 2 on fatal error

### Reference
- `docs/research/10-implementation-issues.md` Issues #7-9
- Sandbox CLI: `research-sandbox/.claude/teamkit/bin/teamkit`

---

## Stage 3: Validation Hook + Python Validator
**Goal**: SessionStart hook + production Python validator  
**Status**: Not Started (sandbox prototype at `research-sandbox/.claude/teamkit/bin/validate-roles`)

### Success Criteria
- [ ] `validate-roles --hook-mode` outputs valid JSON with `additionalContext`
- [ ] `validate-roles --hook-mode` adds `blockReason` on validation failure
- [ ] `validate-roles --file <path>` validates a single file
- [ ] `validate-roles` validates all `team-*.md` in agents dir
- [ ] JSON Schema used for validation (not hand-rolled YAML parser)
- [ ] 30+ unit tests passing

### Hook config (`.claude/settings.json`)
```json
{
  "hooks": {
    "SessionStart": [{
      "type": "command",
      "command": "python3 .claude/teamkit/bin/validate-roles --hook-mode",
      "async": true
    }]
  }
}
```

### Tests
- 23 tests from sandbox prototype (extend with JSON Schema tests)
- Test: hook-mode JSON is valid JSON
- Test: blockReason present on validation failure
- Test: exit 0 on success, exit 1 on validation fail, exit 2 on fatal error

### Reference
- `docs/research/10-implementation-issues.md` Issue #10
- Sandbox validator: `research-sandbox/.claude/teamkit/bin/validate-roles`

---

## Stage 4: Diff + Upgrade
**Goal**: `teamkit diff` and `teamkit upgrade` commands  
**Status**: Not Started (basic prototype in sandbox)

### Success Criteria
- [ ] `teamkit diff <role>` shows unified diff between local and registry version
- [ ] `teamkit diff` (no args) shows diff summary for all roles
- [ ] `teamkit upgrade <role>` upgrades one role from registry (with confirmation)
- [ ] `teamkit upgrade` upgrades all roles (with confirmation for locally-modified)
- [ ] Upgrade does NOT overwrite locally-modified roles without `--force`
- [ ] After upgrade: manifest updated with new registryVersion and hash

### Local modification detection
- Compare `sha256(installed_file)` vs `registryHash` in manifest
- If hashes differ: mark `localModified: true` in manifest
- `teamkit upgrade` skips `localModified: true` roles unless `--force`

### Tests
- Diff: identical files → empty diff, exit 0
- Diff: different files → unified diff shown, exit 0
- Upgrade: upgrades cleanly when not locally modified
- Upgrade: skips locally-modified without --force (exit 0, warn)
- Upgrade: updates manifest correctly after upgrade

### Reference
- `docs/research/10-implementation-issues.md` Issues #11-12

---

## Stage 5: Uninstall + Plugin + install.sh + E2E Tests
**Goal**: Uninstall command + plugin distribution + end-to-end test  
**Status**: Not Started (plugin prototype at `research-sandbox/teamkit-plugin/`)

### Success Criteria
- [ ] `teamkit uninstall <role>` removes role file + manifest entry (with y/N confirmation)
- [ ] `teamkit uninstall --all` removes all tracked roles (with y/N confirmation)
- [ ] Plugin structure compliant with `.claude-plugin/plugin.json` format
- [ ] `install.sh` works end-to-end in fresh project directory
- [ ] E2E test: install → list → validate → diff → upgrade → uninstall

### Plugin structure
```
teamkit-plugin/
├── .claude-plugin/plugin.json     # name, version, agents[], skills[], hooks
├── agents/team-*.md               # 8 role files
├── skills/teamkit/SKILL.md        # Management skill
├── hooks/hooks.json               # SessionStart hook config
└── bin/
    ├── install.sh                 # Installer
    ├── teamkit                    # CLI
    └── validate-roles             # Validator
```

### Tests
- E2E test: `bash install.sh` in temp dir → all 8 files installed → validate passes → manifest written
- Uninstall: removes file + manifest entry, confirmation required
- Plugin JSON: passes structure check (all referenced files exist)

### Reference
- `docs/research/10-implementation-issues.md` Issues #13-16
- Sandbox plugin: `research-sandbox/teamkit-plugin/`

---

## Boundaries (What We Are NOT Building)

Per research findings in `docs/research/03-gap-analysis.md`:

- **NOT** a new LLM harness or agent orchestration engine
- **NOT** replacing Claude Code Agent Teams
- **NOT** replacing CCPM, Superpowers, cc-sdd, Spec Kit
- **NOT** targeting `~/.claude/teams/` (runtime-only, not pre-authorable)
- **NOT** building a GitHub integration (no PR automation, no issues)
- **NOT** building a web UI or marketplace

---

## Definition of Done

Each stage is done when:
- [ ] All acceptance criteria met
- [ ] Tests written and passing  
- [ ] Code follows project conventions (Python validator, Bash CLI)
- [ ] No linter/formatter warnings
- [ ] Stage status updated to "Complete" in this file

---

## Quick Start for New Contributors

```bash
# 1. Review research
ls docs/research/

# 2. Run sandbox prototype tests
cd research-sandbox
python3 tests/test_validator.py        # 23 tests
bash tests/test_teamkit_cli.sh         # 21 tests
cd app && npx vitest run               # 18 tests (1 intentional fail)

# 3. Start with Stage 1 issues
# See: docs/research/10-implementation-issues.md Issues #1-6
```
