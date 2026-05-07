#!/usr/bin/env python3
"""
Tests for src/explainability_score.py.

Run with:
  python3 tests/test_explainability_score.py

Stdlib only.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
PLUGIN_ROOT = ROOT / "plugins" / "teamkit-plugin"
SCORE = PLUGIN_ROOT / "src" / "explainability_score.py"
FIXTURES = ROOT / "tests" / "run_bundle_fixtures"

_spec = importlib.util.spec_from_loader(
    "explainability_score",
    importlib.machinery.SourceFileLoader("explainability_score", str(SCORE)),
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

score_bundle = _mod.score_bundle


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


# ---------------------------------------------------------------------------
section("Score on known fixtures")
# ---------------------------------------------------------------------------

s = score_bundle(FIXTURES / "valid_good_run")
check(
    "valid_good_run: all 7 cards present",
    s.cards_complete and len(s.cards_present) == 7,
    f"present={s.cards_present} missing={s.cards_missing}",
)
check(
    "valid_good_run: 0 fail gates",
    s.gate_counts["fail"] == 0,
    f"gate_counts={s.gate_counts}",
)
check(
    "valid_good_run: merge_ready (merge-ready gate=pass)",
    s.suggested_status == "merge_ready",
    f"got {s.suggested_status}",
)

s = score_bundle(FIXTURES / "missing_intent_card")
check(
    "missing_intent_card: intent missing",
    "intent" in s.cards_missing,
    f"missing={s.cards_missing}",
)
check(
    "missing_intent_card: blocked_by_missing_cards",
    s.suggested_status == "blocked_by_missing_cards",
    f"got {s.suggested_status}",
)

s = score_bundle(FIXTURES / "missing_test_card")
check(
    "missing_test_card: test missing",
    "test" in s.cards_missing,
    f"missing={s.cards_missing}",
)
check(
    "missing_test_card: blocked_by_missing_cards",
    s.suggested_status == "blocked_by_missing_cards",
    f"got {s.suggested_status}",
)

s = score_bundle(FIXTURES / "forbidden_file_drift")
check(
    "forbidden_file_drift: at least one fail gate",
    s.gate_counts["fail"] >= 1,
    f"gate_counts={s.gate_counts}",
)
check(
    "forbidden_file_drift: blocked_by_drift",
    s.suggested_status == "blocked_by_drift",
    f"got {s.suggested_status}",
)


# ---------------------------------------------------------------------------
section("Synthetic: review_ready (no merge-ready gate)")
# ---------------------------------------------------------------------------

tmp = Path(tempfile.mkdtemp(prefix="rtk-score-"))
shutil.rmtree(tmp)
shutil.copytree(FIXTURES / "valid_good_run", tmp)
gpath = tmp / "gates" / "gate-results.json"
gdata = json.loads(gpath.read_text(encoding="utf-8"))
gdata["results"] = [
    g for g in gdata["results"] if g.get("id") != "merge-ready"
]
gpath.write_text(json.dumps(gdata), encoding="utf-8")
s = score_bundle(tmp)
check(
    "no merge-ready gate -> review_ready",
    s.suggested_status == "review_ready",
    f"got {s.suggested_status}",
)
shutil.rmtree(tmp)


# ---------------------------------------------------------------------------
section("Synthetic: failing test gate -> completed_partially_explained")
# ---------------------------------------------------------------------------

tmp = Path(tempfile.mkdtemp(prefix="rtk-score-"))
shutil.rmtree(tmp)
shutil.copytree(FIXTURES / "valid_good_run", tmp)
gpath = tmp / "gates" / "gate-results.json"
gdata = json.loads(gpath.read_text(encoding="utf-8"))
# Mark only the 'tests' gate as fail
for g in gdata["results"]:
    if g.get("id") == "tests":
        g["status"] = "fail"
        g["summary"] = "tests failed"
    if g.get("id") == "merge-ready":
        # remove merge-ready so we don't get a non-test drift fail
        gdata["results"].remove(g)
gpath.write_text(json.dumps(gdata), encoding="utf-8")
s = score_bundle(tmp)
check(
    "test gate fail (no drift gate fail) -> completed_partially_explained",
    s.suggested_status == "completed_partially_explained",
    f"got {s.suggested_status} | gates={s.gate_counts}",
)
shutil.rmtree(tmp)


# ---------------------------------------------------------------------------
section("Synthetic: empty bundle -> completed_unexplained")
# ---------------------------------------------------------------------------

tmp = Path(tempfile.mkdtemp(prefix="rtk-score-"))
s = score_bundle(tmp)
check(
    "no cards/ dir -> completed_unexplained",
    s.suggested_status == "completed_unexplained",
    f"got {s.suggested_status}",
)
shutil.rmtree(tmp)


# ---------------------------------------------------------------------------
section("CLI exit codes")
# ---------------------------------------------------------------------------

proc = subprocess.run(
    [sys.executable, str(SCORE), str(FIXTURES / "valid_good_run")],
    capture_output=True,
)
check(
    "score on valid_good_run exits 0",
    proc.returncode == 0,
    f"exit={proc.returncode}\nstdout={proc.stdout.decode()}",
)
check(
    "score CLI prints suggested status",
    b"merge_ready" in proc.stdout,
    f"stdout={proc.stdout.decode()}",
)

proc = subprocess.run(
    [sys.executable, str(SCORE), "/nonexistent/abc"],
    capture_output=True,
)
check(
    "score CLI on missing dir exits 2",
    proc.returncode == 2,
    f"exit={proc.returncode}",
)


# ---------------------------------------------------------------------------
print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")
sys.exit(0 if FAILED == 0 else 1)
