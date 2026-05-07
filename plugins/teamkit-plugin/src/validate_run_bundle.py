#!/usr/bin/env python3
"""
Repo Team Kit — Run Bundle Validator

Validates a repo-local agent-team run bundle directory against the V0
card-based protocol. Run bundles live at:

  .agent-runs/<runId>/
    run.json
    cards/
      intent.json
      plan.json
      change.json
      decision.json
      risk.json
      test.json
      handoff.json
    evidence/...
    gates/gate-results.json   (optional)
    events.jsonl              (optional)

Validation rules (V0):
  * run.json exists, parses, has required fields.
  * cards/ exists.
  * All required card types are present, exactly once.
  * Every card has valid required top-level fields and valid enum values.
  * Every card runId matches run.json runId.
  * Local evidenceRefs (kind in {file,diff,test,log,terminal,manual-note})
    with relative uri must resolve to an existing file inside the bundle.
  * If gates/ exists, gates/gate-results.json must exist, parse, have a
    matching runId, and a well-formed results array. Any gate result with
    status=fail is reported as a validation error.
  * Cross-card: change.content.files paths must be a subset of
    plan.content.expectedFiles when both are present.
  * Malformed JSON files are reported clearly.

This validator is dependency-free (Python stdlib only) and performs no
network access. It never reads or writes ~/.claude/teams.

Usage:
  python3 src/validate_run_bundle.py path/to/run_bundle_dir

Exit codes:
  0  Bundle is valid.
  1  One or more validation errors found.
  2  Runtime error (path not found, etc.).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Constants — must match src/schema/*.schema.json and docs/protocol/*.md
# ---------------------------------------------------------------------------

REQUIRED_CARD_TYPES = (
    "intent",
    "plan",
    "change",
    "decision",
    "risk",
    "test",
    "handoff",
)

CARD_REQUIRED_FIELDS = (
    "id",
    "runId",
    "type",
    "status",
    "authorRole",
    "schemaVersion",
    "createdAt",
    "updatedAt",
    "content",
    "evidenceRefs",
)

CARD_STATUSES = frozenset(
    ["draft", "confirmed", "changed", "stale", "superseded", "blocked", "accepted"]
)

CARD_AUTHOR_ROLES = frozenset(
    ["coordinator", "implementer", "reviewer", "tester", "integrator", "human"]
)

EVIDENCE_KINDS = frozenset(
    ["diff", "commit", "test", "log", "file", "screenshot", "issue", "pr",
     "terminal", "manual-note"]
)

LOCAL_EVIDENCE_KINDS = frozenset(
    ["diff", "test", "log", "file", "terminal", "manual-note"]
)

GATE_STATUSES = frozenset(["pass", "fail", "warn", "skipped"])

RUN_JSON_REQUIRED = ("runId", "schemaVersion", "createdAt", "updatedAt", "status")
RUN_STATUSES = frozenset(["in-progress", "complete", "aborted"])


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

class ValidationResult:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_remote_uri(uri: str) -> bool:
    """Treat URLs as remote — they are not validated for existence."""
    if not isinstance(uri, str):
        return False
    return "://" in uri or uri.startswith("http://") or uri.startswith("https://")


def _load_json(path: Path) -> "tuple[Any, str | None]":
    """Return (data, error_message). data is None on failure."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"Cannot read {path.name}: {exc}"
    try:
        return json.loads(text), None
    except json.JSONDecodeError as exc:
        return None, f"Invalid JSON in {path.name}: {exc.msg} at line {exc.lineno}"


def _validate_evidence_ref(
    ref: Any,
    *,
    parent_label: str,
    bundle_dir: Path,
    result: ValidationResult,
) -> None:
    """Validate a single evidenceRef object."""
    if not isinstance(ref, dict):
        result.error(
            f"{parent_label}: evidenceRef must be an object, got {type(ref).__name__}"
        )
        return

    for field in ("id", "kind", "uri"):
        if field not in ref:
            result.error(f"{parent_label}: evidenceRef missing required field '{field}'")
            return

    kind = ref.get("kind")
    uri = ref.get("uri")

    if not isinstance(kind, str) or kind not in EVIDENCE_KINDS:
        result.error(
            f"{parent_label}: evidenceRef.kind must be one of "
            f"{sorted(EVIDENCE_KINDS)}, got {kind!r}"
        )
        return

    if not isinstance(uri, str) or not uri:
        result.error(f"{parent_label}: evidenceRef.uri must be a non-empty string")
        return

    if kind not in LOCAL_EVIDENCE_KINDS:
        return

    if _is_remote_uri(uri):
        return

    if uri.startswith("/") or ".." in Path(uri).parts:
        result.error(
            f"{parent_label}: evidenceRef.uri {uri!r} must be a relative path "
            f"inside the run bundle (no '..' or absolute paths)"
        )
        return

    candidate = (bundle_dir / uri).resolve()
    try:
        candidate.relative_to(bundle_dir.resolve())
    except ValueError:
        result.error(
            f"{parent_label}: evidenceRef.uri {uri!r} resolves outside the run bundle"
        )
        return

    if not candidate.exists():
        result.error(
            f"{parent_label}: evidenceRef.uri {uri!r} points to a missing file "
            f"(expected at {candidate.relative_to(bundle_dir.resolve())})"
        )


def _validate_card(
    data: Any,
    *,
    expected_type: str,
    expected_run_id: str,
    bundle_dir: Path,
    file_label: str,
    result: ValidationResult,
) -> "dict | None":
    """Validate a single card dict. Returns the dict if structurally OK."""
    if not isinstance(data, dict):
        result.error(f"{file_label}: card file must be a JSON object")
        return None

    for field in CARD_REQUIRED_FIELDS:
        if field not in data:
            result.error(f"{file_label}: card missing required field '{field}'")

    card_type = data.get("type")
    if card_type != expected_type:
        result.error(
            f"{file_label}: card.type expected {expected_type!r}, got {card_type!r}"
        )

    run_id = data.get("runId")
    if run_id != expected_run_id:
        result.error(
            f"{file_label}: card.runId {run_id!r} does not match run.json runId "
            f"{expected_run_id!r}"
        )

    status = data.get("status")
    if status is not None and status not in CARD_STATUSES:
        result.error(
            f"{file_label}: card.status {status!r} is not a known value "
            f"(expected one of {sorted(CARD_STATUSES)})"
        )

    author = data.get("authorRole")
    if author is not None and author not in CARD_AUTHOR_ROLES:
        result.error(
            f"{file_label}: card.authorRole {author!r} is not a known value "
            f"(expected one of {sorted(CARD_AUTHOR_ROLES)})"
        )

    for str_field in ("id", "schemaVersion", "createdAt", "updatedAt"):
        v = data.get(str_field)
        if str_field in data and (not isinstance(v, str) or not v):
            result.error(f"{file_label}: card.{str_field} must be a non-empty string")

    if "content" in data and not isinstance(data["content"], dict):
        result.error(f"{file_label}: card.content must be an object")

    refs = data.get("evidenceRefs")
    if "evidenceRefs" in data:
        if not isinstance(refs, list):
            result.error(f"{file_label}: card.evidenceRefs must be an array")
        else:
            for idx, ref in enumerate(refs):
                _validate_evidence_ref(
                    ref,
                    parent_label=f"{file_label}.evidenceRefs[{idx}]",
                    bundle_dir=bundle_dir,
                    result=result,
                )

    return data if isinstance(data, dict) else None


def _validate_run_json(
    data: Any, *, file_label: str, result: ValidationResult
) -> "tuple[str | None, dict | None]":
    """Return (runId, run_data) on structural success, otherwise (None, None)."""
    if not isinstance(data, dict):
        result.error(f"{file_label}: must be a JSON object")
        return None, None

    for field in RUN_JSON_REQUIRED:
        if field not in data:
            result.error(f"{file_label}: missing required field '{field}'")

    run_id = data.get("runId")
    if run_id is not None and (not isinstance(run_id, str) or not run_id):
        result.error(f"{file_label}: runId must be a non-empty string")

    status = data.get("status")
    if status is not None and status not in RUN_STATUSES:
        result.error(
            f"{file_label}: status {status!r} is not a known value "
            f"(expected one of {sorted(RUN_STATUSES)})"
        )

    if isinstance(run_id, str) and run_id:
        return run_id, data
    return None, data if isinstance(data, dict) else None


def _validate_gates(
    bundle_dir: Path,
    *,
    expected_run_id: str,
    result: ValidationResult,
) -> "list[dict]":
    """Validate gates/gate-results.json if gates/ exists. Returns gate dicts."""
    gates_dir = bundle_dir / "gates"
    if not gates_dir.exists():
        return []

    gate_file = gates_dir / "gate-results.json"
    if not gate_file.exists():
        result.error(
            "gates/ directory exists but gates/gate-results.json is missing"
        )
        return []

    data, err = _load_json(gate_file)
    if err is not None:
        result.error(err)
        return []
    if not isinstance(data, dict):
        result.error("gates/gate-results.json: must be a JSON object")
        return []

    for field in ("runId", "schemaVersion", "results"):
        if field not in data:
            result.error(
                f"gates/gate-results.json: missing required field '{field}'"
            )

    gate_run_id = data.get("runId")
    if gate_run_id != expected_run_id:
        result.error(
            f"gates/gate-results.json: runId {gate_run_id!r} does not match "
            f"run.json runId {expected_run_id!r}"
        )

    results = data.get("results")
    if not isinstance(results, list):
        result.error("gates/gate-results.json: 'results' must be an array")
        return []

    valid_gates: list[dict] = []
    for idx, g in enumerate(results):
        label = f"gates/gate-results.json.results[{idx}]"
        if not isinstance(g, dict):
            result.error(f"{label}: must be an object")
            continue
        for field in ("id", "name", "status", "summary"):
            if field not in g:
                result.error(f"{label}: missing required field '{field}'")
        status = g.get("status")
        if status is not None and status not in GATE_STATUSES:
            result.error(
                f"{label}: status {status!r} is not a known value "
                f"(expected one of {sorted(GATE_STATUSES)})"
            )
        refs = g.get("evidenceRefs")
        if refs is not None:
            if not isinstance(refs, list):
                result.error(f"{label}: evidenceRefs must be an array")
            else:
                for j, ref in enumerate(refs):
                    _validate_evidence_ref(
                        ref,
                        parent_label=f"{label}.evidenceRefs[{j}]",
                        bundle_dir=bundle_dir,
                        result=result,
                    )
        valid_gates.append(g if isinstance(g, dict) else {})

    for g in valid_gates:
        if g.get("status") == "fail":
            gate_id = g.get("id", "<unknown>")
            summary = g.get("summary", "")
            result.error(
                f"gate {gate_id!r} reports status=fail: {summary}"
            )

    return valid_gates


def _cross_validate_change_in_plan(
    cards: "dict[str, dict]", *, result: ValidationResult
) -> None:
    """If both plan and change cards declare file lists, change paths must be a
    subset of plan.expectedFiles."""
    plan = cards.get("plan")
    change = cards.get("change")
    if not isinstance(plan, dict) or not isinstance(change, dict):
        return

    plan_content = plan.get("content")
    change_content = change.get("content")
    if not isinstance(plan_content, dict) or not isinstance(change_content, dict):
        return

    expected = plan_content.get("expectedFiles")
    files = change_content.get("files")
    if not isinstance(expected, list) or not isinstance(files, list):
        return

    expected_set = {p for p in expected if isinstance(p, str)}
    if not expected_set:
        return

    for entry in files:
        if not isinstance(entry, dict):
            continue
        path = entry.get("path")
        if not isinstance(path, str):
            continue
        if path not in expected_set:
            result.error(
                f"change card: file {path!r} was changed but is not in "
                f"plan.content.expectedFiles (cross-card scope drift)"
            )


# ---------------------------------------------------------------------------
# Top-level validator
# ---------------------------------------------------------------------------

def validate_bundle(bundle_dir: Path) -> ValidationResult:
    result = ValidationResult()

    if not bundle_dir.exists():
        result.error(f"run bundle directory not found: {bundle_dir}")
        return result
    if not bundle_dir.is_dir():
        result.error(f"run bundle path is not a directory: {bundle_dir}")
        return result

    run_json = bundle_dir / "run.json"
    if not run_json.exists():
        result.error("run.json is missing")
        return result

    run_data, err = _load_json(run_json)
    if err is not None:
        result.error(err)
        return result

    expected_run_id, _run = _validate_run_json(
        run_data, file_label="run.json", result=result
    )
    if expected_run_id is None:
        return result

    cards_dir = bundle_dir / "cards"
    if not cards_dir.exists():
        result.error("cards/ directory is missing")
        return result
    if not cards_dir.is_dir():
        result.error("cards/ exists but is not a directory")
        return result

    cards: "dict[str, dict]" = {}
    seen_types: "dict[str, int]" = {}

    for card_type in REQUIRED_CARD_TYPES:
        card_path = cards_dir / f"{card_type}.json"
        if not card_path.exists():
            result.error(
                f"required card type {card_type!r} is missing "
                f"(expected at cards/{card_type}.json)"
            )
            continue

        data, err = _load_json(card_path)
        if err is not None:
            result.error(err)
            continue

        validated = _validate_card(
            data,
            expected_type=card_type,
            expected_run_id=expected_run_id,
            bundle_dir=bundle_dir,
            file_label=f"cards/{card_type}.json",
            result=result,
        )
        if validated is not None:
            cards[card_type] = validated
            seen_types[card_type] = seen_types.get(card_type, 0) + 1

    extra = sorted(p for p in cards_dir.glob("*.json")
                   if p.stem not in REQUIRED_CARD_TYPES)
    for extra_path in extra:
        result.error(
            f"unexpected card file cards/{extra_path.name} — V0 supports only "
            f"{sorted(REQUIRED_CARD_TYPES)}"
        )

    for card_type, count in seen_types.items():
        if count != 1:
            result.error(
                f"required card type {card_type!r} must appear exactly once, "
                f"found {count}"
            )

    _validate_gates(bundle_dir, expected_run_id=expected_run_id, result=result)

    _cross_validate_change_in_plan(cards, result=result)

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_result(bundle_dir: Path, result: ValidationResult) -> None:
    label = "OK " if result.ok else "ERR"
    print(f"{label}    {bundle_dir}")
    for w in result.warnings:
        print(f"  WARN  {w}")
    for e in result.errors:
        print(f"  ERROR {e}")


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate an RTK run bundle directory."
    )
    parser.add_argument("bundle_dir", help="Path to the run bundle directory.")
    args = parser.parse_args(argv)

    bundle_dir = Path(args.bundle_dir)

    if not bundle_dir.exists():
        print(f"ERROR: path not found: {bundle_dir}", file=sys.stderr)
        return 2

    result = validate_bundle(bundle_dir)
    _print_result(bundle_dir, result)

    if result.ok:
        print(f"\nRun bundle valid: {bundle_dir}")
        return 0
    print(
        f"\nRun bundle invalid: {len(result.errors)} error(s) found.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
