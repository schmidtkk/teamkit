#!/usr/bin/env python3
"""
RTK Mock Claude Hook Demo

Simulates a Claude Code session that uses RTK's project-level hook
enforcement. **Does NOT** spawn agents, call any external service, or
touch ~/.claude/teams. It simply invokes src/hook_enforcer.py in the
same order Claude Code project hooks would, while writing the matching
run-bundle files alongside.

Lifecycle simulated (matches templates/default/adapters/claude-code/
settings.example.json):

  1. coordinator.intent.opened      writes cards/intent.json
  2. coordinator.plan.ready         writes cards/plan.json
  3. implementer.change.applied     writes cards/change.json
                                          + evidence/diff.patch
  4. tester.test.verified           writes cards/test.json
                                          + evidence/test-output.txt
  5. reviewer.risk.reviewed         writes cards/risk.json
  6. reviewer.decision.ready        writes cards/decision.json
  7. coordinator.handoff.ready      writes cards/handoff.json

After the loop, runs:
  - teamkit validate-run on the bundle
  - teamkit score-run on the bundle

Failure-mode flags (used by tests; useful when demonstrating the
"hooks catch hallucinated completion" claim):

  --skip-event EVENT        skip both the file write and the hook call
  --remove-file PATH        remove this file after writing it but
                            BEFORE the corresponding hook runs
                            (PATH is relative to the bundle dir)
  --out-of-order EVENT      run EVENT first, before its prerequisites,
                            then continue with the remaining events
                            in their normal order

Usage:
  python3 demos/mock_claude_hook_run.py \\
      --target-dir /tmp/rtk-claude-hook-demo \\
      --run-id demo_run_001

Exit codes:
  0  All events accepted; validate-run passed; score-run reported
     a non-blocked status.
  1  At least one event was blocked OR validate-run failed.
  2  Setup error (target dir missing, bad run id, etc.).
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
HOOK_ENFORCER = ROOT / "plugins" / "teamkit-plugin" / "src" / "hook_enforcer.py"
TEAMKIT = ROOT / "plugins" / "teamkit-plugin" / "src" / "teamkit.py"
HOOK_FIXTURE = ROOT / "plugins" / "teamkit-plugin" / "templates" / "default" / "adapters" / "claude-code" / "hooks.json"

RUN_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")

# (event, role, stage)
EVENT_SEQUENCE = [
    ("coordinator.intent.opened",   "coordinator", "intent"),
    ("coordinator.plan.ready",      "coordinator", "plan"),
    ("implementer.change.applied",  "implementer", "change"),
    ("tester.test.verified",        "tester",      "test"),
    ("reviewer.risk.reviewed",      "reviewer",    "risk"),
    ("reviewer.decision.ready",     "reviewer",    "decision"),
    ("coordinator.handoff.ready",   "coordinator", "handoff"),
]


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _build_card(card_type: str, run_id: str, role: str) -> dict:
    """Return a minimal but schema-valid card object."""
    base = {
        "id": f"{card_type}-1",
        "runId": run_id,
        "type": card_type,
        "status": "confirmed",
        "authorRole": role,
        "schemaVersion": "1.0.0",
        "createdAt": _now_iso(),
        "updatedAt": _now_iso(),
        "content": {},
        "evidenceRefs": [],
    }
    if card_type == "intent":
        base["content"] = {
            "goal": "Demo: enforce Claude Code hook pipeline against RTK protocol.",
            "nonGoals": ["Do not run real agents."],
            "allowedScope": ["README.md"],
            "forbiddenScope": [".claude/", ".agent-runs/"],
            "invariants": [],
            "acceptanceCriteria": ["All 7 hook events recorded."],
        }
    elif card_type == "plan":
        base["content"] = {
            "steps": ["Apply the demo change.", "Run smoke test.", "Hand off."],
            "expectedFiles": ["README.md"],
            "riskLevel": "low",
            "rollbackPlan": "Revert README.md.",
        }
    elif card_type == "change":
        base["content"] = {
            "files": [
                {
                    "path": "README.md",
                    "reason": "Appended a demo line.",
                    "intentMatch": "yes",
                    "flags": [],
                }
            ]
        }
        base["evidenceRefs"] = [
            {"id": "ev-diff", "kind": "diff", "uri": "evidence/diff.patch"}
        ]
    elif card_type == "decision":
        base["content"] = {
            "decisions": [
                {
                    "decision": "Append, not insert at top.",
                    "alternatives": ["Insert near title."],
                    "rationale": "Keeps the existing intro intact.",
                    "consequence": "Note is at the bottom.",
                }
            ]
        }
    elif card_type == "risk":
        base["content"] = {
            "risks": [
                {"item": "None identified.", "severity": "low", "mitigation": "n/a"}
            ],
            "driftSignals": [],
        }
    elif card_type == "test":
        base["content"] = {
            "commands": [
                {"command": "test -f README.md && echo OK",
                 "status": "pass", "summary": "Smoke check OK."}
            ],
            "manualVerification": [],
            "unverified": [],
        }
        base["evidenceRefs"] = [
            {"id": "ev-test", "kind": "test", "uri": "evidence/test-output.txt"}
        ]
    elif card_type == "handoff":
        base["content"] = {
            "summary": "All hook events recorded.",
            "reviewFocus": ["README.md"],
            "mergeRecommendation": "merge",
            "blockingQuestions": [],
            "knownLimitations": [],
        }
    return base


# Map event -> (cards/files written before the hook fires for that event)
def _files_for_event(event: str, run_id: str) -> "list[tuple[str, object]]":
    """Return [(rel_path, content)] to write before this event's hook runs.

    `content` is either a dict (will be JSON-serialized) or a string.
    Paths are relative to the bundle directory.
    """
    if event == "coordinator.intent.opened":
        return [("cards/intent.json",  _build_card("intent", run_id, "coordinator"))]
    if event == "coordinator.plan.ready":
        return [("cards/plan.json",    _build_card("plan", run_id, "coordinator"))]
    if event == "implementer.change.applied":
        return [
            ("cards/change.json",      _build_card("change", run_id, "implementer")),
            ("evidence/diff.patch",
             "--- a/README.md\n+++ b/README.md\n@@\n+(demo) hook chain demo line\n"),
        ]
    if event == "tester.test.verified":
        return [
            ("cards/test.json",        _build_card("test", run_id, "tester")),
            ("evidence/test-output.txt",
             "$ test -f README.md && echo OK\nOK\nSmoke test status: pass\n"),
        ]
    if event == "reviewer.risk.reviewed":
        return [("cards/risk.json",     _build_card("risk", run_id, "reviewer"))]
    if event == "reviewer.decision.ready":
        return [("cards/decision.json", _build_card("decision", run_id, "reviewer"))]
    if event == "coordinator.handoff.ready":
        return [("cards/handoff.json",  _build_card("handoff", run_id, "coordinator"))]
    return []


def _write_run_json(bundle_dir: Path, run_id: str) -> None:
    payload = {
        "runId": run_id,
        "schemaVersion": "1.0.0",
        "createdAt": _now_iso(),
        "updatedAt": _now_iso(),
        "status": "in-progress",
        "team": {
            "template": "default",
            "templateVersion": "1.0.0",
            "roles": ["coordinator", "implementer", "reviewer", "tester"],
        },
        "intentSummary": "Mock Claude hook demo — exercise hook_enforcer end-to-end.",
    }
    (bundle_dir / "run.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )


def _write_seed_gate_results(bundle_dir: Path, run_id: str) -> None:
    """Seed gate-results.json with non-hook gates so a successful run can
    reach merge_ready. The hook_enforcer upserts the
    'teamkit-hook-enforcement' entry on top of these."""
    gates_dir = bundle_dir / "gates"
    gates_dir.mkdir(parents=True, exist_ok=True)
    seed = {
        "runId": run_id,
        "schemaVersion": "1.0.0",
        "results": [
            {
                "id": "tests",
                "name": "Smoke test",
                "status": "pass",
                "summary": "Smoke check confirmed README.md still exists.",
                "evidenceRefs": [
                    {"id": "ev-test", "kind": "test",
                     "uri": "evidence/test-output.txt"}
                ],
            },
            {
                "id": "scope-drift",
                "name": "Files outside intent scope",
                "status": "pass",
                "summary": "No files outside Intent Card allowedScope were modified.",
            },
        ],
    }
    (gates_dir / "gate-results.json").write_text(
        json.dumps(seed, indent=2) + "\n", encoding="utf-8"
    )


def _finalize_gate_results(bundle_dir: Path, all_events_passed: bool) -> None:
    """Append a 'merge-ready' gate AFTER the loop. Only mark pass when every
    hook event was accepted; otherwise mark fail so score-run reports a
    blocked status."""
    gate_file = bundle_dir / "gates" / "gate-results.json"
    try:
        data = json.loads(gate_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {"runId": "", "schemaVersion": "1.0.0", "results": []}
    if not isinstance(data.get("results"), list):
        data["results"] = []
    entry = {
        "id": "merge-ready",
        "name": "Merge readiness",
        "status": "pass" if all_events_passed else "fail",
        "summary": (
            "All hook events recorded; cards complete; tests pass."
            if all_events_passed else
            "Blocked: at least one hook event was not accepted."
        ),
    }
    replaced = False
    for i, g in enumerate(data["results"]):
        if isinstance(g, dict) and g.get("id") == "merge-ready":
            data["results"][i] = entry
            replaced = True
            break
    if not replaced:
        data["results"].append(entry)
    gate_file.write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )


def _ensure_demo_readme(target: Path) -> None:
    note = "(demo) Claude Code hook chain demo touched this README.\n"
    readme = target / "README.md"
    if readme.exists():
        existing = readme.read_text(encoding="utf-8")
        if note not in existing:
            readme.write_text(
                existing.rstrip() + "\n\n" + note, encoding="utf-8"
            )
    else:
        readme.write_text(
            "# Demo Repo\n\nThis is a temp repo used by the RTK Claude hook demo.\n\n"
            + note,
            encoding="utf-8",
        )


def _write_bundle_file(bundle_dir: Path, rel: str, content) -> None:
    target = bundle_dir / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        target.write_text(content, encoding="utf-8")
    else:
        target.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")


def _reorder(seq, out_of_order: "str | None"):
    """If --out-of-order EV was passed, move EV to the front of the sequence."""
    if not out_of_order:
        return list(seq)
    head = [t for t in seq if t[0] == out_of_order]
    rest = [t for t in seq if t[0] != out_of_order]
    return head + rest


def _call_hook_enforcer(
    target: Path, run_id: str, event: str, role: str, stage: str
) -> "tuple[int, str]":
    proc = subprocess.run(
        [
            sys.executable, str(HOOK_ENFORCER),
            "--repo", str(target),
            "--run-id", run_id,
            "--event", event,
            "--role", role,
            "--stage", stage,
        ],
        capture_output=True, text=True,
    )
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    return proc.returncode, (out or err)


def _call_teamkit(target: Path, args: list) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TEAMKIT)] + args,
        capture_output=True, text=True, cwd=str(target),
    )


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--target-dir", default=".")
    parser.add_argument("--run-id", default="demo_run_001")
    parser.add_argument(
        "--skip-event", action="append", default=[],
        help="Skip this event (and the file writes that go with it).",
    )
    parser.add_argument(
        "--remove-file", action="append", default=[],
        help="Delete this bundle-relative path right before its hook fires.",
    )
    parser.add_argument(
        "--out-of-order",
        help="Move this event to the front of the sequence to force a "
             "missing-prerequisite block.",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Overwrite an existing bundle / runtime state for this run id.",
    )
    args = parser.parse_args(argv)

    target = Path(args.target_dir).resolve()
    target.mkdir(parents=True, exist_ok=True)

    run_id = args.run_id
    if not RUN_ID_RE.match(run_id):
        print(
            f"ERROR  invalid run id {run_id!r} "
            f"(allowed: A-Z a-z 0-9 _ . -)",
            file=sys.stderr,
        )
        return 2

    bundle_dir = target / ".agent-runs" / run_id
    runtime_dir = target / ".claude" / "teamkit" / "runtime" / run_id
    if (bundle_dir.exists() or runtime_dir.exists()) and not args.force:
        print(
            f"ERROR  bundle or runtime state already exists for "
            f"run_id={run_id!r}.\n"
            f"       Use --force to overwrite, or pick another run id.",
            file=sys.stderr,
        )
        return 2

    # Reset bundle + runtime
    if bundle_dir.exists():
        for p in sorted(bundle_dir.rglob("*"), reverse=True):
            try:
                if p.is_file() or p.is_symlink():
                    p.unlink()
                else:
                    p.rmdir()
            except OSError:
                pass
    if runtime_dir.exists():
        for p in sorted(runtime_dir.rglob("*"), reverse=True):
            try:
                if p.is_file() or p.is_symlink():
                    p.unlink()
                else:
                    p.rmdir()
            except OSError:
                pass

    bundle_dir.mkdir(parents=True, exist_ok=True)

    # Install registry
    hooks_dest = target / ".claude" / "teamkit" / "hooks.json"
    hooks_dest.parent.mkdir(parents=True, exist_ok=True)
    hooks_dest.write_text(
        HOOK_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8"
    )

    # Write run.json + seed gates
    _write_run_json(bundle_dir, run_id)
    _write_seed_gate_results(bundle_dir, run_id)
    _ensure_demo_readme(target)

    # Run events
    skip = set(args.skip_event)
    remove = set(args.remove_file)
    sequence = _reorder(EVENT_SEQUENCE, args.out_of_order)

    print(f"Mock Claude hook demo — target={target} run_id={run_id}")
    print(f"  registry: {hooks_dest.relative_to(target)}")
    if skip:
        print(f"  skip events: {sorted(skip)}")
    if remove:
        print(f"  remove files: {sorted(remove)}")
    if args.out_of_order:
        print(f"  out-of-order: {args.out_of_order}")
    print()

    all_passed = True
    for event, role, stage in sequence:
        if event in skip:
            print(f"  SKIP    {event}")
            all_passed = False
            continue

        # Write bundle files for this event
        for rel, content in _files_for_event(event, run_id):
            _write_bundle_file(bundle_dir, rel, content)
            if rel in remove:
                try:
                    (bundle_dir / rel).unlink()
                except OSError:
                    pass

        code, msg = _call_hook_enforcer(target, run_id, event, role, stage)
        if code == 0:
            print(f"  OK      {event}")
        else:
            print(f"  BLOCK   {event}: {msg}")
            all_passed = False

    # Finalize merge-ready gate based on event outcome
    _finalize_gate_results(bundle_dir, all_passed)

    print()
    print(f"Bundle: {bundle_dir}")

    print()
    print("validate-run:")
    proc = _call_teamkit(target, ["validate-run", str(bundle_dir)])
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    validate_ok = (proc.returncode == 0)

    print()
    print("score-run:")
    proc = _call_teamkit(target, ["score-run", str(bundle_dir)])
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    score_text = proc.stdout

    suggested = "(unknown)"
    for line in score_text.splitlines():
        line = line.strip()
        if line.startswith("Suggested status:"):
            suggested = line.split(":", 1)[1].strip()
            break

    print()
    if all_passed and validate_ok:
        print(f"DEMO RESULT  good run, suggested status: {suggested}")
        return 0
    print(
        f"DEMO RESULT  blocked run, suggested status: {suggested}",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
