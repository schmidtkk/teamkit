#!/usr/bin/env python3
"""
Tests for Stage E — Minimal CLI (init, validate, spawn-prompt)

Run with:
  python3 tests/test_teamkit_cli.py

No external dependencies — stdlib only.
Exit code: 0 = all pass, 1 = failures found.
"""

from __future__ import annotations

import json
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
TEMPLATES_AGENTS = PLUGIN_ROOT / "templates" / "default" / "agents"
TEMPLATES_PROCESS = PLUGIN_ROOT / "templates" / "default" / "process"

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
    import shutil
    shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------------------
# File existence
# ---------------------------------------------------------------------------

section("File existence")

check("src/teamkit.py exists", CLI.exists())
check("templates/default/agents/ exists", TEMPLATES_AGENTS.is_dir())
check("templates/default/process/ exists", TEMPLATES_PROCESS.is_dir())
check("templates/default/agents has 4 team-*.md files",
      len(list(TEMPLATES_AGENTS.glob("team-*.md"))) == 4,
      f"found: {[f.name for f in TEMPLATES_AGENTS.glob('team-*.md')]}")

# ---------------------------------------------------------------------------
# CLI --help and no-command behavior
# ---------------------------------------------------------------------------

section("CLI help")

r = run(["--help"])
check("--help exits 0", r.returncode == 0, f"exit={r.returncode}")
check("--help mentions init", "init" in r.stdout)
check("--help mentions validate", "validate" in r.stdout)
check("--help mentions spawn-prompt", "spawn-prompt" in r.stdout)
check("--help output does not mention ~/.claude/teams",
      "~/.claude/teams" not in r.stdout or "never" in r.stdout.lower())

r = run([])
check("no command exits 0 (prints help)", r.returncode == 0)

# ---------------------------------------------------------------------------
# init default — basic success
# ---------------------------------------------------------------------------

section("init default — basic install")

d = make_temp_dir()
try:
    r = run(["init", "default"], cwd=str(d))
    check("init exits 0", r.returncode == 0, r.stderr)
    check("init mentions team-coordinator", "team-coordinator.md" in r.stdout)
    check("init mentions TEAM_PROCESS.md", "TEAM_PROCESS.md" in r.stdout)
    check("init mentions manifest", "manifest.json" in r.stdout)

    # Verify installed files
    agents_dir = d / ".claude" / "agents"
    process_dir = d / ".claude" / "teamkit" / "process"
    manifest_path = d / ".claude" / "teamkit" / "manifest.json"

    check(".claude/agents/ created", agents_dir.is_dir())
    check(".claude/teamkit/process/ created", process_dir.is_dir())
    check(".claude/teamkit/manifest.json created", manifest_path.exists())

    check("team-coordinator.md installed", (agents_dir / "team-coordinator.md").exists())
    check("team-implementer.md installed", (agents_dir / "team-implementer.md").exists())
    check("team-reviewer.md installed", (agents_dir / "team-reviewer.md").exists())
    check("team-tester.md installed", (agents_dir / "team-tester.md").exists())
    check("TEAM_PROCESS.md installed", (process_dir / "TEAM_PROCESS.md").exists())

    # Verify content of installed agents matches source templates
    for name in ("team-coordinator.md", "team-implementer.md",
                 "team-reviewer.md", "team-tester.md"):
        src_content = (TEMPLATES_AGENTS / name).read_text(encoding="utf-8")
        dst_content = (agents_dir / name).read_text(encoding="utf-8")
        check(f"{name} content matches source template", src_content == dst_content)

finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# init default — manifest structure
# ---------------------------------------------------------------------------

section("init default — manifest structure")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    manifest_path = d / ".claude" / "teamkit" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    check("manifest has schemaVersion", "schemaVersion" in manifest)
    check("manifest schemaVersion is 1.0.0", manifest.get("schemaVersion") == "1.0.0")
    check("manifest has rtkVersion", "rtkVersion" in manifest)
    check("manifest has template.name", manifest.get("template", {}).get("name") == "default")
    check("manifest has template.version", "version" in manifest.get("template", {}))
    check("manifest has installedAt", "installedAt" in manifest)
    check("manifest has managedFiles", isinstance(manifest.get("managedFiles"), list))

    mf = manifest.get("managedFiles", [])
    check("manifest has 6 managedFiles", len(mf) == 6, f"got {len(mf)}")
    paths = {e.get("path") for e in mf if isinstance(e, dict)}
    check(
        "manifest tracks team.config.json",
        ".claude/teamkit/team.config.json" in paths,
        f"paths={sorted(paths)}",
    )

    # All required fields present in each managed file
    required = {"path", "kind", "sourceTemplate", "templateVersion", "sha256", "installedAt"}
    for entry in mf:
        missing = required - set(entry.keys())
        check(
            f"managedFile {entry.get('path','?')} has all required fields",
            not missing,
            f"missing: {missing}",
        )

    # sha256 pattern
    import re
    sha256_re = re.compile(r"^[0-9a-f]{64}$")
    for entry in mf:
        sha = entry.get("sha256", "")
        check(
            f"managedFile {Path(entry.get('path','?')).name} sha256 is valid",
            bool(sha256_re.match(sha)),
            f"sha256={sha!r}",
        )

    # kinds
    kinds = {e["kind"] for e in mf}
    check("manifest contains agent-template kind", "agent-template" in kinds)
    check("manifest contains process-contract kind", "process-contract" in kinds)

    # SHA-256 correctness — verify installed file matches recorded sha256
    import hashlib
    for entry in mf:
        installed = d / entry["path"]
        if installed.exists():
            actual = hashlib.sha256(installed.read_bytes()).hexdigest()
            check(
                f"sha256 matches installed content for {Path(entry['path']).name}",
                actual == entry["sha256"],
                f"expected {entry['sha256']}, got {actual}",
            )

finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# init default — --force flag
# ---------------------------------------------------------------------------

section("init default — --force flag")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    # Second init without --force should fail
    r = run(["init", "default"], cwd=str(d))
    check("second init without --force fails", r.returncode != 0,
          "expected non-zero exit code")
    check("second init error mentions --force", "--force" in r.stderr)

    # Second init with --force should succeed
    r = run(["init", "default", "--force"], cwd=str(d))
    check("second init with --force exits 0", r.returncode == 0, r.stderr)

finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# init — unknown template
# ---------------------------------------------------------------------------

section("init — unknown template name")

d = make_temp_dir()
try:
    r = run(["init", "enterprise"], cwd=str(d))
    check("init unknown template exits non-zero", r.returncode != 0)
    check("init unknown template reports error", "enterprise" in r.stderr)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — installed templates pass
# ---------------------------------------------------------------------------

section("validate — installed templates pass")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    r = run(["validate"], cwd=str(d))
    check("validate exits 0 after clean init", r.returncode == 0, r.stdout + r.stderr)
    # New validate outputs: 4 agent OKs + manifest OK + 5 sha256 OKs + process OK = 11
    check("validate reports OK for agent files", "team-coordinator.md" in r.stdout)
    check("validate shows team-coordinator.md", "team-coordinator.md" in r.stdout)
    check("validate shows team-reviewer.md", "team-reviewer.md" in r.stdout)
    check("validate reports manifest OK", "manifest.json" in r.stdout)
    check("validate reports sha256 checks", "sha256 OK" in r.stdout)
    check("validate reports process contract OK", "process contract" in r.stdout)
    check("validate final summary says valid", "valid" in r.stdout.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — corrupted frontmatter fails
# ---------------------------------------------------------------------------

section("validate — corrupted frontmatter detected")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    # Corrupt one file by stripping the frontmatter
    bad_file = d / ".claude" / "agents" / "team-coordinator.md"
    bad_file.write_text("# No frontmatter here\nJust body text.", encoding="utf-8")
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 with corrupted file", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate reports ERROR for corrupted file",
          "ERROR" in r.stdout or "error" in r.stdout.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — missing manifest
# ---------------------------------------------------------------------------

section("validate — missing manifest")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    (d / ".claude" / "teamkit" / "manifest.json").unlink()
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 when manifest missing", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions manifest.json",
          "manifest.json" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — invalid manifest JSON
# ---------------------------------------------------------------------------

section("validate — invalid manifest JSON")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    (d / ".claude" / "teamkit" / "manifest.json").write_text("not json", encoding="utf-8")
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 with invalid manifest JSON", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate reports JSON error", "JSON" in r.stdout or "json" in r.stdout.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — missing process contract
# ---------------------------------------------------------------------------

section("validate — missing process contract")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    (d / ".claude" / "teamkit" / "process" / "TEAM_PROCESS.md").unlink()
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 with missing process contract", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions process contract",
          "process contract" in r.stdout or "TEAM_PROCESS" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — missing managed file
# ---------------------------------------------------------------------------

section("validate — missing managed file")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    (d / ".claude" / "agents" / "team-tester.md").unlink()
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 with missing managed file", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions team-tester.md",
          "team-tester.md" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — sha256 drift
# ---------------------------------------------------------------------------

section("validate — sha256 drift / file tampered")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    reviewer = d / ".claude" / "agents" / "team-reviewer.md"
    reviewer.write_text(
        reviewer.read_text(encoding="utf-8") + "\n# tampered\n",
        encoding="utf-8",
    )
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 with sha256 drift", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions sha256 mismatch",
          "sha256 mismatch" in r.stdout or "sha256" in r.stdout.lower())
    check("validate mentions team-reviewer.md in sha256 error",
          "team-reviewer.md" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — malformed managedFiles: not a list
# ---------------------------------------------------------------------------

section("validate — managedFiles not a list")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    mp = d / ".claude" / "teamkit" / "manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["managedFiles"] = {"bad": "dict"}
    mp.write_text(json.dumps(m), encoding="utf-8")
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 when managedFiles is not a list", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions managedFiles type",
          "managedFiles" in r.stdout and ("list" in r.stdout or "ERROR" in r.stdout))
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — malformed managedFiles: entry not a dict
# ---------------------------------------------------------------------------

section("validate — managedFiles entry not a dict")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    mp = d / ".claude" / "teamkit" / "manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["managedFiles"] = ["not_a_dict"]
    mp.write_text(json.dumps(m), encoding="utf-8")
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 when managedFiles entry is not a dict", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions object/dict for entry",
          "ERROR" in r.stdout and ("object" in r.stdout or "dict" in r.stdout.lower()))
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — malformed managedFiles: entry missing path
# ---------------------------------------------------------------------------

section("validate — managedFiles entry missing path")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    mp = d / ".claude" / "teamkit" / "manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["managedFiles"] = [{"sha256": "abc", "kind": "agent-template"}]
    mp.write_text(json.dumps(m), encoding="utf-8")
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 when entry missing path", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions missing path field",
          "path" in r.stdout and "ERROR" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — malformed managedFiles: entry path not a string
# ---------------------------------------------------------------------------

section("validate — managedFiles entry path not a string")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    mp = d / ".claude" / "teamkit" / "manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["managedFiles"] = [{"path": 42, "sha256": "abc"}]
    mp.write_text(json.dumps(m), encoding="utf-8")
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 when path is not a string", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions path type",
          "path" in r.stdout and "ERROR" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — malformed managedFiles: entry missing sha256
# ---------------------------------------------------------------------------

section("validate — managedFiles entry missing sha256")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    mp = d / ".claude" / "teamkit" / "manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["managedFiles"] = [{"path": ".claude/agents/team-coordinator.md"}]
    mp.write_text(json.dumps(m), encoding="utf-8")
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 when entry missing sha256", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions sha256 field",
          "sha256" in r.stdout and "ERROR" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — path traversal: absolute path in managedFiles
# ---------------------------------------------------------------------------

section("validate — path traversal: absolute path")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    mp = d / ".claude" / "teamkit" / "manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["managedFiles"] = [{"path": "/etc/passwd", "sha256": "abc"}]
    mp.write_text(json.dumps(m), encoding="utf-8")
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 for absolute path in managedFiles", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions absolute or relative",
          "ERROR" in r.stdout and ("absolute" in r.stdout or "relative" in r.stdout))
    check("validate does not read /etc/passwd",
          "/etc/passwd" not in r.stdout or "ERROR" in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — path traversal: '..' in managedFiles path
# ---------------------------------------------------------------------------

section("validate — path traversal: .. in path")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    mp = d / ".claude" / "teamkit" / "manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["managedFiles"] = [{"path": "../../etc/passwd", "sha256": "abc"}]
    mp.write_text(json.dumps(m), encoding="utf-8")
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 for .. path in managedFiles", r.returncode == 1,
          f"exit={r.returncode}")
    check("validate ERROR mentions ..",
          "ERROR" in r.stdout and ".." in r.stdout)
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# validate — no installation
# ---------------------------------------------------------------------------

section("validate — no installation")

d = make_temp_dir()
try:
    r = run(["validate"], cwd=str(d))
    check("validate exits 1 when not initialized", r.returncode == 1,
          f"exit={r.returncode}\nstderr={r.stderr}")
    check("validate mentions init when not initialized",
          "init" in r.stderr.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# spawn-prompt — after init
# ---------------------------------------------------------------------------

section("spawn-prompt — after init")

d = make_temp_dir()
try:
    run(["init", "default"], cwd=str(d))
    r = run(["spawn-prompt"], cwd=str(d))
    check("spawn-prompt exits 0", r.returncode == 0, r.stderr)
    check("spawn-prompt mentions team-coordinator", "team-coordinator" in r.stdout)
    check("spawn-prompt mentions team-implementer", "team-implementer" in r.stdout)
    check("spawn-prompt mentions team-reviewer", "team-reviewer" in r.stdout)
    check("spawn-prompt mentions team-tester", "team-tester" in r.stdout)
    check("spawn-prompt mentions process contract", "TEAM_PROCESS.md" in r.stdout)
    check("spawn-prompt does not mention docs/memory/status.md",
          "docs/memory/status.md" not in r.stdout)
    check("spawn-prompt mentions CLAUDE.md", "CLAUDE.md" in r.stdout)
    check("spawn-prompt mentions AGENTS.md", "AGENTS.md" in r.stdout)
    check("spawn-prompt mentions README.md", "README.md" in r.stdout)
    check("spawn-prompt has repository context placeholder",
          "Repository context to fill in" in r.stdout)
    check("spawn-prompt has language/framework field",
          "Main language/framework" in r.stdout)
    check("spawn-prompt has test command field", "Test command" in r.stdout)
    check("spawn-prompt does not claim ownership of ~/.claude/teams",
          "~/.claude/teams" not in r.stdout or "Do not read" in r.stdout)
    check("spawn-prompt mentions git repo readiness",
          "git repo" in r.stdout)
    check("spawn-prompt mentions diff-based evidence",
          "diff-based evidence" in r.stdout)
    check("spawn-prompt mentions test/build commands readiness",
          "test/build commands" in r.stdout)
    check("spawn-prompt mentions dependencies readiness",
          "dependencies" in r.stdout)
    check("spawn-prompt output is non-trivially long", len(r.stdout) > 200,
          f"only {len(r.stdout)} chars")
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# spawn-prompt — no installation
# ---------------------------------------------------------------------------

section("spawn-prompt — no installation")

d = make_temp_dir()
try:
    r = run(["spawn-prompt"], cwd=str(d))
    check("spawn-prompt exits 1 when not initialized", r.returncode == 1,
          f"exit={r.returncode}")
    check("spawn-prompt mentions init when not initialized",
          "init" in r.stderr.lower())
finally:
    cleanup(d)

# ---------------------------------------------------------------------------
# --target-dir flag
# ---------------------------------------------------------------------------

section("--target-dir flag")

outer = make_temp_dir()
inner = outer / "my-repo"
inner.mkdir()
try:
    # Run from outer dir, targeting inner dir
    r = run(["--target-dir", str(inner), "init", "default"])
    check("--target-dir init exits 0", r.returncode == 0, r.stderr)
    check("--target-dir creates files in target",
          (inner / ".claude" / "agents" / "team-coordinator.md").exists())

    r = run(["--target-dir", str(inner), "validate"])
    check("--target-dir validate exits 0", r.returncode == 0, r.stdout + r.stderr)

    r = run(["--target-dir", str(inner), "spawn-prompt"])
    check("--target-dir spawn-prompt exits 0", r.returncode == 0, r.stderr)
finally:
    cleanup(outer)

# ---------------------------------------------------------------------------
# validate-run — thin wrapper over src/validate_run_bundle.py
# ---------------------------------------------------------------------------

RUN_FIXTURES = ROOT / "tests" / "run_bundle_fixtures"

section("validate-run — valid bundle exits 0")
r = run(["validate-run", str(RUN_FIXTURES / "valid_good_run")])
check("validate-run valid_good_run exits 0", r.returncode == 0,
      f"stdout={r.stdout}\nstderr={r.stderr}")
check("validate-run valid_good_run prints 'Run bundle valid'",
      "Run bundle valid" in r.stdout, r.stdout)

section("validate-run — missing intent card fails")
r = run(["validate-run", str(RUN_FIXTURES / "missing_intent_card")])
check("validate-run missing_intent_card exits 1", r.returncode == 1,
      f"stdout={r.stdout}\nstderr={r.stderr}")
combined = r.stdout + r.stderr
check("validate-run missing_intent_card mentions intent + missing",
      "intent" in combined and "missing" in combined,
      combined)

section("validate-run — forbidden file drift exits 1 (gate fail)")
r = run(["validate-run", str(RUN_FIXTURES / "forbidden_file_drift")])
check("validate-run forbidden_file_drift exits 1", r.returncode == 1,
      r.stdout + r.stderr)
check(
    "validate-run forbidden_file_drift reports gate fail",
    "status=fail" in (r.stdout + r.stderr) or "scope-drift" in (r.stdout + r.stderr),
    r.stdout + r.stderr,
)

section("validate-run — missing PATH argument fails with usage")
r = run(["validate-run"])
check("validate-run with no PATH exits 2", r.returncode == 2,
      f"stdout={r.stdout}\nstderr={r.stderr}")
check(
    "validate-run with no PATH prints usage",
    "usage" in (r.stdout + r.stderr).lower()
    or "required" in (r.stdout + r.stderr).lower(),
    r.stdout + r.stderr,
)

section("validate-run — nonexistent path fails clearly")
r = run(["validate-run", "/nonexistent/abc/xyz"])
check("validate-run nonexistent path exits 2", r.returncode == 2,
      f"stdout={r.stdout}\nstderr={r.stderr}")
check(
    "validate-run nonexistent path mentions 'not found'",
    "not found" in (r.stdout + r.stderr).lower(),
    r.stdout + r.stderr,
)

section("validate-run — points at file (not dir) fails")
tmp_file = make_temp_dir() / "run.json"
tmp_file.parent.mkdir(parents=True, exist_ok=True)
tmp_file.write_text("{}", encoding="utf-8")
r = run(["validate-run", str(tmp_file)])
check("validate-run on a file exits 2", r.returncode == 2, r.stderr)
cleanup(tmp_file.parent)


# ---------------------------------------------------------------------------
# score-run — thin wrapper over src/explainability_score.py
# ---------------------------------------------------------------------------

section("score-run — valid bundle exits 0 with merge_ready")
r = run(["score-run", str(RUN_FIXTURES / "valid_good_run")])
check("score-run valid_good_run exits 0", r.returncode == 0,
      f"stdout={r.stdout}\nstderr={r.stderr}")
check("score-run prints 'Suggested status'",
      "Suggested status" in r.stdout, r.stdout)
check("score-run valid_good_run suggests merge_ready",
      "merge_ready" in r.stdout, r.stdout)

section("score-run — missing intent suggests blocked_by_missing_cards")
r = run(["score-run", str(RUN_FIXTURES / "missing_intent_card")])
check("score-run missing_intent_card exits 0 (score always succeeds)",
      r.returncode == 0, f"stdout={r.stdout}\nstderr={r.stderr}")
check(
    "score-run missing_intent_card reports blocked_by_missing_cards",
    "blocked_by_missing_cards" in r.stdout, r.stdout,
)

section("score-run — forbidden file drift suggests blocked_by_drift")
r = run(["score-run", str(RUN_FIXTURES / "forbidden_file_drift")])
check("score-run forbidden_file_drift exits 0", r.returncode == 0,
      f"stdout={r.stdout}\nstderr={r.stderr}")
check("score-run forbidden_file_drift suggests blocked_by_drift",
      "blocked_by_drift" in r.stdout, r.stdout)

section("score-run — missing PATH argument fails with usage")
r = run(["score-run"])
check("score-run with no PATH exits 2", r.returncode == 2,
      f"stdout={r.stdout}\nstderr={r.stderr}")

section("score-run — nonexistent path fails clearly")
r = run(["score-run", "/nonexistent/abc/xyz"])
check("score-run nonexistent path exits 2", r.returncode == 2,
      r.stdout + r.stderr)
check(
    "score-run nonexistent path mentions 'not found'",
    "not found" in (r.stdout + r.stderr).lower(),
    r.stdout + r.stderr,
)


# ---------------------------------------------------------------------------
# adapter-check — harness compatibility levels
# ---------------------------------------------------------------------------

section("adapter-check — valid_good_run reports Level 3 (events.jsonl, no links)")
r = run(["adapter-check", str(RUN_FIXTURES / "valid_good_run")])
check("adapter-check valid_good_run exits 0", r.returncode == 0,
      f"stdout={r.stdout}\nstderr={r.stderr}")
check("adapter-check valid_good_run reports Level 3",
      "Level 3 Event compatible" in r.stdout, r.stdout)
check("adapter-check valid_good_run shows Level 0..3 satisfied",
      r.stdout.count("+ Level") == 4, r.stdout)
check("adapter-check valid_good_run shows missing for Level 4",
      "To reach Level 4" in r.stdout, r.stdout)

section("adapter-check — panel_compatible_run reports Level 4")
r = run(["adapter-check", str(RUN_FIXTURES / "panel_compatible_run")])
check("adapter-check panel_compatible_run exits 0", r.returncode == 0,
      f"stdout={r.stdout}\nstderr={r.stderr}")
check("adapter-check panel_compatible_run reports Level 4",
      "Level 4 Panel compatible" in r.stdout, r.stdout)
check("adapter-check panel_compatible_run shows all 5 levels satisfied",
      r.stdout.count("+ Level") == 5, r.stdout)

section("adapter-check — missing_intent_card stays at Level 0")
r = run(["adapter-check", str(RUN_FIXTURES / "missing_intent_card")])
check("adapter-check missing_intent_card exits 0", r.returncode == 0,
      f"stdout={r.stdout}\nstderr={r.stderr}")
check("adapter-check missing_intent_card reports Level 0",
      "Level 0 Manual compatible" in r.stdout, r.stdout)
check("adapter-check missing_intent_card explains missing intent",
      "intent" in r.stdout, r.stdout)

section("adapter-check — invalid_card_schema does not crash, reports clearly")
r = run(["adapter-check", str(RUN_FIXTURES / "invalid_card_schema")])
check("adapter-check invalid_card_schema exits 0", r.returncode == 0,
      f"stdout={r.stdout}\nstderr={r.stderr}")
check("adapter-check invalid_card_schema reports Level 0",
      "Level 0 Manual compatible" in r.stdout, r.stdout)
check(
    "adapter-check invalid_card_schema explains unknown enum",
    "unknown status" in r.stdout
    and "approved-by-coordinator" in r.stdout,
    r.stdout,
)

section("adapter-check — failing gate is Level 3 but explainability blocked")
r = run(["adapter-check", str(RUN_FIXTURES / "forbidden_file_drift")])
check("adapter-check forbidden_file_drift exits 0", r.returncode == 0,
      f"stdout={r.stdout}\nstderr={r.stderr}")
check("adapter-check forbidden_file_drift still reports Level 3",
      "Level 3 Event compatible" in r.stdout, r.stdout)
check(
    "adapter-check forbidden_file_drift reports explainability blocked",
    "blocked by failing gates" in r.stdout
    and "scope-drift" in r.stdout,
    r.stdout,
)

section("adapter-check — missing PATH exits 2")
r = run(["adapter-check"])
check("adapter-check with no PATH exits 2", r.returncode == 2,
      f"stdout={r.stdout}\nstderr={r.stderr}")

section("adapter-check — nonexistent PATH exits 2")
r = run(["adapter-check", "/nonexistent/abc/xyz"])
check("adapter-check nonexistent path exits 2", r.returncode == 2,
      r.stdout + r.stderr)
check(
    "adapter-check nonexistent path mentions 'not found'",
    "not found" in (r.stdout + r.stderr).lower(),
    r.stdout + r.stderr,
)

section("adapter-check — PATH is a file (not dir) exits 2")
tmp_file = make_temp_dir() / "fake.json"
tmp_file.parent.mkdir(parents=True, exist_ok=True)
tmp_file.write_text("{}", encoding="utf-8")
r = run(["adapter-check", str(tmp_file)])
check("adapter-check on a file exits 2", r.returncode == 2,
      r.stdout + r.stderr)
cleanup(tmp_file.parent)

section("adapter-check — bundle-like dir failing Level 0 exits 1")
empty_bundle = make_temp_dir()
try:
    r = run(["adapter-check", str(empty_bundle)])
    check("adapter-check on empty dir exits 1", r.returncode == 1,
          f"stdout={r.stdout}\nstderr={r.stderr}")
    check(
        "adapter-check on empty dir explains missing run.json",
        "run.json" in r.stdout, r.stdout,
    )
finally:
    cleanup(empty_bundle)


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")

sys.exit(0 if FAILED == 0 else 1)
