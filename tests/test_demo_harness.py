#!/usr/bin/env python3
"""
End-to-end test for the mock-harness demo.

Walks through the same flow documented in
docs/demo/end-to-end-harness-demo.md but in a temporary directory:

  init default → validate → spawn-prompt
    → demos/mock_harness_run.py
    → validate-run → score-run → adapter-check

The mock harness does not run agents. This test does not run agents.
The point is to prove the RTK <-> harness file contract is stable.

Run with:
  python3 tests/test_demo_harness.py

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
CLI = PLUGIN_ROOT / "src" / "teamkit.py"
MOCK = ROOT / "demos" / "mock_harness_run.py"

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


def run(cmd_args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable] + cmd_args,
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )


# ---------------------------------------------------------------------------
section("Demo deliverables exist")
# ---------------------------------------------------------------------------

check("demos/mock_harness_run.py exists", MOCK.exists(), str(MOCK))
check(
    "docs/demo/end-to-end-harness-demo.md exists",
    (ROOT / "docs" / "demo" / "end-to-end-harness-demo.md").exists(),
)


# ---------------------------------------------------------------------------
section("End-to-end demo flow in a temp dir")
# ---------------------------------------------------------------------------

target = Path(tempfile.mkdtemp(prefix="rtk-demo-"))
try:
    # Step 1: init
    r = run([str(CLI), "init", "default", "--target-dir", str(target)])
    check("step 1: init exits 0", r.returncode == 0,
          f"stdout={r.stdout}\nstderr={r.stderr}")
    check(
        "step 1: agent files installed",
        (target / ".claude" / "agents" / "team-coordinator.md").exists()
        and (target / ".claude" / "teamkit" / "manifest.json").exists(),
    )

    # Step 2: validate
    r = run([str(CLI), "validate", "--target-dir", str(target)])
    check("step 2: validate exits 0", r.returncode == 0,
          f"stdout={r.stdout}\nstderr={r.stderr}")

    # Step 3: spawn-prompt
    r = run([str(CLI), "spawn-prompt", "--target-dir", str(target)])
    check("step 3: spawn-prompt exits 0", r.returncode == 0,
          f"stdout={r.stdout}\nstderr={r.stderr}")
    check(
        "step 3: spawn-prompt mentions cards",
        "card" in r.stdout.lower() or "run bundle" in r.stdout.lower(),
        r.stdout,
    )

    # Step 4: mock harness writes the bundle
    bundle_dir = target / ".agent-runs" / "demo_run_001"
    r = run(
        [str(MOCK), "--target-dir", str(target), "--run-id", "demo_run_001"]
    )
    check("step 4: mock harness exits 0", r.returncode == 0,
          f"stdout={r.stdout}\nstderr={r.stderr}")
    check("step 4: bundle directory created", bundle_dir.is_dir())
    check("step 4: run.json written", (bundle_dir / "run.json").is_file())
    for card in ("intent", "plan", "change", "decision", "risk", "test", "handoff"):
        check(
            f"step 4: cards/{card}.json written",
            (bundle_dir / "cards" / f"{card}.json").is_file(),
        )
    check(
        "step 4: gate-results.json written",
        (bundle_dir / "gates" / "gate-results.json").is_file(),
    )
    check(
        "step 4: events.jsonl written",
        (bundle_dir / "events.jsonl").is_file(),
    )
    check(
        "step 4: evidence files written",
        (bundle_dir / "evidence" / "diff.patch").is_file()
        and (bundle_dir / "evidence" / "test-output.txt").is_file()
        and (bundle_dir / "evidence" / "git-status.txt").is_file(),
    )
    check(
        "step 4: README.md actually contains the demo note",
        (target / "README.md").exists()
        and "(demo)" in (target / "README.md").read_text(encoding="utf-8"),
    )

    # The RTK manifest must NOT mention .agent-runs (different ownership).
    manifest = json.loads(
        (target / ".claude" / "teamkit" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    paths_in_manifest = [
        e.get("path", "")
        for e in manifest.get("managedFiles", [])
        if isinstance(e, dict)
    ]
    check(
        "step 4: RTK manifest does NOT track .agent-runs/",
        not any(p.startswith(".agent-runs/") for p in paths_in_manifest),
        f"managedFiles paths: {paths_in_manifest}",
    )

    # Step 5: validate-run
    r = run([str(CLI), "validate-run", str(bundle_dir)])
    check("step 5: validate-run exits 0", r.returncode == 0,
          f"stdout={r.stdout}\nstderr={r.stderr}")
    check(
        "step 5: validate-run reports 'Run bundle valid'",
        "Run bundle valid" in r.stdout,
        r.stdout,
    )

    # Step 6: score-run
    r = run([str(CLI), "score-run", str(bundle_dir)])
    check("step 6: score-run exits 0", r.returncode == 0,
          f"stdout={r.stdout}\nstderr={r.stderr}")
    check(
        "step 6: score-run suggests merge_ready",
        "Suggested status: merge_ready" in r.stdout,
        r.stdout,
    )

    # Step 7: adapter-check
    r = run([str(CLI), "adapter-check", str(bundle_dir)])
    check("step 7: adapter-check exits 0", r.returncode == 0,
          f"stdout={r.stdout}\nstderr={r.stderr}")
    check(
        "step 7: adapter-check reports Level 3 (events.jsonl, no panel links)",
        "Level 3 Event compatible" in r.stdout,
        r.stdout,
    )
    check(
        "step 7: adapter-check reports explainability not blocked",
        "not blocked by gates" in r.stdout,
        r.stdout,
    )

finally:
    shutil.rmtree(target, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Mock harness defensive behaviour")
# ---------------------------------------------------------------------------

# Refuses to overwrite without --force
target = Path(tempfile.mkdtemp(prefix="rtk-demo-"))
try:
    r = run([str(MOCK), "--target-dir", str(target), "--run-id", "rerun"])
    check("first run exits 0", r.returncode == 0,
          f"stdout={r.stdout}\nstderr={r.stderr}")
    r = run([str(MOCK), "--target-dir", str(target), "--run-id", "rerun"])
    check("second run without --force exits 2", r.returncode == 2,
          f"stdout={r.stdout}\nstderr={r.stderr}")
    r = run(
        [str(MOCK), "--target-dir", str(target), "--run-id", "rerun", "--force"]
    )
    check("second run with --force exits 0", r.returncode == 0,
          f"stdout={r.stdout}\nstderr={r.stderr}")
finally:
    shutil.rmtree(target, ignore_errors=True)

# Rejects unsafe run id
target = Path(tempfile.mkdtemp(prefix="rtk-demo-"))
try:
    r = run([str(MOCK), "--target-dir", str(target), "--run-id", "../escape"])
    check("unsafe run id (path traversal) exits 1", r.returncode == 1,
          f"stdout={r.stdout}\nstderr={r.stderr}")
    r = run([str(MOCK), "--target-dir", str(target), "--run-id", ""])
    check("empty run id exits 1", r.returncode == 1,
          f"stdout={r.stdout}\nstderr={r.stderr}")
finally:
    shutil.rmtree(target, ignore_errors=True)

# Refuses missing target dir
r = run(
    [str(MOCK), "--target-dir", "/nonexistent/path/abc", "--run-id", "x"]
)
check("missing target dir exits 1", r.returncode == 1,
      f"stdout={r.stdout}\nstderr={r.stderr}")


# ---------------------------------------------------------------------------
print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")
sys.exit(0 if FAILED == 0 else 1)
