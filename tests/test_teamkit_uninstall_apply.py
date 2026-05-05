#!/usr/bin/env python3
"""
Tests for v0.2.0-alpha1 — Safe uninstall --apply

Run with:
  python3 tests/test_teamkit_uninstall_apply.py

No external dependencies — stdlib only.
Exit code: 0 = all pass, 1 = failures found.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Project root and CLI path
# ---------------------------------------------------------------------------

ROOT = Path(__file__).parent.parent
CLI = ROOT / "src" / "teamkit.py"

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


def run(args: list[str], cwd: str | None = None, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI)] + args,
        capture_output=True,
        text=True,
        cwd=cwd,
        input=stdin,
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


def count_files(d: Path) -> int:
    """Count all files in a directory tree."""
    return sum(1 for _ in d.rglob("*") if _.is_file())


# ===================================================================
# Helper (must be defined before tests)
# ===================================================================

def manifest_path(d: Path) -> Path:
    return d / ".claude" / "teamkit" / "manifest.json"


# ===================================================================
# Test 1: uninstall --apply --yes on clean install
# ===================================================================

section("uninstall --apply --yes on clean install")

d = make_temp_dir()
try:
    init_dir(d)
    file_count_before = count_files(d / ".claude")
    check("has .claude files before uninstall", file_count_before > 0,
          f"file_count={file_count_before}")

    r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
    check("exits 0", r.returncode == 0, f"exit={r.returncode}\nstderr={r.stderr}")
    check("reports files removed", "file(s) removed" in r.stdout,
          f"stdout: {r.stdout}")

    # All managed files should be gone
    manifest = d / ".claude" / "teamkit" / "manifest.json"
    check("manifest is gone", not manifest.exists())

    agents_dir = d / ".claude" / "agents"
    check("agents dir is gone or empty",
          not agents_dir.exists() or not list(agents_dir.iterdir()),
          f"agents_dir exists={agents_dir.exists()}, "
          f"contents={list(agents_dir.iterdir()) if agents_dir.exists() else 'N/A'}")
finally:
    cleanup(d)


# ===================================================================
# Test 2: uninstall --apply confirmation prompt — 'n' aborts
# ===================================================================

section("uninstall --apply confirmation — abort with 'n'")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["uninstall", "--apply"], cwd=str(d), stdin="n\n")
    check("exits 0 (abort is not error)", r.returncode == 0,
          f"exit={r.returncode}\nstdout={r.stdout}\nstderr={r.stderr}")
    check("reports aborted", "Aborted" in r.stdout or "aborted" in r.stdout.lower(),
          f"stdout: {r.stdout}")

    # Files should still exist
    manifest = d / ".claude" / "teamkit" / "manifest.json"
    check("manifest still exists after abort", manifest.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 3: uninstall --apply confirmation prompt — 'y' proceeds
# ===================================================================

section("uninstall --apply confirmation — proceed with 'y'")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["uninstall", "--apply"], cwd=str(d), stdin="y\n")
    check("exits 0", r.returncode == 0,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("reports files removed", "file(s) removed" in r.stdout,
          f"stdout: {r.stdout}")

    manifest = d / ".claude" / "teamkit" / "manifest.json"
    check("manifest is gone", not manifest.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 4: uninstall --apply with locally-edited file — refusal
# ===================================================================

section("uninstall --apply with local edit — refusal")

d = make_temp_dir()
try:
    init_dir(d)
    # Modify a managed file
    target_file = d / ".claude" / "agents" / "team-coordinator.md"
    original = target_file.read_text(encoding="utf-8")
    target_file.write_text(original + "\n# local edit\n", encoding="utf-8")

    r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
    check("exits 1 (refusal)", r.returncode == 1,
          f"exit={r.returncode}")
    check("reports local edits", "local edits" in r.stderr.lower() or "local edit" in r.stderr.lower(),
          f"stderr: {r.stderr}")

    # No files should be removed
    check("manifest still exists", manifest_path(d).exists())
    check("modified file still exists", target_file.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 5: uninstall --apply --backup with edited file
# ===================================================================

section("uninstall --apply --backup with edited file")

d = make_temp_dir()
try:
    init_dir(d)
    # Modify a managed file
    target_file = d / ".claude" / "agents" / "team-coordinator.md"
    original = target_file.read_text(encoding="utf-8")
    target_file.write_text(original + "\n# local edit\n", encoding="utf-8")

    r = run(["uninstall", "--apply", "--backup", "--yes"], cwd=str(d))
    check("exits 0", r.returncode == 0,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("reports backup created", "backup" in r.stdout.lower(),
          f"stdout: {r.stdout}")
    check("reports files removed", "file(s) removed" in r.stdout,
          f"stdout: {r.stdout}")

    # Backup file should exist
    backup_path = Path(str(target_file) + ".rtk-backup")
    check("backup file created", backup_path.exists(),
          f"backup_path={backup_path}")

    # Original should be gone
    check("original file removed", not target_file.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 6: uninstall --apply preserves unmanaged files
# ===================================================================

section("uninstall --apply preserves unmanaged files")

d = make_temp_dir()
try:
    init_dir(d)
    # Create an unmanaged file in .claude/agents/
    unmanaged = d / ".claude" / "agents" / "my-custom-agent.md"
    unmanaged.write_text("# My custom agent\n", encoding="utf-8")

    r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
    check("exits 0", r.returncode == 0,
          f"exit={r.returncode}\nstderr={r.stderr}")

    # Unmanaged file should still exist
    check("unmanaged file preserved", unmanaged.exists(),
          f"unmanaged={unmanaged}")
finally:
    cleanup(d)


# ===================================================================
# Test 7: uninstall --apply removes empty RTK dirs
# ===================================================================

section("uninstall --apply removes empty RTK dirs")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
    check("exits 0", r.returncode == 0, f"exit={r.returncode}")

    agents_dir = d / ".claude" / "agents"
    teamkit_dir = d / ".claude" / "teamkit"
    claude_dir = d / ".claude"

    check("agents dir pruned", not agents_dir.exists(),
          f"agents_dir exists={agents_dir.exists()}")
    check("teamkit dir pruned", not teamkit_dir.exists(),
          f"teamkit_dir exists={teamkit_dir.exists()}")
    check(".claude dir pruned (was RTK-only)", not claude_dir.exists(),
          f".claude exists={claude_dir.exists()}, "
          f"contents={list(claude_dir.iterdir()) if claude_dir.exists() else 'N/A'}")
finally:
    cleanup(d)


# ===================================================================
# Test 8: .claude/ not removed if non-RTK files present
# ===================================================================

section(".claude/ preserved if non-RTK files present")

d = make_temp_dir()
try:
    init_dir(d)
    # Create a non-RTK file in .claude/
    non_rtk = d / ".claude" / "settings.json"
    non_rtk.write_text('{"key": "value"}\n', encoding="utf-8")

    r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
    check("exits 0", r.returncode == 0, f"exit={r.returncode}")

    claude_dir = d / ".claude"
    check(".claude/ still exists (has non-RTK file)", claude_dir.exists())
    check("non-RTK file preserved", non_rtk.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 9: uninstall (no --apply) still dry-run only
# ===================================================================

section("uninstall (no --apply) still dry-run")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["uninstall"], cwd=str(d))
    check("exits 0", r.returncode == 0, f"exit={r.returncode}")
    check("shows dry-run", "dry-run" in r.stdout.lower(),
          f"stdout: {r.stdout}")

    manifest = d / ".claude" / "teamkit" / "manifest.json"
    check("manifest still exists", manifest.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 10: uninstall --dry-run still dry-run only
# ===================================================================

section("uninstall --dry-run still dry-run")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["uninstall", "--dry-run"], cwd=str(d))
    check("exits 0", r.returncode == 0, f"exit={r.returncode}")
    check("shows dry-run", "dry-run" in r.stdout.lower(),
          f"stdout: {r.stdout}")

    manifest = d / ".claude" / "teamkit" / "manifest.json"
    check("manifest still exists", manifest.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 11: uninstall --apply with missing manifest
# ===================================================================

section("uninstall --apply with missing manifest")

d = make_temp_dir()
try:
    r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
    check("exits 1", r.returncode == 1, f"exit={r.returncode}")
    check("reports no manifest", "no manifest" in r.stderr.lower() or "manifest" in r.stderr.lower(),
          f"stderr: {r.stderr}")
finally:
    cleanup(d)


# ===================================================================
# Test 12: uninstall --apply with missing managed file on disk
# ===================================================================

section("uninstall --apply with missing managed file on disk")

d = make_temp_dir()
try:
    init_dir(d)
    # Delete one managed file before uninstall
    agent_file = d / ".claude" / "agents" / "team-coordinator.md"
    agent_file.unlink()

    r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
    check("exits 0", r.returncode == 0,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("still removes remaining files", "file(s) removed" in r.stdout,
          f"stdout: {r.stdout}")
finally:
    cleanup(d)


# ===================================================================
# Test 13: uninstall --apply --yes --backup combined
# ===================================================================

section("uninstall --apply --yes --backup combined")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["uninstall", "--apply", "--yes", "--backup"], cwd=str(d))
    check("exits 0", r.returncode == 0,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("reports files removed", "file(s) removed" in r.stdout,
          f"stdout: {r.stdout}")
    check("no confirmation prompt (implied --yes)",
          "[y/N]" not in r.stdout,
          f"stdout: {r.stdout}")

    manifest = d / ".claude" / "teamkit" / "manifest.json"
    check("manifest is gone", not manifest.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 14: stdin with empty input (EOF) without --yes aborts
# ===================================================================

section("stdin with empty input without --yes aborts")

d = make_temp_dir()
try:
    init_dir(d)
    # Empty stdin → input() returns "" → aborts with exit 0
    r = run(["uninstall", "--apply"], cwd=str(d), stdin="")
    check("exits 0 (abort is not error)", r.returncode == 0,
          f"exit={r.returncode}")
    check("reports aborted", "Aborted" in r.stdout or "aborted" in r.stdout.lower(),
          f"stdout: {r.stdout}")

    manifest = d / ".claude" / "teamkit" / "manifest.json"
    check("manifest still exists", manifest.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 15: uninstall --apply never touches ~/.claude/teams
# ===================================================================

section("uninstall --apply never touches ~/.claude/teams")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
    check("exits 0", r.returncode == 0,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("no mention of ~/.claude/teams in output",
          "~/.claude/teams" not in r.stdout and "~/.claude/teams" not in r.stderr,
          f"stdout or stderr mentions teams")
finally:
    cleanup(d)


# ===================================================================
# Summary
# ===================================================================

print(f"\n{'=' * 60}")
print(f"Tests: {PASSED} passed, {FAILED} failed, {PASSED + FAILED} total")
print(f"{'=' * 60}")

if FAILED:
    sys.exit(1)
else:
    print("All tests passed.")
    sys.exit(0)
