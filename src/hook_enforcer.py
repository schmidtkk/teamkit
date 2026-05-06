#!/usr/bin/env python3
"""
RTK Claude Code Hook Enforcer (V0)

This script is the deterministic check a Claude Code project-level hook
calls when a teammate or subagent transitions through a lifecycle
event (intent opened, plan ready, change applied, etc.). RTK never
runs agents and never modifies ~/.claude/teams. The enforcer:

  1. Reads the repo-local registry  <repo>/.claude/teamkit/hooks.json.
  2. Looks up the event rule.
  3. Verifies prerequisite events were recorded (via hook-state.json).
  4. Verifies any `requiredCards` exist as cards/<name>.json in the
     bundle (.agent-runs/<runId>/).
  5. Verifies any `requiredFiles` exist relative to the bundle.
  6. Runs configured handlers (shell commands run with cwd=<repo>).
  7. On success: appends to hook-state.json and writes an attestation.
  8. Always: writes gates/hook-enforcement.json AND upserts a
     'teamkit-hook-enforcement' entry into gates/gate-results.json so
     the existing teamkit validate-run / score-run pipeline observes
     the outcome without any new code paths.

State / runtime files live at:
  <repo>/.claude/teamkit/runtime/<runId>/hook-state.json
  <repo>/.claude/teamkit/runtime/<runId>/attestations/<event>.json

Run bundle gate files live at:
  <repo>/.agent-runs/<runId>/gates/hook-enforcement.json
  <repo>/.agent-runs/<runId>/gates/gate-results.json   (upserted)

Usage:
  python3 src/hook_enforcer.py \\
      --repo /path/to/repo \\
      --run-id demo_run_001 \\
      --event tester.test.verified \\
      --role tester \\
      --stage test

Exit codes:
  0   Event accepted; hook gate is pass.
  1   Event blocked; hook gate is fail.
  2   Configuration / runtime error (registry missing, bad arguments,
      malformed registry, event not found, etc.).
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

HOOK_GATE_ID = "teamkit-hook-enforcement"
HOOK_GATE_NAME = "Team Kit hook enforcement"
HANDLER_TIMEOUT_SECONDS = 60

EVENT_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]*$")
RUN_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _safe_relative(rel: str) -> bool:
    """Return True if rel is a non-empty, non-absolute, non-traversing path."""
    if not isinstance(rel, str) or not rel:
        return False
    p = Path(rel)
    if p.is_absolute():
        return False
    if ".." in p.parts:
        return False
    return True


def _safe_load_registry(path: Path) -> "tuple[dict | None, str | None]":
    if not path.exists():
        return None, f"hook registry not found: {path}"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"cannot read {path}: {exc}"
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, (
            f"invalid JSON in {path}: {exc.msg} at line {exc.lineno}"
        )
    if not isinstance(data, dict):
        return None, f"{path}: top-level value must be a JSON object"
    if data.get("version") != "v0":
        return None, (
            f"{path}: unsupported version {data.get('version')!r} "
            f"(expected 'v0')"
        )
    events = data.get("events")
    if not isinstance(events, dict):
        return None, f"{path}: missing or non-object 'events' field"

    list_fields = ("requires", "handlers", "requiredCards", "requiredFiles")
    for ev_name, rule in events.items():
        if not EVENT_NAME_RE.match(ev_name):
            return None, f"{path}: invalid event name {ev_name!r}"
        if not isinstance(rule, dict):
            return None, (
                f"{path}: event {ev_name!r}: rule must be an object"
            )
        for f in list_fields:
            v = rule.get(f)
            if v is not None and not isinstance(v, list):
                return None, (
                    f"{path}: event {ev_name!r}: '{f}' must be a list"
                )
            if isinstance(v, list):
                for item in v:
                    if not isinstance(item, str) or not item:
                        return None, (
                            f"{path}: event {ev_name!r}: '{f}' entries "
                            f"must be non-empty strings"
                        )
        for f in ("description",):
            v = rule.get(f)
            if v is not None and not isinstance(v, str):
                return None, (
                    f"{path}: event {ev_name!r}: '{f}' must be a string"
                )
    return data, None


def _load_hook_state(state_path: Path) -> "dict":
    if not state_path.exists():
        return {"events": []}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"events": []}
    if not isinstance(data, dict):
        return {"events": []}
    if not isinstance(data.get("events"), list):
        data["events"] = []
    return data


def _save_hook_state(state_path: Path, state: dict) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps(state, indent=2) + "\n", encoding="utf-8"
    )


def _record_attestation(
    att_dir: Path, event: str, role: str, stage: str, run_id: str
) -> None:
    att_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "event": event,
        "role": role,
        "stage": stage,
        "time": _now_iso(),
        "runId": run_id,
    }
    (att_dir / f"{event}.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )


def _write_hook_gate_file(
    bundle_dir: Path, status: str, reason: str
) -> None:
    gates_dir = bundle_dir / "gates"
    gates_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "gateId": HOOK_GATE_ID,
        "status": status,
        "reason": reason,
        "updatedAt": _now_iso(),
    }
    (gates_dir / "hook-enforcement.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )


def _upsert_gate_results(
    bundle_dir: Path, run_id: str, status: str, reason: str
) -> None:
    """Add or update teamkit-hook-enforcement in gate-results.json.

    Other gate entries (`tests`, `merge-ready`, etc.) are owned by the
    harness or a test runner; the enforcer never modifies them.
    """
    gates_dir = bundle_dir / "gates"
    gates_dir.mkdir(parents=True, exist_ok=True)
    gate_file = gates_dir / "gate-results.json"

    data: "dict | None" = None
    if gate_file.exists():
        try:
            data = json.loads(gate_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = None
    if not isinstance(data, dict):
        data = {"runId": run_id, "schemaVersion": "1.0.0", "results": []}
    else:
        data.setdefault("runId", run_id)
        data.setdefault("schemaVersion", "1.0.0")
        if not isinstance(data.get("results"), list):
            data["results"] = []

    entry = {
        "id": HOOK_GATE_ID,
        "name": HOOK_GATE_NAME,
        "status": status,
        "summary": reason,
    }
    replaced = False
    for i, existing in enumerate(data["results"]):
        if isinstance(existing, dict) and existing.get("id") == HOOK_GATE_ID:
            data["results"][i] = entry
            replaced = True
            break
    if not replaced:
        data["results"].append(entry)

    gate_file.write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )


def _record_failure(
    bundle_dir: Path, run_id: str, reason: str
) -> None:
    """Best-effort gate write on failure. Never raises."""
    try:
        _write_hook_gate_file(bundle_dir, "fail", reason)
    except OSError:
        pass
    try:
        _upsert_gate_results(bundle_dir, run_id, "fail", reason)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Core enforcement
# ---------------------------------------------------------------------------

def enforce(
    repo: Path,
    run_id: str,
    event: str,
    role: str,
    stage: str,
) -> "tuple[int, str]":
    """Apply the registry rule for *event*. Return (exit_code, reason)."""
    if not RUN_ID_RE.match(run_id):
        return 2, f"invalid run id {run_id!r}"
    if not EVENT_NAME_RE.match(event):
        return 2, f"invalid event name {event!r}"
    if not isinstance(role, str) or not role:
        return 2, "role must be a non-empty string"
    if not isinstance(stage, str) or not stage:
        return 2, "stage must be a non-empty string"

    repo = Path(repo).resolve()
    if not repo.is_dir():
        return 2, f"repo path is not a directory: {repo}"

    registry_path = repo / ".claude" / "teamkit" / "hooks.json"
    registry, err = _safe_load_registry(registry_path)
    if err is not None:
        return 2, err

    rule = registry["events"].get(event)
    if rule is None:
        return 2, (
            f"unknown event {event!r}: not present in {registry_path}"
        )

    bundle_dir = repo / ".agent-runs" / run_id
    runtime_dir = repo / ".claude" / "teamkit" / "runtime" / run_id
    state_path = runtime_dir / "hook-state.json"
    att_dir = runtime_dir / "attestations"

    state = _load_hook_state(state_path)
    recorded = {
        e.get("event")
        for e in state.get("events", [])
        if isinstance(e, dict)
    }

    # Idempotent: if this event was already recorded, succeed without
    # re-checking prerequisites or re-writing. Hook commands for the same
    # event can fire multiple times across different SubagentStop events
    # (e.g. the coordinator's events are in every SubagentStop hook entry).
    # This also handles the case where the coordinator runs as the main
    # agent — its SubagentStop hooks never fire, so its events must be
    # recorded by a subsequent SubagentStop's hook command. When that
    # later command fires and tries to record coordinator.intent.opened
    # (already done), we just succeed instead of blocking.
    if event in recorded:
        return 0, f"event already recorded: {event}"

    # Prerequisites
    requires = rule.get("requires") or []
    missing_pre = [r for r in requires if r not in recorded]
    if missing_pre:
        reason = (
            f"missing prerequisite hooks: {', '.join(sorted(missing_pre))}"
        )
        _record_failure(bundle_dir, run_id, reason)
        return 1, reason

    # Required cards
    required_cards = rule.get("requiredCards") or []
    for c in required_cards:
        if not SAFE_NAME_RE.match(c):
            reason = (
                f"invalid requiredCards entry {c!r} in registry "
                f"(must match {SAFE_NAME_RE.pattern})"
            )
            return 2, reason
    missing_cards = [
        c for c in required_cards
        if not (bundle_dir / "cards" / f"{c}.json").exists()
    ]
    if missing_cards:
        reason = f"missing required cards: {', '.join(missing_cards)}"
        _record_failure(bundle_dir, run_id, reason)
        return 1, reason

    # Required files (relative to bundle dir)
    required_files = rule.get("requiredFiles") or []
    for f in required_files:
        if not _safe_relative(f):
            reason = (
                f"invalid requiredFiles entry {f!r} in registry "
                f"(must be a relative path inside the run bundle, "
                f"no '..' or absolute paths)"
            )
            return 2, reason
    missing_files = [
        f for f in required_files if not (bundle_dir / f).exists()
    ]
    if missing_files:
        reason = f"missing required files: {', '.join(missing_files)}"
        _record_failure(bundle_dir, run_id, reason)
        return 1, reason

    # Handlers
    handlers = rule.get("handlers") or []
    for cmd in handlers:
        try:
            res = subprocess.run(
                cmd,
                shell=True,
                cwd=str(repo),
                capture_output=True,
                text=True,
                timeout=HANDLER_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            reason = f"handler {cmd!r} timed out after {HANDLER_TIMEOUT_SECONDS}s"
            _record_failure(bundle_dir, run_id, reason)
            return 1, reason
        except (OSError, subprocess.SubprocessError) as exc:
            reason = f"handler {cmd!r} could not run: {exc}"
            _record_failure(bundle_dir, run_id, reason)
            return 1, reason
        if res.returncode != 0:
            reason = (
                f"handler {cmd!r} exited {res.returncode}: "
                f"{(res.stderr or res.stdout).strip()[:200]}"
            )
            _record_failure(bundle_dir, run_id, reason)
            return 1, reason

    # Success: append to state, write attestation, mark pass
    state.setdefault("runId", run_id)
    if not isinstance(state.get("events"), list):
        state["events"] = []
    state["events"].append({
        "event": event,
        "role": role,
        "stage": stage,
        "time": _now_iso(),
    })
    _save_hook_state(state_path, state)
    _record_attestation(att_dir, event, role, stage, run_id)

    reason = f"event recorded: {event}"
    _write_hook_gate_file(bundle_dir, "pass", reason)
    _upsert_gate_results(bundle_dir, run_id, "pass", reason)
    return 0, reason


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "RTK Claude Code hook enforcer. Called by a project-level "
            "Claude Code hook (or by the mock demo) to record and gate "
            "lifecycle events deterministically."
        ),
    )
    parser.add_argument(
        "--repo", default=".",
        help="Repo root that contains .claude/teamkit/hooks.json (default: .)",
    )
    parser.add_argument(
        "--run-id", required=True,
        help="Run identifier matching the .agent-runs/<runId>/ directory.",
    )
    parser.add_argument(
        "--event", required=True,
        help="Event id, e.g. tester.test.verified",
    )
    parser.add_argument(
        "--role", required=True,
        help="Role name, e.g. tester",
    )
    parser.add_argument(
        "--stage", required=True,
        help="Stage name, e.g. test",
    )
    args = parser.parse_args(argv)

    code, reason = enforce(
        Path(args.repo),
        args.run_id,
        args.event,
        args.role,
        args.stage,
    )

    if code == 0:
        print(f"OK       {args.event}: {reason}")
    else:
        print(f"BLOCKED  {args.event}: {reason}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
