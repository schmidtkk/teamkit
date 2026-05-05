#!/usr/bin/env python3
"""
Repo Team Kit CLI — src/teamkit.py

Commands:
  init default [--target-dir DIR]
      Install the default 4-role team template into this repo.
      Copies agent templates to .claude/agents/,
      process files to .claude/teamkit/process/,
      writes .claude/teamkit/manifest.json.

  validate [--target-dir DIR]
      Validate installed agent templates in .claude/agents/.
      Uses the same schema and logic as src/validate.py.

  spawn-prompt [--target-dir DIR]
      Print a copy-pasteable Agent Teams launch prompt.
      Reads the installed manifest and agent files.

No external dependencies — stdlib only.
Never reads or writes ~/.claude/teams.

Exit codes:
  0  Success
  1  Validation errors or missing installation
  2  Runtime error (file not found, parse error, etc.)
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

# Directory that contains this file (src/)
_SRC_DIR = Path(__file__).parent

# Repo root (parent of src/)
_REPO_ROOT = _SRC_DIR.parent

# Default template package
_DEFAULT_TEMPLATE_DIR = _REPO_ROOT / "templates" / "default"
_DEFAULT_TEMPLATE_AGENTS = _DEFAULT_TEMPLATE_DIR / "agents"
_DEFAULT_TEMPLATE_PROCESS = _DEFAULT_TEMPLATE_DIR / "process"

# Schema paths
_AGENT_SCHEMA = _SRC_DIR / "schema" / "agent-frontmatter.json"

# RTK version
RTK_VERSION = "0.1.0"
TEMPLATE_NAME = "default"
TEMPLATE_VERSION = "1.0.0"
SCHEMA_VERSION = "1.0.0"


# ---------------------------------------------------------------------------
# Utility: SHA-256
# ---------------------------------------------------------------------------

def _sha256(path: Path) -> str:
    """Return the lowercase hex SHA-256 digest of a file."""
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# Reuse validate.py logic (import the module at runtime to avoid duplication)
# ---------------------------------------------------------------------------

def _load_validate_module():
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("validate", str(_SRC_DIR / "validate.py"))
    spec = importlib.util.spec_from_loader("validate", loader)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Command: init default
# ---------------------------------------------------------------------------

def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.target_dir).resolve()
    template_name = args.template  # currently only "default" is supported

    if template_name != "default":
        print(f"ERROR  Unknown template '{template_name}'. Only 'default' is supported.", file=sys.stderr)
        return 2

    if not _DEFAULT_TEMPLATE_AGENTS.is_dir():
        print(f"ERROR  Template agents dir not found: {_DEFAULT_TEMPLATE_AGENTS}", file=sys.stderr)
        return 2
    if not _DEFAULT_TEMPLATE_PROCESS.is_dir():
        print(f"ERROR  Template process dir not found: {_DEFAULT_TEMPLATE_PROCESS}", file=sys.stderr)
        return 2

    agents_dest = target / ".claude" / "agents"
    process_dest = target / ".claude" / "teamkit" / "process"
    manifest_path = target / ".claude" / "teamkit" / "manifest.json"

    # Check for existing manifest — do not overwrite without --force
    if manifest_path.exists() and not args.force:
        print(
            f"ERROR  RTK is already initialized at {target}.\n"
            f"       Use --force to overwrite.",
            file=sys.stderr,
        )
        return 1

    agents_dest.mkdir(parents=True, exist_ok=True)
    process_dest.mkdir(parents=True, exist_ok=True)

    managed_files: list[dict] = []
    installed_at = _now_iso()

    # Copy agent templates
    agent_sources = sorted(_DEFAULT_TEMPLATE_AGENTS.glob("team-*.md"))
    if not agent_sources:
        print(f"ERROR  No team-*.md files found in {_DEFAULT_TEMPLATE_AGENTS}", file=sys.stderr)
        return 2

    for src in agent_sources:
        dest = agents_dest / src.name
        shutil.copy2(src, dest)
        managed_files.append({
            "path": str(dest.relative_to(target)),
            "kind": "agent-template",
            "sourceTemplate": str(src.relative_to(_REPO_ROOT)),
            "templateVersion": TEMPLATE_VERSION,
            "sha256": _sha256(dest),
            "installedAt": installed_at,
        })
        print(f"  installed  {dest.relative_to(target)}")

    # Copy process files
    for src in sorted(_DEFAULT_TEMPLATE_PROCESS.glob("*.md")):
        dest = process_dest / src.name
        shutil.copy2(src, dest)
        managed_files.append({
            "path": str(dest.relative_to(target)),
            "kind": "process-contract",
            "sourceTemplate": str(src.relative_to(_REPO_ROOT)),
            "templateVersion": TEMPLATE_VERSION,
            "sha256": _sha256(dest),
            "installedAt": installed_at,
        })
        print(f"  installed  {dest.relative_to(target)}")

    # Write manifest
    manifest = {
        "schemaVersion": SCHEMA_VERSION,
        "rtkVersion": RTK_VERSION,
        "template": {
            "name": TEMPLATE_NAME,
            "version": TEMPLATE_VERSION,
        },
        "installedAt": installed_at,
        "managedFiles": managed_files,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"  manifest   {manifest_path.relative_to(target)}")
    print(f"\nDone. {len(managed_files)} file(s) installed.")
    print(f"\nNext steps:")
    print(f"  python3 src/teamkit.py validate")
    print(f"  python3 src/teamkit.py spawn-prompt")
    return 0


# ---------------------------------------------------------------------------
# Command: validate
# ---------------------------------------------------------------------------

def cmd_validate(args: argparse.Namespace) -> int:
    target = Path(args.target_dir).resolve()
    agents_dir = target / ".claude" / "agents"

    if not agents_dir.is_dir():
        print(
            f"ERROR  No .claude/agents/ directory found at {target}.\n"
            f"       Run 'teamkit init default' first.",
            file=sys.stderr,
        )
        return 1

    if not _AGENT_SCHEMA.exists():
        print(f"ERROR  Schema file not found: {_AGENT_SCHEMA}", file=sys.stderr)
        return 2

    try:
        schema = json.loads(_AGENT_SCHEMA.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR  Schema file is not valid JSON: {exc}", file=sys.stderr)
        return 2

    validate_mod = _load_validate_module()

    files = sorted(agents_dir.glob("team-*.md"))
    if not files:
        print(f"INFO   No team-*.md files found in {agents_dir}")
        return 0

    any_error = False
    for f in files:
        r = validate_mod.validate_file(f, schema)
        if r.ok and not r.warnings:
            print(f"  OK     {f.relative_to(target)}")
        elif r.ok and r.warnings:
            print(f"  WARN   {f.relative_to(target)}")
            for w in r.warnings:
                print(f"           {w}")
        else:
            any_error = True
            print(f"  ERROR  {f.relative_to(target)}")
            for e in r.errors:
                print(f"           {e}")
            for w in r.warnings:
                print(f"           WARN: {w}")

    if not any_error:
        print(f"\n{len(files)} file(s) valid.")
    else:
        print(f"\nValidation failed. Fix errors and re-run.", file=sys.stderr)

    return 1 if any_error else 0


# ---------------------------------------------------------------------------
# Command: spawn-prompt
# ---------------------------------------------------------------------------

def cmd_spawn_prompt(args: argparse.Namespace) -> int:
    target = Path(args.target_dir).resolve()
    manifest_path = target / ".claude" / "teamkit" / "manifest.json"

    if not manifest_path.exists():
        print(
            f"ERROR  No manifest found at {manifest_path}.\n"
            f"       Run 'teamkit init default' first.",
            file=sys.stderr,
        )
        return 1

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR  Manifest is not valid JSON: {exc}", file=sys.stderr)
        return 2

    template_name = manifest.get("template", {}).get("name", "default")
    template_version = manifest.get("template", {}).get("version", "unknown")

    # Collect agent files from manifest
    agent_files = [
        f for f in manifest.get("managedFiles", [])
        if f.get("kind") == "agent-template"
    ]

    # Collect process contract paths
    process_files = [
        f for f in manifest.get("managedFiles", [])
        if f.get("kind") == "process-contract"
    ]

    # Read agent names and descriptions from installed files
    agents_info: list[dict] = []
    for entry in sorted(agent_files, key=lambda f: f.get("path", "")):
        agent_path = target / entry["path"]
        name = Path(entry["path"]).stem
        description = _extract_agent_description(agent_path, name)
        agents_info.append({"name": name, "path": entry["path"], "description": description})

    process_contract_path = (
        process_files[0]["path"] if process_files else ".claude/teamkit/process/TEAM_PROCESS.md"
    )

    _print_spawn_prompt(template_name, template_version, agents_info, process_contract_path)
    return 0


def _extract_agent_description(agent_path: Path, fallback_name: str) -> str:
    """Extract the description field from agent frontmatter, or use a fallback."""
    if not agent_path.exists():
        return fallback_name
    content = agent_path.read_text(encoding="utf-8")
    # Find the description field in frontmatter
    m = re.search(r'^description:\s*(.+)$', content, re.MULTILINE)
    if m:
        return m.group(1).strip().strip("'\"")
    return fallback_name


def _print_spawn_prompt(
    template_name: str,
    template_version: str,
    agents: list[dict],
    process_contract_path: str,
) -> None:
    separator = "─" * 72

    print(f"\n{separator}")
    print(f"  RTK Agent Teams Spawn Prompt — template: {template_name} v{template_version}")
    print(f"{separator}")
    print()
    print("Copy and paste the following block into Claude Code to start your Agent Team:")
    print()
    print(f"{'─' * 72}")

    agent_lines = []
    for a in agents:
        agent_lines.append(f"  - {a['name']}: {a['description']}")

    agents_block = "\n".join(agent_lines)
    process_note = f"  {process_contract_path}"

    prompt_text = f"""\
You are starting a Claude Agent Team for this repository.

Your team is defined in .claude/agents/ and consists of:
{agents_block}

Team process contract:
{process_note}

Before starting any work:
1. Read the process contract at {process_contract_path}
2. Read CLAUDE.md if present
3. Read docs/memory/status.md if present

To begin a work session, state the task and route it to the
appropriate agent using the Agent Teams sub-agent feature.

Constraints:
- team-reviewer must not modify implementation files
- team-implementer must not approve their own work
- All agents must produce evidence artifacts per the process contract
- Never read or write ~/.claude/teams"""

    print(prompt_text)
    print(f"{'─' * 72}")
    print()


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="teamkit",
        description=(
            "Repo Team Kit — repo-local agent team template lifecycle manager. "
            "Never reads or writes ~/.claude/teams."
        ),
    )
    parser.add_argument(
        "--target-dir", "-t",
        metavar="DIR",
        default=".",
        help="Target repo directory (default: current directory).",
    )
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    # init
    p_init = sub.add_parser("init", help="Install a team template package.")
    p_init.add_argument(
        "template",
        nargs="?",
        default="default",
        help="Template package to install (currently only 'default'). Default: default.",
    )
    p_init.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing installation.",
    )

    # validate
    sub.add_parser("validate", help="Validate installed agent templates.")

    # spawn-prompt
    sub.add_parser(
        "spawn-prompt",
        help="Print a copy-pasteable Agent Teams launch prompt.",
    )

    return parser


def main(argv: "list[str] | None" = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    if args.command == "init":
        return cmd_init(args)
    if args.command == "validate":
        return cmd_validate(args)
    if args.command == "spawn-prompt":
        return cmd_spawn_prompt(args)

    print(f"ERROR  Unknown command: {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
