#!/usr/bin/env python3
"""
Tests for Stage F — Maintenance dry-run commands (diff, upgrade, uninstall)

Run with:
  python3 tests/test_teamkit_maintenance.py

No external dependencies — stdlib only.
Exit code: 0 = all pass, 1 = failures found.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Project root and CLI path
# ---------------------------------------------------------------------------

ROOT = Path(__file__).parent.parent
PLUGIN_ROOT = ROOT / "plugins" / "teamkit-plugin"
CLI = PLUGIN_ROOT / "src" / "teamkit.py"

# ---------------------------------------------------------------------------
# Minimal test harness (same style as other test files)
# ---------------------------------------------------------------------------

PASSED = 0
FAILED = 0


def section(name: str) -> None:
    print(f"\n{name}:")


def ok(name: str) -> None:
    global PASSED
    PASSED += 1
    print(f"  PASS  {name}")


def fail(name: str, detail: str = "") -> None:
    global FAILED
    FAILED += 1
    msg = f"  FAIL  {name}"
    if detail:
        msg += f"\n        {detail}"
    print(msg)


def check(name: str, condition: bool, detail: str = "") -> None:
    if condition:
        ok(name)
    else:
        fail(name, detail)


def run(args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI)] + args,
        capture_output=True,
        text=True,
        cwd=cwd,
    )


def make_temp_dir() -> Path:
    return Path(tempfile.mkdtemp())


def cleanup(d: Path) -> None:
    shutil.rmtree(d, ignore_errors=True)


def init_dir(d: Path) -> None:
    """Run `init default` in the given directory."""
    r = run(["init", "default"], cwd=str(d))
    if r.returncode != 0:
        raise RuntimeError(f"init failed in {d}:\n{r.stderr}")


# ---------------------------------------------------------------------------
# diff — clean install (no drift)
# ---------------------------------------------------------------------------

section("diff — clean install")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["diff"], cwd=str(d))
    check("diff exits 0 on clean install", r.returncode == 0, r.stderr)
    check("diff reports all files match", "match" in r.stdout.lower() or "unchanged" in r.stdout.lower(),
          f"stdout: {r.stdout}")
    check("diff output does not show MODIFIED or MISSING",
          "MODIFIED" not in r.stdout and "MISSING" not in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# diff — locally modified file
# ---------------------------------------------------------------------------

section("diff — locally modified file")

d = make_temp_dir()
try:
    init_dir(d)
    target_file = d / ".claude" / "agents" / "team-coordinator.md"
    target_file.write_text(
        target_file.read_text(encoding="utf-8") + "\n# local edit\n",
        encoding="utf-8",
    )
    r = run(["diff"], cwd=str(d))
    check("diff exits 0 when file is modified (non-zero would be wrong)", r.returncode == 0,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("diff reports MODIFIED for changed file", "MODIFIED" in r.stdout,
          f"stdout: {r.stdout}")
    check("diff mentions team-coordinator.md", "team-coordinator.md" in r.stdout)
    check("diff summary mentions drifted", "drifted" in r.stdout)
    check("diff does not report MODIFIED for unchanged files",
          r.stdout.count("MODIFIED") == 1)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# diff — missing installed file
# ---------------------------------------------------------------------------

section("diff — missing installed file")

d = make_temp_dir()
try:
    init_dir(d)
    (d / ".claude" / "agents" / "team-reviewer.md").unlink()
    r = run(["diff"], cwd=str(d))
    check("diff exits 0 when file is missing", r.returncode == 0,
          f"exit={r.returncode}")
    check("diff reports MISSING for absent file", "MISSING" in r.stdout,
          f"stdout: {r.stdout}")
    check("diff mentions team-reviewer.md", "team-reviewer.md" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# diff — no installation
# ---------------------------------------------------------------------------

section("diff — no installation")

d = make_temp_dir()
try:
    r = run(["diff"], cwd=str(d))
    check("diff exits 1 when not initialized", r.returncode == 1,
          f"exit={r.returncode}")
    check("diff error mentions init", "init" in r.stderr.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# upgrade --dry-run — nothing to upgrade
# ---------------------------------------------------------------------------

section("upgrade --dry-run — nothing to upgrade")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["upgrade"], cwd=str(d))
    check("upgrade exits 0 when up to date", r.returncode == 0, r.stderr)
    check("upgrade reports up to date", "up to date" in r.stdout.lower(),
          f"stdout: {r.stdout}")
    check("upgrade output mentions dry-run or no changes",
          "nothing" in r.stdout.lower() or "dry-run" in r.stdout.lower() or "up to date" in r.stdout.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# upgrade --dry-run — file needs upgrade (template changed since install)
# ---------------------------------------------------------------------------

section("upgrade --dry-run — template changed since install")

d = make_temp_dir()
src_backup = None
src_file = PLUGIN_ROOT / "templates" / "default" / "agents" / "team-coordinator.md"
backup_content = src_file.read_text(encoding="utf-8")
try:
    init_dir(d)
    # Simulate template update by modifying the source template
    src_file.write_text(
        backup_content + "\n<!-- template updated -->\n",
        encoding="utf-8",
    )
    r = run(["upgrade"], cwd=str(d))
    check("upgrade exits 0 with upgradable file", r.returncode == 0, r.stderr)
    check("upgrade reports UPGRADE for changed template", "UPGRADE" in r.stdout,
          f"stdout: {r.stdout}")
    check("upgrade mentions team-coordinator.md", "team-coordinator.md" in r.stdout)
    check("upgrade mentions dry-run", "dry-run" in r.stdout.lower())
    check("upgrade shows count > 0", "1 file(s) would be upgraded" in r.stdout)
finally:
    # Restore the original template
    src_file.write_text(backup_content, encoding="utf-8")
    cleanup(d)

# ---------------------------------------------------------------------------
# upgrade --dry-run — locally modified file (warns about overwriting edits)
# ---------------------------------------------------------------------------

section("upgrade --dry-run — locally modified + template changed")

d = make_temp_dir()
backup_content2 = src_file.read_text(encoding="utf-8")
try:
    init_dir(d)
    # Modify both the installed file and the template
    installed = d / ".claude" / "agents" / "team-coordinator.md"
    installed.write_text(
        installed.read_text(encoding="utf-8") + "\n# local user edit\n",
        encoding="utf-8",
    )
    src_file.write_text(
        backup_content2 + "\n<!-- template v2 -->\n",
        encoding="utf-8",
    )
    r = run(["upgrade"], cwd=str(d))
    check("upgrade exits 0 for locally modified + template changed",
          r.returncode == 0, r.stderr)
    check("upgrade still lists file as upgradable", "UPGRADE" in r.stdout)
    check("upgrade warns about local modification", "SKIP" in r.stdout or "locally modified" in r.stdout)
finally:
    src_file.write_text(backup_content2, encoding="utf-8")
    cleanup(d)

# ---------------------------------------------------------------------------
# upgrade — no installation
# ---------------------------------------------------------------------------

section("upgrade — no installation")

d = make_temp_dir()
try:
    r = run(["upgrade"], cwd=str(d))
    check("upgrade exits 1 when not initialized", r.returncode == 1,
          f"exit={r.returncode}")
    check("upgrade error mentions init", "init" in r.stderr.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# uninstall --dry-run — clean install
# ---------------------------------------------------------------------------

section("uninstall --dry-run — clean install")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["uninstall"], cwd=str(d))
    check("uninstall exits 0", r.returncode == 0, r.stderr)
    check("uninstall mentions dry-run", "dry-run" in r.stdout.lower(),
          f"stdout: {r.stdout}")
    check("uninstall lists 6 files to remove", "6 file(s) would be removed" in r.stdout,
          f"stdout: {r.stdout}")
    check("uninstall mentions manifest", "manifest.json" in r.stdout)
    check("uninstall mentions PRUNE for .claude/agents", ".claude/agents" in r.stdout)
    check("uninstall does not modify any files",
          (d / ".claude" / "agents" / "team-coordinator.md").exists())
    check("uninstall does not remove manifest",
          (d / ".claude" / "teamkit" / "manifest.json").exists())
    check("uninstall reports no files were modified",
          "no files were modified" in r.stdout.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# uninstall --dry-run — locally modified file warns
# ---------------------------------------------------------------------------

section("uninstall --dry-run — locally modified file")

d = make_temp_dir()
try:
    init_dir(d)
    target_file = d / ".claude" / "agents" / "team-tester.md"
    target_file.write_text(
        target_file.read_text(encoding="utf-8") + "\n# my custom note\n",
        encoding="utf-8",
    )
    r = run(["uninstall"], cwd=str(d))
    check("uninstall exits 0 with modified file", r.returncode == 0, r.stderr)
    check("uninstall warns about local modifications", "WARNING" in r.stdout,
          f"stdout: {r.stdout}")
    check("uninstall mentions edits would be lost", "edits would be lost" in r.stdout)
    check("uninstall still shows team-tester.md", "team-tester.md" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# uninstall — no installation
# ---------------------------------------------------------------------------

section("uninstall — no installation")

d = make_temp_dir()
try:
    r = run(["uninstall"], cwd=str(d))
    check("uninstall exits 1 when not initialized", r.returncode == 1,
          f"exit={r.returncode}")
    check("uninstall error mentions init", "init" in r.stderr.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# --help mentions new commands
# ---------------------------------------------------------------------------

section("--help mentions new commands")

r = run(["--help"])
check("--help mentions diff", "diff" in r.stdout)
check("--help mentions upgrade", "upgrade" in r.stdout)
check("--help mentions uninstall", "uninstall" in r.stdout)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")

sys.exit(0 if FAILED == 0 else 1)
