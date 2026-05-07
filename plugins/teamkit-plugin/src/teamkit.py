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


def _safe_target_path(target: Path, rel: str) -> "Path | None":
    """Validate that *rel* is a safe relative path inside *target*.

    Returns the resolved absolute path if safe, or None if:
      - rel is not a string or is empty
      - rel is absolute
      - rel contains '..' components
      - rel resolves outside target (path traversal)
    """
    if not isinstance(rel, str) or not rel:
        return None
    p = Path(rel)
    if p.is_absolute():
        return None
    if ".." in p.parts:
        return None
    try:
        resolved = (target / p).resolve()
        resolved.relative_to(target.resolve())
        return resolved
    except (ValueError, OSError):
        return None


# ---------------------------------------------------------------------------
# Reuse validate.py logic (import the module at runtime to avoid duplication)
# ---------------------------------------------------------------------------

def _load_sibling_module(module_name: str, filename: str):
    """Import a sibling Python file from src/ without going through sys.path.

    Keeps the wrapper commands thin: validate-run and score-run reuse the
    existing scripts' logic instead of duplicating it.
    """
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader(
        module_name, str(_SRC_DIR / filename)
    )
    spec = importlib.util.spec_from_loader(module_name, loader)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_validate_module():
    return _load_sibling_module("validate", "validate.py")


# ---------------------------------------------------------------------------
# Command: init default
# ---------------------------------------------------------------------------

def _init_plan(target: Path) -> "list[tuple[Path, Path, str, str]]":
    """
    Build the list of (src, dest, kind, rel_dest) tuples that `init` would install.
    Does not touch the filesystem.
    """
    agents_dest = target / ".claude" / "agents"
    process_dest = target / ".claude" / "teamkit" / "process"
    plan: list[tuple[Path, Path, str, str]] = []

    for src in sorted(_DEFAULT_TEMPLATE_AGENTS.glob("team-*.md")):
        dest = agents_dest / src.name
        plan.append((src, dest, "agent-template", str(dest.relative_to(target))))

    for src in sorted(_DEFAULT_TEMPLATE_PROCESS.glob("*.md")):
        dest = process_dest / src.name
        plan.append((src, dest, "process-contract", str(dest.relative_to(target))))

    config_src = _DEFAULT_TEMPLATE_DIR / "team.config.json"
    if config_src.exists():
        config_dest = target / ".claude" / "teamkit" / "team.config.json"
        plan.append(
            (config_src, config_dest, "config",
             str(config_dest.relative_to(target)))
        )

    return plan


def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.target_dir).resolve()
    template_name = args.template  # currently only "default" is supported
    dry_run: bool = getattr(args, "dry_run", False)

    if template_name != "default":
        print(f"ERROR  Unknown template '{template_name}'. Only 'default' is supported.", file=sys.stderr)
        return 2

    if not _DEFAULT_TEMPLATE_AGENTS.is_dir():
        print(f"ERROR  Template agents dir not found: {_DEFAULT_TEMPLATE_AGENTS}", file=sys.stderr)
        return 2
    if not _DEFAULT_TEMPLATE_PROCESS.is_dir():
        print(f"ERROR  Template process dir not found: {_DEFAULT_TEMPLATE_PROCESS}", file=sys.stderr)
        return 2

    manifest_path = target / ".claude" / "teamkit" / "manifest.json"

    # Build installation plan
    plan = _init_plan(target)
    if not plan:
        print(f"ERROR  No files found in template '{template_name}'.", file=sys.stderr)
        return 2

    # -----------------------------------------------------------------
    # Conflict detection: check every target file AND the manifest
    # -----------------------------------------------------------------
    conflicts: list[str] = []
    for _src, dest, _kind, rel in plan:
        if dest.exists():
            conflicts.append(str(rel))
    if manifest_path.exists():
        conflicts.append(str(manifest_path.relative_to(target)))

    if conflicts and not args.force:
        if dry_run:
            # In dry-run mode show conflicts but still exit 1
            print("[dry-run] The following target files already exist (init would be blocked):")
            for c in conflicts:
                print(f"  CONFLICT  {c}")
            print(
                "\n[dry-run] Run with --force to overwrite, or remove these files first.\n"
                "This is a dry-run. No files were modified."
            )
            return 1
        print("ERROR  The following target files already exist:", file=sys.stderr)
        for c in conflicts:
            print(f"  {c}", file=sys.stderr)
        print(
            "       Use --force to overwrite, or remove these files first.",
            file=sys.stderr,
        )
        return 1

    # -----------------------------------------------------------------
    # Dry-run mode: show plan and exit without writing
    # -----------------------------------------------------------------
    if dry_run:
        print("[dry-run] Files that would be installed:")
        for _src, dest, _kind, rel in plan:
            status = "OVERWRITE" if dest.exists() else "CREATE"
            print(f"  {status}  {rel}")
        manifest_status = "OVERWRITE" if manifest_path.exists() else "CREATE"
        print(f"  {manifest_status}  {manifest_path.relative_to(target)}")
        print(f"\n[dry-run] {len(plan)} file(s) would be installed + 1 manifest.")
        print("This is a dry-run. No files were modified.")
        return 0

    # -----------------------------------------------------------------
    # Real install
    # -----------------------------------------------------------------
    if args.force and conflicts:
        print("WARNING  --force: overwriting existing files.")

    agents_dest = target / ".claude" / "agents"
    process_dest = target / ".claude" / "teamkit" / "process"
    agents_dest.mkdir(parents=True, exist_ok=True)
    process_dest.mkdir(parents=True, exist_ok=True)

    managed_files: list[dict] = []
    installed_at = _now_iso()

    for src, dest, kind, rel in plan:
        shutil.copy2(src, dest)
        managed_files.append({
            "path": rel,
            "kind": kind,
            "sourceTemplate": str(src.relative_to(_REPO_ROOT)),
            "templateVersion": TEMPLATE_VERSION,
            "sha256": _sha256(dest),
            "installedAt": installed_at,
        })
        print(f"  installed  {rel}")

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
    """
    Validate the RTK installation in the target directory.

    Checks:
      1. .claude/agents/ directory exists
      2. agent team-*.md files validate against the RTK agent schema
      3. .claude/teamkit/manifest.json exists and is valid JSON
      4. manifest has required top-level fields
      5. manifest managedFiles is non-empty
      6. every managed file exists on disk
      7. every managed file sha256 matches installed content
      8. .claude/teamkit/process/TEAM_PROCESS.md exists

    Never reads or writes ~/.claude/teams.
    """
    target = Path(args.target_dir).resolve()
    agents_dir = target / ".claude" / "agents"
    manifest_path = target / ".claude" / "teamkit" / "manifest.json"
    process_contract = target / ".claude" / "teamkit" / "process" / "TEAM_PROCESS.md"

    any_error = False

    def _err(msg: str) -> None:
        nonlocal any_error
        any_error = True
        print(f"  ERROR  {msg}")

    def _ok(msg: str) -> None:
        print(f"  OK     {msg}")

    # ------------------------------------------------------------------
    # Check 1: .claude/agents/ exists
    # ------------------------------------------------------------------
    if not agents_dir.is_dir():
        print(
            f"ERROR  No .claude/agents/ directory found at {target}.\n"
            f"       Run 'teamkit init default' first.",
            file=sys.stderr,
        )
        return 1

    # ------------------------------------------------------------------
    # Check 2: agent frontmatter validation
    # ------------------------------------------------------------------
    if not _AGENT_SCHEMA.exists():
        print(f"ERROR  RTK agent schema not found: {_AGENT_SCHEMA}", file=sys.stderr)
        return 2

    try:
        schema = json.loads(_AGENT_SCHEMA.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR  RTK agent schema is not valid JSON: {exc}", file=sys.stderr)
        return 2

    validate_mod = _load_validate_module()

    agent_files = sorted(agents_dir.glob("team-*.md"))
    if not agent_files:
        _err(f"No team-*.md files found in .claude/agents/")
    else:
        for f in agent_files:
            r = validate_mod.validate_file(f, schema)
            if r.ok and not r.warnings:
                _ok(f.relative_to(target))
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

    # ------------------------------------------------------------------
    # Check 3: manifest exists
    # ------------------------------------------------------------------
    if not manifest_path.exists():
        _err(f"manifest.json not found: {manifest_path.relative_to(target)}")
        # Cannot perform manifest-dependent checks — report what we have
        print()
        if any_error:
            print("Validation failed. Fix errors and re-run.", file=sys.stderr)
        return 1

    # ------------------------------------------------------------------
    # Check 4: manifest is valid JSON with required fields
    # ------------------------------------------------------------------
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        _err(f"manifest.json is not valid JSON: {exc}")
        print()
        print("Validation failed. Fix errors and re-run.", file=sys.stderr)
        return 1

    # managedFiles is handled separately in Check 5 with full type validation
    _MANIFEST_REQUIRED = ("schemaVersion", "rtkVersion", "template", "installedAt")
    for field in _MANIFEST_REQUIRED:
        if field not in manifest:
            _err(f"manifest.json missing required field: {field}")

    # ------------------------------------------------------------------
    # Check 5: managedFiles exists, is a list, and is non-empty
    # ------------------------------------------------------------------
    if "managedFiles" not in manifest:
        _err("manifest.json missing required field: managedFiles")
        managed: list = []
    elif not isinstance(manifest["managedFiles"], list):
        _err(
            f"manifest.json managedFiles must be a list, "
            f"got {type(manifest['managedFiles']).__name__}"
        )
        managed = []
    else:
        managed = manifest["managedFiles"]
        if not managed:
            _err("manifest.json managedFiles is empty")
        else:
            _ok(f"manifest.json ({len(managed)} managed file(s))")

    # ------------------------------------------------------------------
    # Check 6 + 7: every managed file entry is valid, exists, sha256 matches
    # Path traversal safety: reject absolute paths, paths with '..', and
    # paths that resolve outside target.
    # ------------------------------------------------------------------
    for idx, entry in enumerate(managed):
        entry_label = f"managedFiles[{idx}]"

        # Entry must be a dict
        if not isinstance(entry, dict):
            _err(
                f"manifest.json {entry_label} must be an object, "
                f"got {type(entry).__name__}"
            )
            continue

        # path must be present and a non-empty string
        rel = entry.get("path")
        if rel is None:
            _err(f"manifest.json {entry_label} missing 'path' field")
            continue
        if not isinstance(rel, str):
            _err(
                f"manifest.json {entry_label} 'path' must be a string, "
                f"got {type(rel).__name__}"
            )
            continue
        if not rel:
            _err(f"manifest.json {entry_label} 'path' is empty")
            continue

        # sha256 must be present and a string
        recorded_sha = entry.get("sha256")
        if recorded_sha is None:
            _err(f"manifest.json {entry_label} ({rel!r}) missing 'sha256' field")
            continue
        if not isinstance(recorded_sha, str):
            _err(
                f"manifest.json {entry_label} ({rel!r}) 'sha256' must be a string, "
                f"got {type(recorded_sha).__name__}"
            )
            continue

        # Path safety: validate with shared helper
        installed = _safe_target_path(target, rel)
        if installed is None:
            _err(
                f"manifest.json {entry_label} has unsafe 'path': {rel!r}\n"
                f"             (must be a relative path inside the target directory, "
                f"no '..' or absolute paths)"
            )
            continue

        if not installed.exists():
            _err(f"managed file missing: {rel}")
            continue

        actual_sha = _sha256(installed)
        if actual_sha != recorded_sha:
            _err(
                f"sha256 mismatch: {rel}\n"
                f"             recorded: {recorded_sha}\n"
                f"             actual:   {actual_sha}"
            )
        else:
            _ok(f"sha256 OK: {rel}")

    # ------------------------------------------------------------------
    # Check 8: process contract exists on disk
    # ------------------------------------------------------------------
    if not process_contract.exists():
        _err(f"process contract missing: {process_contract.relative_to(target)}")
    else:
        _ok(f"process contract: {process_contract.relative_to(target)}")

    # ------------------------------------------------------------------
    # Check 9: process contract is tracked in manifest
    # Manifest is the source of truth for RTK-managed files. A process
    # contract that exists on disk but is not listed in manifest cannot
    # be safely diffed, upgraded, or uninstalled by RTK.
    # ------------------------------------------------------------------
    if managed:  # only check if managedFiles was non-empty (already reported otherwise)
        process_contract_rel = str(process_contract.relative_to(target))
        # Normalise path separators for comparison
        process_contract_rel_norm = process_contract_rel.replace("\\", "/")
        manifest_process_entries = [
            e for e in managed
            if isinstance(e, dict)
            and e.get("kind") == "process-contract"
            and isinstance(e.get("path"), str)
            and e.get("path", "").replace("\\", "/") == process_contract_rel_norm
        ]
        if not manifest_process_entries:
            _err(
                f"process contract exists but is not tracked in manifest: "
                f"{process_contract.relative_to(target)}\n"
                f"             Re-run 'teamkit init default --force' to repair, or add "
                f"the entry to manifest.managedFiles."
            )
        else:
            _ok(f"process contract tracked in manifest")

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    print()
    if not any_error:
        agent_count = len(agent_files)
        print(f"RTK installation valid: {agent_count} agent(s), manifest OK, process contract OK.")
    else:
        print("Validation failed. Fix errors and re-run.", file=sys.stderr)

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
    print("⚠  RESTART Claude Code in this repo before spawning team-* subagents.")
    print("   Project-local agents in .claude/agents/ are loaded once at session")
    print("   start; agents installed by /teamkit:init this session are NOT")
    print("   discoverable via Agent('team-*') until you exit and reopen Claude.")
    print()
    print("Copy and paste the following block into Claude Code to start your Agent Team:")
    print()
    print(f"{'─' * 72}")

    process_note = f"  {process_contract_path}"

    # Build the agent table for the prompt (name is the agent_type for
    # SubagentStop hook matching and for Agent() tool invocation)
    agent_table_lines = []
    for a in agents:
        name = a["name"]
        desc = a["description"]
        agent_table_lines.append(f"- `{name}`: {desc}")
    agent_table = "\n".join(agent_table_lines)

    prompt_text = f"""\
You are starting a Claude Agent Team for this repository.

---
Repository context to fill in before starting:
- Project type:
- Main language/framework:
- Test command:
- Build/typecheck command:
- Important directories:
- Current task:
---

Your team is defined in .claude/agents/ and consists of:
{agent_table}

Team process contract:
{process_note}

Before starting any work:
1. Read the process contract at {process_contract_path}
2. Read repository instructions if present: CLAUDE.md, AGENTS.md, README.md
3. Inspect the repository structure before planning.

## How to route work to subagents

Use the `Agent` tool to spawn your specialist teammates. The `name` field
in each `.claude/agents/team-*.md` file IS the agent type — always use
the exact names below:

| Spawn with | For |
|---|---|
| `Agent('team-coordinator')` | You ARE the coordinator. Do NOT spawn yourself. |
| `Agent('team-implementer')` | Code changes, diff evidence |
| `Agent('team-tester')` | Running tests, test-output evidence |
| `Agent('team-reviewer')` | Reviewing diff, risk + decision cards |

Example routing:
```
# Coordinator writes intent + plan, then:
Agent('team-implementer')   # implementer makes the change
Agent('team-tester')        # tester runs the test suite
Agent('team-reviewer')      # reviewer approves or blocks
# Coordinator writes handoff card when reviewer is done
```

**Never do file-writing work yourself (coordinator).** Route all file
changes to `team-implementer`. Route all test runs to `team-tester`.
Route all review passes to `team-reviewer`. Your job is coordination
and card authorship, not implementation.

Workspace readiness before live teamwork:
- Confirm this directory is a git repo before using diff-based evidence.
- If it is not a git repo, initialize git or explicitly state that
  git diff evidence is unavailable.
- Identify test/build commands before assigning implementation work.
- If dependencies are not installed, document that limitation before
  claiming verification.

Constraints:
- team-reviewer must not modify implementation files
- team-implementer must not approve their own work
- All agents must produce evidence artifacts per the process contract
- RTK does not create or manage Claude Agent Teams runtime state
- Do not read, write, or edit ~/.claude/teams
- Use repo-local roles in .claude/agents/ only
- No evidence, no pass. No review, no approval. No test output, no verified.

Run bundle (V0 explainability protocol):
- Maintain a run bundle at .agent-runs/<runId>/ during the session.
- Required card types: intent, plan, change, decision, risk, test, handoff.
- team-coordinator owns intent and handoff; team-implementer owns change;
  team-reviewer owns risk and the decision-review pass; team-tester owns test.
- See docs/protocol/run-bundle-protocol.md for the layout, and validate
  with: python3 src/validate_run_bundle.py .agent-runs/<runId>"""

    print(prompt_text)
    print(f"{'─' * 72}")
    print()


# ---------------------------------------------------------------------------
# Shared helper: load manifest
# ---------------------------------------------------------------------------

def _load_manifest(target: Path) -> "tuple[dict, Path] | tuple[None, Path]":
    """Return (manifest_dict, manifest_path). manifest_dict is None on error."""
    manifest_path = target / ".claude" / "teamkit" / "manifest.json"
    if not manifest_path.exists():
        return None, manifest_path
    try:
        return json.loads(manifest_path.read_text(encoding="utf-8")), manifest_path
    except json.JSONDecodeError:
        return None, manifest_path


def _template_source(entry: dict) -> "Path | None":
    """Resolve the original template source for a managed file entry.

    Safety: only returns a Path when sourceTemplate is a relative path that
    resolves inside _REPO_ROOT. Returns None (treat as unknown/skipped) for
    absolute paths, paths with '..', or paths that escape the repo root.
    """
    src_rel = entry.get("sourceTemplate", "")
    if not src_rel or not isinstance(src_rel, str):
        return None
    # Reject absolute paths
    if Path(src_rel).is_absolute():
        return None
    # Reject '..' components
    if ".." in Path(src_rel).parts:
        return None
    try:
        candidate = (_REPO_ROOT / src_rel).resolve()
        candidate.relative_to(_REPO_ROOT.resolve())
    except (ValueError, OSError):
        return None
    return candidate if candidate.exists() else None


# ---------------------------------------------------------------------------
# Command: diff
# ---------------------------------------------------------------------------

def cmd_diff(args: argparse.Namespace) -> int:
    target = Path(args.target_dir).resolve()
    manifest, manifest_path = _load_manifest(target)

    if manifest is None:
        print(
            f"ERROR  No manifest found at {manifest_path}.\n"
            f"       Run 'teamkit init default' first.",
            file=sys.stderr,
        )
        return 1

    managed = manifest.get("managedFiles", [])
    changed: list[str] = []
    missing: list[str] = []
    template_changed: list[str] = []
    ok_count = 0

    for entry in managed:
        rel = entry.get("path", "")
        installed = target / rel
        recorded_sha = entry.get("sha256", "")

        if not installed.exists():
            missing.append(rel)
            continue

        actual_sha = _sha256(installed)
        if actual_sha != recorded_sha:
            changed.append(rel)
            continue

        # Check whether the template source has drifted from installed
        src = _template_source(entry)
        if src is not None and _sha256(src) != actual_sha:
            template_changed.append(rel)
        else:
            ok_count += 1

    total = len(managed)
    if not changed and not missing and not template_changed:
        print(f"All {total} managed file(s) match their installed state and current templates.")
        return 0

    if ok_count:
        print(f"  UNCHANGED  ({ok_count} file(s))")

    for rel in sorted(changed):
        print(f"  MODIFIED   {rel}  (installed file differs from manifest sha256 — local edits)")

    for rel in sorted(template_changed):
        print(f"  UPGRADABLE {rel}  (template has changed since install — run upgrade)")

    for rel in sorted(missing):
        print(f"  MISSING    {rel}  (not present on disk)")

    drift = len(changed) + len(missing)
    upgradable = len(template_changed)
    parts = []
    if drift:
        parts.append(f"{drift} drifted")
    if upgradable:
        parts.append(f"{upgradable} upgradable")
    print(f"\nSummary: {', '.join(parts)} of {total} managed file(s).")
    return 0


# ---------------------------------------------------------------------------
# Command: upgrade --dry-run
# ---------------------------------------------------------------------------

def cmd_upgrade(args: argparse.Namespace) -> int:
    target = Path(args.target_dir).resolve()
    manifest, manifest_path = _load_manifest(target)

    if manifest is None:
        print(
            f"ERROR  No manifest found at {manifest_path}.\n"
            f"       Run 'teamkit init default' first.",
            file=sys.stderr,
        )
        return 1

    managed = manifest.get("managedFiles", [])
    upgradable: list[tuple[str, Path]] = []   # (rel_path, src)
    skipped: list[str] = []

    for entry in managed:
        rel = entry.get("path", "")
        installed = target / rel
        recorded_sha = entry.get("sha256", "")

        if not installed.exists():
            skipped.append(f"{rel}  (missing — skipped)")
            continue

        src = _template_source(entry)
        if src is None:
            skipped.append(f"{rel}  (no template source — skipped)")
            continue

        installed_sha = _sha256(installed)
        src_sha = _sha256(src)

        if src_sha == installed_sha:
            # Already up to date
            continue

        if installed_sha != recorded_sha:
            # Locally modified — warn but still list as upgradable
            skipped.append(
                f"{rel}  (locally modified — would overwrite local edits)"
            )
            upgradable.append((rel, src))
        else:
            upgradable.append((rel, src))

    if not upgradable and not skipped:
        print("All managed files are already up to date. Nothing to upgrade.")
        return 0

    print("[dry-run] The following files would be upgraded:")
    for rel, src in sorted(upgradable, key=lambda t: t[0]):
        print(f"  UPGRADE  {rel}")
        print(f"           source: {src.relative_to(_REPO_ROOT)}")

    if skipped:
        print("\n[dry-run] Skipped / warnings:")
        for note in skipped:
            print(f"  SKIP  {note}")

    print(f"\n[dry-run] {len(upgradable)} file(s) would be upgraded.")
    print("Write-mode upgrade is not implemented in v0.1.0. This command is dry-run only.")
    return 0


# ---------------------------------------------------------------------------
# Command: uninstall --dry-run
# ---------------------------------------------------------------------------

def _uninstall_apply(
    target: Path,
    manifest: dict,
    manifest_path: Path,
    *,
    yes: bool = False,
    backup: bool = False,
) -> int:
    """Apply-mode uninstall: remove managed files after safety checks.

    Safety model:
      - Only manifest-managed files are removed
      - Local-edit refusal: refuse if sha256 differs (unless --backup)
      - --backup copies modified files to <file>.rtk-backup before removal
      - Confirmation required unless --yes
      - Never touches ~/.claude/teams
      - Empty RTK-owned dirs cleaned only when safe
    """
    managed = manifest.get("managedFiles", [])
    if not managed:
        print("No managed files found. Nothing to uninstall.")
        return 0

    to_remove: list[str] = []
    locally_modified: list[str] = []
    already_gone: list[str] = []
    unsafe_paths: list[str] = []
    failed_removals: list[str] = []

    for entry in managed:
        rel = entry.get("path", "")
        installed = _safe_target_path(target, rel)
        if installed is None:
            unsafe_paths.append(rel)
            continue

        recorded_sha = entry.get("sha256", "")

        if not installed.exists():
            already_gone.append(rel)
            continue

        try:
            actual_sha = _sha256(installed)
        except OSError:
            # File exists but unreadable (e.g. chmod 0) — treat as failure
            failed_removals.append(rel)
            continue
        if actual_sha != recorded_sha:
            locally_modified.append(rel)
        to_remove.append(rel)

    # --- Unsafe path refusal ---
    if unsafe_paths:
        print(
            "ERROR  Manifest contains unsafe paths (aborted, no files removed):",
            file=sys.stderr,
        )
        for p in sorted(unsafe_paths):
            print(f"  {p}", file=sys.stderr)
        print(
            "\nRefusing to process manifest with path-traversal or absolute entries.\n"
            "Validate your installation with 'teamkit validate' first.",
            file=sys.stderr,
        )
        return 1

    # --- Unreadable file refusal ---
    if failed_removals:
        print(
            "ERROR  The following managed files could not be read (aborted):",
            file=sys.stderr,
        )
        for p in sorted(failed_removals):
            print(f"  {p}", file=sys.stderr)
        print(
            "\nFix file permissions and retry.",
            file=sys.stderr,
        )
        return 1

    if not to_remove and not already_gone:
        print("No managed files found on disk. Nothing to uninstall.")
        return 0

    # --- Local-edit refusal (without --backup) ---
    if locally_modified and not backup:
        print(
            f"ERROR  The following managed files have local edits:",
            file=sys.stderr,
        )
        for rel in sorted(locally_modified):
            print(f"  {rel}  (sha256 mismatch)", file=sys.stderr)
        print(
            "\nRefusing to remove files with local edits.\n"
            "Use --backup to create backups before removing, "
            "or restore the files first.",
            file=sys.stderr,
        )
        return 1

    # --- Confirmation ---
    if not yes:
        print("The following managed files will be removed:")
        for rel in sorted(to_remove):
            print(f"  {rel}")
        if already_gone:
            print("\nAlready absent (will be skipped):")
            for rel in sorted(already_gone):
                print(f"  {rel}")
        print(f"\nRemove {len(to_remove)} file(s)? [y/N] ", end="", flush=True)

        try:
            answer = input().strip().lower()
        except EOFError:
            answer = ""

        if answer not in ("y", "yes"):
            print("Aborted. No files were removed.")
            return 0

    # --- Backup modified files ---
    backup_count = 0
    if backup and locally_modified:
        for rel in sorted(locally_modified):
            installed = _safe_target_path(target, rel)
            if installed is None:
                # Already validated above, but defensive check
                print(f"ERROR  Skipping unsafe backup path: {rel}", file=sys.stderr)
                continue
            # Use unique backup name to avoid overwriting existing backups
            timestamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
            backup_name = f"{rel}.rtk-backup.{timestamp}"
            backup_path = target / backup_name
            # If even the timestamped name exists, refuse
            if backup_path.exists():
                print(
                    f"ERROR  Backup already exists: {backup_name}",
                    file=sys.stderr,
                )
                print(
                    "Refusing to overwrite existing backup. "
                    "Remove it manually and retry.",
                    file=sys.stderr,
                )
                return 1
            try:
                backup_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(installed, backup_path)
                print(f"Backed up {rel} -> {backup_name}")
                backup_count += 1
            except OSError as e:
                print(f"ERROR  Failed to back up {rel}: {e}", file=sys.stderr)
                return 1

    # --- Remove files ---
    removed_count = 0
    failed_removals: list[str] = []
    for rel in sorted(to_remove):
        installed = _safe_target_path(target, rel)
        if installed is None:
            # Already validated above, but defensive check
            print(f"WARNING  Skipping unsafe path during removal: {rel}", file=sys.stderr)
            failed_removals.append(rel)
            continue
        try:
            installed.unlink()
            print(f"Removing {rel}")
            removed_count += 1
        except OSError as e:
            print(f"WARNING  Failed to remove {rel}: {e}", file=sys.stderr)
            failed_removals.append(rel)

    # --- If any removal failed, keep manifest and report ---
    if failed_removals:
        print(
            f"\nERROR  {len(failed_removals)} file(s) could not be removed. "
            f"Manifest preserved for recovery.",
            file=sys.stderr,
        )
        for rel in sorted(failed_removals):
            print(f"  {rel}", file=sys.stderr)
        return 1

    # --- Remove manifest ---
    try:
        manifest_path.unlink()
        print(f"Removing {manifest_path.relative_to(target)}")
        removed_count += 1
    except OSError as e:
        print(f"WARNING  Failed to remove manifest: {e}", file=sys.stderr)

    # --- Empty-dir cleanup ---
    rtk_dirs = [
        target / ".claude" / "agents",
        target / ".claude" / "teamkit" / "process",
        target / ".claude" / "teamkit",
        target / ".claude",
    ]
    pruned_dirs: list[str] = []
    for d in rtk_dirs:
        if d.is_dir():
            try:
                remaining = list(d.iterdir())
                # For .claude/, only prune if all remaining items are RTK-owned
                if d.name == ".claude":
                    rtk_subdirs = {
                        "agents", "teamkit",
                    }
                    all_rtk = all(
                        item.name in rtk_subdirs
                        for item in remaining
                        if item.is_dir()
                    )
                    # Check no non-RTK files exist
                    non_dir_files = [i for i in remaining if not i.is_dir()]
                    if non_dir_files:
                        all_rtk = False
                    if not all_rtk:
                        continue
                if not remaining or (d.name == ".claude" and all_rtk):
                    # Double-check: only remove if truly empty
                    # (for .claude, we already checked above)
                    if d.name == ".claude":
                        # Re-check: only remove if all subdirs were already pruned
                        # and no files remain
                        still_has_content = False
                        for item in remaining:
                            if item.is_dir():
                                if item.exists():
                                    still_has_content = True
                                    break
                            else:
                                still_has_content = True
                                break
                        if still_has_content:
                            continue
                    d.rmdir()
                    pruned_dirs.append(str(d.relative_to(target)))
            except OSError:
                pass  # Directory not empty or not accessible — skip silently

    for pd in pruned_dirs:
        print(f"Pruned empty directory: {pd}")

    # --- Summary ---
    parts = [f"{removed_count} file(s) removed"]
    if backup_count:
        parts.append(f"{backup_count} backup(s) created")
    print(f"Done. {' '.join(parts)}.")
    return 0


def cmd_uninstall(args: argparse.Namespace) -> int:
    target = Path(args.target_dir).resolve()
    manifest, manifest_path = _load_manifest(target)

    if manifest is None:
        print(
            f"ERROR  No manifest found at {manifest_path}.\n"
            f"       Run 'teamkit init default' first.",
            file=sys.stderr,
        )
        return 1

    # --- Apply mode ---
    if getattr(args, "apply", False):
        return _uninstall_apply(
            target,
            manifest,
            manifest_path,
            yes=getattr(args, "yes", False),
            backup=getattr(args, "backup", False),
        )

    # --- Dry-run mode (default) ---
    managed = manifest.get("managedFiles", [])
    to_remove: list[str] = []
    locally_modified: list[str] = []
    already_gone: list[str] = []
    unsafe_paths: list[str] = []

    for entry in managed:
        rel = entry.get("path", "")
        installed = _safe_target_path(target, rel)
        if installed is None:
            unsafe_paths.append(rel)
            continue
        recorded_sha = entry.get("sha256", "")

        if not installed.exists():
            already_gone.append(rel)
            continue

        actual_sha = _sha256(installed)
        if actual_sha != recorded_sha:
            locally_modified.append(rel)
        to_remove.append(rel)

    # --- Report unsafe paths ---
    if unsafe_paths:
        print(
            "[dry-run] WARNING  Manifest contains unsafe paths "
            "(apply would be refused):",
            file=sys.stderr,
        )
        for p in sorted(unsafe_paths):
            print(f"  UNSAFE  {p}", file=sys.stderr)

    dirs_to_prune = {
        str((target / ".claude" / "agents").relative_to(target)),
        str((target / ".claude" / "teamkit" / "process").relative_to(target)),
        str((target / ".claude" / "teamkit").relative_to(target)),
    }

    print("[dry-run] The following files would be removed:")
    for rel in sorted(to_remove):
        note = "  (locally modified — edits would be lost)" if rel in locally_modified else ""
        print(f"  REMOVE  {rel}{note}")

    if already_gone:
        print("\n[dry-run] Already absent (would be skipped):")
        for rel in sorted(already_gone):
            print(f"  ABSENT  {rel}")

    print(f"\n[dry-run] Manifest would be removed: {manifest_path.relative_to(target)}")
    print("[dry-run] Empty directories that would be pruned:")
    for d in sorted(dirs_to_prune):
        print(f"  PRUNE  {d}  (if empty after removal)")

    if locally_modified:
        print(
            f"\nWARNING  {len(locally_modified)} file(s) have local modifications and would be lost."
        )

    if unsafe_paths:
        print(
            f"\n[dry-run] {len(unsafe_paths)} unsafe path(s) detected. "
            f"Apply would be refused until manifest is fixed.",
            file=sys.stderr,
        )
        # Exit 1 to signal manifest issues (but don't modify anything)
        print(f"\n[dry-run] {len(to_remove)} file(s) would be removed.")
        print("This was a dry-run. No files were modified.")
        return 1

    print(f"\n[dry-run] {len(to_remove)} file(s) would be removed.")
    print("This was a dry-run. No files were modified.")
    return 0


# ---------------------------------------------------------------------------
# Command: validate-run / score-run (thin wrappers for run bundle protocol)
# ---------------------------------------------------------------------------
#
# These commands expose existing scripts under the main `teamkit` CLI so users
# do not need to know the underlying file paths. The validation / scoring
# logic lives in src/validate_run_bundle.py and src/explainability_score.py
# respectively; the standalone scripts continue to work unchanged.
#
# Boundary: RTK validates and scores run bundles. RTK does not run agents,
# does not produce bundles, and does not own the .agent-runs/ directory.

def cmd_validate_run(args: argparse.Namespace) -> int:
    bundle_dir = Path(args.bundle_dir)

    if not bundle_dir.exists():
        print(f"ERROR  path not found: {bundle_dir}", file=sys.stderr)
        return 2
    if not bundle_dir.is_dir():
        print(f"ERROR  not a directory: {bundle_dir}", file=sys.stderr)
        return 2

    mod = _load_sibling_module("validate_run_bundle", "validate_run_bundle.py")
    result = mod.validate_bundle(bundle_dir)
    mod._print_result(bundle_dir, result)

    if result.ok:
        print(f"\nRun bundle valid: {bundle_dir}")
        return 0
    print(
        f"\nRun bundle invalid: {len(result.errors)} error(s) found.",
        file=sys.stderr,
    )
    return 1


def cmd_score_run(args: argparse.Namespace) -> int:
    bundle_dir = Path(args.bundle_dir)

    if not bundle_dir.exists():
        print(f"ERROR  path not found: {bundle_dir}", file=sys.stderr)
        return 2
    if not bundle_dir.is_dir():
        print(f"ERROR  not a directory: {bundle_dir}", file=sys.stderr)
        return 2

    mod = _load_sibling_module("explainability_score", "explainability_score.py")
    score = mod.score_bundle(bundle_dir)
    mod._print_score(bundle_dir, score)
    return 0


def cmd_config_validate(args: argparse.Namespace) -> int:
    """Validate <target>/.claude/teamkit/team.config.json."""
    target = Path(args.target_dir).resolve()
    if not target.is_dir():
        print(f"ERROR  target dir not found: {target}", file=sys.stderr)
        return 2

    mod = _load_sibling_module("validate_team_config", "validate_team_config.py")
    cfg_path, result = mod.validate_target_dir(target)

    label = "OK " if result.ok else "ERR"
    print(f"{label}    {cfg_path}")
    for w in result.warnings:
        print(f"  WARN  {w}")
    for e in result.errors:
        print(f"  ERROR {e}")

    if result.ok:
        print(f"\nTeam config valid: {cfg_path}")
        return 0
    print(
        f"\nTeam config invalid: {len(result.errors)} error(s) found.",
        file=sys.stderr,
    )
    return 1


def cmd_hook_event(args: argparse.Namespace) -> int:
    """Thin wrapper around src/hook_enforcer.py for Claude Code hooks."""
    target = Path(args.target_dir).resolve()
    if not target.is_dir():
        print(f"ERROR  target dir not found: {target}", file=sys.stderr)
        return 2

    mod = _load_sibling_module("hook_enforcer", "hook_enforcer.py")
    code, reason = mod.enforce(
        target, args.run_id, args.event, args.role, args.stage
    )
    if code == 0:
        print(f"OK       {args.event}: {reason}")
    else:
        print(f"BLOCKED  {args.event}: {reason}", file=sys.stderr)
    return code


def cmd_adapter_check(args: argparse.Namespace) -> int:
    bundle_dir = Path(args.bundle_dir)

    if not bundle_dir.exists():
        print(f"ERROR  path not found: {bundle_dir}", file=sys.stderr)
        return 2
    if not bundle_dir.is_dir():
        print(f"ERROR  not a directory: {bundle_dir}", file=sys.stderr)
        return 2

    mod = _load_sibling_module("adapter_check", "adapter_check.py")
    result = mod.check_adapter_compatibility(bundle_dir)
    mod._print_report(bundle_dir, result)

    if result.fatal is not None:
        return 2
    if not result.levels_satisfied[0]:
        return 1
    return 0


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

    def _add_target_dir(p: argparse.ArgumentParser) -> None:
        # Allow `cmd --target-dir DIR` in addition to the top-level form
        # `--target-dir DIR cmd`. Use SUPPRESS so the subparser does not
        # clobber a value already set by the top-level parser when the
        # subcommand is invoked without the flag.
        p.add_argument(
            "--target-dir", "-t",
            metavar="DIR",
            dest="target_dir",
            default=argparse.SUPPRESS,
            help="Target repo directory (default: current directory).",
        )

    # init
    p_init = sub.add_parser("init", help="Install a team template package.")
    _add_target_dir(p_init)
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
    p_init.add_argument(
        "--dry-run",
        action="store_true",
        dest="dry_run",
        help="Preview what would be installed without writing any files.",
    )

    # validate
    p_validate = sub.add_parser("validate", help="Validate installed agent templates.")
    _add_target_dir(p_validate)

    # spawn-prompt
    p_spawn = sub.add_parser(
        "spawn-prompt",
        help="Print a copy-pasteable Agent Teams launch prompt.",
    )
    _add_target_dir(p_spawn)

    # diff
    p_diff = sub.add_parser(
        "diff",
        help=(
            "Show differences between installed files and current templates. "
            "Detects local edits and available upgrades."
        ),
    )
    _add_target_dir(p_diff)

    # upgrade (dry-run only for now)
    p_upgrade = sub.add_parser(
        "upgrade",
        help="Preview which installed files would be upgraded (dry-run by default).",
    )
    p_upgrade.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Preview changes without modifying files (default; --apply not yet supported).",
    )
    _add_target_dir(p_upgrade)

    # uninstall
    p_uninstall = sub.add_parser(
        "uninstall",
        help="Remove installed team template files. Dry-run by default.",
    )
    _add_target_dir(p_uninstall)
    p_uninstall.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Preview removals without modifying files (default).",
    )
    p_uninstall.add_argument(
        "--apply",
        action="store_true",
        default=False,
        help="Actually remove managed files (requires confirmation or --yes).",
    )
    p_uninstall.add_argument(
        "--yes",
        action="store_true",
        default=False,
        help="Skip confirmation prompt (for scripted use).",
    )
    p_uninstall.add_argument(
        "--backup",
        action="store_true",
        default=False,
        help="Back up modified files before removing them.",
    )

    # validate-run (thin wrapper over src/validate_run_bundle.py)
    p_validate_run = sub.add_parser(
        "validate-run",
        help=(
            "Validate an explainable run bundle directory "
            "(.agent-runs/<runId>/). RTK does not produce bundles; "
            "it validates them."
        ),
    )
    p_validate_run.add_argument(
        "bundle_dir",
        metavar="PATH",
        help="Path to the run bundle directory, e.g. .agent-runs/run_001",
    )

    # score-run (thin wrapper over src/explainability_score.py)
    p_score_run = sub.add_parser(
        "score-run",
        help=(
            "Print the explainability score and suggested final status for a "
            "run bundle directory."
        ),
    )
    p_score_run.add_argument(
        "bundle_dir",
        metavar="PATH",
        help="Path to the run bundle directory, e.g. .agent-runs/run_001",
    )

    # config-validate (thin wrapper over src/validate_team_config.py)
    p_config_validate = sub.add_parser(
        "config-validate",
        help=(
            "Validate the explicit team configuration at "
            ".claude/teamkit/team.config.json."
        ),
    )
    _add_target_dir(p_config_validate)

    # hook-event (thin wrapper over src/hook_enforcer.py)
    p_hook_event = sub.add_parser(
        "hook-event",
        help=(
            "Record a Claude Code hook event for an explainable run "
            "bundle. Calls src/hook_enforcer.py."
        ),
    )
    _add_target_dir(p_hook_event)
    p_hook_event.add_argument("--run-id", required=True)
    p_hook_event.add_argument("--event", required=True)
    p_hook_event.add_argument("--role", required=True)
    p_hook_event.add_argument("--stage", required=True)

    # adapter-check (thin wrapper over src/adapter_check.py)
    p_adapter_check = sub.add_parser(
        "adapter-check",
        help=(
            "Report the highest RTK harness compatibility level a run "
            "bundle satisfies (Levels 0–4)."
        ),
    )
    p_adapter_check.add_argument(
        "bundle_dir",
        metavar="PATH",
        help="Path to the run bundle directory, e.g. .agent-runs/run_001",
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
    if args.command == "diff":
        return cmd_diff(args)
    if args.command == "upgrade":
        return cmd_upgrade(args)
    if args.command == "uninstall":
        return cmd_uninstall(args)
    if args.command == "validate-run":
        return cmd_validate_run(args)
    if args.command == "score-run":
        return cmd_score_run(args)
    if args.command == "adapter-check":
        return cmd_adapter_check(args)
    if args.command == "hook-event":
        return cmd_hook_event(args)
    if args.command == "config-validate":
        return cmd_config_validate(args)

    print(f"ERROR  Unknown command: {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
