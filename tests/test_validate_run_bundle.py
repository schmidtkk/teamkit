#!/usr/bin/env python3
"""
Tests for src/validate_run_bundle.py.

Run with:
  python3 tests/test_validate_run_bundle.py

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
VALIDATOR = PLUGIN_ROOT / "src" / "validate_run_bundle.py"
FIXTURES = ROOT / "tests" / "run_bundle_fixtures"


_spec = importlib.util.spec_from_loader(
    "validate_run_bundle",
    importlib.machinery.SourceFileLoader("validate_run_bundle", str(VALIDATOR)),
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

validate_bundle = _mod.validate_bundle


PASSED = 0
FAILED = 0


def section(name: str) -> None:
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


def _err_text(result) -> str:
    return " | ".join(result.errors).lower()


# ---------------------------------------------------------------------------
section("Validator file existence")
# ---------------------------------------------------------------------------

check("src/validate_run_bundle.py exists", VALIDATOR.exists())
check("tests/run_bundle_fixtures/ exists", FIXTURES.is_dir())


# ---------------------------------------------------------------------------
section("Valid bundle passes")
# ---------------------------------------------------------------------------

valid = FIXTURES / "valid_good_run"
result = validate_bundle(valid)
check("valid_good_run validates clean", result.ok, " | ".join(result.errors))


# ---------------------------------------------------------------------------
section("Invalid fixtures each fail with a clear reason")
# ---------------------------------------------------------------------------

# missing_intent_card → missing card type 'intent'
result = validate_bundle(FIXTURES / "missing_intent_card")
check(
    "missing_intent_card fails",
    not result.ok,
    "expected at least 1 error",
)
check(
    "missing_intent_card mentions intent + missing",
    "intent" in _err_text(result) and "missing" in _err_text(result),
    f"errors={result.errors}",
)

# missing_test_card → missing card type 'test'
result = validate_bundle(FIXTURES / "missing_test_card")
check("missing_test_card fails", not result.ok)
check(
    "missing_test_card mentions test + missing",
    " test'" in _err_text(result) or "'test'" in _err_text(result),
    f"errors={result.errors}",
)

# forbidden_file_drift → at least one fail gate
result = validate_bundle(FIXTURES / "forbidden_file_drift")
check("forbidden_file_drift fails", not result.ok)
check(
    "forbidden_file_drift fails via gate fail (not via path matching)",
    "status=fail" in _err_text(result) or "scope-drift" in _err_text(result),
    f"errors={result.errors}",
)

# change_outside_plan → cross-card scope drift
result = validate_bundle(FIXTURES / "change_outside_plan")
check("change_outside_plan fails", not result.ok)
check(
    "change_outside_plan reports cross-card drift",
    "expectedfiles" in _err_text(result) or "cross-card" in _err_text(result),
    f"errors={result.errors}",
)

# invalid_card_schema → unknown enum value
result = validate_bundle(FIXTURES / "invalid_card_schema")
check("invalid_card_schema fails", not result.ok)
check(
    "invalid_card_schema reports invalid enum value",
    "status" in _err_text(result) and "approved-by-coordinator" in _err_text(result),
    f"errors={result.errors}",
)


# ---------------------------------------------------------------------------
section("Synthetic: malformed JSON / missing files")
# ---------------------------------------------------------------------------


def _make_bundle(base: dict | None, extra_files: dict | None = None) -> Path:
    """Materialize a temp bundle on disk. Returns the temp dir."""
    tmp = Path(tempfile.mkdtemp(prefix="rtk-bundle-"))
    if base is not None:
        (tmp / "run.json").write_text(json.dumps(base), encoding="utf-8")
    if extra_files:
        for rel, content in extra_files.items():
            target = tmp / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, dict):
                target.write_text(json.dumps(content), encoding="utf-8")
            else:
                target.write_text(content, encoding="utf-8")
    return tmp


# Missing run.json
tmp1 = Path(tempfile.mkdtemp(prefix="rtk-bundle-"))
result = validate_bundle(tmp1)
check(
    "missing run.json reports clearly",
    not result.ok and "run.json" in _err_text(result) and "missing" in _err_text(result),
    f"errors={result.errors}",
)
shutil.rmtree(tmp1)

# Malformed run.json
tmp2 = Path(tempfile.mkdtemp(prefix="rtk-bundle-"))
(tmp2 / "run.json").write_text("{ this is not json ", encoding="utf-8")
result = validate_bundle(tmp2)
check(
    "malformed run.json reports invalid JSON",
    not result.ok and "invalid json" in _err_text(result),
    f"errors={result.errors}",
)
shutil.rmtree(tmp2)

# run.json missing required field
tmp3 = _make_bundle({"runId": "r1"})
result = validate_bundle(tmp3)
check(
    "run.json missing required fields fails",
    not result.ok and "missing required field" in _err_text(result),
    f"errors={result.errors}",
)
shutil.rmtree(tmp3)


# ---------------------------------------------------------------------------
section("Mismatched runId")
# ---------------------------------------------------------------------------

# Copy valid_good_run, change one card's runId
tmp4 = Path(tempfile.mkdtemp(prefix="rtk-bundle-"))
shutil.rmtree(tmp4)
shutil.copytree(FIXTURES / "valid_good_run", tmp4)
intent_path = tmp4 / "cards" / "intent.json"
intent = json.loads(intent_path.read_text(encoding="utf-8"))
intent["runId"] = "wrong-run-id"
intent_path.write_text(json.dumps(intent), encoding="utf-8")
result = validate_bundle(tmp4)
check(
    "mismatched card runId fails",
    not result.ok
    and "runid" in _err_text(result)
    and "wrong-run-id" in _err_text(result),
    f"errors={result.errors}",
)
shutil.rmtree(tmp4)


# ---------------------------------------------------------------------------
section("Evidence ref pointing to a missing file")
# ---------------------------------------------------------------------------

tmp5 = Path(tempfile.mkdtemp(prefix="rtk-bundle-"))
shutil.rmtree(tmp5)
shutil.copytree(FIXTURES / "valid_good_run", tmp5)
# Delete the diff.patch file but the change card still references it
(tmp5 / "evidence" / "diff.patch").unlink()
result = validate_bundle(tmp5)
check(
    "evidenceRef pointing to a missing file fails",
    not result.ok
    and "diff.patch" in _err_text(result)
    and "missing" in _err_text(result),
    f"errors={result.errors}",
)
shutil.rmtree(tmp5)


# ---------------------------------------------------------------------------
section("Duplicate card type (extra file with same type)")
# ---------------------------------------------------------------------------

# V0 only allows the canonical filename, e.g. cards/intent.json. Adding
# cards/intent2.json must be rejected as 'unexpected card file' since only
# the seven canonical names are accepted in V0.
tmp6 = Path(tempfile.mkdtemp(prefix="rtk-bundle-"))
shutil.rmtree(tmp6)
shutil.copytree(FIXTURES / "valid_good_run", tmp6)
extra = json.loads((tmp6 / "cards" / "intent.json").read_text(encoding="utf-8"))
extra["id"] = "intent-2"
(tmp6 / "cards" / "extra-card.json").write_text(json.dumps(extra), encoding="utf-8")
result = validate_bundle(tmp6)
check(
    "extra card file is rejected",
    not result.ok and "unexpected card file" in _err_text(result),
    f"errors={result.errors}",
)
shutil.rmtree(tmp6)


# ---------------------------------------------------------------------------
section("Gates required when gates/ exists")
# ---------------------------------------------------------------------------

tmp7 = Path(tempfile.mkdtemp(prefix="rtk-bundle-"))
shutil.rmtree(tmp7)
shutil.copytree(FIXTURES / "valid_good_run", tmp7)
(tmp7 / "gates" / "gate-results.json").unlink()
# gates/ still exists but file is gone
result = validate_bundle(tmp7)
check(
    "gates/ without gate-results.json fails",
    not result.ok and "gate-results.json is missing" in _err_text(result),
    f"errors={result.errors}",
)
shutil.rmtree(tmp7)


# ---------------------------------------------------------------------------
section("Gates with mismatched runId")
# ---------------------------------------------------------------------------

tmp8 = Path(tempfile.mkdtemp(prefix="rtk-bundle-"))
shutil.rmtree(tmp8)
shutil.copytree(FIXTURES / "valid_good_run", tmp8)
gpath = tmp8 / "gates" / "gate-results.json"
gdata = json.loads(gpath.read_text(encoding="utf-8"))
gdata["runId"] = "wrong-id-99"
gpath.write_text(json.dumps(gdata), encoding="utf-8")
result = validate_bundle(tmp8)
check(
    "gate-results.json with mismatched runId fails",
    not result.ok and "wrong-id-99" in _err_text(result),
    f"errors={result.errors}",
)
shutil.rmtree(tmp8)


# ---------------------------------------------------------------------------
section("CLI exit codes")
# ---------------------------------------------------------------------------

proc = subprocess.run(
    [sys.executable, str(VALIDATOR), str(FIXTURES / "valid_good_run")],
    capture_output=True,
)
check(
    "valid_good_run CLI exits 0",
    proc.returncode == 0,
    f"exit={proc.returncode}\nstdout={proc.stdout.decode()}\nstderr={proc.stderr.decode()}",
)

proc = subprocess.run(
    [sys.executable, str(VALIDATOR), str(FIXTURES / "missing_intent_card")],
    capture_output=True,
)
check(
    "missing_intent_card CLI exits 1",
    proc.returncode == 1,
    f"exit={proc.returncode}\nstdout={proc.stdout.decode()}",
)

proc = subprocess.run(
    [sys.executable, str(VALIDATOR), "/nonexistent/path/abc"],
    capture_output=True,
)
check(
    "missing path CLI exits 2",
    proc.returncode == 2,
    f"exit={proc.returncode}",
)


# ---------------------------------------------------------------------------
print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")
sys.exit(0 if FAILED == 0 else 1)
