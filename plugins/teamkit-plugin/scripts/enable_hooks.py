#!/usr/bin/env python3
"""
Enable Claude Code project hooks for an RTK target repo.

This is the plugin's helper for `/teamkit:enable-hooks`. It mirrors the
text-replacement rewriter at demos/claude_code_e2e_runner.sh:240-249 in
the parent RTK repo, with three additions:

  - refuses to overwrite an existing .claude/settings.local.json without
    --force; with --force, writes a timestamped .bak.<ts> backup first;
  - if --run-id is not given, rewrites ${TEAMKIT_RUN_ID} to
    ${TEAMKIT_RUN_ID:-default} so an unset env var at hook-fire time
    falls through to the literal run id "default" instead of crashing
    hook_enforcer.py with an empty --run-id arg;
  - --self-test runs the three replacements against the bundled
    settings.example.json fixture and asserts the expected mutations.

The text-replacement approach preserves the && chaining inside each hook
command string (the fix from RTK commit 504450c that took hook E2E run
005 -> run 006 PASS). DO NOT switch to a JSON parse-and-rewrite path
that re-renders commands — that would break the chain ordering.

Stdlib only. Python 3.6+.
"""

from __future__ import annotations

import argparse
import datetime
import re
import shutil
import sys
from pathlib import Path

RUN_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def _now_iso_compact() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _resolve_rtk_root(rtk_root: Path) -> Path:
    rtk_root = rtk_root.resolve()
    teamkit = rtk_root / "src" / "teamkit.py"
    enforcer = rtk_root / "src" / "hook_enforcer.py"
    settings = rtk_root / "templates" / "default" / "adapters" / "claude-code" / "settings.example.json"
    registry = rtk_root / "templates" / "default" / "adapters" / "claude-code" / "hooks.json"
    missing = [str(p) for p in (teamkit, enforcer, settings, registry) if not p.exists()]
    if missing:
        raise SystemExit(
            "ERROR  rtk-root does not look like the RTK repo: "
            + str(rtk_root)
            + "\n  missing: " + ", ".join(missing)
        )
    return rtk_root


def _rewrite_settings_text(text: str, rtk_root: Path, run_id: str | None) -> str:
    """Apply the three text replacements. Preserves all formatting incl. && chains.

    Run-id substitution rules:
      - If run_id is given, replace ${TEAMKIT_RUN_ID} with the literal value.
      - Otherwise rewrite ${TEAMKIT_RUN_ID} as ${TEAMKIT_RUN_ID:-default} so
        the hook's shell expands an unset env var to the literal "default"
        instead of an empty string. (An empty --run-id arg crashes
        hook_enforcer.py with `argument --run-id: expected one argument`.)
    """
    text = text.replace(
        "python3 src/hook_enforcer.py",
        f"python3 {rtk_root}/src/hook_enforcer.py",
    )
    text = text.replace(
        "python3 src/teamkit.py",
        f"python3 {rtk_root}/src/teamkit.py",
    )
    if run_id is not None:
        text = text.replace("${TEAMKIT_RUN_ID}", run_id)
    else:
        text = text.replace("${TEAMKIT_RUN_ID}", "${TEAMKIT_RUN_ID:-default}")
    return text


def enable_hooks(
    target_dir: Path,
    rtk_root: Path,
    run_id: str | None,
    force: bool,
) -> int:
    target_dir = target_dir.resolve()
    if not target_dir.is_dir():
        print(f"ERROR  target-dir is not a directory: {target_dir}", file=sys.stderr)
        return 2
    rtk_root = _resolve_rtk_root(rtk_root)

    if run_id is not None and not RUN_ID_RE.match(run_id):
        print(
            f"ERROR  invalid --run-id {run_id!r} (allowed: A-Za-z 0-9 _ . -)",
            file=sys.stderr,
        )
        return 2

    settings_src = (
        rtk_root / "templates" / "default" / "adapters" / "claude-code" / "settings.example.json"
    )
    settings_dst = target_dir / ".claude" / "settings.local.json"
    registry_src = rtk_root / "templates" / "default" / "adapters" / "claude-code" / "hooks.json"
    registry_dst = target_dir / ".claude" / "teamkit" / "hooks.json"

    if settings_dst.exists() and not force:
        print(
            f"ERROR  {settings_dst} already exists — refusing to overwrite without --force.\n"
            "  Re-run with --force to back up the existing file as "
            f"{settings_dst.name}.bak.<ts> and write the RTK settings on top.",
            file=sys.stderr,
        )
        return 1

    settings_dst.parent.mkdir(parents=True, exist_ok=True)
    registry_dst.parent.mkdir(parents=True, exist_ok=True)

    if settings_dst.exists() and force:
        bak = settings_dst.with_suffix(settings_dst.suffix + ".bak." + _now_iso_compact())
        shutil.copy2(settings_dst, bak)
        print(f"backed up existing settings.local.json -> {bak}")

    settings_text = settings_src.read_text(encoding="utf-8")
    new_text = _rewrite_settings_text(settings_text, rtk_root, run_id)
    settings_dst.write_text(new_text, encoding="utf-8")
    print(f"wrote {settings_dst}")

    shutil.copy2(registry_src, registry_dst)
    print(f"wrote {registry_dst}")

    if run_id is None:
        print(
            "note: hook commands use ${TEAMKIT_RUN_ID:-default} so an unset env var "
            "falls through to the literal run id 'default'. Set TEAMKIT_RUN_ID before "
            "invoking claude to override, or re-run with --run-id <id> to bake a value in."
        )
    else:
        print(f"note: run id {run_id!r} substituted into all hook commands.")

    print("OK     hooks enabled — open Claude Code in this repo to fire SubagentStop / Stop hooks.")
    return 0


def self_test(rtk_root: Path) -> int:
    """Round-trip the live settings.example.json fixture to assert the three replacements work."""
    rtk_root = _resolve_rtk_root(rtk_root)
    settings_src = (
        rtk_root / "templates" / "default" / "adapters" / "claude-code" / "settings.example.json"
    )
    raw = settings_src.read_text(encoding="utf-8")

    failures = []

    rewritten_with_id = _rewrite_settings_text(raw, rtk_root, "self_test_run")
    must_have_with_id = [
        f"python3 {rtk_root}/src/hook_enforcer.py",
        f"python3 {rtk_root}/src/teamkit.py",
        "self_test_run",
        "&&",
    ]
    for s in must_have_with_id:
        if s not in rewritten_with_id:
            failures.append(f"with --run-id: missing {s!r} in rewritten text")
    if "${TEAMKIT_RUN_ID}" in rewritten_with_id:
        failures.append("with --run-id: ${TEAMKIT_RUN_ID} should have been substituted")
    if "python3 src/hook_enforcer.py" in rewritten_with_id:
        failures.append("with --run-id: relative hook_enforcer.py path leaked through")
    if "python3 src/teamkit.py" in rewritten_with_id:
        failures.append("with --run-id: relative teamkit.py path leaked through")

    rewritten_no_id = _rewrite_settings_text(raw, rtk_root, None)
    fallback_count = rewritten_no_id.count("${TEAMKIT_RUN_ID:-default}")
    if fallback_count == 0:
        failures.append(
            "without --run-id: ${TEAMKIT_RUN_ID:-default} fallback expansion missing"
        )
    # Bare ${TEAMKIT_RUN_ID} (no fallback) must not survive the rewrite — it would
    # crash the hook with an empty --run-id arg if the env var is unset. Count
    # excluding the wrapped form: every literal "${TEAMKIT_RUN_ID}" occurrence in
    # the rewritten text must be inside a "${TEAMKIT_RUN_ID:-default}" wrapper.
    bare_total = rewritten_no_id.count("${TEAMKIT_RUN_ID}")
    if bare_total != 0:
        # ${TEAMKIT_RUN_ID:-default} does not contain ${TEAMKIT_RUN_ID} as a substring
        # (the closing brace differs), so any bare match is a real leak.
        failures.append(
            f"without --run-id: {bare_total} bare ${{TEAMKIT_RUN_ID}} reference(s) "
            "leaked through unwrapped — every reference must be the :-default form"
        )
    if f"python3 {rtk_root}/src/hook_enforcer.py" not in rewritten_no_id:
        failures.append("without --run-id: hook_enforcer.py path was not rewritten")

    chain_count_raw = raw.count(" && ")
    chain_count_rewritten = rewritten_with_id.count(" && ")
    if chain_count_raw != chain_count_rewritten:
        failures.append(
            f"&& chain count changed: raw={chain_count_raw} rewritten={chain_count_rewritten}"
        )
    if chain_count_raw < 3:
        failures.append(
            f"settings.example.json has only {chain_count_raw} && chains — expected >= 3 "
            "(implementer + reviewer + Stop hook). Did the fix from commit 504450c regress?"
        )

    if failures:
        print("FAIL   self-test:", file=sys.stderr)
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        return 1
    print(f"PASS   self-test: {chain_count_raw} && chains preserved, both substitution modes work.")
    return 0


def main(argv: "list[str] | None" = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__.split("\n")[1],
    )
    p.add_argument(
        "--target-dir", "-t", default=".",
        help="Target repo directory (default: current directory).",
    )
    p.add_argument(
        "--rtk-root", required=False,
        help=(
            "Absolute path to the RTK source repo. Required unless --self-test "
            "and the script can find RTK two levels up from itself."
        ),
    )
    p.add_argument(
        "--run-id",
        help=(
            "If given, bake this run id into every hook command. If omitted, "
            "rewrite ${TEAMKIT_RUN_ID} to ${TEAMKIT_RUN_ID:-default} so an unset "
            "env var at hook-fire time falls through to the literal run id 'default'."
        ),
    )
    p.add_argument(
        "--force", action="store_true",
        help="Overwrite an existing .claude/settings.local.json (creates a .bak.<ts> backup first).",
    )
    p.add_argument(
        "--self-test", action="store_true",
        help="Run the rewriter against the bundled settings.example.json fixture; do not modify any target.",
    )
    args = p.parse_args(argv)

    if args.rtk_root is None:
        # Walk up from this script's location looking for src/teamkit.py.
        # Layout: <rtk-root>/plugins/teamkit-plugin/scripts/enable_hooks.py
        here = Path(__file__).resolve()
        for cand in here.parents:
            if (cand / "src" / "teamkit.py").exists():
                args.rtk_root = str(cand)
                break
        else:
            print("ERROR  --rtk-root is required (could not auto-detect from script location)", file=sys.stderr)
            return 2

    rtk_root = Path(args.rtk_root)

    if args.self_test:
        return self_test(rtk_root)

    return enable_hooks(
        target_dir=Path(args.target_dir),
        rtk_root=rtk_root,
        run_id=args.run_id,
        force=args.force,
    )


if __name__ == "__main__":
    sys.exit(main())
