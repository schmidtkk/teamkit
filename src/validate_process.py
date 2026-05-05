#!/usr/bin/env python3
"""
Repo Team Kit — Process Evidence Validator

Validates RTK process evidence JSON files against the stage-specific rules
defined in templates/default/process/TEAM_PROCESS.md. No external dependencies.

Usage:
  python3 src/validate_process.py --file path/to/evidence.json
  python3 src/validate_process.py --dir .claude/teamkit/evidence

Exit codes:
  0  All files valid
  1  One or more validation errors found
  2  Runtime error (file not found, invalid JSON, etc.)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_STAGES = frozenset(
    ["scope", "plan", "implement", "self-check", "review", "test", "release-summary"]
)
VALID_ROLES = frozenset(
    ["team-coordinator", "team-implementer", "team-reviewer", "team-tester"]
)
VALID_STATUSES = frozenset(["pass", "warn", "fail", "blocked"])
REQUIRED_FIELDS = ["runId", "stage", "ownerRole", "status", "summary", "evidence"]
ALLOWED_FIELDS = frozenset(
    REQUIRED_FIELDS + ["nextRequiredStage", "timestamp"]
)
EVIDENCE_ARRAY_FIELDS = frozenset(
    ["filesRead", "filesChanged", "commandsRun", "testsRun", "risks", "decisions"]
)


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
# Core validator
# ---------------------------------------------------------------------------

def validate_evidence(data: Any, filename: str = "<input>") -> ValidationResult:
    result = ValidationResult()

    if not isinstance(data, dict):
        result.error("Evidence file must be a JSON object")
        return result

    # Unknown fields
    for key in data:
        if key not in ALLOWED_FIELDS:
            result.error(f"Unknown field: {key}")

    # Required fields
    for field in REQUIRED_FIELDS:
        if field not in data:
            result.error(f"Missing required field: {field}")

    if result.errors:
        return result

    # Enum checks
    stage = data.get("stage", "")
    owner = data.get("ownerRole", "")
    status = data.get("status", "")
    summary = data.get("summary", "")
    evidence = data.get("evidence")

    if stage not in VALID_STAGES:
        result.error(f"Invalid stage: {stage!r} — expected one of {sorted(VALID_STAGES)}")

    if owner not in VALID_ROLES:
        result.error(f"Invalid ownerRole: {owner!r} — expected one of {sorted(VALID_ROLES)}")

    if status not in VALID_STATUSES:
        result.error(f"Invalid status: {status!r} — expected one of {sorted(VALID_STATUSES)}")

    if not isinstance(summary, str) or not summary.strip():
        result.error("Field 'summary' must be a non-empty string")

    if not isinstance(evidence, dict):
        result.error("Field 'evidence' must be an object")
        return result

    # evidence array fields must be arrays when present
    for arr_field in EVIDENCE_ARRAY_FIELDS:
        val = evidence.get(arr_field)
        if val is not None and not isinstance(val, list):
            result.error(
                f"evidence.{arr_field} must be an array when present, got {type(val).__name__}"
            )

    if result.errors:
        return result

    _ev = lambda key: evidence.get(key) or []

    # Stage-specific rules
    if stage == "implement":
        if owner != "team-implementer":
            result.error(
                f"Implement stage requires ownerRole 'team-implementer', got {owner!r}"
            )
        if status in ("pass", "warn") and not _ev("filesChanged"):
            result.error(
                f"Implement {status.upper()} requires evidence.filesChanged to be non-empty"
            )
        if status == "pass" and not summary.strip():
            result.error("Implement PASS requires a non-empty summary")

    elif stage == "review":
        if owner != "team-reviewer":
            result.error(
                f"Review stage requires ownerRole 'team-reviewer', got {owner!r}"
            )
        if status in ("pass", "warn") and not _ev("filesRead"):
            result.error(
                f"Review {status.upper()} requires evidence.filesRead to be non-empty"
            )
        if _ev("filesChanged"):
            result.error(
                "Review stage must not include evidence.filesChanged "
                "(reviewer must not modify code)"
            )

    elif stage == "test":
        if owner != "team-tester":
            result.error(
                f"Test stage requires ownerRole 'team-tester', got {owner!r}"
            )
        if status == "pass" and not _ev("commandsRun") and not _ev("testsRun"):
            result.error(
                "Test PASS requires evidence.commandsRun or evidence.testsRun to be non-empty"
            )

    elif stage == "release-summary":
        if owner != "team-coordinator":
            result.error(
                f"Release-summary stage requires ownerRole 'team-coordinator', got {owner!r}"
            )
        if status == "pass" and len(_ev("decisions")) < 3:
            result.error(
                "Release-summary PASS requires evidence.decisions to contain at least 3 entries"
            )

    elif stage == "scope":
        if owner != "team-coordinator":
            result.error(
                f"Scope stage requires ownerRole 'team-coordinator', got {owner!r}"
            )
        if status == "pass":
            if not _ev("decisions") and not _ev("risks"):
                result.warn(
                    "Scope PASS: evidence.decisions or evidence.risks is recommended "
                    "but not present"
                )

    elif stage == "plan":
        if owner not in ("team-coordinator", "team-implementer"):
            result.error(
                f"Plan stage requires ownerRole 'team-coordinator' or 'team-implementer', "
                f"got {owner!r}"
            )
        if status == "pass" and not _ev("filesRead") and not _ev("decisions"):
            result.error(
                "Plan PASS requires evidence.filesRead or evidence.decisions to be non-empty"
            )

    elif stage == "self-check":
        if owner != "team-implementer":
            result.error(
                f"Self-check stage requires ownerRole 'team-implementer', got {owner!r}"
            )
        if status in ("pass", "warn"):
            if not _ev("commandsRun") and not _ev("risks") and not _ev("decisions"):
                result.error(
                    f"Self-check {status.upper()} requires at least one of evidence.commandsRun, "
                    "evidence.risks, or evidence.decisions to be non-empty"
                )

    return result


# ---------------------------------------------------------------------------
# File loader
# ---------------------------------------------------------------------------

def validate_file(path: Path) -> ValidationResult:
    result = ValidationResult()
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        result.error(f"Cannot read file: {e}")
        return result
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        result.error(f"Invalid JSON: {e}")
        return result
    return validate_evidence(data, filename=str(path))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_result(path: Path, result: ValidationResult) -> None:
    label = "OK " if result.ok else "ERR"
    print(f"{label}    {path}")
    for w in result.warnings:
        print(f"  WARN  {w}")
    for e in result.errors:
        print(f"  ERROR {e}")


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate RTK process evidence JSON files."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--file", metavar="PATH", help="Validate a single evidence file")
    group.add_argument("--dir", metavar="DIR", help="Validate all *.json files in a directory")
    args = parser.parse_args(argv)

    any_errors = False

    if args.file:
        path = Path(args.file)
        if not path.exists():
            print(f"ERROR: file not found: {path}", file=sys.stderr)
            return 2
        result = validate_file(path)
        _print_result(path, result)
        if not result.ok:
            any_errors = True

    elif args.dir:
        directory = Path(args.dir)
        if not directory.is_dir():
            print(f"ERROR: not a directory: {directory}", file=sys.stderr)
            return 2
        files = sorted(directory.glob("*.json"))
        if not files:
            print(f"No *.json files found in {directory}")
            return 0
        for path in files:
            result = validate_file(path)
            _print_result(path, result)
            if not result.ok:
                any_errors = True

    return 1 if any_errors else 0


if __name__ == "__main__":
    sys.exit(main())
