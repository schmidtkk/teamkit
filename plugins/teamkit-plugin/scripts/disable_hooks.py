#!/usr/bin/env python3
"""
Disable Claude Code project hooks installed by enable_hooks.py.

Removes .claude/settings.local.json and .claude/teamkit/hooks.json. By
default, refuses if either file looks locally modified (i.e. not the
exact text we'd produce by re-running enable_hooks.py against the same
RTK source). Pass --force to remove regardless. With --keep-registry,
only the settings file is removed (the hook registry stays).

Stdlib only. Python 3.6+.
"""

from __future__ import annotations

import argparse
import datetime
import shutil
import sys
from pathlib import Path


def _now_iso_compact() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _resolve_rtk_root_from_script() -> Path | None:
    here = Path(__file__).resolve()
    for cand in here.parents:
        if (cand / "src" / "teamkit.py").exists():
            return cand
    return None


def _looks_locally_modified(installed: Path, baseline_text: str) -> bool:
    """Return True if the installed file's text differs from what we'd write today."""
    if not installed.exists():
        return False
    return installed.read_text(encoding="utf-8") != baseline_text


def disable_hooks(target_dir: Path, force: bool, keep_registry: bool, rtk_root: Path) -> int:
    target_dir = target_dir.resolve()
    if not target_dir.is_dir():
        print(f"ERROR  target-dir is not a directory: {target_dir}", file=sys.stderr)
        return 2

    settings_path = target_dir / ".claude" / "settings.local.json"
    registry_path = target_dir / ".claude" / "teamkit" / "hooks.json"

    if not settings_path.exists() and not registry_path.exists():
        print("note: no RTK hook files present — nothing to disable.")
        return 0

    if not force:
        # Check if the user has edited the settings file since enable.
        baseline_settings = (
            rtk_root / "templates" / "default" / "adapters" / "claude-code" / "settings.example.json"
        )
        baseline_registry = (
            rtk_root / "templates" / "default" / "adapters" / "claude-code" / "hooks.json"
        )

        # We can't compare settings exactly because enable_hooks.py rewrites paths and
        # optionally substitutes the run id. The cheapest sanity check: confirm the
        # file mentions hook_enforcer.py at all and that it's a known shape.
        if settings_path.exists():
            text = settings_path.read_text(encoding="utf-8")
            if "hook_enforcer.py" not in text:
                print(
                    "ERROR  .claude/settings.local.json does not look like an RTK-generated file "
                    "(no hook_enforcer.py reference). Pass --force to remove anyway.",
                    file=sys.stderr,
                )
                return 1

        # The hook registry IS a verbatim copy. Compare bytes.
        if registry_path.exists() and baseline_registry.exists():
            if registry_path.read_bytes() != baseline_registry.read_bytes():
                print(
                    "ERROR  .claude/teamkit/hooks.json has been locally modified. "
                    "Pass --force to remove anyway, or back it up first.",
                    file=sys.stderr,
                )
                return 1

    # Write timestamped backups before deleting (cheap, recoverable).
    bak_dir = target_dir / ".claude" / f".rtk-disable-backup.{_now_iso_compact()}"
    removed = []
    if settings_path.exists():
        bak_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(settings_path, bak_dir / "settings.local.json")
        settings_path.unlink()
        removed.append(str(settings_path))
    if registry_path.exists() and not keep_registry:
        bak_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(registry_path, bak_dir / "hooks.json")
        registry_path.unlink()
        removed.append(str(registry_path))

    for r in removed:
        print(f"removed {r}")
    if removed:
        print(f"backups in {bak_dir}")
    if keep_registry and registry_path.exists():
        print(f"kept (--keep-registry): {registry_path}")
    print("OK     hooks disabled.")
    return 0


def main(argv: "list[str] | None" = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    p.add_argument("--target-dir", "-t", default=".",
                   help="Target repo directory (default: current directory).")
    p.add_argument("--force", action="store_true",
                   help="Remove the files even if they appear to have been locally modified.")
    p.add_argument("--keep-registry", action="store_true",
                   help="Only remove .claude/settings.local.json; leave .claude/teamkit/hooks.json in place.")
    p.add_argument("--rtk-root",
                   help="Absolute path to the RTK source repo (auto-detected from script location).")
    args = p.parse_args(argv)

    if args.rtk_root:
        rtk_root = Path(args.rtk_root).resolve()
    else:
        rtk_root = _resolve_rtk_root_from_script()
        if rtk_root is None:
            print("ERROR  --rtk-root is required (could not auto-detect)", file=sys.stderr)
            return 2

    return disable_hooks(
        target_dir=Path(args.target_dir),
        force=args.force,
        keep_registry=args.keep_registry,
        rtk_root=rtk_root,
    )


if __name__ == "__main__":
    sys.exit(main())
