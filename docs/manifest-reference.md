# Manifest Reference

## Overview

The RTK manifest tracks every repo-local file that RTK installed.
It is written to `.claude/teamkit/manifest.json` when `teamkit init`
runs (Stage E). Manifest v0 defines the format only — no CLI writes
the manifest yet.

The manifest allows future `teamkit diff`, `teamkit upgrade`, and
`teamkit uninstall` commands to know exactly which files RTK owns.

## Schema File

  src/schema/manifest.schema.json

JSON Schema draft 2020-12.

## Install Path

  .claude/teamkit/manifest.json

This path is repo-local. RTK never reads or writes `~/.claude/teams`.

## What the Manifest Tracks

The manifest tracks only repo-local files that RTK installed:

- Agent templates (`.claude/agents/team-*.md`)
- Process contract documents (`.claude/teamkit/process/TEAM_PROCESS.md`)
- Skills (`.claude/skills/teamkit/SKILL.md`)
- Config and documentation files installed by RTK

## What the Manifest Does NOT Track

- Workflow runtime state
- Agent Teams runtime state (`~/.claude/teams` — never touched)
- Process evidence artifacts (`.claude/teamkit/evidence/`)
- GitHub issue state
- Worktree state
- Any file not installed by RTK

## Top-Level Fields

| Field           | Type   | Required | Description                                           |
|-----------------|--------|----------|-------------------------------------------------------|
| `schemaVersion` | string | yes      | Manifest schema version. Currently `"1.0.0"`.        |
| `rtkVersion`    | string | yes      | RTK version that produced this manifest.              |
| `template`      | object | yes      | Template package name and version that was installed. |
| `installedAt`   | string | yes      | ISO-8601 datetime of the install.                     |
| `managedFiles`  | array  | yes      | List of files RTK installed. Must not be empty.       |

### `template` Object

| Field     | Type   | Required | Description                                      |
|-----------|--------|----------|--------------------------------------------------|
| `name`    | string | yes      | Template package name, e.g. `"default"`.         |
| `version` | string | yes      | Template package version, e.g. `"1.0.0"`.        |

Both fields follow semver (`MAJOR.MINOR.PATCH`).

## `managedFiles` Entry Fields

| Field             | Type   | Required | Description                                                          |
|-------------------|--------|----------|----------------------------------------------------------------------|
| `path`            | string | yes      | Repo-relative install path, e.g. `.claude/agents/team-coordinator.md`. |
| `kind`            | string | yes      | Category of this file. See allowed values below.                     |
| `sourceTemplate`  | string | yes      | Repo-relative path of the source template that was copied.           |
| `templateVersion` | string | yes      | Version of the source template at install time.                      |
| `sha256`          | string | yes      | SHA-256 hex digest (64 lowercase hex chars) of the installed content. |
| `installedAt`     | string | yes      | ISO-8601 datetime when this file was installed.                      |

### Allowed `kind` Values

| Value              | Description                                         |
|--------------------|-----------------------------------------------------|
| `agent-template`   | Claude subagent template (`.claude/agents/*.md`)    |
| `process-contract` | Process contract document (e.g. `TEAM_PROCESS.md`) |
| `skill`            | Skill file (`.claude/skills/**`)                    |
| `config`           | Configuration file installed by RTK                 |
| `documentation`    | Documentation file installed by RTK                 |

### `sha256` Format

64-character lowercase hexadecimal SHA-256 digest.
Pattern: `^[0-9a-f]{64}$`

Example: `a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2`

## Example Manifest

```json
{
  "schemaVersion": "1.0.0",
  "rtkVersion": "0.1.0",
  "template": {
    "name": "default",
    "version": "1.0.0"
  },
  "installedAt": "2026-05-05T10:00:00Z",
  "managedFiles": [
    {
      "path": ".claude/agents/team-coordinator.md",
      "kind": "agent-template",
      "sourceTemplate": "templates/default/agents/team-coordinator.md",
      "templateVersion": "1.0.0",
      "sha256": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2",
      "installedAt": "2026-05-05T10:00:00Z"
    },
    {
      "path": ".claude/teamkit/process/TEAM_PROCESS.md",
      "kind": "process-contract",
      "sourceTemplate": "templates/default/process/TEAM_PROCESS.md",
      "templateVersion": "1.0.0",
      "sha256": "e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6",
      "installedAt": "2026-05-05T10:00:00Z"
    }
  ]
}
```

## Validation

Use the test suite to verify manifest files against this schema:

  python3 tests/test_manifest_schema.py

The validator is dependency-free (stdlib only).

## Design Decisions

- `managedFiles` must not be empty. A manifest with zero files is
  not a valid RTK installation.
- `additionalProperties: false` at both top level and per managed
  file. Unknown fields are rejected to prevent drift.
- `sha256` is required and pattern-validated to prevent silent hash
  omission.
- The manifest does not store file content — only metadata.
- Evidence artifacts live at `.claude/teamkit/evidence/` and are
  not manifest-managed.
