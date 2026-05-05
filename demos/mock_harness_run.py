#!/usr/bin/env python3
"""
RTK Mock Harness — deterministic demo

This script does NOT execute agents and is NOT an RTK feature. It is a
*mock harness* used by the end-to-end demo. It writes an RTK-compatible
explainable run bundle into <target>/.agent-runs/<runId>/ for a
fictional task ("add a note to README.md") so that RTK's validate-run /
score-run / adapter-check commands can be demonstrated against a
realistic bundle.

What it produces:

  <target>/.agent-runs/<runId>/
    run.json
    cards/
      intent.json plan.json change.json decision.json
      risk.json   test.json handoff.json
    evidence/
      diff.patch test-output.txt git-status.txt
    gates/
      gate-results.json
    events.jsonl

What it does NOT do:
  - run agents
  - call any external service
  - manage worktrees, branches, or PRs
  - read or write ~/.claude/teams
  - touch the RTK manifest under .claude/teamkit/

Usage:
  python3 demos/mock_harness_run.py --target-dir /tmp/rtk-demo-repo \\
                                     --run-id demo_run_001

Exit codes:
  0  Bundle written.
  1  Target directory does not exist or run id is invalid.
  2  Refused to overwrite an existing bundle (use --force).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


_RUN_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def _safe_run_id(run_id: str) -> bool:
    if not run_id:
        return False
    if run_id in (".", ".."):
        return False
    return bool(_RUN_ID_RE.match(run_id))


def _build_bundle(run_id: str) -> "dict[str, object]":
    """Return an in-memory representation of the bundle. Pure data."""
    created = "2026-05-06T09:00:00Z"
    updated = "2026-05-06T09:05:00Z"

    intent = {
        "id": "intent-1",
        "runId": run_id,
        "type": "intent",
        "status": "confirmed",
        "authorRole": "coordinator",
        "schemaVersion": "1.0.0",
        "createdAt": created,
        "updatedAt": created,
        "content": {
            "goal": "Add a one-line note to README.md describing the demo repo.",
            "issueRef": "demo/RTK-DEMO-1",
            "nonGoals": [
                "Do not modify any other file.",
                "Do not change build, test, or CI configuration.",
            ],
            "allowedScope": ["README.md"],
            "forbiddenScope": [".claude/", ".agent-runs/"],
            "invariants": [
                "README.md remains valid Markdown.",
                "No other repo content changes.",
            ],
            "acceptanceCriteria": [
                "README.md contains the new note.",
                "Smoke test passes.",
            ],
        },
        "evidenceRefs": [],
    }

    plan = {
        "id": "plan-1",
        "runId": run_id,
        "type": "plan",
        "status": "confirmed",
        "authorRole": "coordinator",
        "schemaVersion": "1.0.0",
        "createdAt": created,
        "updatedAt": created,
        "content": {
            "steps": [
                "Append a single line to README.md.",
                "Run a smoke check on the file's existence.",
            ],
            "expectedFiles": ["README.md"],
            "riskLevel": "low",
            "rollbackPlan": "git checkout -- README.md",
        },
        "evidenceRefs": [
            {
                "id": "ev-status",
                "kind": "terminal",
                "uri": "evidence/git-status.txt",
                "summary": "git status before edits (mocked)",
            }
        ],
    }

    change = {
        "id": "change-1",
        "runId": run_id,
        "type": "change",
        "status": "confirmed",
        "authorRole": "implementer",
        "schemaVersion": "1.0.0",
        "createdAt": updated,
        "updatedAt": updated,
        "content": {
            "files": [
                {
                    "path": "README.md",
                    "reason": "Added a one-line note describing the demo repo.",
                    "intentMatch": "yes",
                    "flags": [],
                }
            ]
        },
        "evidenceRefs": [
            {
                "id": "ev-diff",
                "kind": "diff",
                "uri": "evidence/diff.patch",
                "summary": "Unified diff of the README.md change.",
            }
        ],
    }

    decision = {
        "id": "decision-1",
        "runId": run_id,
        "type": "decision",
        "status": "confirmed",
        "authorRole": "implementer",
        "schemaVersion": "1.0.0",
        "createdAt": updated,
        "updatedAt": updated,
        "content": {
            "decisions": [
                {
                    "decision": "Append, not insert at top.",
                    "alternatives": ["Insert near the title."],
                    "rationale": "Keeps the existing intro intact.",
                    "consequence": "Note is at the bottom; readers must scroll.",
                }
            ]
        },
        "evidenceRefs": [],
    }

    risk = {
        "id": "risk-1",
        "runId": run_id,
        "type": "risk",
        "status": "confirmed",
        "authorRole": "reviewer",
        "schemaVersion": "1.0.0",
        "createdAt": updated,
        "updatedAt": updated,
        "content": {
            "risks": [
                {
                    "item": "None identified — change is one line in a doc file.",
                    "severity": "low",
                    "mitigation": "n/a",
                }
            ],
            "driftSignals": [],
        },
        "evidenceRefs": [
            {
                "id": "ev-diff",
                "kind": "diff",
                "uri": "evidence/diff.patch",
                "summary": "Reviewer read the diff to confirm scope.",
            }
        ],
    }

    test = {
        "id": "test-1",
        "runId": run_id,
        "type": "test",
        "status": "confirmed",
        "authorRole": "tester",
        "schemaVersion": "1.0.0",
        "createdAt": updated,
        "updatedAt": updated,
        "content": {
            "commands": [
                {
                    "command": "test -f README.md && echo OK",
                    "status": "pass",
                    "summary": "Smoke check confirmed README.md exists.",
                }
            ],
            "manualVerification": [
                "Visually inspected the appended line."
            ],
            "unverified": [],
        },
        "evidenceRefs": [
            {
                "id": "ev-test",
                "kind": "test",
                "uri": "evidence/test-output.txt",
                "summary": "Captured smoke test output.",
            }
        ],
    }

    handoff = {
        "id": "handoff-1",
        "runId": run_id,
        "type": "handoff",
        "status": "confirmed",
        "authorRole": "coordinator",
        "schemaVersion": "1.0.0",
        "createdAt": updated,
        "updatedAt": updated,
        "content": {
            "summary": "Appended a one-line demo note to README.md.",
            "reviewFocus": ["README.md — read the appended line."],
            "mergeRecommendation": "merge",
            "blockingQuestions": [],
            "knownLimitations": [
                "Note placement is at the bottom of README.md.",
            ],
        },
        "evidenceRefs": [],
    }

    gate_results = {
        "runId": run_id,
        "schemaVersion": "1.0.0",
        "results": [
            {
                "id": "tests",
                "name": "Smoke test",
                "status": "pass",
                "summary": "Smoke test confirmed README.md still exists.",
                "evidenceRefs": [
                    {
                        "id": "ev-test",
                        "kind": "test",
                        "uri": "evidence/test-output.txt",
                        "summary": "Captured smoke test output.",
                    }
                ],
            },
            {
                "id": "scope-drift",
                "name": "Files outside intent scope",
                "status": "pass",
                "summary": "No files outside Intent Card allowedScope were modified.",
            },
            {
                "id": "merge-ready",
                "name": "Merge readiness",
                "status": "pass",
                "summary": "All cards confirmed; smoke test passed; no drift.",
            },
        ],
    }

    run_json = {
        "runId": run_id,
        "schemaVersion": "1.0.0",
        "createdAt": created,
        "updatedAt": updated,
        "status": "complete",
        "team": {
            "template": "default",
            "templateVersion": "1.0.0",
            "roles": ["coordinator", "implementer", "reviewer", "tester"],
        },
        "intentSummary": "Add a one-line note to README.md describing the demo repo.",
    }

    events = [
        {"ts": created, "role": "coordinator", "event": "harness.run.created",   "runId": run_id},
        {"ts": created, "role": "coordinator", "event": "harness.run.started",   "runId": run_id},
        {"ts": created, "role": "coordinator", "event": "harness.card.updated",  "runId": run_id, "cardType": "intent"},
        {"ts": created, "role": "coordinator", "event": "harness.card.updated",  "runId": run_id, "cardType": "plan"},
        {"ts": updated, "role": "implementer", "event": "harness.card.updated",  "runId": run_id, "cardType": "change"},
        {"ts": updated, "role": "implementer", "event": "harness.evidence.attached", "runId": run_id, "kind": "diff"},
        {"ts": updated, "role": "tester",      "event": "harness.gate.evaluated", "runId": run_id, "gate": "tests", "status": "pass"},
        {"ts": updated, "role": "coordinator", "event": "harness.run.completed", "runId": run_id},
    ]

    cards = {
        "intent": intent,
        "plan": plan,
        "change": change,
        "decision": decision,
        "risk": risk,
        "test": test,
        "handoff": handoff,
    }

    diff_patch = (
        "--- a/README.md\n"
        "+++ b/README.md\n"
        "@@\n"
        "+\n"
        "+(demo) This repository was set up by the RTK end-to-end demo.\n"
    )
    test_output = (
        "$ test -f README.md && echo OK\n"
        "OK\n"
        "Smoke test status: pass\n"
    )
    git_status = (
        "On branch demo\n"
        "Changes not staged for commit:\n"
        "  modified:   README.md\n"
        "\n"
        "no changes added to commit\n"
    )

    return {
        "run.json": run_json,
        "cards": cards,
        "gates": gate_results,
        "events": events,
        "evidence": {
            "diff.patch": diff_patch,
            "test-output.txt": test_output,
            "git-status.txt": git_status,
        },
    }


def _write_bundle(bundle_dir: Path, bundle: dict) -> None:
    bundle_dir.mkdir(parents=True, exist_ok=True)
    cards_dir = bundle_dir / "cards"
    cards_dir.mkdir(exist_ok=True)
    evidence_dir = bundle_dir / "evidence"
    evidence_dir.mkdir(exist_ok=True)
    gates_dir = bundle_dir / "gates"
    gates_dir.mkdir(exist_ok=True)

    (bundle_dir / "run.json").write_text(
        json.dumps(bundle["run.json"], indent=2) + "\n", encoding="utf-8"
    )
    for card_type, card in bundle["cards"].items():
        (cards_dir / f"{card_type}.json").write_text(
            json.dumps(card, indent=2) + "\n", encoding="utf-8"
        )
    (gates_dir / "gate-results.json").write_text(
        json.dumps(bundle["gates"], indent=2) + "\n", encoding="utf-8"
    )
    (bundle_dir / "events.jsonl").write_text(
        "\n".join(json.dumps(e) for e in bundle["events"]) + "\n",
        encoding="utf-8",
    )
    for fname, content in bundle["evidence"].items():
        (evidence_dir / fname).write_text(content, encoding="utf-8")


def _ensure_demo_readme(target: Path) -> None:
    """Make the demo realistic: actually append a line to README.md if there
    is one. If README.md does not exist, create a minimal one. The diff in
    the bundle describes this exact change."""
    readme = target / "README.md"
    note = "(demo) This repository was set up by the RTK end-to-end demo.\n"
    if readme.exists():
        existing = readme.read_text(encoding="utf-8")
        if note not in existing:
            readme.write_text(
                existing.rstrip() + "\n\n" + note,
                encoding="utf-8",
            )
        return
    readme.write_text(
        "# Demo Repository\n\n"
        "This is a temporary repo created by the RTK end-to-end demo.\n\n"
        + note,
        encoding="utf-8",
    )


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Mock harness for the RTK end-to-end demo. Writes an "
            "RTK-compatible run bundle. Does NOT run agents."
        ),
    )
    parser.add_argument(
        "--target-dir", "-t",
        default=".",
        help="Repo directory to write the bundle into (default: current dir).",
    )
    parser.add_argument(
        "--run-id",
        default="demo_run_001",
        help="Run identifier (default: demo_run_001). Used for the directory "
             "name and runId field. Allowed: [A-Za-z0-9_.-]",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing run bundle directory.",
    )
    parser.add_argument(
        "--touch-readme",
        action="store_true",
        default=True,
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args(argv)

    target = Path(args.target_dir).resolve()
    if not target.is_dir():
        print(f"ERROR  target dir does not exist: {target}", file=sys.stderr)
        return 1

    run_id = args.run_id
    if not _safe_run_id(run_id):
        print(
            f"ERROR  invalid run id {run_id!r} "
            f"(allowed characters: A-Z a-z 0-9 _ . -)",
            file=sys.stderr,
        )
        return 1

    bundle_dir = target / ".agent-runs" / run_id
    if bundle_dir.exists() and not args.force:
        print(
            f"ERROR  run bundle already exists: {bundle_dir}\n"
            f"       Use --force to overwrite, or pick a different --run-id.",
            file=sys.stderr,
        )
        return 2

    if args.touch_readme:
        _ensure_demo_readme(target)

    bundle = _build_bundle(run_id)
    _write_bundle(bundle_dir, bundle)

    print(f"Mock harness wrote run bundle: {bundle_dir}")
    print()
    print("Next steps:")
    print(f"  python3 src/teamkit.py validate-run  {bundle_dir}")
    print(f"  python3 src/teamkit.py score-run     {bundle_dir}")
    print(f"  python3 src/teamkit.py adapter-check {bundle_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
