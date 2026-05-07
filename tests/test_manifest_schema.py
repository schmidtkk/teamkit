#!/usr/bin/env python3
"""
Tests for Stage D — Manifest v0 Schema

Validates src/schema/manifest.schema.json using dependency-free
structural checks. Style matches test_schema.py and test_process.py.

Run with:
  python3 tests/test_manifest_schema.py

Exit code: 0 = all pass, 1 = failures found.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Locate project root
# ---------------------------------------------------------------------------

ROOT = Path(__file__).parent.parent
PLUGIN_ROOT = ROOT / "plugins" / "teamkit-plugin"
SCHEMA_FILE = PLUGIN_ROOT / "src" / "schema" / "manifest.schema.json"
FIXTURES = ROOT / "tests" / "manifest_fixtures"

# ---------------------------------------------------------------------------
# Minimal test harness (same style as test_schema.py and test_process.py)
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Structural validator — stdlib-only, no jsonschema library
# ---------------------------------------------------------------------------

ALLOWED_KINDS = {"agent-template", "process-contract", "skill", "config", "documentation"}
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
TOP_LEVEL_REQUIRED = {"schemaVersion", "rtkVersion", "template", "installedAt", "managedFiles"}
TOP_LEVEL_ALLOWED = TOP_LEVEL_REQUIRED
TEMPLATE_REQUIRED = {"name", "version"}
MANAGED_FILE_REQUIRED = {"path", "kind", "sourceTemplate", "templateVersion", "sha256", "installedAt"}
MANAGED_FILE_ALLOWED = MANAGED_FILE_REQUIRED


def validate_manifest(data: dict) -> tuple[bool, list[str]]:
    """
    Structural validator for manifest objects.
    Returns (ok, errors).
    """
    errors: list[str] = []

    if not isinstance(data, dict):
        return False, ["manifest must be a JSON object"]

    # Unknown top-level fields
    unknown = set(data.keys()) - TOP_LEVEL_ALLOWED
    if unknown:
        errors.append(f"unknown top-level fields: {sorted(unknown)}")

    # Required top-level fields
    for field in sorted(TOP_LEVEL_REQUIRED):
        if field not in data:
            errors.append(f"missing required field: {field}")

    if errors:
        return False, errors

    # schemaVersion
    if not isinstance(data["schemaVersion"], str) or not SEMVER_RE.match(data["schemaVersion"]):
        errors.append(f"schemaVersion must be a semver string, got: {data['schemaVersion']!r}")

    # rtkVersion
    if not isinstance(data["rtkVersion"], str) or not SEMVER_RE.match(data["rtkVersion"]):
        errors.append(f"rtkVersion must be a semver string, got: {data['rtkVersion']!r}")

    # template
    tmpl = data["template"]
    if not isinstance(tmpl, dict):
        errors.append("template must be an object")
    else:
        unknown_tmpl = set(tmpl.keys()) - TEMPLATE_REQUIRED
        if unknown_tmpl:
            errors.append(f"unknown template fields: {sorted(unknown_tmpl)}")
        for field in sorted(TEMPLATE_REQUIRED):
            if field not in tmpl:
                errors.append(f"template.{field} is required")
        if "name" in tmpl and (not isinstance(tmpl["name"], str) or not tmpl["name"].strip()):
            errors.append("template.name must be a non-empty string")
        if "version" in tmpl and (not isinstance(tmpl["version"], str) or not SEMVER_RE.match(tmpl["version"])):
            errors.append(f"template.version must be a semver string, got: {tmpl.get('version')!r}")

    # installedAt (top-level)
    if not isinstance(data["installedAt"], str) or not data["installedAt"].strip():
        errors.append("installedAt must be a non-empty string")

    # managedFiles
    mf = data["managedFiles"]
    if not isinstance(mf, list):
        errors.append("managedFiles must be an array")
    elif len(mf) == 0:
        errors.append("managedFiles must not be empty")
    else:
        for i, entry in enumerate(mf):
            prefix = f"managedFiles[{i}]"
            if not isinstance(entry, dict):
                errors.append(f"{prefix} must be an object")
                continue
            unknown_mf = set(entry.keys()) - MANAGED_FILE_ALLOWED
            if unknown_mf:
                errors.append(f"{prefix}: unknown fields: {sorted(unknown_mf)}")
            for field in sorted(MANAGED_FILE_REQUIRED):
                if field not in entry:
                    errors.append(f"{prefix}: missing required field: {field}")
            if "kind" in entry:
                if entry["kind"] not in ALLOWED_KINDS:
                    errors.append(
                        f"{prefix}: invalid kind {entry['kind']!r}; "
                        f"allowed: {sorted(ALLOWED_KINDS)}"
                    )
            if "path" in entry and (not isinstance(entry["path"], str) or not entry["path"].strip()):
                errors.append(f"{prefix}: path must be a non-empty string")
            if "sourceTemplate" in entry and (
                not isinstance(entry["sourceTemplate"], str) or not entry["sourceTemplate"].strip()
            ):
                errors.append(f"{prefix}: sourceTemplate must be a non-empty string")
            if "templateVersion" in entry and (
                not isinstance(entry["templateVersion"], str)
                or not SEMVER_RE.match(entry["templateVersion"])
            ):
                errors.append(
                    f"{prefix}: templateVersion must be a semver string, "
                    f"got: {entry.get('templateVersion')!r}"
                )
            if "sha256" in entry and (
                not isinstance(entry["sha256"], str) or not SHA256_RE.match(entry["sha256"])
            ):
                errors.append(
                    f"{prefix}: sha256 must be a 64-char lowercase hex string, "
                    f"got: {entry.get('sha256')!r}"
                )
            if "installedAt" in entry and (
                not isinstance(entry["installedAt"], str) or not entry["installedAt"].strip()
            ):
                errors.append(f"{prefix}: installedAt must be a non-empty string")

    return len(errors) == 0, errors


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Schema and reference file existence
# ---------------------------------------------------------------------------

section("File existence")

check("src/schema/manifest.schema.json exists", SCHEMA_FILE.exists())
check("docs/manifest-reference.md exists", (ROOT / "docs" / "manifest-reference.md").exists())
check("tests/manifest_fixtures/valid-manifest.json exists",
      (FIXTURES / "valid-manifest.json").exists())
check("tests/manifest_fixtures/invalid-missing-managed-files.json exists",
      (FIXTURES / "invalid-missing-managed-files.json").exists())
check("tests/manifest_fixtures/invalid-unknown-file-kind.json exists",
      (FIXTURES / "invalid-unknown-file-kind.json").exists())

# ---------------------------------------------------------------------------
# Schema file is valid JSON with expected top-level keys
# ---------------------------------------------------------------------------

section("Schema file structure")

if SCHEMA_FILE.exists():
    schema = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
    check("schema has $schema key", "$schema" in schema)
    check("schema $schema is draft 2020-12",
          "2020-12" in schema.get("$schema", ""))
    check("schema has required array",
          "required" in schema.get("properties", {}).get("managedFiles", {}).get("items", {}).get("$ref", "")
          or "$defs" in schema)
    check("schema has managedFile $def",
          "managedFile" in schema.get("$defs", {}))
    check("schema managedFile has sha256 property",
          "sha256" in schema.get("$defs", {}).get("managedFile", {}).get("properties", {}))
    check("schema managedFile sha256 has pattern",
          "pattern" in schema.get("$defs", {}).get("managedFile", {}).get("properties", {}).get("sha256", {}))
    check("schema has additionalProperties: false at top level",
          schema.get("additionalProperties") is False)
    check("schema managedFile has additionalProperties: false",
          schema.get("$defs", {}).get("managedFile", {}).get("additionalProperties") is False)
    kind_enum = (schema.get("$defs", {}).get("managedFile", {})
                       .get("properties", {}).get("kind", {}).get("enum", []))
    check("schema kind enum contains agent-template", "agent-template" in kind_enum)
    check("schema kind enum contains process-contract", "process-contract" in kind_enum)
    check("schema kind enum contains skill", "skill" in kind_enum)
    check("schema kind enum contains config", "config" in kind_enum)
    check("schema kind enum contains documentation", "documentation" in kind_enum)
    check("schema kind enum has exactly 5 values", len(kind_enum) == 5,
          f"got {len(kind_enum)}: {kind_enum}")

# ---------------------------------------------------------------------------
# Valid fixture passes
# ---------------------------------------------------------------------------

section("Valid fixture")

if (FIXTURES / "valid-manifest.json").exists():
    data = load_fixture("valid-manifest.json")
    ok_flag, errs = validate_manifest(data)
    check("valid-manifest.json passes", ok_flag, "; ".join(errs))
    check("valid-manifest.json has 5 managedFiles",
          len(data.get("managedFiles", [])) == 5,
          f"got {len(data.get('managedFiles', []))}")
    check("valid-manifest.json managedFiles[0] kind is agent-template",
          data["managedFiles"][0].get("kind") == "agent-template")
    check("valid-manifest.json managedFiles[4] kind is process-contract",
          data["managedFiles"][4].get("kind") == "process-contract")

# ---------------------------------------------------------------------------
# Invalid fixtures fail with relevant errors
# ---------------------------------------------------------------------------

section("Invalid fixtures")

if (FIXTURES / "invalid-missing-managed-files.json").exists():
    data = load_fixture("invalid-missing-managed-files.json")
    ok_flag, errs = validate_manifest(data)
    check("invalid-missing-managed-files.json fails",
          not ok_flag, "expected failure but got pass")
    check("invalid-missing-managed-files.json error mentions managedFiles",
          any("managedFiles" in e for e in errs),
          f"errors: {errs}")

if (FIXTURES / "invalid-unknown-file-kind.json").exists():
    data = load_fixture("invalid-unknown-file-kind.json")
    ok_flag, errs = validate_manifest(data)
    check("invalid-unknown-file-kind.json fails",
          not ok_flag, "expected failure but got pass")
    check("invalid-unknown-file-kind.json error mentions kind",
          any("kind" in e for e in errs),
          f"errors: {errs}")

# ---------------------------------------------------------------------------
# Inline unit tests — validate_manifest
# ---------------------------------------------------------------------------

section("validate_manifest — missing required top-level fields")

_base = {
    "schemaVersion": "1.0.0",
    "rtkVersion": "0.1.0",
    "template": {"name": "default", "version": "1.0.0"},
    "installedAt": "2026-05-05T10:00:00Z",
    "managedFiles": [{
        "path": ".claude/agents/team-coordinator.md",
        "kind": "agent-template",
        "sourceTemplate": "templates/default/agents/team-coordinator.md",
        "templateVersion": "1.0.0",
        "sha256": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2",
        "installedAt": "2026-05-05T10:00:00Z"
    }]
}


def _drop(d: dict, key: str) -> dict:
    r = dict(d)
    r.pop(key, None)
    return r


def _set(d: dict, key: str, value) -> dict:
    r = dict(d)
    r[key] = value
    return r


check("missing schemaVersion fails",
      not validate_manifest(_drop(_base, "schemaVersion"))[0])
check("missing rtkVersion fails",
      not validate_manifest(_drop(_base, "rtkVersion"))[0])
check("missing template fails",
      not validate_manifest(_drop(_base, "template"))[0])
check("missing installedAt fails",
      not validate_manifest(_drop(_base, "installedAt"))[0])
check("missing managedFiles fails",
      not validate_manifest(_drop(_base, "managedFiles"))[0])

section("validate_manifest — unknown top-level field")

check("unknown top-level field fails",
      not validate_manifest({**_base, "unknownField": "bad"})[0])

section("validate_manifest — template field validation")

check("template missing name fails",
      not validate_manifest(_set(_base, "template", {"version": "1.0.0"}))[0])
check("template missing version fails",
      not validate_manifest(_set(_base, "template", {"name": "default"}))[0])
check("template version invalid semver fails",
      not validate_manifest(_set(_base, "template", {"name": "default", "version": "v1"}))[0])
check("template extra field fails",
      not validate_manifest(_set(_base, "template",
                                 {"name": "default", "version": "1.0.0", "extra": "x"}))[0])

section("validate_manifest — managedFiles validation")

check("empty managedFiles fails",
      not validate_manifest(_set(_base, "managedFiles", []))[0])
check("managedFiles not array fails",
      not validate_manifest(_set(_base, "managedFiles", {}))[0])

_good_file = {
    "path": ".claude/agents/team-coordinator.md",
    "kind": "agent-template",
    "sourceTemplate": "templates/default/agents/team-coordinator.md",
    "templateVersion": "1.0.0",
    "sha256": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2",
    "installedAt": "2026-05-05T10:00:00Z"
}

section("validate_manifest — managedFile field validation")

check("managedFile missing path fails",
      not validate_manifest(_set(_base, "managedFiles", [{**_good_file, "path": None}]))[0])
check("managedFile missing kind fails",
      not validate_manifest(_set(_base, "managedFiles",
                                 [{k: v for k, v in _good_file.items() if k != "kind"}]))[0])
check("managedFile missing sourceTemplate fails",
      not validate_manifest(_set(_base, "managedFiles",
                                 [{k: v for k, v in _good_file.items() if k != "sourceTemplate"}]))[0])
check("managedFile missing templateVersion fails",
      not validate_manifest(_set(_base, "managedFiles",
                                 [{k: v for k, v in _good_file.items() if k != "templateVersion"}]))[0])
check("managedFile missing sha256 fails",
      not validate_manifest(_set(_base, "managedFiles",
                                 [{k: v for k, v in _good_file.items() if k != "sha256"}]))[0])
check("managedFile missing installedAt fails",
      not validate_manifest(_set(_base, "managedFiles",
                                 [{k: v for k, v in _good_file.items() if k != "installedAt"}]))[0])

section("validate_manifest — managedFile kind enum")

check("kind agent-template is valid",
      validate_manifest(_set(_base, "managedFiles", [{**_good_file, "kind": "agent-template"}]))[0])
check("kind process-contract is valid",
      validate_manifest(_set(_base, "managedFiles", [{**_good_file, "kind": "process-contract"}]))[0])
check("kind skill is valid",
      validate_manifest(_set(_base, "managedFiles", [{**_good_file, "kind": "skill"}]))[0])
check("kind config is valid",
      validate_manifest(_set(_base, "managedFiles", [{**_good_file, "kind": "config"}]))[0])
check("kind documentation is valid",
      validate_manifest(_set(_base, "managedFiles", [{**_good_file, "kind": "documentation"}]))[0])
check("kind agent-config is invalid",
      not validate_manifest(_set(_base, "managedFiles", [{**_good_file, "kind": "agent-config"}]))[0])
check("kind runtime-state is invalid",
      not validate_manifest(_set(_base, "managedFiles", [{**_good_file, "kind": "runtime-state"}]))[0])

section("validate_manifest — sha256 pattern")

check("sha256 63 chars fails",
      not validate_manifest(_set(_base, "managedFiles",
                                 [{**_good_file, "sha256": "a" * 63}]))[0])
check("sha256 65 chars fails",
      not validate_manifest(_set(_base, "managedFiles",
                                 [{**_good_file, "sha256": "a" * 65}]))[0])
check("sha256 uppercase fails",
      not validate_manifest(_set(_base, "managedFiles",
                                 [{**_good_file, "sha256": "A" * 64}]))[0])
check("sha256 non-hex fails",
      not validate_manifest(_set(_base, "managedFiles",
                                 [{**_good_file, "sha256": "g" * 64}]))[0])
check("sha256 64 lowercase hex passes",
      validate_manifest(_set(_base, "managedFiles",
                             [{**_good_file, "sha256": "0123456789abcdef" * 4}]))[0])

section("validate_manifest — semver pattern")

check("schemaVersion invalid semver fails",
      not validate_manifest(_set(_base, "schemaVersion", "v1.0.0"))[0])
check("rtkVersion invalid semver fails",
      not validate_manifest(_set(_base, "rtkVersion", "1.0"))[0])
check("managedFile templateVersion invalid semver fails",
      not validate_manifest(_set(_base, "managedFiles",
                                 [{**_good_file, "templateVersion": "1.0"}]))[0])

section("validate_manifest — valid full manifest passes")

check("base manifest passes",
      validate_manifest(_base)[0])
check("manifest with multiple files and all kinds passes",
      validate_manifest({
          **_base,
          "managedFiles": [
              {**_good_file, "kind": "agent-template"},
              {**_good_file, "path": ".claude/teamkit/process/TEAM_PROCESS.md",
               "kind": "process-contract",
               "sourceTemplate": "templates/default/process/TEAM_PROCESS.md",
               "sha256": "b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3"},
              {**_good_file, "path": ".claude/skills/teamkit/SKILL.md",
               "kind": "skill",
               "sourceTemplate": "templates/default/skills/SKILL.md",
               "sha256": "c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4"},
          ]
      })[0])

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")

sys.exit(0 if FAILED == 0 else 1)
