#!/usr/bin/env python3
"""
Repo Team Kit — Explainability Score

Reads an RTK V0 run bundle and reports:
  * card completeness (which required cards are present)
  * gate counts (pass / warn / fail / skipped)
  * missing cards
  * blocking gates
  * a final status suggestion

Suggested final statuses:
  completed_unexplained        — bundle has no cards at all
  completed_partially_explained — some cards but not all required
  blocked_by_missing_cards     — at least one required card is missing
  blocked_by_drift             — a non-test gate has status=fail
  review_ready                 — all cards present, no fail gates, no merge-ready=pass
  merge_ready                  — all cards present, no fail gates, merge-ready gate=pass

This module never runs agents and never writes anywhere outside stdout.

Usage:
  python3 src/explainability_score.py path/to/run_bundle_dir

Exit codes:
  0  Score computed (regardless of suggestion).
  2  Runtime error (path not found, malformed run.json/cards).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


# Same required types as the validator. Kept as a local copy to keep the
# explainability score module independent of validate_run_bundle.
REQUIRED_CARD_TYPES = (
    "intent",
    "plan",
    "change",
    "decision",
    "risk",
    "test",
    "handoff",
)

GATE_STATUSES = ("pass", "warn", "fail", "skipped")

# Gate ids that, when failing, indicate scope/policy drift rather than just a
# test failure. A failing test gate alone produces 'completed_partially_explained';
# a failing non-test gate produces 'blocked_by_drift'.
DRIFT_GATE_IDS = frozenset(
    ["scope-drift", "forbidden-files", "merge-ready", "intent-drift"]
)


# ---------------------------------------------------------------------------
# Score result type
# ---------------------------------------------------------------------------

class ScoreResult:
    def __init__(self) -> None:
        self.cards_present: list[str] = []
        self.cards_missing: list[str] = []
        self.gate_counts: "dict[str, int]" = {k: 0 for k in GATE_STATUSES}
        self.blocking_gates: list[dict] = []
        self.merge_ready_pass: bool = False
        self.suggested_status: str = "completed_unexplained"
        self.notes: list[str] = []

    @property
    def cards_complete(self) -> bool:
        return not self.cards_missing


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_load_json(path: Path) -> Any:
    """Return parsed JSON or None on failure."""
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


# ---------------------------------------------------------------------------
# Score core
# ---------------------------------------------------------------------------

def score_bundle(bundle_dir: Path) -> ScoreResult:
    score = ScoreResult()

    cards_dir = bundle_dir / "cards"
    if cards_dir.is_dir():
        for card_type in REQUIRED_CARD_TYPES:
            card_path = cards_dir / f"{card_type}.json"
            if card_path.exists():
                score.cards_present.append(card_type)
            else:
                score.cards_missing.append(card_type)
    else:
        score.cards_missing = list(REQUIRED_CARD_TYPES)

    gate_file = bundle_dir / "gates" / "gate-results.json"
    gate_data = _safe_load_json(gate_file)
    if isinstance(gate_data, dict) and isinstance(gate_data.get("results"), list):
        for g in gate_data["results"]:
            if not isinstance(g, dict):
                continue
            status = g.get("status")
            if status in score.gate_counts:
                score.gate_counts[status] += 1
            if status == "fail":
                score.blocking_gates.append(g)
            if g.get("id") == "merge-ready" and status == "pass":
                score.merge_ready_pass = True

    score.suggested_status = _suggest_status(score)
    return score


def _suggest_status(score: ScoreResult) -> str:
    if not score.cards_present and not score.cards_missing:
        return "completed_unexplained"

    if not score.cards_present:
        return "completed_unexplained"

    if score.cards_missing:
        return "blocked_by_missing_cards"

    if score.blocking_gates:
        non_test_drift = [
            g for g in score.blocking_gates
            if g.get("id") in DRIFT_GATE_IDS
        ]
        if non_test_drift:
            return "blocked_by_drift"
        return "completed_partially_explained"

    if score.merge_ready_pass:
        return "merge_ready"

    return "review_ready"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_score(bundle_dir: Path, score: ScoreResult) -> None:
    print(f"Run bundle: {bundle_dir}")
    print()
    print(f"Cards present  ({len(score.cards_present)}/{len(REQUIRED_CARD_TYPES)}):")
    for c in score.cards_present:
        print(f"  + {c}")
    if score.cards_missing:
        print(f"Cards missing  ({len(score.cards_missing)}):")
        for c in score.cards_missing:
            print(f"  - {c}")

    print()
    print("Gate counts:")
    for s in GATE_STATUSES:
        print(f"  {s:8s} {score.gate_counts[s]}")

    if score.blocking_gates:
        print()
        print("Blocking gates:")
        for g in score.blocking_gates:
            gid = g.get("id", "<unknown>")
            summary = g.get("summary", "")
            print(f"  FAIL {gid}: {summary}")

    print()
    print(f"Suggested status: {score.suggested_status}")


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute an RTK explainability score for a run bundle."
    )
    parser.add_argument("bundle_dir", help="Path to the run bundle directory.")
    args = parser.parse_args(argv)

    bundle_dir = Path(args.bundle_dir)
    if not bundle_dir.exists():
        print(f"ERROR: path not found: {bundle_dir}", file=sys.stderr)
        return 2
    if not bundle_dir.is_dir():
        print(f"ERROR: not a directory: {bundle_dir}", file=sys.stderr)
        return 2

    score = score_bundle(bundle_dir)
    _print_score(bundle_dir, score)
    return 0


if __name__ == "__main__":
    sys.exit(main())
