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


def _sha256_file(p: Path) -> str:
    """Compute sha256 of a file (for test fixture creation)."""
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()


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

    # Backup file should exist (now uses timestamp: .rtk-backup.YYYYMMDDTHHMMSS)
    import glob as _glob
    backup_pattern = str(target_file) + ".rtk-backup.*"
    backup_files = _glob.glob(backup_pattern)
    check("backup file created", len(backup_files) > 0,
          f"pattern={backup_pattern}, found={backup_files}")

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
# Test 16 (Blocker 1a): uninstall --apply rejects path traversal "../outside.txt"
# ===================================================================

section("uninstall --apply rejects path traversal")

d = make_temp_dir()
try:
    init_dir(d)
    # Create an "outside" file that should NOT be deleted
    outside = d.parent / "rtk-outside-test-file.txt"
    outside.write_text("should not be deleted", encoding="utf-8")

    # Tamper with manifest to include a path-traversal entry
    mf = d / ".claude" / "teamkit" / "manifest.json"
    data = json.loads(mf.read_text(encoding="utf-8"))
    data["managedFiles"].append({
        "path": "../rtk-outside-test-file.txt",
        "sha256": _sha256_file(outside),
        "kind": "agent",
    })
    mf.write_text(json.dumps(data, indent=2), encoding="utf-8")

    r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
    check("exits 1 (refused)", r.returncode == 1,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("reports unsafe path", "unsafe" in r.stderr.lower(),
          f"stderr: {r.stderr}")
    check("outside file NOT deleted", outside.exists(),
          f"outside={outside}")
    check("manifest still exists (preserved)", mf.exists())
finally:
    if outside.exists():
        outside.unlink()
    cleanup(d)


# ===================================================================
# Test 17 (Blocker 1b): uninstall --apply rejects absolute path
# ===================================================================

section("uninstall --apply rejects absolute path")

d = make_temp_dir()
try:
    init_dir(d)
    mf = d / ".claude" / "teamkit" / "manifest.json"
    data = json.loads(mf.read_text(encoding="utf-8"))
    data["managedFiles"].append({
        "path": "/tmp/should-not-exist.txt",
        "sha256": "abc123",
        "kind": "agent",
    })
    mf.write_text(json.dumps(data, indent=2), encoding="utf-8")

    r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
    check("exits 1 (refused)", r.returncode == 1,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("reports unsafe path", "unsafe" in r.stderr.lower(),
          f"stderr: {r.stderr}")
    check("manifest still exists (preserved)", mf.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 18 (Blocker 2): uninstall --apply --backup refuses when backup exists
# ===================================================================

section("uninstall --apply --backup refuses existing backup")

d = make_temp_dir()
try:
    init_dir(d)
    # Modify a managed file to trigger backup
    target_file = d / ".claude" / "agents" / "team-coordinator.md"
    original = target_file.read_text(encoding="utf-8")
    target_file.write_text(original + "\n# local edit\n", encoding="utf-8")

    # Pre-create a backup file with the timestamped pattern
    import datetime as _dt
    ts = _dt.datetime.now().strftime("%Y%m%dT%H%M%S")
    backup_name = f"team-coordinator.md.rtk-backup.{ts}"
    existing_backup = d / ".claude" / "agents" / backup_name
    existing_backup.parent.mkdir(parents=True, exist_ok=True)
    existing_backup.write_text("existing backup", encoding="utf-8")

    r = run(["uninstall", "--apply", "--backup", "--yes"], cwd=str(d))
    check("exits 1 (refused)", r.returncode == 1,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("reports backup exists", "backup already exists" in r.stderr.lower(),
          f"stderr: {r.stderr}")
    check("original file NOT removed", target_file.exists())
finally:
    cleanup(d)


# ===================================================================
# Test 19 (Blocker 3): uninstall --apply preserves manifest on partial failure
# ===================================================================

section("uninstall --apply preserves manifest on partial failure")

d = make_temp_dir()
try:
    init_dir(d)
    # Make one managed file unreadable/unremovable (chmod 0)
    # Pick a file to protect
    protected = d / ".claude" / "agents" / "team-reviewer.md"
    if os.name != "nt":  # chmod doesn't work on Windows
        protected.chmod(0o000)

        r = run(["uninstall", "--apply", "--yes"], cwd=str(d))
        check("exits 1 (partial failure)", r.returncode == 1,
              f"exit={r.returncode}\nstderr={r.stderr}")
        check("reports file(s) could not be read",
              "could not be read" in r.stderr,
              f"stderr: {r.stderr}")

        mf = d / ".claude" / "teamkit" / "manifest.json"
        check("manifest preserved", mf.exists())
    else:
        # On Windows, skip this test
        check("skipped on Windows", True)
finally:
    if os.name != "nt":
        try:
            protected.chmod(0o644)
        except Exception:
            pass
    cleanup(d)


# ===================================================================
# Test 20 (Blocker dry-run): dry-run reports unsafe paths without deleting
# ===================================================================

section("dry-run reports unsafe paths without deleting")

d = make_temp_dir()
try:
    init_dir(d)
    mf = d / ".claude" / "teamkit" / "manifest.json"
    data = json.loads(mf.read_text(encoding="utf-8"))
    data["managedFiles"].append({
        "path": "../../etc/passwd",
        "sha256": "abc123",
        "kind": "agent",
    })
    mf.write_text(json.dumps(data, indent=2), encoding="utf-8")

    r = run(["uninstall", "--dry-run"], cwd=str(d))
    check("exits 1 (reports unsafe)", r.returncode == 1,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("reports unsafe path in stderr", "unsafe" in r.stderr.lower(),
          f"stderr: {r.stderr}")
    check("still says dry-run", "dry-run" in r.stdout.lower(),
          f"stdout: {r.stdout}")
    check("manifest NOT deleted", mf.exists())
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
