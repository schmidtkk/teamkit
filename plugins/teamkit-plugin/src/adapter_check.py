#!/usr/bin/env python3
"""
Repo Team Kit — Harness Adapter Compatibility Check

Inspects an explainable run bundle and reports the highest harness
compatibility level it satisfies (0–4) per the ladder defined in
docs/protocol/harness-interop-protocol.md §4.

Levels (V0):
  0 Manual compatible    — run.json + cards/ + at least one valid card.
  1 Prompt compatible    — all 7 required cards + valid top-level fields.
  2 Artifact compatible  — Level 1 + evidence/ + gates/gate-results.json
                           + every local evidenceRef resolves.
                           A failing gate does NOT downgrade the level;
                           it is reported as "explainability blocked".
  3 Event compatible     — Level 2 + events.jsonl exists, non-empty,
                           with at least one parseable JSON line.
  4 Panel compatible     — Level 3 + panel/deep-link metadata present
                           (run.json field `links` / `sourceLinks` /
                           `panelLinks`, OR any evidenceRef whose URI
                           uses a panel-style scheme).

This module is read-only and dependency-free. It never executes agents
and never writes to ~/.claude/teams.

Usage:
  python3 src/adapter_check.py path/to/run_bundle_dir

Exit codes:
  0  Level 0 (or higher) is satisfied.
  1  Path is a bundle-like directory but Level 0 is not satisfied.
  2  Usage or path error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Constants — keep in sync with src/validate_run_bundle.py and the protocol
# ---------------------------------------------------------------------------

LEVEL_NAMES: "dict[int, str]" = {
    0: "Manual compatible",
    1: "Prompt compatible",
    2: "Artifact compatible",
    3: "Event compatible",
    4: "Panel compatible",
}

REQUIRED_CARD_TYPES = (
    "intent", "plan", "change", "decision", "risk", "test", "handoff",
)

CARD_REQUIRED_FIELDS = (
    "id", "runId", "type", "status", "authorRole",
    "schemaVersion", "createdAt", "updatedAt", "content", "evidenceRefs",
)

CARD_STATUSES = frozenset(
    ["draft", "confirmed", "changed", "stale",
     "superseded", "blocked", "accepted"]
)

CARD_AUTHOR_ROLES = frozenset(
    ["coordinator", "implementer", "reviewer",
     "tester", "integrator", "human"]
)

LOCAL_EVIDENCE_KINDS = frozenset(
    ["diff", "test", "log", "file", "terminal", "manual-note"]
)

# Schemes considered sufficient for Level 4 panel deep linking. We accept
# common URL schemes plus IDE/tool-specific ones often used for deep links.
PANEL_URI_SCHEMES = frozenset(
    ["https", "http", "vscode", "vscode-insiders", "jetbrains",
     "cursor", "tws"]
)

PANEL_LINK_FIELDS = ("links", "sourceLinks", "panelLinks")


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

class AdapterResult:
    """Outcome of an adapter compatibility check.

    levels_satisfied  — per-level bool, indexed 0..4.
    missing           — per-level list of human-readable reasons that
                        prevent moving up to that level. Only populated
                        for the first level that fails (and below).
    explainability_blocking_gates  — gate result dicts with status=fail.
                                      A non-empty list means the bundle
                                      is structurally compatible but
                                      explainability is blocked.
    fatal             — message set when the path is not even a
                        bundle-like directory; used by the CLI for
                        exit-code 2 vs 1 routing.
    """

    def __init__(self) -> None:
        self.levels_satisfied: "dict[int, bool]" = {n: False for n in range(5)}
        self.missing: "dict[int, list[str]]" = {n: [] for n in range(5)}
        self.explainability_blocking_gates: "list[dict]" = []
        self.fatal: "str | None" = None

    @property
    def highest_level(self) -> int:
        """Highest contiguous level satisfied. -1 if even Level 0 fails."""
        h = -1
        for n in range(5):
            if self.levels_satisfied[n]:
                h = n
            else:
                break
        return h

    @property
    def explainability_blocked(self) -> bool:
        return bool(self.explainability_blocking_gates)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_load_json(path: Path) -> "tuple[Any, str | None]":
    if not path.exists():
        return None, f"missing file: {path.name}"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"cannot read {path.name}: {exc}"
    try:
        return json.loads(text), None
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON in {path.name}: {exc.msg} at line {exc.lineno}"


def _has_remote_uri_scheme(uri: str) -> bool:
    """Return True if uri begins with a panel-friendly URI scheme."""
    if not isinstance(uri, str) or "://" not in uri:
        return False
    scheme = uri.split("://", 1)[0].strip().lower()
    return scheme in PANEL_URI_SCHEMES


def _card_basic_valid(
    data: Any,
    *,
    expected_type: str,
    expected_run_id: "str | None",
) -> "list[str]":
    """Return a list of validation problems on this card. Empty if valid."""
    problems: list[str] = []
    if not isinstance(data, dict):
        return [f"cards/{expected_type}.json is not a JSON object"]
    for f in CARD_REQUIRED_FIELDS:
        if f not in data:
            problems.append(f"cards/{expected_type}.json missing field {f!r}")
    if data.get("type") != expected_type:
        problems.append(
            f"cards/{expected_type}.json has type={data.get('type')!r}, "
            f"expected {expected_type!r}"
        )
    status = data.get("status")
    if status is not None and status not in CARD_STATUSES:
        problems.append(
            f"cards/{expected_type}.json has unknown status {status!r}"
        )
    role = data.get("authorRole")
    if role is not None and role not in CARD_AUTHOR_ROLES:
        problems.append(
            f"cards/{expected_type}.json has unknown authorRole {role!r}"
        )
    if expected_run_id is not None:
        run_id = data.get("runId")
        if run_id != expected_run_id:
            problems.append(
                f"cards/{expected_type}.json runId {run_id!r} does not "
                f"match run.json runId {expected_run_id!r}"
            )
    return problems


def _evidence_ref_unresolved(
    refs: Any, *, bundle_dir: Path, parent_label: str
) -> "list[str]":
    """Return reasons why local evidenceRefs do not resolve."""
    problems: list[str] = []
    if not isinstance(refs, list):
        return problems
    for idx, ref in enumerate(refs):
        if not isinstance(ref, dict):
            continue
        kind = ref.get("kind")
        uri = ref.get("uri")
        if not isinstance(uri, str) or not uri:
            continue
        if kind not in LOCAL_EVIDENCE_KINDS:
            continue
        if "://" in uri:
            continue
        candidate = (bundle_dir / uri).resolve()
        try:
            candidate.relative_to(bundle_dir.resolve())
        except ValueError:
            problems.append(
                f"{parent_label}.evidenceRefs[{idx}].uri {uri!r} resolves "
                f"outside the run bundle"
            )
            continue
        if not candidate.exists():
            problems.append(
                f"{parent_label}.evidenceRefs[{idx}].uri {uri!r} points to "
                f"a missing file"
            )
    return problems


# ---------------------------------------------------------------------------
# Per-level checks
# ---------------------------------------------------------------------------

def _check_level_0(bundle_dir: Path) -> "tuple[list[str], dict | None]":
    """Return (missing_reasons, run_json_data). Both may be None."""
    missing: list[str] = []

    run_json_path = bundle_dir / "run.json"
    run_data, err = _safe_load_json(run_json_path)
    if err is not None:
        missing.append(f"run.json: {err}")
        return missing, None
    if not isinstance(run_data, dict):
        missing.append("run.json must be a JSON object")
        return missing, None

    cards_dir = bundle_dir / "cards"
    if not cards_dir.is_dir():
        missing.append("cards/ directory is missing")
        return missing, run_data

    expected_run_id = run_data.get("runId") if isinstance(run_data, dict) else None

    found_any_valid = False
    for card_type in REQUIRED_CARD_TYPES:
        card_path = cards_dir / f"{card_type}.json"
        if not card_path.exists():
            continue
        data, perr = _safe_load_json(card_path)
        if perr is not None:
            continue
        if not _card_basic_valid(
            data,
            expected_type=card_type,
            expected_run_id=expected_run_id if isinstance(expected_run_id, str) else None,
        ):
            found_any_valid = True
            break
    if not found_any_valid:
        missing.append(
            "cards/ must contain at least one parseable, schema-valid card"
        )

    return missing, run_data


def _check_level_1(
    bundle_dir: Path, *, expected_run_id: "str | None"
) -> "tuple[list[str], dict[str, dict]]":
    missing: list[str] = []
    cards_dir = bundle_dir / "cards"
    cards: "dict[str, dict]" = {}

    for card_type in REQUIRED_CARD_TYPES:
        card_path = cards_dir / f"{card_type}.json"
        if not card_path.exists():
            missing.append(f"required card missing: cards/{card_type}.json")
            continue
        data, err = _safe_load_json(card_path)
        if err is not None:
            missing.append(f"cards/{card_type}.json: {err}")
            continue
        problems = _card_basic_valid(
            data,
            expected_type=card_type,
            expected_run_id=expected_run_id,
        )
        if problems:
            missing.extend(problems)
            continue
        cards[card_type] = data

    return missing, cards


def _check_level_2(
    bundle_dir: Path,
    *,
    cards: "dict[str, dict]",
    expected_run_id: "str | None",
) -> "tuple[list[str], list[dict]]":
    missing: list[str] = []

    if not (bundle_dir / "evidence").is_dir():
        missing.append("evidence/ directory is missing")

    gate_file = bundle_dir / "gates" / "gate-results.json"
    if not gate_file.exists():
        missing.append("gates/gate-results.json is missing")

    blocking_gates: "list[dict]" = []
    if gate_file.exists():
        gdata, gerr = _safe_load_json(gate_file)
        if gerr is not None:
            missing.append(f"gates/gate-results.json: {gerr}")
        elif isinstance(gdata, dict):
            if expected_run_id is not None:
                grid = gdata.get("runId")
                if grid != expected_run_id:
                    missing.append(
                        f"gates/gate-results.json runId {grid!r} does not "
                        f"match run.json runId {expected_run_id!r}"
                    )
            results = gdata.get("results")
            if isinstance(results, list):
                for g in results:
                    if isinstance(g, dict) and g.get("status") == "fail":
                        blocking_gates.append(g)
            else:
                missing.append(
                    "gates/gate-results.json: 'results' must be an array"
                )
        else:
            missing.append("gates/gate-results.json must be a JSON object")

    for card_type, card in cards.items():
        refs = card.get("evidenceRefs", [])
        problems = _evidence_ref_unresolved(
            refs,
            bundle_dir=bundle_dir,
            parent_label=f"cards/{card_type}.json",
        )
        if problems:
            missing.extend(problems)

    return missing, blocking_gates


def _check_level_3(bundle_dir: Path) -> "list[str]":
    missing: list[str] = []
    events = bundle_dir / "events.jsonl"
    if not events.exists():
        missing.append("events.jsonl is missing")
        return missing
    try:
        text = events.read_text(encoding="utf-8")
    except OSError as exc:
        missing.append(f"events.jsonl: cannot read: {exc}")
        return missing
    if not text.strip():
        missing.append("events.jsonl is empty")
        return missing
    found_any = False
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            found_any = True
            break
    if not found_any:
        missing.append("events.jsonl has no parseable JSON-object lines")
    return missing


def _check_level_4(
    bundle_dir: Path,
    *,
    run_data: "dict | None",
    cards: "dict[str, dict]",
) -> "list[str]":
    missing: list[str] = []

    has_panel_field = False
    if isinstance(run_data, dict):
        for f in PANEL_LINK_FIELDS:
            v = run_data.get(f)
            if isinstance(v, (list, dict)) and v:
                has_panel_field = True
                break
            if isinstance(v, str) and v.strip():
                has_panel_field = True
                break

    has_panel_uri = False
    for card in cards.values():
        refs = card.get("evidenceRefs")
        if not isinstance(refs, list):
            continue
        for ref in refs:
            if isinstance(ref, dict) and _has_remote_uri_scheme(ref.get("uri", "")):
                has_panel_uri = True
                break
        if has_panel_uri:
            break

    gate_file = bundle_dir / "gates" / "gate-results.json"
    if not has_panel_uri and gate_file.exists():
        gdata, _ = _safe_load_json(gate_file)
        if isinstance(gdata, dict):
            for g in gdata.get("results") or []:
                if not isinstance(g, dict):
                    continue
                for ref in g.get("evidenceRefs") or []:
                    if isinstance(ref, dict) and _has_remote_uri_scheme(ref.get("uri", "")):
                        has_panel_uri = True
                        break
                if has_panel_uri:
                    break

    if not (has_panel_field or has_panel_uri):
        missing.append(
            "no panel/deep-link metadata found "
            "(no run.json links/sourceLinks/panelLinks field, "
            "and no evidenceRef with a panel-style URI scheme like "
            "https://, vscode://, jetbrains://, cursor://, tws://)"
        )
    return missing


# ---------------------------------------------------------------------------
# Top-level entry point
# ---------------------------------------------------------------------------

def check_adapter_compatibility(bundle_dir: Path) -> AdapterResult:
    """Compute compatibility-level satisfaction for a run bundle."""
    result = AdapterResult()

    if not bundle_dir.exists():
        result.fatal = f"path not found: {bundle_dir}"
        return result
    if not bundle_dir.is_dir():
        result.fatal = f"not a directory: {bundle_dir}"
        return result

    # Level 0
    l0_missing, run_data = _check_level_0(bundle_dir)
    result.missing[0] = l0_missing
    if l0_missing:
        return result
    result.levels_satisfied[0] = True

    expected_run_id = run_data.get("runId") if isinstance(run_data, dict) else None
    if not isinstance(expected_run_id, str) or not expected_run_id:
        expected_run_id = None

    # Level 1
    l1_missing, cards = _check_level_1(
        bundle_dir, expected_run_id=expected_run_id
    )
    result.missing[1] = l1_missing
    if l1_missing:
        return result
    result.levels_satisfied[1] = True

    # Level 2 — gate fails do NOT downgrade; reported separately.
    l2_missing, blocking_gates = _check_level_2(
        bundle_dir, cards=cards, expected_run_id=expected_run_id
    )
    result.missing[2] = l2_missing
    result.explainability_blocking_gates = blocking_gates
    if l2_missing:
        return result
    result.levels_satisfied[2] = True

    # Level 3
    l3_missing = _check_level_3(bundle_dir)
    result.missing[3] = l3_missing
    if l3_missing:
        return result
    result.levels_satisfied[3] = True

    # Level 4
    l4_missing = _check_level_4(bundle_dir, run_data=run_data, cards=cards)
    result.missing[4] = l4_missing
    if l4_missing:
        return result
    result.levels_satisfied[4] = True

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_report(bundle_dir: Path, r: AdapterResult) -> None:
    print(f"Run bundle: {bundle_dir}")
    print()
    if r.fatal is not None:
        print(f"ERROR  {r.fatal}")
        return

    h = r.highest_level
    if h < 0:
        print("Compatibility: none — Level 0 not satisfied")
    else:
        print(f"Compatibility: Level {h} {LEVEL_NAMES[h]}")

    print()
    print("Levels satisfied:")
    for n in range(5):
        mark = "+" if r.levels_satisfied[n] else "-"
        print(f"  {mark} Level {n} {LEVEL_NAMES[n]}")

    next_level = h + 1
    if next_level <= 4:
        print()
        print(f"To reach Level {next_level} {LEVEL_NAMES[next_level]}:")
        for reason in r.missing.get(next_level, []) or ["(no diagnostics)"]:
            print(f"  - {reason}")

    if r.explainability_blocked:
        print()
        print("Explainability status: blocked by failing gates")
        for g in r.explainability_blocking_gates:
            gid = g.get("id", "<unknown>")
            summary = g.get("summary", "")
            print(f"  FAIL gate {gid}: {summary}")
    elif h >= 2:
        print()
        print("Explainability status: not blocked by gates")


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Report the highest RTK harness compatibility level a run "
            "bundle satisfies (0–4)."
        ),
    )
    parser.add_argument(
        "bundle_dir",
        metavar="PATH",
        help="Path to the run bundle directory, e.g. .agent-runs/run_001",
    )
    args = parser.parse_args(argv)

    bundle_dir = Path(args.bundle_dir)

    if not bundle_dir.exists():
        print(f"ERROR  path not found: {bundle_dir}", file=sys.stderr)
        return 2
    if not bundle_dir.is_dir():
        print(f"ERROR  not a directory: {bundle_dir}", file=sys.stderr)
        return 2

    result = check_adapter_compatibility(bundle_dir)
    _print_report(bundle_dir, result)

    if result.fatal is not None:
        return 2
    if not result.levels_satisfied[0]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
