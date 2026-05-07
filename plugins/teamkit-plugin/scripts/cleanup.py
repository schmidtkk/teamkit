#!/usr/bin/env python3
"""
Bundled removal of every artifact a TeamKit-driven session leaves in a
repo. This is the helper for `/teamkit:cleanup`.

The default cleanup path used to require three manual steps:

    /teamkit:disable-hooks --apply --backup     # remove hook artifacts
    /teamkit:uninstall      --apply --yes --backup  # remove templates
    rm -rf .agent-runs/                         # remove run bundles

This script bundles those into a single dry-run-by-default plan with one
union backup directory. See GitHub issue #2 for the user-facing rationale.

Categories handled:

  hooks       — .claude/settings.local.json + .claude/teamkit/hooks.json
                (mirrors disable_hooks.py)
  templates   — every entry in .claude/teamkit/manifest.json#managedFiles,
                plus the manifest itself
                (mirrors src/teamkit.py uninstall --apply)
  runs        — .agent-runs/<runId>/ directories whose run.json#teamId
                matches the installed team.config.json#teamId
                (only when --remove-runs is passed; safe default = leave)

Stdlib only. Python 3.6+.

Exit codes:
  0   dry-run completed, or --apply succeeded
  1   --apply failed (e.g. unsafe path in manifest, partial deletion)
  2   runtime error (target dir missing, RTK root not found, etc.)
"""

from __future__ import annotations

import argparse
import datetime
import json
import shutil
import subprocess
import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
DISABLE_HOOKS = SCRIPT_DIR / "disable_hooks.py"


def _now_iso_compact() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _resolve_rtk_root_from_script() -> "Path | None":
    here = Path(__file__).resolve()
    for cand in here.parents:
        if (cand / "src" / "teamkit.py").exists():
            return cand
    return None


# ---------------------------------------------------------------------------
# Plan: hooks category
# ---------------------------------------------------------------------------

def _plan_hooks(target: Path) -> "list[Path]":
    """Files disable_hooks.py would remove."""
    settings = target / ".claude" / "settings.local.json"
    registry = target / ".claude" / "teamkit" / "hooks.json"
    return [p for p in (settings, registry) if p.exists()]


# ---------------------------------------------------------------------------
# Plan: templates category
# ---------------------------------------------------------------------------

def _safe_rel_inside(target: Path, rel: str) -> "Path | None":
    """Return the absolute path if *rel* is a safe relative path inside *target*."""
    if not isinstance(rel, str) or not rel:
        return None
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        return None
    try:
        resolved = (target / p).resolve()
        resolved.relative_to(target.resolve())
        return resolved
    except (ValueError, OSError):
        return None


def _plan_templates(target: Path) -> "tuple[list[Path], Path | None, list[str]]":
    """Read manifest, return (managed_paths, manifest_path, unsafe_entries)."""
    manifest_path = target / ".claude" / "teamkit" / "manifest.json"
    if not manifest_path.exists():
        return [], None, []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return [], manifest_path, []
    managed_paths: list[Path] = []
    unsafe: list[str] = []
    for entry in manifest.get("managedFiles", []):
        if not isinstance(entry, dict):
            continue
        rel = entry.get("path")
        resolved = _safe_rel_inside(target, rel) if isinstance(rel, str) else None
        if resolved is None:
            if isinstance(rel, str):
                unsafe.append(rel)
            continue
        if resolved.exists():
            managed_paths.append(resolved)
    return managed_paths, manifest_path, unsafe


# ---------------------------------------------------------------------------
# Plan: runs category
# ---------------------------------------------------------------------------

def _read_team_id(target: Path) -> "str | None":
    cfg = target / ".claude" / "teamkit" / "team.config.json"
    if not cfg.exists():
        return None
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    team = data.get("team")
    if isinstance(team, dict):
        # Prefer an explicit teamId field if present, fall back to the
        # team name (the V0 schema uses `name` as the canonical id).
        for field in ("teamId", "name"):
            v = team.get(field)
            if isinstance(v, str) and v:
                return v
    return None


def _plan_runs(target: Path, team_id: "str | None") -> "list[Path]":
    """Return run-bundle dirs to remove. A bundle is in scope if its
    run.json#teamId (or run.json#team) matches the installed team config's id.
    Without an installed team config, no runs are matched (safer default).
    """
    runs_root = target / ".agent-runs"
    if not runs_root.is_dir():
        return []
    matches: list[Path] = []
    for entry in sorted(runs_root.iterdir()):
        if not entry.is_dir():
            continue
        run_json = entry / "run.json"
        if not run_json.exists():
            continue
        try:
            data = json.loads(run_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        bundle_team = data.get("teamId") or data.get("team")
        if team_id is not None and bundle_team == team_id:
            matches.append(entry)
        elif team_id is None and bundle_team is None:
            # No installed config and no embedded teamId: still treat as
            # a TeamKit-shaped bundle (cards/, gates/, events.jsonl present).
            cards = entry / "cards"
            gates = entry / "gates"
            if cards.is_dir() and gates.is_dir():
                matches.append(entry)
    return matches


# ---------------------------------------------------------------------------
# Apply: helpers
# ---------------------------------------------------------------------------

def _backup_into(backup_dir: Path, src: Path, target: Path, subdir: str) -> None:
    """Copy *src* into <backup_dir>/<subdir>/<rel-from-target>, preserving structure."""
    try:
        rel = src.resolve().relative_to(target.resolve())
    except ValueError:
        rel = Path(src.name)
    dest = backup_dir / subdir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dest, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dest)


def _remove_path(p: Path) -> None:
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p)
    elif p.exists() or p.is_symlink():
        p.unlink()


def _apply_hooks(target: Path, backup_dir: "Path | None") -> "tuple[int, list[str]]":
    """Delegate to disable_hooks.py with --force --rtk-root, capture logs."""
    rtk_root = _resolve_rtk_root_from_script()
    if rtk_root is None:
        return 1, ["ERROR  could not auto-detect rtk-root for disable-hooks"]
    if not _plan_hooks(target):
        return 0, ["note: no RTK hook files present — nothing to disable."]
    # Pre-backup mirroring the union-backup contract; disable_hooks.py also
    # writes its own .rtk-disable-backup but we want a single combined dir.
    if backup_dir is not None:
        for p in _plan_hooks(target):
            _backup_into(backup_dir, p, target, "hooks")
    cp = subprocess.run(
        [sys.executable, str(DISABLE_HOOKS),
         "--target-dir", str(target), "--force",
         "--rtk-root", str(rtk_root)],
        capture_output=True, text=True,
    )
    return cp.returncode, [
        line for line in (cp.stdout + cp.stderr).splitlines() if line
    ]


def _apply_templates(
    target: Path,
    managed_paths: "list[Path]",
    manifest_path: "Path | None",
    backup_dir: "Path | None",
) -> "tuple[int, list[str]]":
    if manifest_path is None or not manifest_path.exists():
        return 0, ["note: no RTK manifest — nothing to uninstall."]

    if backup_dir is not None:
        for p in managed_paths:
            if p.exists():
                _backup_into(backup_dir, p, target, "templates")
        if manifest_path.exists():
            _backup_into(backup_dir, manifest_path, target, "templates")

    logs: list[str] = []
    failed = False
    for p in managed_paths:
        try:
            _remove_path(p)
            logs.append(f"removed {p.relative_to(target)}")
        except OSError as exc:
            logs.append(f"ERROR  failed to remove {p.relative_to(target)}: {exc}")
            failed = True

    # Remove the manifest only after every other managed file is gone — same
    # invariant src/teamkit.py uses, so partial failures are recoverable.
    if not failed and manifest_path.exists():
        try:
            manifest_path.unlink()
            logs.append(f"removed {manifest_path.relative_to(target)}")
        except OSError as exc:
            logs.append(f"ERROR  failed to remove manifest: {exc}")
            failed = True

    # Best-effort empty-directory cleanup for the RTK-owned dirs only.
    for rel in (".claude/agents", ".claude/teamkit/process",
                ".claude/teamkit", ".claude"):
        d = target / rel
        if d.is_dir():
            try:
                if not any(d.iterdir()):
                    d.rmdir()
                    logs.append(f"removed empty {rel}/")
            except OSError:
                pass

    return (1 if failed else 0), logs


def _apply_runs(target: Path, run_dirs: "list[Path]",
                backup_dir: "Path | None") -> "tuple[int, list[str]]":
    if not run_dirs:
        return 0, []
    if backup_dir is not None:
        for d in run_dirs:
            _backup_into(backup_dir, d, target, "runs")
    logs: list[str] = []
    failed = False
    for d in run_dirs:
        try:
            shutil.rmtree(d)
            logs.append(f"removed {d.relative_to(target)}/")
        except OSError as exc:
            logs.append(f"ERROR  failed to remove {d.relative_to(target)}/: {exc}")
            failed = True
    runs_root = target / ".agent-runs"
    if runs_root.is_dir():
        try:
            if not any(runs_root.iterdir()):
                runs_root.rmdir()
                logs.append("removed empty .agent-runs/")
        except OSError:
            pass
    return (1 if failed else 0), logs


# ---------------------------------------------------------------------------
# Top-level
# ---------------------------------------------------------------------------

def _confirm() -> bool:
    try:
        ans = input("Proceed? [y/N] ").strip().lower()
    except EOFError:
        return False
    return ans in ("y", "yes")


def cleanup(
    target_dir: Path,
    apply: bool,
    yes: bool,
    backup: bool,
    remove_runs: bool,
) -> int:
    target = target_dir.resolve()
    if not target.is_dir():
        print(f"ERROR  target-dir is not a directory: {target}", file=sys.stderr)
        return 2

    hook_files = _plan_hooks(target)
    template_files, manifest_path, unsafe = _plan_templates(target)
    team_id = _read_team_id(target)
    run_dirs = _plan_runs(target, team_id) if remove_runs else []

    nothing_to_do = (
        not hook_files
        and not template_files
        and (manifest_path is None or not manifest_path.exists())
        and not run_dirs
    )

    print(f"target: {target}")
    print()
    print("hooks:")
    if hook_files:
        for p in hook_files:
            print(f"  WOULD REMOVE  {p.relative_to(target)}")
    else:
        print("  (no hook artifacts)")

    print()
    print("templates (manifest-tracked):")
    if manifest_path and manifest_path.exists():
        for p in template_files:
            print(f"  WOULD REMOVE  {p.relative_to(target)}")
        print(f"  WOULD REMOVE  {manifest_path.relative_to(target)}")
    else:
        print("  (no manifest)")
    if unsafe:
        print()
        print("  WARNING  manifest contained unsafe entries (skipped):")
        for u in unsafe:
            print(f"    {u!r}")

    print()
    print("run bundles:")
    if remove_runs:
        if run_dirs:
            for d in run_dirs:
                print(f"  WOULD REMOVE  {d.relative_to(target)}/")
        else:
            print("  (no matching .agent-runs entries)")
    else:
        runs_root = target / ".agent-runs"
        if runs_root.is_dir():
            count = sum(1 for x in runs_root.iterdir() if x.is_dir())
            print(f"  ({count} .agent-runs/* entries on disk; pass --remove-runs to include)")
        else:
            print("  (no .agent-runs directory)")

    if nothing_to_do:
        print()
        print("Nothing to clean up.")
        return 0

    print()
    if not apply:
        print("This is a dry-run. No files were modified. Pass --apply to remove.")
        return 0

    if not yes and not _confirm():
        print("Aborted.")
        return 0

    backup_dir: "Path | None" = None
    if backup:
        backup_dir = target / ".claude" / f".rtk-cleanup-backup.{_now_iso_compact()}"
        backup_dir.mkdir(parents=True, exist_ok=True)
        print(f"backup dir: {backup_dir.relative_to(target)}/")

    overall = 0

    print()
    print("removing hooks…")
    rc, logs = _apply_hooks(target, backup_dir)
    overall = overall or rc
    for ln in logs:
        print(f"  {ln}")

    print()
    print("removing templates…")
    rc, logs = _apply_templates(target, template_files, manifest_path, backup_dir)
    overall = overall or rc
    for ln in logs:
        print(f"  {ln}")

    if remove_runs:
        print()
        print("removing run bundles…")
        rc, logs = _apply_runs(target, run_dirs, backup_dir)
        overall = overall or rc
        for ln in logs:
            print(f"  {ln}")

    print()
    if overall == 0:
        print("OK     teamkit cleanup complete.")
    else:
        print("ERROR  teamkit cleanup finished with errors (see above).",
              file=sys.stderr)
    return overall


def main(argv: "list[str] | None" = None) -> int:
    p = argparse.ArgumentParser(
        description=(
            "Bundled removal of every TeamKit artifact in a repo: hooks, "
            "templates, and (optionally) run bundles. Dry-run by default."
        )
    )
    p.add_argument("--target-dir", "-t", default=".",
                   help="Target repo directory (default: current directory).")
    p.add_argument("--apply", action="store_true",
                   help="Actually remove the files. Without --apply, prints a dry-run plan.")
    p.add_argument("--yes", action="store_true",
                   help="Skip the confirmation prompt (required for non-interactive use with --apply).")
    p.add_argument("--backup", action="store_true",
                   help=("Copy every file slated for removal into a single "
                         "timestamped .claude/.rtk-cleanup-backup.<ts>/ directory "
                         "before deletion."))
    p.add_argument("--remove-runs", action="store_true",
                   help=("Also remove .agent-runs/<runId>/ bundles whose "
                         "run.json#teamId matches the installed team config. "
                         "Safe default: leave run bundles in place."))
    args = p.parse_args(argv)
    return cleanup(
        target_dir=Path(args.target_dir),
        apply=args.apply,
        yes=args.yes,
        backup=args.backup,
        remove_runs=args.remove_runs,
    )


if __name__ == "__main__":
    sys.exit(main())
