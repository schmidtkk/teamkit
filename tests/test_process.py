#!/usr/bin/env python3
"""
Tests for Stage C.5 — Process Evidence Validator

Run with:
  python3 tests/test_process.py

No external dependencies — stdlib only.
Exit code: 0 = all pass, 1 = failures found.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Locate project root and import the validator
# ---------------------------------------------------------------------------

ROOT = Path(__file__).parent.parent
PLUGIN_ROOT = ROOT / "plugins" / "teamkit-plugin"
VALIDATE_PROCESS = PLUGIN_ROOT / "src" / "validate_process.py"
FIXTURES = ROOT / "tests" / "process_fixtures"

_spec = importlib.util.spec_from_loader(
    "validate_process",
    importlib.machinery.SourceFileLoader("validate_process", str(VALIDATE_PROCESS)),
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

validate_file = _mod.validate_file
validate_evidence = _mod.validate_evidence


# ---------------------------------------------------------------------------
# Minimal test harness (same style as test_schema.py)
# ---------------------------------------------------------------------------

PASSED = 0
FAILED = 0
SECTION: str = ""


def section(name: str) -> None:
    global SECTION
    SECTION = name
    print(f"\n{name}:")


def ok(name: str) -> None:
    global PASSED
    PASSED += 1
    print(f"  PASS  {name}")


def fail(name: str, detail: str = "") -> None:
    global FAILED
    FAILED += 1
    msg = f"  FAIL  {name}"
    if detail:
        msg += f"\n        {detail}"
    print(msg)


def check(name: str, condition: bool, detail: str = "") -> None:
    if condition:
        ok(name)
    else:
        fail(name, detail)


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _write_temp_evidence(data: dict) -> Path:
    tmp = Path(tempfile.mktemp(suffix=".json"))
    tmp.write_text(json.dumps(data), encoding="utf-8")
    return tmp


# ---------------------------------------------------------------------------
# validate_process.py file existence
# ---------------------------------------------------------------------------

section("Validator file existence")

check("src/validate_process.py exists", VALIDATE_PROCESS.exists())
check("src/schema/process-evidence.schema.json exists",
      (PLUGIN_ROOT / "src" / "schema" / "process-evidence.schema.json").exists())


# ---------------------------------------------------------------------------
# Valid fixture files — all must PASS
# ---------------------------------------------------------------------------

section("Valid fixtures (must PASS)")

for fname in (
    "valid-scope.json",
    "valid-implement.json",
    "valid-review.json",
    "valid-test.json",
    "valid-release-summary.json",
):
    fp = FIXTURES / fname
    if fp.exists():
        r = validate_file(fp)
        check(
            f"{fname} passes validation",
            r.ok,
            "; ".join(r.errors) if r.errors else "",
        )
    else:
        fail(f"{fname} fixture not found at {fp}")


# ---------------------------------------------------------------------------
# Invalid fixture files — all must FAIL with relevant keywords
# ---------------------------------------------------------------------------

section("Invalid fixtures (must FAIL)")

invalid_fixtures = {
    "invalid-review-pass-no-files-read.json": ("filesRead", "review"),
    "invalid-test-pass-no-command.json": ("commandsRun", "testsRun"),
    "invalid-implement-pass-no-files-changed.json": ("filesChanged", "implement"),
    "invalid-release-pass-no-decisions.json": ("decisions", "3"),
    "invalid-stage.json": ("deploy", "stage"),
    "invalid-owner-role.json": ("team-architect", "ownerRole"),
}

for fname, keywords in invalid_fixtures.items():
    fp = FIXTURES / fname
    if fp.exists():
        r = validate_file(fp)
        all_errs = " ".join(r.errors).lower()
        matched = any(k.lower() in all_errs for k in keywords)
        check(
            f"{fname} fails with relevant error",
            not r.ok and matched,
            f"errors={r.errors}" if not r.ok and not matched else (
                "no errors — expected failure" if r.ok else ""),
        )
    else:
        fail(f"{fname} fixture not found at {fp}")


# ---------------------------------------------------------------------------
# validate_evidence — inline unit tests
# ---------------------------------------------------------------------------

section("validate_evidence — required field checks")

check("missing runId is an error",
      not validate_evidence(
          {"stage": "scope", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "s", "evidence": {}}
      ).ok)

check("missing stage is an error",
      not validate_evidence(
          {"runId": "r1", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "s", "evidence": {}}
      ).ok)

check("missing evidence is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "scope", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "s"}
      ).ok)

check("unknown top-level field is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "scope", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "s", "evidence": {},
           "unknownField": "bad"}
      ).ok)

section("validate_evidence — enum checks")

check("invalid stage 'deploy' is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "deploy", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "s", "evidence": {}}
      ).ok)

check("invalid ownerRole 'team-architect' is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "scope", "ownerRole": "team-architect",
           "status": "pass", "summary": "s", "evidence": {}}
      ).ok)

check("invalid status 'approved' is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "scope", "ownerRole": "team-coordinator",
           "status": "approved", "summary": "s", "evidence": {}}
      ).ok)

section("validate_evidence — evidence array type checks")

check("evidence.filesRead must be array (not string)",
      not validate_evidence(
          {"runId": "r1", "stage": "scope", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "s",
           "evidence": {"filesRead": "file.py"}}
      ).ok)

section("validate_evidence — implement stage")

check("implement PASS without filesChanged is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "implement", "ownerRole": "team-implementer",
           "status": "pass", "summary": "done",
           "evidence": {"commandsRun": ["python3 tests/test_schema.py"]}}
      ).ok)

check("implement PASS with filesChanged passes",
      validate_evidence(
          {"runId": "r1", "stage": "implement", "ownerRole": "team-implementer",
           "status": "pass", "summary": "done",
           "evidence": {"filesChanged": ["src/validate.py"],
                        "commandsRun": ["python3 tests/test_schema.py"]}}
      ).ok)

check("implement stage wrong ownerRole is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "implement", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "done",
           "evidence": {"filesChanged": ["src/validate.py"]}}
      ).ok)

section("validate_evidence — review stage")

check("review PASS without filesRead is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "review", "ownerRole": "team-reviewer",
           "status": "pass", "summary": "looks good",
           "evidence": {"decisions": ["ok"]}}
      ).ok)

check("review with filesChanged is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "review", "ownerRole": "team-reviewer",
           "status": "pass", "summary": "looks good",
           "evidence": {"filesRead": ["src/validate.py"],
                        "filesChanged": ["src/validate.py"]}}
      ).ok)

check("review PASS with filesRead and no filesChanged passes",
      validate_evidence(
          {"runId": "r1", "stage": "review", "ownerRole": "team-reviewer",
           "status": "pass", "summary": "looks good",
           "evidence": {"filesRead": ["src/validate.py"]}}
      ).ok)

section("validate_evidence — test stage")

check("test PASS without commandsRun or testsRun is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "test", "ownerRole": "team-tester",
           "status": "pass", "summary": "all good",
           "evidence": {}}
      ).ok)

check("test PASS with commandsRun passes",
      validate_evidence(
          {"runId": "r1", "stage": "test", "ownerRole": "team-tester",
           "status": "pass", "summary": "84 passed",
           "evidence": {"commandsRun": ["python3 tests/test_schema.py"]}}
      ).ok)

check("test fail status without commands is not an error (fail doesn't need evidence)",
      validate_evidence(
          {"runId": "r1", "stage": "test", "ownerRole": "team-tester",
           "status": "fail", "summary": "tests failed",
           "evidence": {}}
      ).ok)

section("validate_evidence — release-summary stage")

check("release-summary PASS with only 2 decisions is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "release-summary", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "done",
           "evidence": {"decisions": ["d1", "d2"]}}
      ).ok)

check("release-summary PASS with 3 decisions passes",
      validate_evidence(
          {"runId": "r1", "stage": "release-summary", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "done",
           "evidence": {"decisions": ["d1", "d2", "d3"]}}
      ).ok)

section("validate_evidence — scope stage")

check("scope PASS with decisions passes",
      validate_evidence(
          {"runId": "r1", "stage": "scope", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "scoped",
           "evidence": {"decisions": ["task: add tests"]}}
      ).ok)

check("scope PASS with no decisions or risks produces a warning (not error)",
      (lambda r: r.ok and len(r.warnings) > 0)(
          validate_evidence(
              {"runId": "r1", "stage": "scope", "ownerRole": "team-coordinator",
               "status": "pass", "summary": "scoped",
               "evidence": {}}
          )
      ))

section("validate_evidence — plan stage")

check("plan PASS without filesRead or decisions is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "plan", "ownerRole": "team-implementer",
           "status": "pass", "summary": "plan",
           "evidence": {"risks": ["none"]}}
      ).ok)

check("plan PASS with filesRead passes",
      validate_evidence(
          {"runId": "r1", "stage": "plan", "ownerRole": "team-implementer",
           "status": "pass", "summary": "plan",
           "evidence": {"filesRead": ["src/validate.py"]}}
      ).ok)

check("plan with coordinator ownerRole passes",
      validate_evidence(
          {"runId": "r1", "stage": "plan", "ownerRole": "team-coordinator",
           "status": "pass", "summary": "plan",
           "evidence": {"decisions": ["approach: X"]}}
      ).ok)

section("validate_evidence — self-check stage")

check("self-check PASS with no evidence items is an error",
      not validate_evidence(
          {"runId": "r1", "stage": "self-check", "ownerRole": "team-implementer",
           "status": "pass", "summary": "checked",
           "evidence": {}}
      ).ok)

check("self-check PASS with commandsRun passes",
      validate_evidence(
          {"runId": "r1", "stage": "self-check", "ownerRole": "team-implementer",
           "status": "pass", "summary": "checked",
           "evidence": {"commandsRun": ["python3 tests/test_schema.py"]}}
      ).ok)


# ---------------------------------------------------------------------------
# CLI exit code tests (subprocess)
# ---------------------------------------------------------------------------

section("CLI exit codes")

valid_fixture = FIXTURES / "valid-review.json"
invalid_fixture = FIXTURES / "invalid-review-pass-no-files-read.json"

if valid_fixture.exists():
    proc = subprocess.run(
        [sys.executable, str(VALIDATE_PROCESS), "--file", str(valid_fixture)],
        capture_output=True
    )
    check("valid-review.json exits with code 0",
          proc.returncode == 0,
          f"exit code: {proc.returncode}\n{proc.stdout.decode()}")

if invalid_fixture.exists():
    proc = subprocess.run(
        [sys.executable, str(VALIDATE_PROCESS), "--file", str(invalid_fixture)],
        capture_output=True
    )
    check("invalid-review-pass-no-files-read.json exits with code 1",
          proc.returncode == 1,
          f"exit code: {proc.returncode}\n{proc.stdout.decode()}")

# Directory validation
if FIXTURES.is_dir():
    # Create a temp dir with just the valid fixtures
    valid_dir = Path(tempfile.mkdtemp())
    for name in ("valid-scope.json", "valid-implement.json", "valid-review.json"):
        src = FIXTURES / name
        if src.exists():
            (valid_dir / name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(VALIDATE_PROCESS), "--dir", str(valid_dir)],
        capture_output=True
    )
    check("--dir with valid fixtures exits code 0",
          proc.returncode == 0,
          f"exit code: {proc.returncode}\n{proc.stdout.decode()}")
    # Cleanup
    for f in valid_dir.iterdir():
        f.unlink()
    valid_dir.rmdir()


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")

sys.exit(0 if FAILED == 0 else 1)
