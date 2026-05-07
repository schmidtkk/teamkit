#!/usr/bin/env python3
"""
Tests for Stage G — MVP Hardening + Dogfooding + Release Readiness

Tests:
  - init --dry-run behavior
  - init conflict detection (G2)
  - bin/teamkit wrapper (G3)
  - docs existence (G4, G5)

Run with:
  python3 tests/test_teamkit_g.py

No external dependencies — stdlib only.
Exit code: 0 = all pass, 1 = failures found.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Project root, CLI, and bin wrapper paths
# ---------------------------------------------------------------------------

ROOT = Path(__file__).parent.parent
PLUGIN_ROOT = ROOT / "plugins" / "teamkit-plugin"
CLI = PLUGIN_ROOT / "src" / "teamkit.py"
BIN = ROOT / "bin" / "teamkit"

# ---------------------------------------------------------------------------
# Minimal test harness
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


def run_bin(args: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(BIN)] + args,
        capture_output=True,
        text=True,
        cwd=cwd,
    )


def make_temp_dir() -> Path:
    return Path(tempfile.mkdtemp())


def cleanup(d: Path) -> None:
    shutil.rmtree(d, ignore_errors=True)


def init_dir(d: Path) -> None:
    r = run(["init", "default"], cwd=str(d))
    if r.returncode != 0:
        raise RuntimeError(f"init failed:\n{r.stderr}")


# ---------------------------------------------------------------------------
# G1: init --dry-run — basic behavior
# ---------------------------------------------------------------------------

section("G1: init --dry-run — clean target")

d = make_temp_dir()
try:
    r = run(["init", "default", "--dry-run"], cwd=str(d))
    check("dry-run exits 0 on clean target", r.returncode == 0, r.stderr)
    check("dry-run says 'dry-run'", "dry-run" in r.stdout.lower())
    check("dry-run says no files modified", "no files were modified" in r.stdout.lower(),
          f"stdout: {r.stdout}")
    check("dry-run lists team-coordinator.md", "team-coordinator.md" in r.stdout)
    check("dry-run lists team-implementer.md", "team-implementer.md" in r.stdout)
    check("dry-run lists team-reviewer.md", "team-reviewer.md" in r.stdout)
    check("dry-run lists team-tester.md", "team-tester.md" in r.stdout)
    check("dry-run lists TEAM_PROCESS.md", "TEAM_PROCESS.md" in r.stdout)
    check("dry-run lists manifest.json path", "manifest.json" in r.stdout)
    check("dry-run shows CREATE for all files", r.stdout.count("CREATE") >= 5,
          f"CREATE count={r.stdout.count('CREATE')}")

    # Verify no files were actually written
    check("dry-run wrote no .claude/ directory",
          not (d / ".claude").exists(),
          ".claude/ was created despite dry-run")
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# G1: init --dry-run — with conflicts (exits 1)
# ---------------------------------------------------------------------------

section("G1: init --dry-run — conflict detection")

d = make_temp_dir()
try:
    # Place a single pre-existing file to trigger conflict
    agents = d / ".claude" / "agents"
    agents.mkdir(parents=True)
    (agents / "team-reviewer.md").write_text("# existing", encoding="utf-8")

    r = run(["init", "default", "--dry-run"], cwd=str(d))
    check("dry-run exits 1 when conflict exists", r.returncode == 1,
          f"exit={r.returncode}")
    check("dry-run reports CONFLICT keyword", "CONFLICT" in r.stdout,
          f"stdout: {r.stdout}")
    check("dry-run mentions team-reviewer.md as conflict",
          "team-reviewer.md" in r.stdout)
    check("dry-run says no files modified even on conflict",
          "no files were modified" in r.stdout.lower())
    check("dry-run mentions --force", "--force" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# G1: init --dry-run — manifest conflict
# ---------------------------------------------------------------------------

section("G1: init --dry-run — manifest conflict only")

d = make_temp_dir()
try:
    # Pre-existing manifest (e.g. previous RTK install partially removed)
    manifest_dir = d / ".claude" / "teamkit"
    manifest_dir.mkdir(parents=True)
    (manifest_dir / "manifest.json").write_text("{}", encoding="utf-8")

    r = run(["init", "default", "--dry-run"], cwd=str(d))
    check("dry-run exits 1 when only manifest exists", r.returncode == 1,
          f"exit={r.returncode}")
    check("dry-run lists manifest.json as CONFLICT", "manifest.json" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# G1: init --dry-run — --force overrides conflict in dry-run
# ---------------------------------------------------------------------------

section("G1: init --dry-run --force — overrides conflict")

d = make_temp_dir()
try:
    init_dir(d)
    r = run(["init", "default", "--dry-run", "--force"], cwd=str(d))
    check("dry-run --force exits 0 even with conflicts", r.returncode == 0, r.stderr)
    check("dry-run --force shows OVERWRITE", "OVERWRITE" in r.stdout,
          f"stdout: {r.stdout}")
    check("dry-run --force says no files modified",
          "no files were modified" in r.stdout.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# G2: init conflict detection — pre-existing agent file (no manifest) blocks
# ---------------------------------------------------------------------------

section("G2: conflict detection — agent file exists without manifest")

d = make_temp_dir()
try:
    agents = d / ".claude" / "agents"
    agents.mkdir(parents=True)
    (agents / "team-coordinator.md").write_text("# existing", encoding="utf-8")

    r = run(["init", "default"], cwd=str(d))
    check("init exits 1 when agent file exists (no manifest)", r.returncode == 1,
          f"exit={r.returncode}")
    check("error mentions team-coordinator.md", "team-coordinator.md" in r.stderr)
    check("error mentions --force", "--force" in r.stderr)

    # Verify NO partial files were copied
    check("no additional agents were copied despite conflict",
          len(list(agents.glob("team-*.md"))) == 1,
          f"found {len(list(agents.glob('team-*.md')))} files")
    check("manifest was not written",
          not (d / ".claude" / "teamkit" / "manifest.json").exists())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# G2: conflict detection — all 5 managed files checked
# ---------------------------------------------------------------------------

section("G2: conflict detection — all managed target paths checked")

d = make_temp_dir()
try:
    # Place a process file (not an agent) to trigger conflict
    process_dir = d / ".claude" / "teamkit" / "process"
    process_dir.mkdir(parents=True)
    (process_dir / "TEAM_PROCESS.md").write_text("# existing", encoding="utf-8")

    r = run(["init", "default"], cwd=str(d))
    check("init blocked by pre-existing TEAM_PROCESS.md", r.returncode == 1,
          f"exit={r.returncode}")
    check("error mentions TEAM_PROCESS.md", "TEAM_PROCESS.md" in r.stderr)

    # No agents should have been copied
    agents_dir = d / ".claude" / "agents"
    check("no agent files were copied after conflict",
          not agents_dir.exists() or len(list(agents_dir.glob("team-*.md"))) == 0)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# G2: --force overwrites all conflicting files
# ---------------------------------------------------------------------------

section("G2: --force overwrites all conflicts")

d = make_temp_dir()
try:
    init_dir(d)
    # Modify one file to confirm --force overwrites it
    coord = d / ".claude" / "agents" / "team-coordinator.md"
    coord.write_text("# replaced content", encoding="utf-8")

    r = run(["init", "default", "--force"], cwd=str(d))
    check("init --force exits 0 with conflicts", r.returncode == 0, r.stderr)
    check("WARNING about --force shown", "WARNING" in r.stdout or "force" in r.stdout.lower())

    # Content should be restored
    restored = coord.read_text(encoding="utf-8")
    check("--force restores overwritten file content",
          "# replaced content" not in restored)
    check("--force installed file is non-trivially long", len(restored) > 50)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# G2: --force does not delete unmanaged files
# ---------------------------------------------------------------------------

section("G2: --force does not delete unmanaged files")

d = make_temp_dir()
try:
    init_dir(d)
    # Place an unmanaged file in .claude/agents/
    unmanaged = d / ".claude" / "agents" / "my-custom-agent.md"
    unmanaged.write_text("# my custom agent", encoding="utf-8")

    r = run(["init", "default", "--force"], cwd=str(d))
    check("--force succeeds", r.returncode == 0, r.stderr)
    check("unmanaged file still exists after --force", unmanaged.exists(),
          "unmanaged file was deleted")
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# G3: bin/teamkit wrapper
# ---------------------------------------------------------------------------

section("G3: bin/teamkit wrapper — existence and permissions")

check("bin/teamkit exists", BIN.exists())
check("bin/teamkit is a file", BIN.is_file())
check("bin/teamkit is executable", BIN.stat().st_mode & 0o111 != 0,
      f"mode={oct(BIN.stat().st_mode)}")

section("G3: bin/teamkit wrapper — --help")

r = run_bin(["--help"])
check("bin/teamkit --help exits 0", r.returncode == 0, r.stderr)
check("bin/teamkit --help mentions init", "init" in r.stdout)
check("bin/teamkit --help mentions validate", "validate" in r.stdout)
check("bin/teamkit --help mentions spawn-prompt", "spawn-prompt" in r.stdout)

section("G3: bin/teamkit wrapper — init default in temp dir")

d = make_temp_dir()
try:
    r = run_bin(["--target-dir", str(d), "init", "default"])
    check("bin/teamkit init default exits 0", r.returncode == 0, r.stderr)
    check("bin/teamkit init installed team-coordinator.md",
          (d / ".claude" / "agents" / "team-coordinator.md").exists())
    check("bin/teamkit init wrote manifest.json",
          (d / ".claude" / "teamkit" / "manifest.json").exists())
finally:
    cleanup(d)

section("G3: bin/teamkit wrapper — dry-run")

d = make_temp_dir()
try:
    r = run_bin(["--target-dir", str(d), "init", "default", "--dry-run"])
    check("bin/teamkit dry-run exits 0", r.returncode == 0, r.stderr)
    check("bin/teamkit dry-run writes no files", not (d / ".claude").exists())
    check("bin/teamkit dry-run output matches CLI",
          "dry-run" in r.stdout.lower() and "no files were modified" in r.stdout.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# G4/G5: Documentation files exist
# ---------------------------------------------------------------------------

section("G4/G5: Documentation files")

check("docs/product/example-walkthrough.md exists",
      (ROOT / "docs" / "product" / "example-walkthrough.md").exists())
check("docs/product/release-checklist.md exists",
      (ROOT / "docs" / "product" / "release-checklist.md").exists())

walkthrough = (ROOT / "docs" / "product" / "example-walkthrough.md").read_text(encoding="utf-8")
check("walkthrough mentions bin/teamkit", "bin/teamkit" in walkthrough)
check("walkthrough shows init --dry-run command", "init default --dry-run" in walkthrough)
check("walkthrough shows spawn-prompt", "spawn-prompt" in walkthrough)
check("walkthrough mentions process contract", "TEAM_PROCESS.md" in walkthrough)
check("walkthrough states RTK does not write ~/.claude/teams",
      "~/.claude/teams" in walkthrough)
check("walkthrough covers all 5 installed files",
      ".claude/teamkit/manifest.json" in walkthrough)

checklist = (ROOT / "docs" / "product" / "release-checklist.md").read_text(encoding="utf-8")
check("checklist mentions security scan command", "find ." in checklist)
check("checklist mentions upgrade --apply not implemented",
      "--apply" in checklist)
check("checklist covers known limitations section", "Known Limitations" in checklist)

# ---------------------------------------------------------------------------
# Security: no secrets scan
# ---------------------------------------------------------------------------

section("Security: no secrets in tracked files")

import subprocess as _sp
result = _sp.run(
    ["find", ".", "-maxdepth", "4",
     "(", "-name", ".env*", "-o", "-name", "*token*",
     "-o", "-name", "*secret*", "-o", "-name", "id_rsa*", "-o", "-name", "*.pem", ")",
     "-not", "-path", "*/.git/*",
     "-not", "-path", "*/node_modules/*",
     "-print"],
    cwd=str(ROOT),
    capture_output=True,
    text=True,
)
found = result.stdout.strip()
check("no secret files found in repo", not found, f"found: {found}")

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")

sys.exit(0 if FAILED == 0 else 1)
