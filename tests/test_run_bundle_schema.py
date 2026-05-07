#!/usr/bin/env python3
"""
Tests for the V0 run bundle schema files under src/schema/.

These tests don't run a full JSON-Schema engine (RTK is stdlib-only). They
verify that the schema files exist, parse as JSON, declare the required
fields and enums documented in docs/protocol/, and stay in sync with the
constants used by src/validate_run_bundle.py.

Run with:
  python3 tests/test_run_bundle_schema.py

Exit code: 0 = all pass, 1 = failures found.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
PLUGIN_ROOT = ROOT / "plugins" / "teamkit-plugin"
SCHEMA_DIR = PLUGIN_ROOT / "src" / "schema"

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


def _load(name: str) -> dict:
    path = SCHEMA_DIR / name
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
section("Schema files exist and parse")
# ---------------------------------------------------------------------------

for name in (
    "run-bundle.schema.json",
    "card.schema.json",
    "evidence-ref.schema.json",
    "gate-result.schema.json",
):
    p = SCHEMA_DIR / name
    check(f"{name} exists", p.exists(), str(p))
    if p.exists():
        try:
            json.loads(p.read_text(encoding="utf-8"))
            check(f"{name} parses as JSON", True)
        except json.JSONDecodeError as exc:
            check(f"{name} parses as JSON", False, str(exc))


# ---------------------------------------------------------------------------
section("Run bundle schema declares required fields")
# ---------------------------------------------------------------------------

run_schema = _load("run-bundle.schema.json")
expected = {"runId", "schemaVersion", "createdAt", "updatedAt", "status"}
check(
    "run-bundle required matches expected",
    expected.issubset(set(run_schema.get("required", []))),
    f"required={run_schema.get('required')}",
)
check(
    "run-bundle.status enum is in-progress/complete/aborted",
    set(run_schema["properties"]["status"]["enum"])
    == {"in-progress", "complete", "aborted"},
)


# ---------------------------------------------------------------------------
section("Card schema declares required fields and enums")
# ---------------------------------------------------------------------------

card_schema = _load("card.schema.json")
required = set(card_schema.get("required", []))
expected_required = {
    "id", "runId", "type", "status", "authorRole",
    "schemaVersion", "createdAt", "updatedAt", "content", "evidenceRefs",
}
check(
    "card schema required fields match",
    expected_required == required,
    f"missing={expected_required - required} extra={required - expected_required}",
)

type_enum = set(card_schema["properties"]["type"]["enum"])
expected_types = {"intent", "plan", "change", "decision", "risk", "test", "handoff"}
check("card.type enum has 7 required types", type_enum == expected_types)

status_enum = set(card_schema["properties"]["status"]["enum"])
expected_status = {
    "draft", "confirmed", "changed", "stale",
    "superseded", "blocked", "accepted",
}
check("card.status enum matches protocol", status_enum == expected_status)

role_enum = set(card_schema["properties"]["authorRole"]["enum"])
expected_roles = {"coordinator", "implementer", "reviewer", "tester", "integrator", "human"}
check("card.authorRole enum matches protocol", role_enum == expected_roles)


# ---------------------------------------------------------------------------
section("Evidence-ref schema declares kinds")
# ---------------------------------------------------------------------------

ev_schema = _load("evidence-ref.schema.json")
ev_required = set(ev_schema.get("required", []))
check("evidence-ref required = id/kind/uri", ev_required == {"id", "kind", "uri"})

ev_kinds = set(ev_schema["properties"]["kind"]["enum"])
expected_kinds = {
    "diff", "commit", "test", "log", "file", "screenshot",
    "issue", "pr", "terminal", "manual-note",
}
check("evidence-ref.kind enum matches protocol", ev_kinds == expected_kinds)


# ---------------------------------------------------------------------------
section("Gate-result schema declares statuses")
# ---------------------------------------------------------------------------

gate_schema = _load("gate-result.schema.json")
gate_required = set(gate_schema.get("required", []))
check(
    "gate-result top-level required = runId/schemaVersion/results",
    gate_required == {"runId", "schemaVersion", "results"},
)

gate_status_enum = set(
    gate_schema["$defs"]["gateResult"]["properties"]["status"]["enum"]
)
check(
    "gate result status enum = pass/fail/warn/skipped",
    gate_status_enum == {"pass", "fail", "warn", "skipped"},
)

gate_inner_required = set(
    gate_schema["$defs"]["gateResult"].get("required", [])
)
check(
    "gate result inner required = id/name/status/summary",
    gate_inner_required == {"id", "name", "status", "summary"},
)


# ---------------------------------------------------------------------------
section("Schemas in sync with validate_run_bundle constants")
# ---------------------------------------------------------------------------

import importlib.machinery
import importlib.util

VALIDATOR = PLUGIN_ROOT / "src" / "validate_run_bundle.py"
spec = importlib.util.spec_from_loader(
    "validate_run_bundle",
    importlib.machinery.SourceFileLoader("validate_run_bundle", str(VALIDATOR)),
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

check(
    "validator REQUIRED_CARD_TYPES matches schema enum",
    set(mod.REQUIRED_CARD_TYPES) == expected_types,
)
check(
    "validator CARD_STATUSES matches schema enum",
    mod.CARD_STATUSES == expected_status,
)
check(
    "validator CARD_AUTHOR_ROLES matches schema enum",
    mod.CARD_AUTHOR_ROLES == expected_roles,
)
check(
    "validator EVIDENCE_KINDS matches schema enum",
    mod.EVIDENCE_KINDS == expected_kinds,
)
check(
    "validator GATE_STATUSES matches schema enum",
    mod.GATE_STATUSES == {"pass", "fail", "warn", "skipped"},
)


# ---------------------------------------------------------------------------
print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")
sys.exit(0 if FAILED == 0 else 1)
