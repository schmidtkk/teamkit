#!/usr/bin/env python3
"""
End-to-end test for the mock Claude hook demo.

Walks through the demo at demos/mock_claude_hook_run.py with the good
path and three failure-mode flags, then asserts that:
  - the good demo completes,
  - the good demo bundle validates (validate-run exits 0),
  - the good demo scores merge_ready,
  - skip_event=tester.test.verified is detected and reported,
  - --remove-file cards/test.json is detected,
  - --out-of-order reviewer.risk.reviewed is blocked with a
    missing-prerequisite explanation.

No real agents are executed. Stdlib only.

Run with:
  python3 tests/test_claude_hook_demo.py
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
DEMO = ROOT / "demos" / "mock_claude_hook_run.py"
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


def _run_demo(target: Path, run_id: str, *extra_args) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable, str(DEMO),
            "--target-dir", str(target),
            "--run-id", run_id,
            *extra_args,
        ],
        capture_output=True, text=True,
    )


def _run_teamkit(target: Path, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TEAMKIT)] + args,
        capture_output=True, text=True, cwd=str(target),
    )


def _read_gate_results(bundle: Path) -> dict:
    return json.loads(
        (bundle / "gates" / "gate-results.json").read_text(encoding="utf-8")
    )


# ---------------------------------------------------------------------------
section("Good run: all 7 events accepted, validate-run + score-run pass")
# ---------------------------------------------------------------------------

target = Path(tempfile.mkdtemp(prefix="rtk-claude-hook-"))
try:
    proc = _run_demo(target, "good_run")
    check("good demo exits 0", proc.returncode == 0,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
    bundle = target / ".agent-runs" / "good_run"
    check("bundle directory created", bundle.is_dir())

    # Hook state and attestations
    state_path = (
        target / ".claude" / "teamkit" / "runtime" / "good_run" / "hook-state.json"
    )
    state = json.loads(state_path.read_text(encoding="utf-8"))
    events_in_state = [e["event"] for e in state["events"]]
    check(
        "hook-state recorded all 7 events in order",
        events_in_state == [
            "coordinator.intent.opened",
            "coordinator.plan.ready",
            "implementer.change.applied",
            "tester.test.verified",
            "reviewer.risk.reviewed",
            "reviewer.decision.ready",
            "coordinator.handoff.ready",
        ],
        f"got: {events_in_state}",
    )
    att_dir = (
        target / ".claude" / "teamkit" / "runtime" / "good_run" / "attestations"
    )
    check("7 attestations written", len(list(att_dir.glob("*.json"))) == 7)

    # gate-results.json contains teamkit-hook-enforcement = pass
    gr = _read_gate_results(bundle)
    teamkit_gate = next(
        (r for r in gr["results"] if r.get("id") == "teamkit-hook-enforcement"),
        None,
    )
    check("gate-results has teamkit-hook-enforcement entry",
          teamkit_gate is not None)
    check("teamkit-hook-enforcement is pass",
          teamkit_gate is not None and teamkit_gate["status"] == "pass")

    # validate-run + score-run
    p = _run_teamkit(target, ["validate-run", str(bundle)])
    check("validate-run exits 0", p.returncode == 0,
          f"stdout={p.stdout}\nstderr={p.stderr}")
    p = _run_teamkit(target, ["score-run", str(bundle)])
    check("score-run reports merge_ready",
          "Suggested status: merge_ready" in p.stdout, p.stdout)
finally:
    shutil.rmtree(target, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Skip tester event: blocked, score reflects missing cards")
# ---------------------------------------------------------------------------

target = Path(tempfile.mkdtemp(prefix="rtk-claude-hook-"))
try:
    proc = _run_demo(
        target, "skip_run",
        "--skip-event", "tester.test.verified",
    )
    check("demo exits 1 when tester event skipped", proc.returncode == 1,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
    out = proc.stdout + proc.stderr
    check(
        "demo output mentions missing prerequisite (cascade)",
        "missing prerequisite hooks: tester.test.verified" in out, out,
    )

    bundle = target / ".agent-runs" / "skip_run"
    p = _run_teamkit(target, ["validate-run", str(bundle)])
    check("validate-run exits 1 for skipped tester", p.returncode == 1,
          f"stdout={p.stdout}\nstderr={p.stderr}")

    p = _run_teamkit(target, ["score-run", str(bundle)])
    check(
        "score-run reports blocked status",
        "Suggested status: blocked_" in p.stdout,
        p.stdout,
    )
    check(
        "score-run lists missing test card",
        "Cards missing" in p.stdout and "test" in p.stdout,
        p.stdout,
    )
finally:
    shutil.rmtree(target, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Remove test card: blocked at tester event")
# ---------------------------------------------------------------------------

target = Path(tempfile.mkdtemp(prefix="rtk-claude-hook-"))
try:
    proc = _run_demo(
        target, "rm_card_run",
        "--remove-file", "cards/test.json",
    )
    check("demo exits 1 when test card removed", proc.returncode == 1,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
    out = proc.stdout + proc.stderr
    check(
        "block reason mentions missing required cards",
        "missing required cards" in out and "test" in out,
        out,
    )
finally:
    shutil.rmtree(target, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Remove test evidence: blocked at tester event")
# ---------------------------------------------------------------------------

target = Path(tempfile.mkdtemp(prefix="rtk-claude-hook-"))
try:
    proc = _run_demo(
        target, "rm_ev_run",
        "--remove-file", "evidence/test-output.txt",
    )
    check("demo exits 1 when test evidence removed", proc.returncode == 1,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
    out = proc.stdout + proc.stderr
    check(
        "block reason mentions missing required files",
        "missing required files" in out
        and "evidence/test-output.txt" in out,
        out,
    )
finally:
    shutil.rmtree(target, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Out-of-order reviewer event: blocked by missing prerequisite")
# ---------------------------------------------------------------------------

target = Path(tempfile.mkdtemp(prefix="rtk-claude-hook-"))
try:
    proc = _run_demo(
        target, "ooo_run",
        "--out-of-order", "reviewer.risk.reviewed",
    )
    check("demo exits 1 on out-of-order", proc.returncode == 1,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
    out = proc.stdout + proc.stderr
    check(
        "block reason names the missing prerequisite",
        "missing prerequisite hooks: tester.test.verified" in out,
        out,
    )

    bundle = target / ".agent-runs" / "ooo_run"
    gr = _read_gate_results(bundle)
    teamkit_gate = next(
        (r for r in gr["results"] if r.get("id") == "teamkit-hook-enforcement"),
        None,
    )
    check(
        "teamkit-hook-enforcement gate is fail after the cascade",
        teamkit_gate is not None and teamkit_gate["status"] == "fail",
        f"gate={teamkit_gate}",
    )
finally:
    shutil.rmtree(target, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Bundle is not added to RTK manifest (different ownership domain)")
# ---------------------------------------------------------------------------

# This test runs init then the demo and checks that .agent-runs/ paths
# are NOT in .claude/teamkit/manifest.json.
target = Path(tempfile.mkdtemp(prefix="rtk-claude-hook-"))
try:
    p = _run_teamkit(target, ["init", "default", "--target-dir", str(target)])
    check("init exits 0", p.returncode == 0,
          f"stdout={p.stdout}\nstderr={p.stderr}")
    proc = _run_demo(target, "ownership_run", "--force")
    check("demo exits 0 after init", proc.returncode == 0,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
    manifest = json.loads(
        (target / ".claude" / "teamkit" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    bad = [
        e.get("path", "") for e in manifest.get("managedFiles", [])
        if isinstance(e, dict) and e.get("path", "").startswith(".agent-runs/")
    ]
    check(".agent-runs/ entries not in RTK manifest", bad == [], f"bad={bad}")
finally:
    shutil.rmtree(target, ignore_errors=True)


# ---------------------------------------------------------------------------
print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")
sys.exit(0 if FAILED == 0 else 1)
