#!/usr/bin/env python3
"""
Repo Team Kit — Team Configuration Validator (V0)

Validates a repo-local team config file against the V0 contract defined
in src/schema/team-config.schema.json and docs explained in
README.md ("Explicit team configuration"). The config is the
user-editable, inspectable surface that exposes who is on the team,
what each member owns, which cards/evidence/gates are required, and
what hook/heartbeat expectations the team has.

This validator is dependency-free (Python stdlib only). It does not
run agents. It does not modify any file. It never reads or writes
~/.claude/teams.

Default location of the config file:
  <repo>/.claude/teamkit/team.config.json

Usage:
  python3 src/validate_team_config.py --target-dir /path/to/repo
  python3 src/validate_team_config.py --file path/to/team.config.json

Exit codes:
  0  Config is valid.
  1  One or more validation errors found.
  2  Runtime error (file not found, malformed JSON, etc.).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Constants — keep in sync with src/schema/team-config.schema.json
# ---------------------------------------------------------------------------

ALLOWED_VERSIONS = frozenset(["v0"])
ALLOWED_CARDS = frozenset(
    ["intent", "plan", "change", "decision", "risk", "test", "handoff"]
)
ALLOWED_GATE_STRICTNESS = frozenset(["fail", "warn", "skip"])
ALLOWED_PERMISSION_MODES = frozenset(
    ["default", "acceptEdits", "auto", "dontAsk", "bypassPermissions", "plan"]
)
ALLOWED_MODEL_SHORT = frozenset(["sonnet", "opus", "haiku", "inherit"])
ALLOWED_TOOL_NAMES = frozenset([
    "Agent", "Bash", "Computer", "Edit", "Glob", "Grep", "LS", "MultiEdit",
    "NotebookEdit", "NotebookRead", "Read", "Task", "TodoRead", "TodoWrite",
    "WebFetch", "WebSearch", "Write",
])
AGENT_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
TOP_REQUIRED = ("version", "team", "members", "cards", "evidence", "gates")
TOP_ALLOWED = TOP_REQUIRED + ("heartbeat", "hooks")
MEMBER_REQUIRED = ("role", "agent", "enabled", "cardOwnership")
MEMBER_ALLOWED = MEMBER_REQUIRED + (
    "responsibilities", "model", "permissionMode", "disallowedTools",
)


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

class ValidationResult:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    @property
    def ok(self) -> bool:
        return not self.errors

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_string_list(v: Any) -> bool:
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def _validate_model(label: str, value: Any, result: ValidationResult) -> None:
    if value is None:
        return
    if not isinstance(value, str) or not value:
        result.error(f"{label}.model must be a non-empty string")
        return
    if value in ALLOWED_MODEL_SHORT:
        return
    if value.startswith("claude-"):
        return
    result.error(
        f"{label}.model {value!r} is not a recognised value "
        f"(expected one of {sorted(ALLOWED_MODEL_SHORT)} or a "
        f"'claude-…' model id)"
    )


# ---------------------------------------------------------------------------
# Core validator
# ---------------------------------------------------------------------------

def validate_config(
    data: Any,
    *,
    repo_root: "Path | None" = None,
) -> ValidationResult:
    """Validate a parsed team config object.

    If *repo_root* is provided, also checks that every enabled member's
    `agent` field corresponds to a file at <repo_root>/.claude/agents/<agent>.md.
    """
    result = ValidationResult()

    if not isinstance(data, dict):
        result.error("team config must be a JSON object")
        return result

    # Top-level shape
    for k in data:
        if k not in TOP_ALLOWED:
            result.error(f"unknown top-level field: {k!r}")
    for f in TOP_REQUIRED:
        if f not in data:
            result.error(f"missing required top-level field: {f!r}")

    if result.errors:
        return result

    # version
    version = data.get("version")
    if version not in ALLOWED_VERSIONS:
        result.error(
            f"unsupported version {version!r} (expected one of "
            f"{sorted(ALLOWED_VERSIONS)})"
        )

    # team
    team = data.get("team")
    if not isinstance(team, dict):
        result.error("'team' must be an object")
    else:
        for k in team:
            if k not in {"name", "description"}:
                result.error(f"unknown team.{k} field")
        if not isinstance(team.get("name"), str) or not team.get("name"):
            result.error("team.name must be a non-empty string")
        if "description" in team and not isinstance(team["description"], str):
            result.error("team.description must be a string when present")

    # members
    members = data.get("members")
    member_roles: list[str] = []
    enabled_owners: dict[str, list[str]] = {}
    if not isinstance(members, list) or not members:
        result.error("'members' must be a non-empty array")
        members = []
    for idx, m in enumerate(members):
        label = f"members[{idx}]"
        if not isinstance(m, dict):
            result.error(f"{label} must be an object")
            continue
        for k in m:
            if k not in MEMBER_ALLOWED:
                result.error(f"{label}: unknown field {k!r}")
        for f in MEMBER_REQUIRED:
            if f not in m:
                result.error(f"{label} missing required field {f!r}")

        role = m.get("role")
        if isinstance(role, str) and role:
            if role in member_roles:
                result.error(
                    f"{label}: duplicate role {role!r} (each role must "
                    f"appear at most once)"
                )
            member_roles.append(role)
        else:
            result.error(f"{label}.role must be a non-empty string")

        agent = m.get("agent")
        if not isinstance(agent, str) or not AGENT_NAME_RE.match(agent or ""):
            result.error(
                f"{label}.agent must be a name matching {AGENT_NAME_RE.pattern}"
            )

        if not isinstance(m.get("enabled"), bool):
            result.error(f"{label}.enabled must be a boolean")

        co = m.get("cardOwnership")
        if not _is_string_list(co):
            result.error(f"{label}.cardOwnership must be an array of strings")
            co = []
        for c in co:
            if c not in ALLOWED_CARDS:
                result.error(
                    f"{label}.cardOwnership contains unknown card {c!r} "
                    f"(allowed: {sorted(ALLOWED_CARDS)})"
                )

        if "responsibilities" in m and not _is_string_list(m["responsibilities"]):
            result.error(
                f"{label}.responsibilities must be an array of strings"
            )

        _validate_model(label, m.get("model"), result)

        pm = m.get("permissionMode")
        if pm is not None and pm not in ALLOWED_PERMISSION_MODES:
            result.error(
                f"{label}.permissionMode {pm!r} is not allowed "
                f"(expected one of {sorted(ALLOWED_PERMISSION_MODES)})"
            )

        dt = m.get("disallowedTools")
        if dt is not None:
            if not isinstance(dt, list):
                result.error(
                    f"{label}.disallowedTools must be an array of tool names"
                )
            else:
                seen_dt: set = set()
                for tname in dt:
                    if not isinstance(tname, str) or not tname:
                        result.error(
                            f"{label}.disallowedTools entries must be non-empty strings"
                        )
                        continue
                    if tname in seen_dt:
                        result.error(
                            f"{label}.disallowedTools has duplicate entry {tname!r}"
                        )
                    seen_dt.add(tname)
                    if tname not in ALLOWED_TOOL_NAMES:
                        result.error(
                            f"{label}.disallowedTools contains unknown tool "
                            f"{tname!r} (allowed: {sorted(ALLOWED_TOOL_NAMES)})"
                        )

        # Track enabled members' card ownership for cross-checks
        if m.get("enabled") is True and isinstance(role, str) and role:
            enabled_owners[role] = list(co)

        # Cross-check: agent file exists when repo_root provided
        if (
            repo_root is not None
            and isinstance(agent, str)
            and AGENT_NAME_RE.match(agent or "")
        ):
            agent_path = repo_root / ".claude" / "agents" / f"{agent}.md"
            if m.get("enabled") is True and not agent_path.exists():
                result.error(
                    f"{label}: enabled member references missing agent "
                    f"template: {agent_path.relative_to(repo_root)}"
                )

    # cards
    cards = data.get("cards") or {}
    if not isinstance(cards, dict):
        result.error("'cards' must be an object")
        cards = {}
    for k in cards:
        if k not in {"required", "strict"}:
            result.error(f"unknown cards.{k} field")
    required_cards = cards.get("required")
    if not _is_string_list(required_cards):
        result.error("cards.required must be an array of strings")
        required_cards = []
    seen: set = set()
    for c in required_cards:
        if c in seen:
            result.error(f"cards.required has duplicate entry {c!r}")
        seen.add(c)
        if c not in ALLOWED_CARDS:
            result.error(
                f"cards.required contains unknown card {c!r} "
                f"(allowed: {sorted(ALLOWED_CARDS)})"
            )
    if "strict" in cards and not isinstance(cards["strict"], bool):
        result.error("cards.strict must be a boolean")

    # Cross-check: every required card must have at least one enabled owner
    owner_index: dict[str, list[str]] = {}
    for role, owned in enabled_owners.items():
        for c in owned:
            owner_index.setdefault(c, []).append(role)
    for c in required_cards:
        if c in ALLOWED_CARDS and not owner_index.get(c):
            result.error(
                f"cards.required {c!r} has no enabled member listed as owner "
                f"in members[*].cardOwnership"
            )

    # evidence
    evidence = data.get("evidence") or {}
    if not isinstance(evidence, dict):
        result.error("'evidence' must be an object")
    else:
        for k in evidence:
            if k not in {"required", "allowUnverifiedNotes"}:
                result.error(f"unknown evidence.{k} field")
        ev_required = evidence.get("required")
        if ev_required is not None and not _is_string_list(ev_required):
            result.error("evidence.required must be an array of strings")
        if (
            "allowUnverifiedNotes" in evidence
            and not isinstance(evidence["allowUnverifiedNotes"], bool)
        ):
            result.error("evidence.allowUnverifiedNotes must be a boolean")

    # gates
    gates = data.get("gates")
    if not isinstance(gates, dict):
        result.error("'gates' must be an object")
    else:
        for gid, val in gates.items():
            if not isinstance(gid, str) or not gid:
                result.error(f"gate id {gid!r} must be a non-empty string")
            if val not in ALLOWED_GATE_STRICTNESS:
                result.error(
                    f"gates.{gid} {val!r} is not a recognised strictness "
                    f"value (allowed: {sorted(ALLOWED_GATE_STRICTNESS)})"
                )

    # heartbeat (optional)
    hb = data.get("heartbeat")
    if hb is not None:
        if not isinstance(hb, dict):
            result.error("'heartbeat' must be an object when present")
        else:
            for k in hb:
                if k not in {"enabled", "coordinatorRole", "stages"}:
                    result.error(f"unknown heartbeat.{k} field")
            if "enabled" in hb and not isinstance(hb["enabled"], bool):
                result.error("heartbeat.enabled must be a boolean")
            cr = hb.get("coordinatorRole")
            if cr is not None:
                if not isinstance(cr, str) or not cr:
                    result.error("heartbeat.coordinatorRole must be a non-empty string")
                elif cr not in member_roles:
                    result.error(
                        f"heartbeat.coordinatorRole {cr!r} does not match "
                        f"any member role"
                    )
            if "stages" in hb and not _is_string_list(hb["stages"]):
                result.error("heartbeat.stages must be an array of strings")

    # hooks (optional)
    hooks = data.get("hooks")
    if hooks is not None:
        if not isinstance(hooks, dict):
            result.error("'hooks' must be an object when present")
        else:
            for k in hooks:
                if k not in {"enabled", "provider", "registry"}:
                    result.error(f"unknown hooks.{k} field")
            if "enabled" in hooks and not isinstance(hooks["enabled"], bool):
                result.error("hooks.enabled must be a boolean")
            if "provider" in hooks and not isinstance(hooks["provider"], str):
                result.error("hooks.provider must be a string")
            if "registry" in hooks:
                reg = hooks["registry"]
                if not isinstance(reg, str) or not reg:
                    result.error("hooks.registry must be a non-empty string")
                elif Path(reg).is_absolute() or ".." in Path(reg).parts:
                    result.error(
                        f"hooks.registry {reg!r} must be a relative path "
                        f"inside the repo"
                    )

    return result


# ---------------------------------------------------------------------------
# File loader
# ---------------------------------------------------------------------------

def validate_file(
    path: Path, *, repo_root: "Path | None" = None
) -> ValidationResult:
    result = ValidationResult()
    if not path.exists():
        result.error(f"team config not found: {path}")
        return result
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        result.error(f"cannot read {path}: {exc}")
        return result
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        result.error(
            f"invalid JSON in {path}: {exc.msg} at line {exc.lineno}"
        )
        return result
    return validate_config(data, repo_root=repo_root)


def validate_target_dir(target: Path) -> "tuple[Path, ValidationResult]":
    """Validate the team config under <target>/.claude/teamkit/team.config.json."""
    cfg = target / ".claude" / "teamkit" / "team.config.json"
    return cfg, validate_file(cfg, repo_root=target)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_result(path: Path, result: ValidationResult) -> None:
    label = "OK " if result.ok else "ERR"
    print(f"{label}    {path}")
    for w in result.warnings:
        print(f"  WARN  {w}")
    for e in result.errors:
        print(f"  ERROR {e}")


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate the RTK team configuration file."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--target-dir",
        help="Repo dir containing .claude/teamkit/team.config.json",
    )
    group.add_argument(
        "--file",
        help="Path to a specific team.config.json file (no agent-template "
             "cross-checks are performed in this mode).",
    )
    args = parser.parse_args(argv)

    if args.target_dir:
        target = Path(args.target_dir)
        if not target.is_dir():
            print(f"ERROR: not a directory: {target}", file=sys.stderr)
            return 2
        cfg_path, result = validate_target_dir(target)
    else:
        cfg_path = Path(args.file)
        if not cfg_path.exists():
            print(f"ERROR: file not found: {cfg_path}", file=sys.stderr)
            return 2
        result = validate_file(cfg_path)

    _print_result(cfg_path, result)

    if result.ok:
        print(f"\nTeam config valid: {cfg_path}")
        return 0
    print(
        f"\nTeam config invalid: {len(result.errors)} error(s) found.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
