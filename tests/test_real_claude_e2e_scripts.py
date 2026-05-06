#!/usr/bin/env python3
"""
Tests for the outside-Claude E2E shell scripts.

NEVER calls a real `claude` / `ccsp`. The runner is exercised in
--prepare-only mode so we can inspect the prepared repo and the
rendered launcher line without launching anything. The validator is
exercised against bundles produced by `demos/mock_harness_run.py`.

Run with:
  python3 tests/test_real_claude_e2e_scripts.py

Stdlib only. Exit 0 = all pass.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
RUNNER = ROOT / "demos" / "claude_code_e2e_runner.sh"
VALIDATOR = ROOT / "demos" / "validate_claude_code_e2e.sh"
PROMPT_TEMPLATE = ROOT / "demos" / "prompts" / "claude-code-e2e-system.md"
MOCK_HARNESS = ROOT / "demos" / "mock_harness_run.py"
TEAMKIT = ROOT / "src" / "teamkit.py"


PASSED = 0
FAILED = 0


def section(name: str) -> None:
    print(f"\n{name}:")


def check(name: str, condition: bool, detail: str = "") -> None:
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS  {name}")
    else:
        FAILED += 1
        msg = f"  FAIL  {name}"
        if detail:
            msg += f"\n        {detail}"
        print(msg)


def run_runner(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(RUNNER)] + list(args),
        capture_output=True, text=True,
    )


def run_validator(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(VALIDATOR)] + list(args),
        capture_output=True, text=True,
    )


def make_target(prefix: str = "rtk-e2e-test-") -> Path:
    return Path(tempfile.mkdtemp(prefix=prefix))


def cleanup(d: Path) -> None:
    shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Files exist")
# ---------------------------------------------------------------------------

check("runner script exists", RUNNER.is_file())
check("validator script exists", VALIDATOR.is_file())
check("prompt template exists", PROMPT_TEMPLATE.is_file())


# ---------------------------------------------------------------------------
section("--help works")
# ---------------------------------------------------------------------------

p = run_runner("--help")
check("runner --help exits 0", p.returncode == 0,
      f"stdout={p.stdout}\nstderr={p.stderr}")
check("runner --help mentions --mode", "--mode" in p.stdout)
check("runner --help mentions --hooks", "--hooks" in p.stdout)
check("runner --help mentions --claude-prefix", "--claude-prefix" in p.stdout)
check("runner --help mentions --claude-cmd",    "--claude-cmd" in p.stdout)

p = run_validator("--help")
check("validator --help exits 0", p.returncode == 0,
      f"stdout={p.stdout}\nstderr={p.stderr}")
check("validator --help mentions --hooks", "--hooks" in p.stdout)


# ---------------------------------------------------------------------------
section("Runner --prepare-only — default values + RTK install")
# ---------------------------------------------------------------------------

target = make_target()
try:
    p = run_runner("--mode", "manual", "--prepare-only",
                   "--run-id", "prep_test_001",
                   "--target-dir", str(target))
    check("runner --prepare-only exits 0", p.returncode == 0,
          f"stdout={p.stdout}\nstderr={p.stderr}")
    check("runner prints Run id",   "prep_test_001" in p.stdout)
    check("runner prints Target dir",  str(target) in p.stdout)

    # Default rendered launcher: source ~/.bashrc; minimax && ccsp ; NOT trailing claude
    launcher_line = next(
        (l for l in p.stdout.splitlines() if l.startswith("Launcher:")),
        "",
    )
    check(
        "default launcher includes 'source ~/.bashrc'",
        "source ~/.bashrc" in launcher_line, launcher_line,
    )
    check(
        "default launcher includes 'minimax && ccsp'",
        "minimax && ccsp" in launcher_line, launcher_line,
    )
    check(
        "default launcher does NOT append '&& claude'",
        "&& claude" not in launcher_line, launcher_line,
    )
    check(
        "default launcher does NOT include 'claude' as last token",
        not launcher_line.rstrip().endswith("claude"), launcher_line,
    )

    # RTK installation files
    cl = target / ".claude"
    check("agents installed",   (cl / "agents" / "team-coordinator.md").exists())
    check("manifest installed", (cl / "teamkit" / "manifest.json").exists())
    check("team config installed", (cl / "teamkit" / "team.config.json").exists())
    check("CLAUDE.md installed", (target / "CLAUDE.md").exists())

    claude_md = (target / "CLAUDE.md").read_text(encoding="utf-8")
    check("CLAUDE.md contains run id", "prep_test_001" in claude_md)
    check("CLAUDE.md contains RTK repo absolute path", str(ROOT) in claude_md)
    check("CLAUDE.md does not have unsubstituted placeholders",
          "{{RUN_ID}}" not in claude_md and "{{RTK_REPO}}" not in claude_md
          and "{{HOOKS_NOTE}}" not in claude_md)

    # Without --hooks, the hook note should NOT appear
    check("CLAUDE.md (no --hooks) omits the hook note",
          "Hooks are enabled for this run" not in claude_md)

    # And settings.local.json should NOT exist
    check("no .claude/settings.local.json without --hooks",
          not (cl / "settings.local.json").exists())
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Runner --prepare-only --hooks — settings + registry")
# ---------------------------------------------------------------------------

target = make_target()
try:
    p = run_runner("--mode", "manual", "--prepare-only", "--hooks",
                   "--run-id", "hook_prep_001",
                   "--target-dir", str(target))
    check("runner --hooks --prepare-only exits 0", p.returncode == 0,
          f"stdout={p.stdout}\nstderr={p.stderr}")

    cl = target / ".claude"
    settings = cl / "settings.local.json"
    registry = cl / "teamkit" / "hooks.json"

    check("hook registry installed", registry.exists())
    check("settings.local.json installed", settings.exists())

    text = settings.read_text(encoding="utf-8")
    check(
        "settings.local.json: rewrote hook_enforcer.py to absolute RTK path",
        f"python3 {ROOT}/src/hook_enforcer.py" in text, text[:400],
    )
    check(
        "settings.local.json: rewrote teamkit.py to absolute RTK path",
        f"python3 {ROOT}/src/teamkit.py" in text, text[:400],
    )
    check(
        "settings.local.json: ${TEAMKIT_RUN_ID} substituted with run id",
        "${TEAMKIT_RUN_ID}" not in text and "hook_prep_001" in text,
    )

    claude_md = (target / "CLAUDE.md").read_text(encoding="utf-8")
    check("CLAUDE.md (with --hooks) includes the hook note",
          "Hooks are enabled for this run" in claude_md)
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Runner — launcher overrides")
# ---------------------------------------------------------------------------

# Bare claude
target = make_target()
try:
    p = run_runner("--mode", "manual", "--prepare-only",
                   "--run-id", "bare_001", "--target-dir", str(target),
                   "--claude-prefix", "", "--claude-cmd", "claude")
    launcher = next(
        (l for l in p.stdout.splitlines() if l.startswith("Launcher:")), "",
    )
    check("bare claude: launcher renders 'claude' (no minimax)",
          "minimax" not in launcher and launcher.rstrip().endswith("claude"),
          launcher)
finally:
    cleanup(target)

# `cc` wrapper
target = make_target()
try:
    p = run_runner("--mode", "manual", "--prepare-only",
                   "--run-id", "cc_001", "--target-dir", str(target),
                   "--claude-prefix", "", "--claude-cmd", "cc")
    launcher = next(
        (l for l in p.stdout.splitlines() if l.startswith("Launcher:")), "",
    )
    check("cc wrapper: launcher ends with ' cc'",
          launcher.rstrip().endswith(" cc") or launcher.rstrip().endswith("cc"),
          launcher)
finally:
    cleanup(target)

# proxy + bare claude
target = make_target()
try:
    p = run_runner("--mode", "manual", "--prepare-only",
                   "--run-id", "proxy_001", "--target-dir", str(target),
                   "--claude-prefix", "ccproxy &&", "--claude-cmd", "claude")
    launcher = next(
        (l for l in p.stdout.splitlines() if l.startswith("Launcher:")), "",
    )
    check("proxy: launcher includes 'ccproxy && claude'",
          "ccproxy && claude" in launcher, launcher)
finally:
    cleanup(target)

# --no-bashrc strips the source line
target = make_target()
try:
    p = run_runner("--mode", "manual", "--prepare-only", "--no-bashrc",
                   "--run-id", "nobashrc_001", "--target-dir", str(target))
    launcher = next(
        (l for l in p.stdout.splitlines() if l.startswith("Launcher:")), "",
    )
    check("--no-bashrc strips 'source ~/.bashrc'",
          "source ~/.bashrc" not in launcher, launcher)
    check("--no-bashrc still renders 'minimax && ccsp'",
          "minimax && ccsp" in launcher, launcher)
finally:
    cleanup(target)

# Custom suffix
target = make_target()
try:
    p = run_runner("--mode", "manual", "--prepare-only",
                   "--run-id", "suffix_001", "--target-dir", str(target),
                   "--claude-suffix", "--debug")
    launcher = next(
        (l for l in p.stdout.splitlines() if l.startswith("Launcher:")), "",
    )
    check("custom suffix appended", launcher.rstrip().endswith("--debug"),
          launcher)
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Runner — manual block contains rendered launcher + run id + validator command")
# ---------------------------------------------------------------------------

target = make_target()
try:
    p = run_runner("--mode", "manual",
                   "--run-id", "manual_block_001",
                   "--target-dir", str(target))
    out = p.stdout
    check("manual mode exits 0", p.returncode == 0,
          f"stderr={p.stderr}")
    check("manual block prints rendered launcher line",
          "minimax && ccsp" in out, out[-800:])
    check("manual block prints run id in prompt",
          "manual_block_001" in out)
    check("manual block prints validator command",
          "validate_claude_code_e2e.sh" in out)
    check("manual block does NOT append '&& claude' anywhere",
          "&& claude" not in out)
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Runner — invalid args fail with rc=2")
# ---------------------------------------------------------------------------

target = make_target()
try:
    p = run_runner("--mode", "garbage", "--prepare-only",
                   "--run-id", "x", "--target-dir", str(target))
    check("invalid --mode exits 2", p.returncode == 2)

    p = run_runner("--mode", "manual", "--prepare-only",
                   "--run-id", "../escape", "--target-dir", str(target))
    check("path-traversal run id exits 2", p.returncode == 2)

    p = run_runner("--garbage")
    check("unknown argument exits 2", p.returncode == 2)
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Validator — passes on a mock_harness bundle")
# ---------------------------------------------------------------------------

target = make_target()
try:
    subprocess.run(
        [sys.executable, str(TEAMKIT), "init", "default",
         "--target-dir", str(target)],
        capture_output=True, check=True,
    )
    subprocess.run(
        [sys.executable, str(MOCK_HARNESS),
         "--target-dir", str(target), "--run-id", "valid_001"],
        capture_output=True, check=True,
    )

    p = run_validator(str(target), "valid_001")
    check("validator PASS on a clean mock_harness bundle",
          p.returncode == 0, f"stdout={p.stdout}\nstderr={p.stderr}")
    check("validator output includes 'RESULT  PASS'",
          "RESULT  PASS" in p.stdout, p.stdout[-400:])

    # With --hooks but no hooks were ever fired → FAIL
    p = run_validator(str(target), "valid_001", "--hooks")
    check("validator FAIL when --hooks expected but artifacts missing",
          p.returncode == 1, f"stdout={p.stdout}\nstderr={p.stderr}")
    check("validator hook diagnosis mentions hook configuration",
          "hook configuration failure" in p.stdout
          or "Claude Code hooks did not fire" in p.stdout,
          p.stdout[-600:])
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Validator — fails clearly on a missing bundle")
# ---------------------------------------------------------------------------

target = make_target()
try:
    p = run_validator(str(target), "no_such_run")
    check("missing bundle exits 1", p.returncode == 1,
          f"stdout={p.stdout}\nstderr={p.stderr}")
    check("missing bundle diagnosis names what to check",
          "model did not produce a bundle" in p.stdout, p.stdout)
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Validator — usage error rc=2")
# ---------------------------------------------------------------------------

p = run_validator()
check("validator with no args exits 2", p.returncode == 2,
      f"stdout={p.stdout}\nstderr={p.stderr}")

p = run_validator("/nonexistent/abc", "x")
check("validator with missing target dir exits 2", p.returncode == 2,
      f"stdout={p.stdout}\nstderr={p.stderr}")

p = run_validator("/tmp", "../escape")
check("validator with bad run id exits 2", p.returncode == 2,
      f"stdout={p.stdout}\nstderr={p.stderr}")


# ---------------------------------------------------------------------------
print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")
sys.exit(0 if FAILED == 0 else 1)
