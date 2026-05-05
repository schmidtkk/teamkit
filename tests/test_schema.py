#!/usr/bin/env python3
"""
Tests for Issue #1 — Agent Frontmatter Schema (8-field narrow spec)

Run with:
  python tests/test_schema.py

No external dependencies — stdlib only.
Exit code: 0 = all pass, 1 = failures found.

Schema fields: name (req), description (req), tools (req, non-empty),
               disallowedTools, model, permissionMode, role, templateVersion
All other fields are errors (additionalProperties: false).
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

# ---------------------------------------------------------------------------
# Locate project root and import the validator
# ---------------------------------------------------------------------------

ROOT = Path(__file__).parent.parent
SCHEMA_PATH = ROOT / "src" / "schema" / "agent-frontmatter.json"
VALIDATE_MODULE = ROOT / "src" / "validate.py"
FIXTURES = ROOT / "tests" / "fixtures"

import importlib.util
import importlib.machinery

_spec = importlib.util.spec_from_loader(
    "validate",
    importlib.machinery.SourceFileLoader("validate", str(VALIDATE_MODULE)),
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

extract_frontmatter = _mod.extract_frontmatter
parse_frontmatter_yaml = _mod.parse_frontmatter_yaml
validate_file = _mod.validate_file


# ---------------------------------------------------------------------------
# Minimal test harness (no pytest)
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


def _load_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def _write_temp_agent(frontmatter: str, body: str = "# Role\nYou are a role.") -> Path:
    """Write a temp team-*.md file named after the 'name' field in the frontmatter.
    Filename matches name so name/filename mismatch tests are opt-in."""
    name_m = re.search(r'^name:\s*(\S+)', frontmatter, re.MULTILINE)
    name = name_m.group(1).strip("'\"") if name_m else "team-test-unnamed"
    tmp_dir = Path(tempfile.mkdtemp())
    tmp_file = tmp_dir / f"{name}.md"
    tmp_file.write_text(f"---\n{frontmatter}\n---\n{body}", encoding="utf-8")
    return tmp_file


# ---------------------------------------------------------------------------
# Schema file integrity
# ---------------------------------------------------------------------------

section("Schema file integrity")

check("schema file exists at src/schema/agent-frontmatter.json", SCHEMA_PATH.exists())

if SCHEMA_PATH.exists():
    try:
        schema = _load_schema()
        check("schema is valid JSON", True)
    except json.JSONDecodeError as e:
        check("schema is valid JSON", False, str(e))
        schema = {}

    check('schema has "$schema" key', "$schema" in schema)
    check('schema has "title" key', "title" in schema)
    check('schema has "properties" key', "properties" in schema)
    check('schema has "required" array', isinstance(schema.get("required"), list))

    # Required fields: name, description, tools
    for req in ("name", "description", "tools"):
        check(f'"{req}" is in required fields', req in schema.get("required", []))

    check('schema has "$defs" section', "$defs" in schema)
    check('"toolName" def exists', "toolName" in schema.get("$defs", {}))
    check('"modelRef" def exists', "modelRef" in schema.get("$defs", {}))

    # colorRef must NOT exist in the new schema
    check('"colorRef" def is absent (not in 8-field spec)', "colorRef" not in schema.get("$defs", {}))

    # Exactly the 8 official RTK fields
    expected_fields = {"name", "description", "tools", "disallowedTools", "model",
                       "permissionMode", "role", "templateVersion"}
    props = set(schema.get("properties", {}).keys())
    missing = expected_fields - props
    extra = props - expected_fields
    check(
        "all 8 RTK fields are in schema properties",
        not missing,
        f"Missing from schema: {sorted(missing)}" if missing else "",
    )
    check(
        "no extra fields beyond the 8-field spec",
        not extra,
        f"Unexpected fields in schema: {sorted(extra)}" if extra else "",
    )

    # Fields removed from spec must NOT exist
    for removed in ("effort", "maxTurns", "color", "background", "isolation",
                    "initialPrompt", "skills", "mcpServers", "hooks", "memory"):
        check(f'"{removed}" is absent from schema (not in 8-field spec)',
              removed not in props)

    # toolName enum contains expected tools
    tool_enum = schema.get("$defs", {}).get("toolName", {}).get("enum", [])
    for t in ("Agent", "Bash", "Read", "Write", "Edit", "WebSearch", "Task"):
        check(f'toolName enum contains "{t}"', t in tool_enum)

    # permissionMode enum
    pm_schema = schema.get("properties", {}).get("permissionMode", {})
    pm_enum = pm_schema.get("enum", [])
    for pm in ("default", "acceptEdits", "bypassPermissions", "plan", "auto", "dontAsk"):
        check(f'permissionMode enum contains "{pm}"', pm in pm_enum)

    # additionalProperties: false (guards against unknown fields)
    check(
        '"additionalProperties" is false (guards unknown fields)',
        schema.get("additionalProperties") is False,
    )

    # tools field: minItems 1 enforced in schema
    tools_schema = schema.get("properties", {}).get("tools", {})
    check(
        '"tools" has minItems: 1 in schema',
        tools_schema.get("minItems") == 1,
    )

    # templateVersion: must have a semver pattern
    tv_schema = schema.get("properties", {}).get("templateVersion", {})
    check(
        '"templateVersion" has a pattern constraint',
        bool(tv_schema.get("pattern")),
    )

    # role: must be string type
    role_schema = schema.get("properties", {}).get("role", {})
    check('"role" is type string', role_schema.get("type") == "string")

else:
    schema = {}


# ---------------------------------------------------------------------------
# extract_frontmatter
# ---------------------------------------------------------------------------

section("extract_frontmatter")

check(
    "returns YAML between --- delimiters",
    extract_frontmatter("---\nname: foo\n---\nBody") == "name: foo",
)
check(
    "strips leading/trailing whitespace",
    extract_frontmatter("---\n\nname: foo\n\n---\nBody") == "name: foo",
)
check(
    "returns None when no opening ---",
    extract_frontmatter("No frontmatter here") is None,
)
check(
    "returns None when no closing ---",
    extract_frontmatter("---\nname: foo\nno closing delimiter") is None,
)


# ---------------------------------------------------------------------------
# parse_frontmatter_yaml
# ---------------------------------------------------------------------------

section("parse_frontmatter_yaml")

fm1 = parse_frontmatter_yaml("name: team-coordinator\ndescription: A coordinator")
check("parses string scalar name", fm1.get("name") == "team-coordinator")
check("parses string scalar description", fm1.get("description") == "A coordinator")

fm2 = parse_frontmatter_yaml("tools:\n  - Read\n  - Bash\n  - Write")
check("parses list field (tools)", fm2.get("tools") == ["Read", "Bash", "Write"])

fm3 = parse_frontmatter_yaml("disallowedTools:\n  - Write\n  - Edit")
check("parses list field (disallowedTools)", fm3.get("disallowedTools") == ["Write", "Edit"])

fm4 = parse_frontmatter_yaml("name: team-foo\ndescription: 'single quoted'")
check("parses single-quoted string", fm4.get("description") == "single quoted")

fm5 = parse_frontmatter_yaml('description: "double quoted value"')
check("parses double-quoted string", fm5.get("description") == "double quoted value")

fm6 = parse_frontmatter_yaml("templateVersion: 1.2.3")
check("parses templateVersion string", fm6.get("templateVersion") == "1.2.3")

fm7 = parse_frontmatter_yaml("role: coordinator")
check("parses role string", fm7.get("role") == "coordinator")


# ---------------------------------------------------------------------------
# validate_file — fixture files
# ---------------------------------------------------------------------------

section("validate_file — valid fixture files (must PASS)")

if schema:
    for fname in ("team-coordinator.md", "team-reviewer.md"):
        fp = FIXTURES / fname
        if fp.exists():
            r = validate_file(fp, schema)
            check(
                f"{fname} passes validation",
                r.ok,
                "; ".join(r.errors) if r.errors else "",
            )
        else:
            fail(f"{fname} fixture not found at {fp}")

    section("validate_file — invalid fixture files (must FAIL)")

    expected_errors = {
        "invalid-missing-name.md":   ("missing", "name"),
        "invalid-empty-tools.md":    ("tools",),
        "invalid-unknown-tool.md":   ("FakeTool",),
        "invalid-unknown-field.md":  ("maxTurns", "unknown"),
    }

    for fname, keywords in expected_errors.items():
        fp = FIXTURES / fname
        if fp.exists():
            r = validate_file(fp, schema)
            all_errs = " ".join(r.errors).lower()
            matched = any(k.lower() in all_errs for k in keywords)
            check(
                f"{fname} fails with relevant error",
                not r.ok and matched,
                f"errors: {r.errors}" if not r.ok and not matched else (
                    f"no errors found" if r.ok else ""),
            )
        else:
            fail(f"{fname} fixture not found at {fp}")
else:
    print("  SKIP  (schema failed to load)")


# ---------------------------------------------------------------------------
# validate_file — inline error detection (targeted unit tests)
# ---------------------------------------------------------------------------

section("validate_file — error detection (inline)")

if schema:
    # Required: name missing
    tmp = _write_temp_agent("description: A role without name\ntools:\n  - Read")
    r = validate_file(tmp, schema)
    check("detects missing 'name' field",
          not r.ok and any("name" in e.lower() for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Required: description missing
    tmp = _write_temp_agent("name: team-test-missing-desc\ntools:\n  - Read")
    r = validate_file(tmp, schema)
    check("detects missing 'description' field",
          not r.ok and any("description" in e.lower() for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Required: tools missing entirely
    tmp = _write_temp_agent("name: team-test-no-tools\ndescription: No tools field")
    r = validate_file(tmp, schema)
    check("detects missing 'tools' field",
          not r.ok and any("tools" in e.lower() for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Required: tools empty list
    tmp = _write_temp_agent("name: team-test-empty-tools\ndescription: Empty\ntools: []")
    # Our minimal YAML parser represents tools: [] as None; cover both paths
    r = validate_file(tmp, schema)
    check("detects empty tools list",
          not r.ok and any("tools" in e.lower() for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Unknown frontmatter field (additionalProperties: false)
    tmp = _write_temp_agent(
        "name: team-test-unknown\ndescription: Test\ntools:\n  - Read\nunknown_field: oops"
    )
    r = validate_file(tmp, schema)
    check("detects unknown frontmatter field",
          not r.ok and any("unknown_field" in e or "Unknown" in e for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Unknown field: 'effort' (previously valid, now error in 8-field spec)
    tmp = _write_temp_agent(
        "name: team-test-effort\ndescription: Test\ntools:\n  - Read\neffort: high"
    )
    r = validate_file(tmp, schema)
    check("detects 'effort' as unknown field (removed from spec)",
          not r.ok and any("effort" in e.lower() for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Unknown field: 'maxTurns' (previously valid, now error in 8-field spec)
    tmp = _write_temp_agent(
        "name: team-test-maxturns\ndescription: Test\ntools:\n  - Read\nmaxTurns: 20"
    )
    r = validate_file(tmp, schema)
    check("detects 'maxTurns' as unknown field (removed from spec)",
          not r.ok and any("maxTurns" in e or "unknown" in e.lower() for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Invalid tool name
    tmp = _write_temp_agent(
        "name: team-test-bad-tool\ndescription: Test\ntools:\n  - NotARealTool"
    )
    r = validate_file(tmp, schema)
    check("detects invalid tool name 'NotARealTool'",
          not r.ok and any("NotARealTool" in e for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Invalid permissionMode
    tmp = _write_temp_agent(
        "name: team-test-bad-pm\ndescription: Test\ntools:\n  - Read\npermissionMode: superAdmin"
    )
    r = validate_file(tmp, schema)
    check("detects invalid permissionMode 'superAdmin'",
          not r.ok and any("permissionMode" in e or "superAdmin" in e for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Invalid model (not a shorthand or claude-* prefix)
    tmp = _write_temp_agent(
        "name: team-test-bad-model\ndescription: Test\ntools:\n  - Read\nmodel: gpt-5-turbo"
    )
    r = validate_file(tmp, schema)
    check("detects invalid model 'gpt-5-turbo'",
          not r.ok and any("model" in e.lower() or "gpt" in e for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Invalid templateVersion (not semver)
    tmp = _write_temp_agent(
        "name: team-test-bad-ver\ndescription: Test\ntools:\n  - Read\ntemplateVersion: v1.0"
    )
    r = validate_file(tmp, schema)
    check("detects invalid templateVersion 'v1.0' (not semver)",
          not r.ok and any("templateVersion" in e for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Valid: model shorthand
    tmp = _write_temp_agent(
        "name: team-test-model\ndescription: Test\ntools:\n  - Read\nmodel: sonnet"
    )
    r = validate_file(tmp, schema)
    check("model shorthand 'sonnet' passes", r.ok, "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Valid: full claude- model ID
    tmp = _write_temp_agent(
        "name: team-test-model2\ndescription: Test\ntools:\n  - Read\nmodel: claude-opus-4-5"
    )
    r = validate_file(tmp, schema)
    check("full model id 'claude-opus-4-5' passes", r.ok, "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Valid: role field (free string)
    tmp = _write_temp_agent(
        "name: team-test-role\ndescription: Test\ntools:\n  - Read\nrole: implementer"
    )
    r = validate_file(tmp, schema)
    check("role 'implementer' passes (free string)", r.ok, "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Valid: templateVersion semver
    tmp = _write_temp_agent(
        "name: team-test-ver\ndescription: Test\ntools:\n  - Read\ntemplateVersion: 1.0.0"
    )
    r = validate_file(tmp, schema)
    check("templateVersion '1.0.0' passes", r.ok, "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # bypassPermissions: valid but warns
    tmp = _write_temp_agent(
        "name: team-test-bypass\ndescription: Test\ntools:\n  - Read\npermissionMode: bypassPermissions"
    )
    r = validate_file(tmp, schema)
    check("bypassPermissions is valid (no error)", r.ok, "; ".join(r.errors))
    check("bypassPermissions triggers a warning",
          any("bypassPermissions" in w for w in r.warnings))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # permissionMode safe values: all must pass without warnings
    for pm_val in ("default", "plan", "acceptEdits", "auto", "dontAsk"):
        tmp = _write_temp_agent(
            f"name: team-test-pm\ndescription: Test\ntools:\n  - Read\npermissionMode: {pm_val}"
        )
        r = validate_file(tmp, schema)
        check(f'permissionMode "{pm_val}" passes validation', r.ok, "; ".join(r.errors))
        tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # name/filename mismatch
    tmp_dir = Path(tempfile.mkdtemp())
    mismatch_file = tmp_dir / "team-test-name-mismatch.md"
    mismatch_file.write_text(
        "---\nname: team-other\ndescription: Mismatch test\ntools:\n  - Read\n---\nBody",
        encoding="utf-8",
    )
    r = validate_file(mismatch_file, schema)
    check("name/filename mismatch triggers error",
          not r.ok and any("team-other" in e or "mismatch" in e.lower() for e in r.errors),
          "; ".join(r.errors))
    mismatch_file.unlink()
    tmp_dir.rmdir()

    # No frontmatter at all
    tmp_dir = Path(tempfile.mkdtemp())
    no_fm = tmp_dir / "team-test-nofm.md"
    no_fm.write_text("# No frontmatter at all\nJust body text.", encoding="utf-8")
    r = validate_file(no_fm, schema)
    check("file without frontmatter fails",
          not r.ok and any("frontmatter" in e.lower() for e in r.errors),
          "; ".join(r.errors))
    no_fm.unlink(); tmp_dir.rmdir()


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")

sys.exit(0 if FAILED == 0 else 1)
