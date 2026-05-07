#!/usr/bin/env python3
"""
Tests for src/hook_enforcer.py.

Run with:
  python3 tests/test_hook_enforcer.py

Stdlib only. Exit 0 = all pass.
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
ENFORCER = PLUGIN_ROOT / "src" / "hook_enforcer.py"
VALID_HOOKS = PLUGIN_ROOT / "templates" / "default" / "adapters" / "claude-code" / "hooks.json"
INVALID_HOOKS = (
    ROOT
    / "tests"
    / "hook_fixtures"
    / "claude_hooks_invalid_missing_requires"
    / "hooks.json"
)

_spec = importlib.util.spec_from_loader(
    "hook_enforcer",
    importlib.machinery.SourceFileLoader("hook_enforcer", str(ENFORCER)),
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
enforce = _mod.enforce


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
# Per-test scaffolding
# ---------------------------------------------------------------------------

CARD_SKELETON = {
    "id": "x",
    "runId": "<runid>",
    "type": "<t>",
    "status": "confirmed",
    "authorRole": "coordinator",
    "schemaVersion": "1.0.0",
    "createdAt": "2026-05-06T00:00:00Z",
    "updatedAt": "2026-05-06T00:00:00Z",
    "content": {},
    "evidenceRefs": [],
}


def _new_repo(hooks_src: Path = VALID_HOOKS) -> Path:
    """Create a temp repo with .claude/teamkit/hooks.json populated."""
    repo = Path(tempfile.mkdtemp(prefix="rtk-hook-"))
    (repo / ".claude" / "teamkit").mkdir(parents=True)
    (repo / ".claude" / "teamkit" / "hooks.json").write_text(
        hooks_src.read_text(encoding="utf-8"), encoding="utf-8"
    )
    return repo


def _make_card(repo: Path, run_id: str, name: str) -> None:
    cards_dir = repo / ".agent-runs" / run_id / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    card = dict(CARD_SKELETON)
    card["runId"] = run_id
    card["type"] = name
    (cards_dir / f"{name}.json").write_text(
        json.dumps(card), encoding="utf-8"
    )


def _make_evidence(repo: Path, run_id: str, rel: str, content: str = "x") -> None:
    p = repo / ".agent-runs" / run_id / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def _state_events(repo: Path, run_id: str) -> list[str]:
    state = repo / ".claude" / "teamkit" / "runtime" / run_id / "hook-state.json"
    if not state.exists():
        return []
    data = json.loads(state.read_text(encoding="utf-8"))
    return [e.get("event") for e in data.get("events", []) if isinstance(e, dict)]


# ---------------------------------------------------------------------------
section("First event with no prerequisites is accepted")
# ---------------------------------------------------------------------------

repo = _new_repo()
try:
    _make_card(repo, "r1", "intent")
    code, reason = enforce(repo, "r1", "coordinator.intent.opened",
                           "coordinator", "intent")
    check("first event accepted", code == 0, f"reason={reason}")
    check("attestation file written",
          (repo / ".claude" / "teamkit" / "runtime" / "r1"
           / "attestations" / "coordinator.intent.opened.json").exists())
    check("hook-enforcement.json written",
          (repo / ".agent-runs" / "r1" / "gates" / "hook-enforcement.json").exists())
    check("gate-results.json upserted",
          (repo / ".agent-runs" / "r1" / "gates" / "gate-results.json").exists())
    grdata = json.loads(
        (repo / ".agent-runs" / "r1" / "gates" / "gate-results.json").read_text(
            encoding="utf-8"
        )
    )
    ids = [r.get("id") for r in grdata.get("results", []) if isinstance(r, dict)]
    check("gate-results contains teamkit-hook-enforcement",
          "teamkit-hook-enforcement" in ids, f"ids={ids}")
finally:
    shutil.rmtree(repo, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Recording the same event twice is idempotent (exit 0)")
# ---------------------------------------------------------------------------

repo = _new_repo()
try:
    _make_card(repo, "r1b", "intent")
    code1, reason1 = enforce(repo, "r1b", "coordinator.intent.opened",
                               "coordinator", "intent")
    check("first record succeeds", code1 == 0, f"reason={reason1}")

    # Record the same event again — should succeed (idempotent), not block
    code2, reason2 = enforce(repo, "r1b", "coordinator.intent.opened",
                               "coordinator", "intent")
    check("second record is idempotent (rc=0, not 1)", code2 == 0,
          f"reason={reason2}")
    check("idempotent reason mentions already recorded",
          "already recorded" in reason2, reason2)
    # State should still have exactly one entry for this event
    state_path = (repo / ".claude" / "teamkit" / "runtime" / "r1b"
                  / "hook-state.json")
    state_data = json.loads(state_path.read_text(encoding="utf-8"))
    evts = [e.get("event") for e in state_data.get("events", [])
            if isinstance(e, dict)]
    count = sum(1 for e in evts if e == "coordinator.intent.opened")
    check("event appears exactly once in state", count == 1,
          f"count={count} events={evts}")
finally:
    shutil.rmtree(repo, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Event blocked when prerequisite is missing")
# ---------------------------------------------------------------------------

repo = _new_repo()
try:
    _make_card(repo, "r2", "plan")
    code, reason = enforce(repo, "r2", "coordinator.plan.ready",
                           "coordinator", "plan")
    check("missing prereq blocks event", code == 1, f"reason={reason}")
    check("reason names the missing prereq",
          "missing prerequisite hooks" in reason
          and "coordinator.intent.opened" in reason,
          reason)
    check("hook-enforcement.json reflects fail",
          json.loads(
              (repo / ".agent-runs" / "r2" / "gates" / "hook-enforcement.json")
              .read_text(encoding="utf-8")
          )["status"] == "fail")
    check("hook state did NOT record the event",
          _state_events(repo, "r2") == [])
finally:
    shutil.rmtree(repo, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Required cards are checked")
# ---------------------------------------------------------------------------

repo = _new_repo()
try:
    code, reason = enforce(repo, "r3", "coordinator.intent.opened",
                           "coordinator", "intent")
    check("missing required card blocks event", code == 1, reason)
    check("reason names missing cards",
          "missing required cards" in reason and "intent" in reason, reason)
finally:
    shutil.rmtree(repo, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Required files are checked")
# ---------------------------------------------------------------------------

repo = _new_repo()
try:
    # Set up state so prereqs through implementer.change.applied are present
    for ev, role, stage, card_extra in [
        ("coordinator.intent.opened", "coordinator", "intent", []),
        ("coordinator.plan.ready", "coordinator", "plan", []),
        ("implementer.change.applied", "implementer", "change",
         ["evidence/diff.patch"]),
    ]:
        _make_card(repo, "r4", stage)
        for f in card_extra:
            _make_evidence(repo, "r4", f)
        c, _ = enforce(repo, "r4", ev, role, stage)
        if c != 0:
            check(f"setup {ev} OK", False, f"unexpected blocked: {ev}")
            break

    # Now try tester.test.verified WITHOUT writing evidence/test-output.txt
    _make_card(repo, "r4", "test")
    code, reason = enforce(repo, "r4", "tester.test.verified",
                           "tester", "test")
    check("missing required file blocks event", code == 1, reason)
    check("reason names the missing file",
          "missing required files" in reason
          and "test-output.txt" in reason, reason)
finally:
    shutil.rmtree(repo, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Handler nonzero exit causes failure")
# ---------------------------------------------------------------------------

repo = _new_repo()
try:
    # Override the registry with a single event that runs `false`
    bad = {
        "version": "v0",
        "events": {
            "x.run": {
                "requires": [],
                "handlers": ["false"],
            }
        },
    }
    (repo / ".claude" / "teamkit" / "hooks.json").write_text(
        json.dumps(bad), encoding="utf-8"
    )
    code, reason = enforce(repo, "rh", "x.run", "coordinator", "stage")
    check("handler failure blocks event", code == 1, reason)
    check("reason mentions handler",
          "handler" in reason.lower(), reason)
finally:
    shutil.rmtree(repo, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Unknown event fails clearly")
# ---------------------------------------------------------------------------

repo = _new_repo()
try:
    code, reason = enforce(repo, "ru", "made.up.event",
                           "coordinator", "intent")
    check("unknown event exits 2", code == 2, f"reason={reason}")
    check("reason mentions unknown event",
          "unknown event" in reason.lower(), reason)
finally:
    shutil.rmtree(repo, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Invalid hooks.json fails clearly")
# ---------------------------------------------------------------------------

repo = _new_repo(INVALID_HOOKS)
try:
    code, reason = enforce(repo, "ri", "coordinator.plan.ready",
                           "coordinator", "plan")
    check("malformed registry exits 2", code == 2, reason)
    check("reason names the offending field",
          "requires" in reason.lower(), reason)
finally:
    shutil.rmtree(repo, ignore_errors=True)

# Missing registry
repo = Path(tempfile.mkdtemp(prefix="rtk-hook-"))
try:
    (repo / ".claude" / "teamkit").mkdir(parents=True, exist_ok=True)
    code, reason = enforce(repo, "rm", "coordinator.intent.opened",
                           "coordinator", "intent")
    check("missing registry exits 2", code == 2, reason)
    check("reason mentions hook registry",
          "hook registry" in reason.lower(), reason)
finally:
    shutil.rmtree(repo, ignore_errors=True)


# ---------------------------------------------------------------------------
section("Argument validation")
# ---------------------------------------------------------------------------

repo = _new_repo()
try:
    code, reason = enforce(repo, "../escape",
                           "coordinator.intent.opened",
                           "coordinator", "intent")
    check("unsafe run id rejected", code == 2, reason)
    check("unsafe run id reason mentions run id",
          "run id" in reason.lower(), reason)

    code, reason = enforce(repo, "ok",
                           "Bad Event With Spaces",
                           "coordinator", "intent")
    check("bad event name rejected", code == 2, reason)
    check("bad event name reason mentions event",
          "event" in reason.lower(), reason)
finally:
    shutil.rmtree(repo, ignore_errors=True)


# ---------------------------------------------------------------------------
section("CLI exit codes")
# ---------------------------------------------------------------------------

repo = _new_repo()
try:
    _make_card(repo, "cli1", "intent")
    proc = subprocess.run(
        [
            sys.executable, str(ENFORCER),
            "--repo", str(repo),
            "--run-id", "cli1",
            "--event", "coordinator.intent.opened",
            "--role", "coordinator",
            "--stage", "intent",
        ],
        capture_output=True, text=True,
    )
    check("CLI accepted event exits 0", proc.returncode == 0,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")

    proc = subprocess.run(
        [
            sys.executable, str(ENFORCER),
            "--repo", str(repo),
            "--run-id", "cli1",
            "--event", "no.such.event",
            "--role", "coordinator",
            "--stage", "intent",
        ],
        capture_output=True, text=True,
    )
    check("CLI unknown event exits 2", proc.returncode == 2,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
finally:
    shutil.rmtree(repo, ignore_errors=True)


# ---------------------------------------------------------------------------
print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")
sys.exit(0 if FAILED == 0 else 1)
