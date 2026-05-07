#!/usr/bin/env python3
"""
Tests for the RTK Agent Frontmatter Schema (Claude Code-loadable subset).

Run with:
  python tests/test_schema.py

No external dependencies — stdlib only.
Exit code: 0 = all pass, 1 = failures found.

Schema fields: name (req), description (req), tools (req, non-empty), model (opt).
All other fields are errors (additionalProperties: false). The schema is
restricted to the four fields Claude Code's project-local subagent loader
accepts. Fields previously in the RTK 8-field "narrow" schema (role,
permissionMode, templateVersion, disallowedTools) live in
.claude/teamkit/team.config.json now — see issue #1 for context.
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
PLUGIN_ROOT = ROOT / "plugins" / "teamkit-plugin"
SCHEMA_PATH = PLUGIN_ROOT / "src" / "schema" / "agent-frontmatter.json"
VALIDATE_MODULE = PLUGIN_ROOT / "src" / "validate.py"
FIXTURES = ROOT / "tests" / "fixtures"
TEMPLATES = PLUGIN_ROOT / "templates" / "default" / "agents"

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

    for req in ("name", "description", "tools"):
        check(f'"{req}" is in required fields', req in schema.get("required", []))

    check('schema has "$defs" section', "$defs" in schema)
    check('"toolName" def exists', "toolName" in schema.get("$defs", {}))
    check('"modelRef" def exists', "modelRef" in schema.get("$defs", {}))

    expected_fields = {"name", "description", "tools", "model"}
    props = set(schema.get("properties", {}).keys())
    missing = expected_fields - props
    extra = props - expected_fields
    check(
        "all 4 Claude Code-loadable fields are in schema properties",
        not missing,
        f"Missing from schema: {sorted(missing)}" if missing else "",
    )
    check(
        "no extra fields beyond Claude Code's accepted subset",
        not extra,
        f"Unexpected fields in schema: {sorted(extra)}" if extra else "",
    )

    # Fields removed from the schema (now live in team.config.json sidecar
    # or were dropped entirely).
    for removed in (
        "disallowedTools", "permissionMode", "role", "templateVersion",
        "effort", "maxTurns", "color", "background", "isolation",
        "initialPrompt", "skills", "mcpServers", "hooks", "memory",
    ):
        check(f'"{removed}" is absent from schema', removed not in props)

    tool_enum = schema.get("$defs", {}).get("toolName", {}).get("enum", [])
    for t in ("Agent", "Bash", "Read", "Write", "Edit", "WebSearch", "Task"):
        check(f'toolName enum contains "{t}"', t in tool_enum)

    check(
        '"additionalProperties" is false (guards unknown fields)',
        schema.get("additionalProperties") is False,
    )

    # tools accepts string (Claude Code canonical) OR array (legacy/alt).
    tools_schema = schema.get("properties", {}).get("tools", {})
    one_of = tools_schema.get("oneOf", [])
    check('"tools" uses oneOf (string CSV or array)', isinstance(one_of, list) and len(one_of) == 2)
    type_set = {sub.get("type") for sub in one_of if isinstance(sub, dict)}
    check('"tools" oneOf contains "string" branch', "string" in type_set)
    check('"tools" oneOf contains "array" branch', "array" in type_set)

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
check("parses list-form tools", fm2.get("tools") == ["Read", "Bash", "Write"])

fm3 = parse_frontmatter_yaml("tools: Read, Bash, Write")
check("parses CSV tools (Claude Code canonical form)",
      fm3.get("tools") == ["Read", "Bash", "Write"])

fm4 = parse_frontmatter_yaml("tools: Read")
check("parses single-token CSV tools as 1-item list",
      fm4.get("tools") == ["Read"])

fm5 = parse_frontmatter_yaml("tools: Read,Bash , Edit ,Glob")
check("CSV tokenisation tolerates irregular whitespace",
      fm5.get("tools") == ["Read", "Bash", "Edit", "Glob"])

fm6 = parse_frontmatter_yaml("name: team-foo\ndescription: 'single quoted'")
check("parses single-quoted string", fm6.get("description") == "single quoted")

fm7 = parse_frontmatter_yaml('description: "double quoted value"')
check("parses double-quoted string", fm7.get("description") == "double quoted value")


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
# Default templates must validate (regression guard for issue #1 — the
# templates RTK ships have to pass Claude Code's accepted shape)
# ---------------------------------------------------------------------------

section("templates/default/agents — Claude Code-loadable shape")

if schema and TEMPLATES.is_dir():
    template_files = sorted(TEMPLATES.glob("team-*.md"))
    check("template directory has 4 team-* files",
          len(template_files) == 4,
          f"found {len(template_files)} files: {[f.name for f in template_files]}")

    ALLOWED_TEMPLATE_KEYS = {"name", "description", "tools", "model"}
    for tf in template_files:
        r = validate_file(tf, schema)
        check(f"{tf.name} validates against the schema",
              r.ok, "; ".join(r.errors))

        # Also assert the file itself only contains the 4 accepted keys —
        # not just that the schema validates them. Belt-and-suspenders.
        text = tf.read_text(encoding="utf-8")
        fm = extract_frontmatter(text) or ""
        keys = {ln.split(":", 1)[0].strip() for ln in fm.splitlines()
                if ln and not ln.startswith(" ") and ":" in ln}
        # Filter out continuation/list lines (not real keys).
        keys = {k for k in keys if k and not k.startswith("-")}
        unexpected = keys - ALLOWED_TEMPLATE_KEYS
        check(f"{tf.name} frontmatter has no extra keys",
              not unexpected,
              f"unexpected keys: {sorted(unexpected)}")

        # And the canonical RTK form for tools is the comma-separated string.
        tools_line = next(
            (ln for ln in fm.splitlines() if ln.startswith("tools:")),
            None,
        )
        check(f"{tf.name} emits tools as comma-separated string",
              tools_line is not None
              and not tools_line.rstrip().endswith(":")
              and "[" not in tools_line,
              f"tools line: {tools_line!r}")
else:
    print("  SKIP  (schema failed to load or templates missing)")


# ---------------------------------------------------------------------------
# validate_file — error detection (inline)
# ---------------------------------------------------------------------------

section("validate_file — error detection (inline)")

if schema:
    # Required: name missing
    tmp = _write_temp_agent("description: A role without name\ntools: Read")
    r = validate_file(tmp, schema)
    check("detects missing 'name' field",
          not r.ok and any("name" in e.lower() for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Required: description missing
    tmp = _write_temp_agent("name: team-test-missing-desc\ntools: Read")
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
    # The minimal YAML parser represents tools: [] as None; cover that path.
    r = validate_file(tmp, schema)
    check("detects empty tools list",
          not r.ok and any("tools" in e.lower() for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Unknown frontmatter field (additionalProperties: false)
    tmp = _write_temp_agent(
        "name: team-test-unknown\ndescription: Test\ntools: Read\nunknown_field: oops"
    )
    r = validate_file(tmp, schema)
    check("detects unknown frontmatter field",
          not r.ok and any("unknown_field" in e or "Unknown" in e for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Fields removed in this migration must now be rejected.
    for removed_field, sample_value in (
        ("role", "implementer"),
        ("permissionMode", "default"),
        ("templateVersion", "1.0.0"),
        ("disallowedTools", "Write, Edit"),
    ):
        tmp = _write_temp_agent(
            f"name: team-test-{removed_field.lower()}\n"
            f"description: Test\ntools: Read\n{removed_field}: {sample_value}"
        )
        r = validate_file(tmp, schema)
        check(
            f"detects '{removed_field}' as unknown field (moved to team.config.json)",
            not r.ok and any(removed_field in e or "unknown" in e.lower()
                              for e in r.errors),
            "; ".join(r.errors),
        )
        tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Removed in earlier migrations — still must reject.
    for removed_field, sample_value in (
        ("effort", "high"),
        ("maxTurns", "20"),
    ):
        tmp = _write_temp_agent(
            f"name: team-test-{removed_field.lower()}\n"
            f"description: Test\ntools: Read\n{removed_field}: {sample_value}"
        )
        r = validate_file(tmp, schema)
        check(
            f"detects '{removed_field}' as unknown field",
            not r.ok and any(removed_field in e or "unknown" in e.lower()
                              for e in r.errors),
            "; ".join(r.errors),
        )
        tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Invalid tool name (CSV form)
    tmp = _write_temp_agent(
        "name: team-test-bad-tool\ndescription: Test\ntools: Read, NotARealTool"
    )
    r = validate_file(tmp, schema)
    check("detects invalid tool name in CSV form",
          not r.ok and any("NotARealTool" in e for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Invalid tool name (list form, legacy)
    tmp = _write_temp_agent(
        "name: team-test-bad-tool2\ndescription: Test\ntools:\n  - Read\n  - NotARealTool"
    )
    r = validate_file(tmp, schema)
    check("detects invalid tool name in list form",
          not r.ok and any("NotARealTool" in e for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Invalid model
    tmp = _write_temp_agent(
        "name: team-test-bad-model\ndescription: Test\ntools: Read\nmodel: gpt-5-turbo"
    )
    r = validate_file(tmp, schema)
    check("detects invalid model 'gpt-5-turbo'",
          not r.ok and any("model" in e.lower() or "gpt" in e for e in r.errors),
          "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Valid: model shorthand
    tmp = _write_temp_agent(
        "name: team-test-model\ndescription: Test\ntools: Read\nmodel: sonnet"
    )
    r = validate_file(tmp, schema)
    check("model shorthand 'sonnet' passes", r.ok, "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Valid: full claude- model ID
    tmp = _write_temp_agent(
        "name: team-test-model2\ndescription: Test\ntools: Read\nmodel: claude-opus-4-5"
    )
    r = validate_file(tmp, schema)
    check("full model id 'claude-opus-4-5' passes", r.ok, "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Valid: tools list form (legacy syntax, still accepted)
    tmp = _write_temp_agent(
        "name: team-test-list-tools\ndescription: Test\n"
        "tools:\n  - Read\n  - Bash\nmodel: sonnet"
    )
    r = validate_file(tmp, schema)
    check("list-form tools still passes (back-compat)", r.ok, "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # Valid: tools CSV form (canonical)
    tmp = _write_temp_agent(
        "name: team-test-csv-tools\ndescription: Test\ntools: Read, Bash, Edit\nmodel: sonnet"
    )
    r = validate_file(tmp, schema)
    check("CSV-form tools passes", r.ok, "; ".join(r.errors))
    tmp.unlink(missing_ok=True); tmp.parent.rmdir()

    # name/filename mismatch
    tmp_dir = Path(tempfile.mkdtemp())
    mismatch_file = tmp_dir / "team-test-name-mismatch.md"
    mismatch_file.write_text(
        "---\nname: team-other\ndescription: Mismatch test\ntools: Read\n---\nBody",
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
