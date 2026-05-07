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
PLUGIN_ROOT = ROOT / "plugins" / "teamkit-plugin"
RUNNER = ROOT / "demos" / "claude_code_e2e_runner.sh"
VALIDATOR = ROOT / "demos" / "validate_claude_code_e2e.sh"
PROMPT_TEMPLATE = ROOT / "demos" / "prompts" / "claude-code-e2e-system.md"
MOCK_HARNESS = ROOT / "demos" / "mock_harness_run.py"
TEAMKIT = PLUGIN_ROOT / "src" / "teamkit.py"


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
        f"python3 {PLUGIN_ROOT}/src/hook_enforcer.py" in text, text[:400],
    )
    check(
        "settings.local.json: rewrote teamkit.py to absolute RTK path",
        f"python3 {PLUGIN_ROOT}/src/teamkit.py" in text, text[:400],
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
section("Runner — auto mode help / new flags wired")
# ---------------------------------------------------------------------------

p = run_runner("--help")
check("runner --help mentions --budget-usd", "--budget-usd" in p.stdout)
check("runner --help mentions --timeout-seconds", "--timeout-seconds" in p.stdout)
help_norm = " ".join(p.stdout.split())
check(
    "runner --help describes --mode auto as full automation",
    ("manual|auto" in help_norm or "--mode auto" in help_norm)
    and ("interactively" in help_norm.lower()
         or "--print" in help_norm),
    p.stdout,
)


# ---------------------------------------------------------------------------
section("Analyzer — script exists and --help works")
# ---------------------------------------------------------------------------

ANALYZER = ROOT / "demos" / "analyze_claude_code_e2e.py"
check("analyzer script exists", ANALYZER.is_file())

p = subprocess.run(
    [sys.executable, str(ANALYZER), "--help"],
    capture_output=True, text=True,
)
check("analyzer --help exits 0", p.returncode == 0,
      f"stdout={p.stdout}\nstderr={p.stderr}")
check("analyzer --help mentions --target-dir + --run-id + --hooks",
      all(s in p.stdout for s in ("--target-dir", "--run-id", "--hooks")))


def run_analyzer(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(ANALYZER)] + list(args),
        capture_output=True, text=True,
    )


# ---------------------------------------------------------------------------
section("Analyzer — PASS on a clean mock_harness bundle (no hooks, no session)")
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
         "--target-dir", str(target), "--run-id", "an_pass_001"],
        capture_output=True, check=True,
    )

    p = run_analyzer("--target-dir", str(target), "--run-id", "an_pass_001")
    check("analyzer PASS on mock_harness bundle (no hooks)",
          p.returncode == 0, f"stdout={p.stdout}\nstderr={p.stderr}")
    check("analyzer prints 'E2E ANALYSIS: PASS'",
          "E2E ANALYSIS: PASS" in p.stdout)
    check("analyzer wrote .e2e/report.md",
          (target / ".e2e" / "report.md").is_file())
    check("analyzer wrote .e2e/report.json",
          (target / ".e2e" / "report.json").is_file())

    # Validate JSON shape
    data = json.loads((target / ".e2e" / "report.json").read_text(encoding="utf-8"))
    check("report.json has overallOk=true",
          data.get("overallOk") is True, str(data)[:300])
    check("report.json has 'checks' list",
          isinstance(data.get("checks"), list) and len(data["checks"]) > 0)
    check("report.json marks no-hooks correctly",
          data.get("hooksMode") is False)
    check("report.json captured no claude session in this mode",
          data.get("stream", {}).get("present") is False)
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Analyzer — FAIL with --hooks expected but no hook artifacts present")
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
         "--target-dir", str(target), "--run-id", "an_no_hooks_001"],
        capture_output=True, check=True,
    )
    p = run_analyzer(
        "--target-dir", str(target),
        "--run-id", "an_no_hooks_001",
        "--hooks",
    )
    check("analyzer FAIL when --hooks but no runtime",
          p.returncode == 1, f"stdout={p.stdout}\nstderr={p.stderr}")
    check("analyzer reports hook-state.json missing diagnosis",
          "hook configuration failure" in p.stdout
          or "hook-state.json" in p.stdout, p.stdout[-600:])
    data = json.loads((target / ".e2e" / "report.json").read_text(encoding="utf-8"))
    check("report.json has overallOk=false", data.get("overallOk") is False)
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Analyzer — PASS with --hooks when full hook chain has been recorded")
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
         "--target-dir", str(target), "--run-id", "an_hook_pass_001"],
        capture_output=True, check=True,
    )
    # Install hook registry and drive hook_enforcer through the 7-event chain
    HOOKS_REGISTRY = PLUGIN_ROOT / "templates" / "default" / "adapters" / "claude-code" / "hooks.json"
    (target / ".claude" / "teamkit").mkdir(parents=True, exist_ok=True)
    (target / ".claude" / "teamkit" / "hooks.json").write_text(
        HOOKS_REGISTRY.read_text(encoding="utf-8"), encoding="utf-8"
    )
    HOOK_ENFORCER = PLUGIN_ROOT / "src" / "hook_enforcer.py"
    chain = [
        ("coordinator.intent.opened",   "coordinator", "intent"),
        ("coordinator.plan.ready",      "coordinator", "plan"),
        ("implementer.change.applied",  "implementer", "change"),
        ("tester.test.verified",        "tester",      "test"),
        ("reviewer.risk.reviewed",      "reviewer",    "risk"),
        ("reviewer.decision.ready",     "reviewer",    "decision"),
        ("coordinator.handoff.ready",   "coordinator", "handoff"),
    ]
    for ev, role, stage in chain:
        cp = subprocess.run(
            [sys.executable, str(HOOK_ENFORCER),
             "--repo", str(target), "--run-id", "an_hook_pass_001",
             "--event", ev, "--role", role, "--stage", stage],
            capture_output=True, text=True,
        )
        if cp.returncode != 0:
            check(f"hook enforce {ev} OK during setup", False,
                  f"stdout={cp.stdout}\nstderr={cp.stderr}")
            break
    p = run_analyzer(
        "--target-dir", str(target),
        "--run-id", "an_hook_pass_001",
        "--hooks",
    )
    check("analyzer PASS with full hook chain",
          p.returncode == 0, f"stdout={p.stdout}\nstderr={p.stderr}")
    data = json.loads((target / ".e2e" / "report.json").read_text(encoding="utf-8"))
    check("report.json hooksMode=true", data.get("hooksMode") is True)
    runtime = data.get("runtime", {})
    check("report.json captured 7 attestations",
          runtime.get("attestationCount") == 7,
          f"got {runtime.get('attestationCount')}")
    state_events = [e.get("event") for e in runtime.get("stateEvents", [])]
    check(
        "report.json captured 7 hook-state events in correct order",
        state_events == [t[0] for t in chain],
        f"got {state_events}",
    )
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Analyzer — FAIL when bundle missing")
# ---------------------------------------------------------------------------

target = make_target()
try:
    p = run_analyzer("--target-dir", str(target), "--run-id", "no_such_run")
    check("analyzer FAIL on missing bundle",
          p.returncode == 1, f"stdout={p.stdout}\nstderr={p.stderr}")
    check("analyzer diagnosis names 'bundle exists' check failure",
          "bundle exists" in p.stdout, p.stdout)
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Analyzer — FAIL when claude session captured a non-zero rc")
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
         "--target-dir", str(target), "--run-id", "an_rc_001"],
        capture_output=True, check=True,
    )
    e2e = target / ".e2e"
    e2e.mkdir(parents=True, exist_ok=True)
    # Synthesise a claude-stream.jsonl + a non-zero rc
    (e2e / "claude-stream.jsonl").write_text(
        '{"type":"system","subtype":"init"}\n'
        '{"type":"assistant","message":"working..."}\n'
        '{"type":"error","message":"budget exceeded"}\n',
        encoding="utf-8",
    )
    (e2e / "claude-rc").write_text("2\n", encoding="utf-8")
    p = run_analyzer("--target-dir", str(target), "--run-id", "an_rc_001")
    check("analyzer FAIL when claude rc != 0",
          p.returncode == 1, f"stdout={p.stdout}\nstderr={p.stderr}")
    data = json.loads((target / ".e2e" / "report.json").read_text(encoding="utf-8"))
    check("report.json captured claudeRc=2", data.get("claudeRc") == 2)
    check("report.json reports stream.present=true",
          data.get("stream", {}).get("present") is True)
    check("report.json counted 3 valid stream lines",
          data.get("stream", {}).get("validJsonLines") == 3,
          str(data.get("stream"))[:300])
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
section("Analyzer — usage errors (exit 2)")
# ---------------------------------------------------------------------------

p = run_analyzer("--target-dir", "/nonexistent/abc", "--run-id", "x")
check("analyzer with missing target dir exits 2", p.returncode == 2,
      f"stdout={p.stdout}\nstderr={p.stderr}")

target = make_target()
try:
    p = run_analyzer("--target-dir", str(target), "--run-id", "../escape")
    check("analyzer with bad run id exits 2", p.returncode == 2,
          f"stdout={p.stdout}\nstderr={p.stderr}")
finally:
    cleanup(target)


# ---------------------------------------------------------------------------
print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")
sys.exit(0 if FAILED == 0 else 1)
