#!/usr/bin/env python3
"""
Repo Team Kit — Agent Frontmatter Validator

Validates .claude/agents/*.md YAML frontmatter against the RTK Claude
Code-loadable schema defined in src/schema/agent-frontmatter.json.

The schema is intentionally restricted to the four fields Claude Code's
project-local subagent loader actually accepts (name, description, tools,
model). Anything else — including RTK-specific protocol metadata like
disallowedTools, permissionMode, role — would either be ignored by Claude
Code or cause silent rejection of the agent file. RTK's protocol metadata
lives in .claude/teamkit/team.config.json instead.

Unknown fields are reported as errors. Schema validation never requires
the Claude Code runtime and never reads or writes ~/.claude/teams.

No external dependencies — stdlib only.

Usage:
  python src/validate.py                                      Validate all team-*.md in .claude/agents/
  python src/validate.py --file .claude/agents/foo.md        Validate a single file
  python src/validate.py --agents-dir path/to/agents/        Validate files in a custom dir
  python src/validate.py --all-files                         Validate all *.md, not just team-*.md
  python src/validate.py --schema path/to/schema.json        Use a custom schema file

Exit codes:
  0  All files valid
  1  One or more validation errors found
  2  Script error (file not found, invalid schema path, etc.)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Frontmatter extraction — no YAML library required
# ---------------------------------------------------------------------------

def extract_frontmatter(content: str) -> "str | None":
    """Return the raw YAML string between the opening and closing --- delimiters.

    Returns None if the content does not start with --- or lacks a closing ---.
    """
    if not content.startswith("---"):
        return None
    end = content.find("\n---", 3)
    if end == -1:
        return None
    return content[3:end].strip()


_CSV_LIST_FIELDS = ("tools", "disallowedTools")


def _split_csv_list(val: str) -> "list[str]":
    """Split a comma-separated tool string ('Read, Bash, Edit') into a list."""
    return [tok.strip() for tok in val.split(",") if tok.strip()]


def parse_frontmatter_yaml(yaml_str: str) -> "dict[str, Any]":
    """Minimal YAML parser for the flat key/value + list subset used in agent
    frontmatter.  Handles:
      - Scalar values:    key: value
      - Quoted strings:   key: "value" or key: 'value'
      - Block lists:      key:\n  - item1\n  - item2
      - Block scalars:    key: |\n  line1\n  line2
      - Booleans:         true / false
      - Integers:         123
      - CSV lists:        tools: Read, Write, Bash  (Claude Code form)

    Nested maps (object fields) are detected but not deeply parsed.
    """
    result: "dict[str, Any]" = {}
    lines = yaml_str.splitlines()
    i = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        m = re.match(r'^(\S[^:]*?):\s*(.*)', line)
        if not m:
            i += 1
            continue

        key = m.group(1).strip()
        val = m.group(2).strip()

        if val in ("", "|", ">", "|2", ">-", "|-"):
            i += 1
            items = []
            block_lines = []
            while i < len(lines):
                nxt = lines[i]
                nxt_stripped = nxt.strip()
                if nxt_stripped.startswith("- "):
                    items.append(nxt_stripped[2:].strip().strip("'\""))
                    i += 1
                elif nxt.startswith("  ") or nxt.startswith("\t"):
                    block_lines.append(nxt)
                    i += 1
                else:
                    break
            if items:
                result[key] = items
            elif block_lines:
                result[key] = "\n".join(block_lines)
            else:
                result[key] = None
        else:
            val = val.strip("'\"")
            if key in _CSV_LIST_FIELDS:
                # Always normalise CSV-list fields (tools, disallowedTools) to a
                # list so downstream validation runs against the array branch
                # of the schema's oneOf — even when the user wrote a single
                # token like `tools: Read`.
                result[key] = _split_csv_list(val) if val else []
            else:
                if val.lower() == "true":
                    val_typed = True
                elif val.lower() == "false":
                    val_typed = False
                else:
                    try:
                        val_typed = int(val)
                    except ValueError:
                        val_typed = val
                result[key] = val_typed
            i += 1

    return result


# ---------------------------------------------------------------------------
# Schema-driven validator
# ---------------------------------------------------------------------------

def _resolve_ref(ref: str, defs: "dict[str, Any]") -> "dict[str, Any]":
    if ref.startswith("#/$defs/"):
        name = ref[len("#/$defs/"):]
        return defs.get(name, {})
    if ref.startswith("#/definitions/"):
        name = ref[len("#/definitions/"):]
        return defs.get(name, {})
    return {}


def _check_value(field: str, value: Any, fschema: "dict[str, Any]",
                 defs: "dict[str, Any]") -> "list[str]":
    """Return error strings for a single field value against its field schema."""
    if "$ref" in fschema:
        fschema = _resolve_ref(fschema["$ref"], defs)

    if "oneOf" in fschema:
        passing = [
            sub for sub in fschema["oneOf"]
            if not _check_value(field, value, sub, defs)
        ]
        if not passing:
            hints = []
            for sub in fschema["oneOf"]:
                if "enum" in sub:
                    hints.append(f"one of {sub['enum']}")
                if "pattern" in sub:
                    hints.append(f"matches /{sub['pattern']}/")
            hint_str = " OR ".join(hints) if hints else "a valid value"
            return [f"Invalid {field}: '{value}' — expected {hint_str}"]
        return []

    ftype = fschema.get("type")

    if ftype == "string":
        if not isinstance(value, str):
            return [f"Invalid {field}: Expected string, got {type(value).__name__} ({value!r})"]
        errs = []
        if "minLength" in fschema and len(value) < fschema["minLength"]:
            errs.append(f"Invalid {field}: string is empty (minLength: {fschema['minLength']})")
        if "enum" in fschema and value not in fschema["enum"]:
            errs.append(f"Invalid {field}: '{value}' must be one of: {fschema['enum']}")
        if "pattern" in fschema and not re.search(fschema["pattern"], value):
            errs.append(f"Invalid {field}: '{value}' does not match required pattern: {fschema['pattern']}")
        return errs

    if ftype == "integer":
        try:
            ival = int(value)
        except (TypeError, ValueError):
            return [f"Invalid {field}: expected integer, got {type(value).__name__} ({value!r})"]
        errs = []
        if "minimum" in fschema and ival < fschema["minimum"]:
            errs.append(f"Invalid {field}: {ival} is below minimum ({fschema['minimum']})")
        if "maximum" in fschema and ival > fschema["maximum"]:
            errs.append(f"Invalid {field}: {ival} exceeds maximum ({fschema['maximum']})")
        return errs

    if ftype == "boolean":
        if not isinstance(value, bool):
            return [f"Invalid {field}: expected boolean (true/false), got {type(value).__name__} ({value!r})"]
        return []

    if ftype == "array":
        if not isinstance(value, list):
            return [f"Invalid {field}: expected a list, got {type(value).__name__}"]
        errs = []
        if "minItems" in fschema and len(value) < fschema["minItems"]:
            errs.append(
                f"Invalid {field}: list must have at least {fschema['minItems']} item(s) "
                f"(got {len(value)})"
            )
        item_schema = fschema.get("items", {})
        for idx, item in enumerate(value):
            item_errs = _check_value(f"{field}[{idx}]", item, item_schema, defs)
            errs.extend(item_errs)
        if fschema.get("uniqueItems") and len(value) != len(set(str(v) for v in value)):
            errs.append(f"Invalid {field}: list must not contain duplicate values")
        return errs

    if ftype == "object":
        if not isinstance(value, dict) and value is not None:
            return [f"Invalid {field}: expected a mapping, got {type(value).__name__}"]
        return []

    return []


class ValidationResult:
    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.errors: "list[str]" = []
        self.warnings: "list[str]" = []

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_file(filepath: Path, schema: "dict[str, Any]") -> ValidationResult:
    """Validate a single agent frontmatter file against the loaded JSON schema.

    Returns a ValidationResult with .errors and .warnings lists.
    Never reads or writes ~/.claude/teams or any path outside the repo.
    """
    result = ValidationResult(filepath)
    defs: "dict[str, Any]" = schema.get("$defs", schema.get("definitions", {}))

    try:
        content = filepath.read_text(encoding="utf-8")
    except OSError as exc:
        result.errors.append(f"[file] Cannot read file: {exc}")
        return result

    fm_str = extract_frontmatter(content)
    if fm_str is None:
        result.errors.append(
            "[frontmatter] No YAML frontmatter block found. "
            "File must start with --- and contain a closing ---."
        )
        return result

    try:
        data = parse_frontmatter_yaml(fm_str)
    except Exception as exc:
        result.errors.append(f"[frontmatter] Failed to parse YAML: {exc}")
        return result

    schema_props: "dict[str, Any]" = schema.get("properties", {})

    # 1. Required fields
    for req in schema.get("required", []):
        val = data.get(req)
        if val is None or (isinstance(val, str) and not val.strip()):
            result.errors.append(f"Missing required field: {req}")
        elif isinstance(val, list) and len(val) == 0:
            result.errors.append(f"Missing required field: {req} (must be a non-empty list)")

    # 2. Unknown fields are errors
    if schema.get("additionalProperties") is False:
        known = set(schema_props.keys())
        for key in data:
            if key not in known:
                result.errors.append(f"Unknown frontmatter field: {key}")

    # 3. Validate each present field against its schema
    for field, fschema in schema_props.items():
        if field not in data or data[field] is None:
            continue
        errs = _check_value(field, data[field], fschema, defs)
        result.errors.extend(errs)

    # 4. RTK convention: name must match filename stem
    if "name" in data and data["name"] is not None:
        name = str(data["name"])
        stem = filepath.stem
        if name != stem:
            result.errors.append(
                f"Filename/name mismatch: file {filepath.name} declares name: {name} "
                f"(file should be named {name}.md)"
            )
        if not name.startswith("team-"):
            result.warnings.append(
                f"[name] '{name}' does not follow the RTK team-* naming convention"
            )

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _default_schema_path() -> Path:
    return Path(__file__).parent / "schema" / "agent-frontmatter.json"


def _default_agents_dir() -> Path:
    return Path(".claude") / "agents"


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(
        prog="validate",
        description=(
            "Validate .claude/agents/team-*.md frontmatter against the RTK schema. "
            "Never reads or writes ~/.claude/teams."
        ),
    )
    parser.add_argument("--file", "-f", metavar="PATH", type=Path)
    parser.add_argument("--agents-dir", metavar="DIR", type=Path, default=_default_agents_dir())
    parser.add_argument("--schema", metavar="PATH", type=Path, default=_default_schema_path())
    parser.add_argument("--all-files", action="store_true")

    args = parser.parse_args(argv)

    schema_path: Path = args.schema
    if not schema_path.exists():
        print(f"ERROR  schema file not found: {schema_path}", file=sys.stderr)
        return 2
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR  schema file is not valid JSON: {exc}", file=sys.stderr)
        return 2

    if args.file:
        files = [args.file]
    else:
        agents_dir: Path = args.agents_dir
        if not agents_dir.is_dir():
            print(f"ERROR  agents directory not found: {agents_dir}", file=sys.stderr)
            return 2
        pattern = "*.md" if args.all_files else "team-*.md"
        files = sorted(agents_dir.glob(pattern))
        if not files:
            print(f"INFO   no agent files found in {agents_dir}", file=sys.stderr)
            return 0

    any_error = False
    for f in files:
        r = validate_file(f, schema)
        if r.ok and not r.warnings:
            print(f"OK     {f}")
        elif r.ok and r.warnings:
            print(f"WARN   {f}")
            for w in r.warnings:
                print(f"         {w}")
        else:
            any_error = True
            print(f"ERROR  {f}")
            for e in r.errors:
                print(f"         {e}")
            for w in r.warnings:
                print(f"         WARN: {w}")

    return 1 if any_error else 0


if __name__ == "__main__":
    sys.exit(main())
