#!/usr/bin/env python3
"""
RTK Real Claude Code E2E — Auto Analyzer

Read-only post-run analyzer. Reads everything left on disk by an
auto-mode `demos/claude_code_e2e_runner.sh --mode auto` run (or a
manual run, in which case the claude-session log is simply skipped),
and produces:

  <target>/.e2e/report.md     — human-readable verdict + diagnostics
  <target>/.e2e/report.json   — structured machine-readable result

Inputs (all optional except the run id and target dir):
  <target>/.e2e/claude-stream.jsonl   stream-json from `claude --print
                                      --output-format stream-json
                                      --include-hook-events`
  <target>/.e2e/claude-rc             claude exit code (single int)
  <target>/.e2e/claude-cmd            rendered launcher (for the report)
  <target>/.agent-runs/<runId>/       the explainable run bundle
  <target>/.claude/teamkit/runtime/<runId>/   hook runtime state (-hooks)

The analyzer never spawns claude, never makes network calls, never
modifies any RTK source — it only reads, computes, and writes its
report.

Usage:
  python3 demos/analyze_claude_code_e2e.py \\
      --target-dir /tmp/rtk-claude-e2e-... \\
      --run-id real_claude_e2e_001 \\
      [--hooks]

Exit codes:
  0  All checks passed.
  1  At least one check failed; reasons in the report.
  2  Usage / runtime error.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


REQUIRED_CARDS = (
    "intent", "plan", "change", "decision", "risk", "test", "handoff",
)
REQUIRED_EVIDENCE = (
    "evidence/diff.patch",
    "evidence/test-output.txt",
    "evidence/git-status.txt",
)
EXPECTED_HOOK_EVENTS = (
    "coordinator.intent.opened",
    "coordinator.plan.ready",
    "implementer.change.applied",
    "tester.test.verified",
    "reviewer.risk.reviewed",
    "reviewer.decision.ready",
    "coordinator.handoff.ready",
)
RUN_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str = ""

    def to_json(self) -> dict:
        return {"name": self.name, "ok": self.ok, "detail": self.detail}


@dataclass
class AnalysisReport:
    target: str
    run_id: str
    hooks_mode: bool
    rtk_repo: str
    timestamp: str
    claude_rc: "int | None" = None
    claude_cmd: str = ""
    stream_present: bool = False
    stream_summary: dict = field(default_factory=dict)
    bundle_summary: dict = field(default_factory=dict)
    runtime_summary: dict = field(default_factory=dict)
    validators: dict = field(default_factory=dict)
    checks: list = field(default_factory=list)

    @property
    def overall_ok(self) -> bool:
        return all(c.ok for c in self.checks)

    def fail_count(self) -> int:
        return sum(1 for c in self.checks if not c.ok)

    def to_json(self) -> dict:
        return {
            "target": self.target,
            "runId": self.run_id,
            "hooksMode": self.hooks_mode,
            "rtkRepo": self.rtk_repo,
            "timestamp": self.timestamp,
            "claudeRc": self.claude_rc,
            "claudeCmd": self.claude_cmd,
            "stream": {"present": self.stream_present, **self.stream_summary},
            "bundle": self.bundle_summary,
            "runtime": self.runtime_summary,
            "validators": self.validators,
            "checks": [c.to_json() for c in self.checks],
            "overallOk": self.overall_ok,
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_json_file(p: Path) -> "Any | None":
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _read_text_safe(p: Path, max_bytes: int = 200_000) -> str:
    if not p.exists():
        return ""
    try:
        data = p.read_bytes()[:max_bytes]
        return data.decode("utf-8", errors="replace")
    except OSError:
        return ""


def _now_iso() -> str:
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


# ---------------------------------------------------------------------------
# Stream parsing
# ---------------------------------------------------------------------------

def _parse_stream(stream_path: Path) -> dict:
    """Summarise the claude --output-format stream-json log.

    Returns a dict with counts and a small head/tail. Tolerant of
    malformed lines.
    """
    summary: dict = {
        "lineCount": 0,
        "validJsonLines": 0,
        "eventTypeCounts": {},
        "hookEventCounts": {},
        "subagentStopCount": 0,
        "stopCount": 0,
        "preToolUseCount": 0,
        "postToolUseCount": 0,
        "errorCount": 0,
        "head": [],
        "tail": [],
        "approxBytes": 0,
    }
    if not stream_path.exists():
        return summary

    try:
        data = stream_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return summary
    summary["approxBytes"] = len(data)

    lines = data.splitlines()
    summary["lineCount"] = len(lines)
    parsed: list[dict] = []
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        try:
            obj = json.loads(ln)
        except json.JSONDecodeError:
            continue
        summary["validJsonLines"] += 1
        if not isinstance(obj, dict):
            continue
        parsed.append(obj)

        t = obj.get("type") or obj.get("event") or obj.get("kind") or "?"
        if isinstance(t, str):
            summary["eventTypeCounts"][t] = (
                summary["eventTypeCounts"].get(t, 0) + 1
            )

        # Hook lifecycle events surface either as event.name or hook.event_name
        for k in ("hookEvent", "hook_event", "hook_name", "hook"):
            v = obj.get(k)
            if isinstance(v, str) and v:
                summary["hookEventCounts"][v] = (
                    summary["hookEventCounts"].get(v, 0) + 1
                )

        # Some Claude versions surface lifecycle as type=hook with a
        # nested hook_event_name; capture both shapes.
        if isinstance(t, str):
            if t.lower() == "subagentstop":
                summary["subagentStopCount"] += 1
            elif t.lower() == "stop":
                summary["stopCount"] += 1
            elif t.lower() == "pretooluse":
                summary["preToolUseCount"] += 1
            elif t.lower() == "posttooluse":
                summary["postToolUseCount"] += 1
            elif "error" in t.lower():
                summary["errorCount"] += 1

    if parsed:
        summary["head"] = parsed[:3]
        summary["tail"] = parsed[-3:]
    return summary


# ---------------------------------------------------------------------------
# Bundle / runtime inspection
# ---------------------------------------------------------------------------

def _summarise_bundle(bundle_dir: Path, expected_run_id: str) -> dict:
    summary: dict = {
        "exists": bundle_dir.is_dir(),
        "cardsPresent": [],
        "cardsMissing": [],
        "cardsRunIdMatch": True,
        "evidencePresent": [],
        "evidenceMissing": [],
        "gateResultsRunIdMatch": True,
        "gateEntries": [],
        "hookEnforcementGate": None,
        "eventsJsonl": False,
    }
    if not summary["exists"]:
        summary["cardsMissing"] = list(REQUIRED_CARDS)
        summary["evidenceMissing"] = list(REQUIRED_EVIDENCE)
        return summary

    for c in REQUIRED_CARDS:
        cp = bundle_dir / "cards" / f"{c}.json"
        if cp.exists():
            summary["cardsPresent"].append(c)
            data = _load_json_file(cp)
            if isinstance(data, dict) and data.get("runId") != expected_run_id:
                summary["cardsRunIdMatch"] = False
        else:
            summary["cardsMissing"].append(c)

    for f in REQUIRED_EVIDENCE:
        if (bundle_dir / f).exists():
            summary["evidencePresent"].append(f)
        else:
            summary["evidenceMissing"].append(f)

    summary["eventsJsonl"] = (bundle_dir / "events.jsonl").exists()

    gr = _load_json_file(bundle_dir / "gates" / "gate-results.json")
    if isinstance(gr, dict):
        if gr.get("runId") != expected_run_id:
            summary["gateResultsRunIdMatch"] = False
        results = gr.get("results")
        if isinstance(results, list):
            for r in results:
                if isinstance(r, dict):
                    summary["gateEntries"].append({
                        "id": r.get("id", "?"),
                        "status": r.get("status", "?"),
                        "summary": (r.get("summary") or "")[:200],
                    })

    he = _load_json_file(bundle_dir / "gates" / "hook-enforcement.json")
    if isinstance(he, dict):
        summary["hookEnforcementGate"] = {
            "status": he.get("status"),
            "reason": he.get("reason"),
        }
    return summary


def _summarise_runtime(runtime_dir: Path) -> dict:
    summary: dict = {
        "stateExists": False,
        "stateEvents": [],
        "attestationCount": 0,
        "attestationFiles": [],
    }
    state = runtime_dir / "hook-state.json"
    if state.exists():
        summary["stateExists"] = True
        data = _load_json_file(state)
        if isinstance(data, dict):
            for e in data.get("events") or []:
                if isinstance(e, dict):
                    summary["stateEvents"].append({
                        "event": e.get("event"),
                        "role": e.get("role"),
                        "stage": e.get("stage"),
                        "time": e.get("time"),
                    })

    att_dir = runtime_dir / "attestations"
    if att_dir.is_dir():
        files = sorted(p.name for p in att_dir.iterdir() if p.is_file())
        summary["attestationCount"] = len(files)
        summary["attestationFiles"] = files
    return summary


# ---------------------------------------------------------------------------
# Validator orchestration
# ---------------------------------------------------------------------------

def _run_validators(
    rtk_repo: Path, bundle_dir: Path, e2e_dir: Path
) -> dict:
    teamkit = rtk_repo / "plugins" / "teamkit-plugin" / "src" / "teamkit.py"
    out: dict = {}

    def _capture(label: str, args: list, log_path: Path) -> dict:
        proc = subprocess.run(
            [sys.executable, str(teamkit), *args],
            capture_output=True, text=True,
        )
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(
            f"$ {sys.executable} {teamkit} {' '.join(args)}\n\n"
            + (proc.stdout or "") + "\n--- stderr ---\n"
            + (proc.stderr or ""),
            encoding="utf-8",
        )
        return {
            "rc": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }

    out["validate"] = _capture(
        "validate-run",
        ["validate-run", str(bundle_dir)],
        e2e_dir / "validate-run.log",
    )
    out["score"] = _capture(
        "score-run",
        ["score-run", str(bundle_dir)],
        e2e_dir / "score-run.log",
    )
    out["adapter"] = _capture(
        "adapter-check",
        ["adapter-check", str(bundle_dir)],
        e2e_dir / "adapter-check.log",
    )

    # Extract suggested status
    suggested = "unknown"
    for line in (out["score"]["stdout"] or "").splitlines():
        s = line.strip()
        if s.startswith("Suggested status:"):
            suggested = s.split(":", 1)[1].strip()
            break
    out["score"]["suggestedStatus"] = suggested

    # Extract adapter-check level + explainability
    level_line = ""
    expl_line = ""
    for line in (out["adapter"]["stdout"] or "").splitlines():
        s = line.strip()
        if s.startswith("Compatibility:"):
            level_line = s
        elif s.startswith("Explainability status:"):
            expl_line = s
    out["adapter"]["compatibility"] = level_line
    out["adapter"]["explainability"] = expl_line

    return out


# ---------------------------------------------------------------------------
# Verdict
# ---------------------------------------------------------------------------

def _build_checks(report: AnalysisReport, hooks: bool) -> None:
    """Populate report.checks based on collected data."""
    add = report.checks.append

    # 1. Claude session
    if report.stream_present:
        rc = report.claude_rc
        ok = rc == 0
        add(CheckResult(
            "claude session",
            ok,
            f"rc={rc}; {report.stream_summary.get('validJsonLines', 0)} "
            f"valid stream events; ~"
            f"{report.stream_summary.get('approxBytes', 0)} bytes",
        ))
    else:
        # Manual run; not a failure on its own.
        add(CheckResult(
            "claude session log",
            True,
            "no .e2e/claude-stream.jsonl (manual run, skipped)",
        ))

    # 2. Bundle structure
    bs = report.bundle_summary
    if not bs.get("exists"):
        add(CheckResult(
            "bundle exists",
            False,
            "no .agent-runs/<runId>/ directory — model did not produce a bundle, "
            "OR Claude wrote it under a different run id",
        ))
        return
    add(CheckResult("bundle exists", True))

    add(CheckResult(
        "all 7 cards present",
        not bs["cardsMissing"],
        ("missing: " + ", ".join(bs["cardsMissing"]))
        if bs["cardsMissing"] else f"present: {len(bs['cardsPresent'])}/7",
    ))
    add(CheckResult(
        "card runIds match run.json",
        bool(bs["cardsRunIdMatch"]),
        "all match" if bs["cardsRunIdMatch"]
        else "at least one card has a different runId — bundle is internally inconsistent",
    ))
    add(CheckResult(
        "required evidence files present",
        not bs["evidenceMissing"],
        ("missing: " + ", ".join(bs["evidenceMissing"]))
        if bs["evidenceMissing"] else "diff/test-output/git-status all present",
    ))
    add(CheckResult(
        "gate-results.json runId matches",
        bool(bs["gateResultsRunIdMatch"]),
        "ok" if bs["gateResultsRunIdMatch"] else "mismatch",
    ))

    # 3. Validators
    v = report.validators or {}
    if "validate" in v:
        rc = v["validate"]["rc"]
        add(CheckResult("teamkit validate-run", rc == 0, f"rc={rc}"))
    if "score" in v:
        sug = v["score"].get("suggestedStatus", "unknown")
        ok = sug in ("merge_ready", "review_ready")
        add(CheckResult(
            "teamkit score-run",
            ok,
            f"suggested status: {sug}",
        ))
    if "adapter" in v:
        compat = v["adapter"].get("compatibility", "")
        expl = v["adapter"].get("explainability", "")
        # Pass if Compatibility line present and explainability is "not blocked by gates"
        ok_compat = bool(compat)
        ok_expl = "not blocked by gates" in expl
        add(CheckResult(
            "teamkit adapter-check",
            ok_compat and ok_expl,
            f"{compat or '(no compatibility line)'} | {expl or '(no expl line)'}",
        ))

    # 4. Hooks
    if not hooks:
        return
    rs = report.runtime_summary or {}
    add(CheckResult(
        "hook-state.json present",
        bool(rs.get("stateExists")),
        "ok" if rs.get("stateExists") else
        "MISSING — Claude Code hooks did not fire. "
        "Check that .claude/settings.local.json was loaded and that "
        "SubagentStop/PostToolUse/Stop matcher names match your "
        "Claude Code version. This is a hook configuration failure, "
        "NOT a TeamKit validator failure.",
    ))

    state_events = [e.get("event") for e in (rs.get("stateEvents") or [])]
    expected = list(EXPECTED_HOOK_EVENTS)
    add(CheckResult(
        "all 7 hook events recorded in hook-state",
        state_events == expected,
        "in correct order" if state_events == expected
        else f"got: {state_events}",
    ))

    add(CheckResult(
        "attestations directory has 7 entries",
        rs.get("attestationCount") == 7,
        f"{rs.get('attestationCount', 0)} files",
    ))

    he = bs.get("hookEnforcementGate")
    if isinstance(he, dict):
        add(CheckResult(
            "hook-enforcement.json status",
            he.get("status") == "pass",
            f"status={he.get('status')!r} reason={he.get('reason')!r}",
        ))
    else:
        add(CheckResult(
            "hook-enforcement.json status",
            False,
            "missing — hook_enforcer.py never ran successfully",
        ))

    # gate-results.json contains teamkit-hook-enforcement
    has_hook_gate_entry = any(
        g.get("id") == "teamkit-hook-enforcement"
        for g in bs.get("gateEntries") or []
    )
    add(CheckResult(
        "gate-results.json contains teamkit-hook-enforcement",
        has_hook_gate_entry,
        "ok" if has_hook_gate_entry
        else "missing — hook_enforcer.py did not upsert into gate-results.json",
    ))

    # Stream-side hook visibility (only if stream present; soft check)
    if report.stream_present:
        ss = report.stream_summary or {}
        any_hook_visible = (
            ss.get("subagentStopCount", 0)
            + ss.get("postToolUseCount", 0)
            + ss.get("stopCount", 0)
            + sum((ss.get("hookEventCounts") or {}).values())
        ) > 0
        add(CheckResult(
            "stream-json contains hook lifecycle events",
            any_hook_visible,
            f"counts: subagentStop={ss.get('subagentStopCount', 0)}, "
            f"postToolUse={ss.get('postToolUseCount', 0)}, "
            f"stop={ss.get('stopCount', 0)}, "
            f"named hookEvents={len(ss.get('hookEventCounts') or {})}",
        ))


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------

def _render_markdown(report: AnalysisReport) -> str:
    lines: list[str] = []
    lines.append(f"# RTK Real Claude E2E — Analysis Report")
    lines.append("")
    lines.append(f"- target dir : `{report.target}`")
    lines.append(f"- run id     : `{report.run_id}`")
    lines.append(f"- hooks      : {'yes' if report.hooks_mode else 'no'}")
    lines.append(f"- rtk repo   : `{report.rtk_repo}`")
    lines.append(f"- generated  : {report.timestamp}")
    lines.append("")

    lines.append("## Verdict")
    lines.append("")
    if report.overall_ok:
        lines.append(f"**RESULT: PASS** ({len(report.checks)} checks, 0 failures)")
    else:
        lines.append(f"**RESULT: FAIL** ({report.fail_count()} failure(s) of {len(report.checks)} checks)")
    lines.append("")
    lines.append("| Check | Status | Detail |")
    lines.append("|---|---|---|")
    for c in report.checks:
        status = "PASS" if c.ok else "FAIL"
        det = (c.detail or "").replace("\n", " ").replace("|", r"\|")[:240]
        lines.append(f"| {c.name} | {status} | {det} |")
    lines.append("")

    lines.append("## Claude session")
    lines.append("")
    if not report.stream_present:
        lines.append("_No `.e2e/claude-stream.jsonl` — this report covers a manual run; "
                     "skipping session-output analysis._")
    else:
        ss = report.stream_summary or {}
        lines.append(f"- claude exit code : `{report.claude_rc}`")
        lines.append(f"- log size         : ~{ss.get('approxBytes', 0)} bytes")
        lines.append(f"- valid JSON lines : {ss.get('validJsonLines', 0)} / {ss.get('lineCount', 0)}")
        lines.append("- event-type counts:")
        for k, v in sorted((ss.get("eventTypeCounts") or {}).items(),
                           key=lambda kv: -kv[1])[:10]:
            lines.append(f"    - `{k}`: {v}")
        if ss.get("hookEventCounts"):
            lines.append("- named hook events:")
            for k, v in sorted((ss.get("hookEventCounts") or {}).items()):
                lines.append(f"    - `{k}`: {v}")
        lines.append(f"- pre/post tool counts : "
                     f"{ss.get('preToolUseCount', 0)} pre / "
                     f"{ss.get('postToolUseCount', 0)} post")
        lines.append(f"- subagent-stop count  : {ss.get('subagentStopCount', 0)}")
        lines.append(f"- stop count           : {ss.get('stopCount', 0)}")
        lines.append("")
        if report.claude_cmd:
            lines.append("Rendered command:")
            lines.append("")
            lines.append("```")
            lines.append(report.claude_cmd.strip())
            lines.append("```")
    lines.append("")

    lines.append("## Bundle structure")
    lines.append("")
    bs = report.bundle_summary
    if not bs.get("exists"):
        lines.append("_Bundle directory missing._")
    else:
        lines.append(f"- cards present: {bs.get('cardsPresent')}")
        lines.append(f"- cards missing: {bs.get('cardsMissing')}")
        lines.append(f"- evidence present: {bs.get('evidencePresent')}")
        lines.append(f"- evidence missing: {bs.get('evidenceMissing')}")
        lines.append(f"- events.jsonl present: {bs.get('eventsJsonl')}")
        lines.append(f"- gate-results.json runId match: {bs.get('gateResultsRunIdMatch')}")
        if bs.get("gateEntries"):
            lines.append("- gate entries:")
            for g in bs["gateEntries"]:
                lines.append(f"    - `{g['id']}` status=`{g['status']}` — {g['summary']}")
        if bs.get("hookEnforcementGate"):
            he = bs["hookEnforcementGate"]
            lines.append(f"- hook-enforcement.json: status=`{he.get('status')}` "
                         f"reason=`{he.get('reason')}`")
    lines.append("")

    if report.hooks_mode:
        lines.append("## Hook runtime")
        lines.append("")
        rs = report.runtime_summary or {}
        if not rs.get("stateExists"):
            lines.append("_No `.claude/teamkit/runtime/<runId>/hook-state.json`. "
                         "Claude Code hooks did not fire. This is a hook "
                         "configuration failure, not a TeamKit validator failure._")
        else:
            lines.append(f"- attestations: {rs.get('attestationCount', 0)}")
            for f in rs.get("attestationFiles") or []:
                lines.append(f"    - `{f}`")
            lines.append("- hook-state events (in order):")
            for ev in rs.get("stateEvents") or []:
                lines.append(f"    - `{ev.get('event')}` "
                             f"role=`{ev.get('role')}` "
                             f"stage=`{ev.get('stage')}` "
                             f"time=`{ev.get('time')}`")
        lines.append("")

    lines.append("## Validators")
    lines.append("")
    v = report.validators or {}
    for name, key in (
        ("validate-run", "validate"),
        ("score-run", "score"),
        ("adapter-check", "adapter"),
    ):
        d = v.get(key) or {}
        rc = d.get("rc", "(not run)")
        lines.append(f"### `{name}` (rc={rc})")
        lines.append("")
        if name == "score-run":
            lines.append(f"_Suggested status:_ `{d.get('suggestedStatus', '?')}`")
        elif name == "adapter-check":
            lines.append(f"_{d.get('compatibility', '')}_  ")
            lines.append(f"_{d.get('explainability', '')}_")
        lines.append("")
        out = (d.get("stdout") or "")[-2000:]
        if out:
            lines.append("```")
            lines.append(out.rstrip())
            lines.append("```")
        lines.append("")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def analyze(
    target: Path,
    run_id: str,
    *,
    hooks: bool,
    rtk_repo: Path,
) -> AnalysisReport:
    e2e_dir = target / ".e2e"
    bundle_dir = target / ".agent-runs" / run_id
    runtime_dir = target / ".claude" / "teamkit" / "runtime" / run_id

    e2e_dir.mkdir(parents=True, exist_ok=True)

    report = AnalysisReport(
        target=str(target),
        run_id=run_id,
        hooks_mode=hooks,
        rtk_repo=str(rtk_repo),
        timestamp=_now_iso(),
    )

    # Claude session
    rc_text = (e2e_dir / "claude-rc").read_text(encoding="utf-8").strip() \
        if (e2e_dir / "claude-rc").exists() else ""
    if rc_text.lstrip("-").isdigit():
        report.claude_rc = int(rc_text)
    report.claude_cmd = _read_text_safe(e2e_dir / "claude-cmd", 4000)

    stream_path = e2e_dir / "claude-stream.jsonl"
    report.stream_present = stream_path.exists()
    report.stream_summary = _parse_stream(stream_path)

    # Bundle + runtime
    report.bundle_summary = _summarise_bundle(bundle_dir, run_id)
    if hooks:
        report.runtime_summary = _summarise_runtime(runtime_dir)

    # Validators (always re-run; cheap and authoritative)
    report.validators = _run_validators(rtk_repo, bundle_dir, e2e_dir)

    # Verdict
    _build_checks(report, hooks)
    return report


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analyze an RTK real-Claude E2E run end-to-end."
    )
    parser.add_argument("--target-dir", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--hooks", action="store_true")
    parser.add_argument("--rtk-repo", default=str(Path(__file__).parent.parent))
    parser.add_argument("--print-report", action="store_true",
                        help="Print the markdown report to stdout in addition "
                             "to writing it to .e2e/report.md")
    args = parser.parse_args(argv)

    target = Path(args.target_dir).resolve()
    rtk_repo = Path(args.rtk_repo).resolve()

    if not RUN_ID_RE.match(args.run_id):
        print(f"ERROR  invalid run id: {args.run_id!r}", file=sys.stderr)
        return 2
    if not target.is_dir():
        print(f"ERROR  target dir not found: {target}", file=sys.stderr)
        return 2
    if not (rtk_repo / "plugins" / "teamkit-plugin" / "src" / "teamkit.py").is_file():
        print(f"ERROR  rtk repo path is not the RTK repo: {rtk_repo}",
              file=sys.stderr)
        return 2

    report = analyze(target, args.run_id, hooks=args.hooks, rtk_repo=rtk_repo)

    md_path = target / ".e2e" / "report.md"
    json_path = target / ".e2e" / "report.json"
    md_text = _render_markdown(report)
    md_path.write_text(md_text, encoding="utf-8")
    json_path.write_text(
        json.dumps(report.to_json(), indent=2) + "\n", encoding="utf-8"
    )

    # Concise stdout summary
    if report.overall_ok:
        print(f"E2E ANALYSIS: PASS  ({len(report.checks)} checks)")
    else:
        print(f"E2E ANALYSIS: FAIL  "
              f"({report.fail_count()} failure(s) of {len(report.checks)} checks)")
    for c in report.checks:
        mark = "  OK  " if c.ok else "  FAIL"
        print(f"  {mark}  {c.name}: {c.detail}")
    print(f"\nFull report: {md_path}")
    print(f"Machine-readable: {json_path}")

    if args.print_report:
        print()
        sys.stdout.write(md_text)

    return 0 if report.overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
