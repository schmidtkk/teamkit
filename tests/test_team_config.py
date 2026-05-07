#!/usr/bin/env python3
"""
Tests for src/validate_team_config.py.

Run with:
  python3 tests/test_team_config.py

Stdlib only. Exit 0 = all pass.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).parent.parent
PLUGIN_ROOT = ROOT / "plugins" / "teamkit-plugin"
VALIDATOR = PLUGIN_ROOT / "src" / "validate_team_config.py"
TEAMKIT = PLUGIN_ROOT / "src" / "teamkit.py"
DEFAULT_CONFIG = PLUGIN_ROOT / "templates" / "default" / "team.config.json"
TEMPLATE_AGENTS = PLUGIN_ROOT / "templates" / "default" / "agents"


_spec = importlib.util.spec_from_loader(
    "validate_team_config",
    importlib.machinery.SourceFileLoader("validate_team_config", str(VALIDATOR)),
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
validate_config = _mod.validate_config
validate_file = _mod.validate_file
validate_target_dir = _mod.validate_target_dir


PASSED = 0
FAILED = 0


def section(name: str) -> None:
    print(f"\n{name}:")


def check(name: str, condition: bool, detail: str = "") -> None:
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS  {name}")
    else:
        FAILED += 1
        msg = f"  FAIL  {name}"
        if detail:
            msg += f"\n        {detail}"
        print(msg)


def _load_default() -> dict:
    return json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))


def _has_error(result, needle: str) -> bool:
    return any(needle.lower() in e.lower() for e in result.errors)


# ---------------------------------------------------------------------------
section("Default config validates clean")
# ---------------------------------------------------------------------------

check("templates/default/team.config.json exists", DEFAULT_CONFIG.exists())
result = validate_file(DEFAULT_CONFIG)
check("default config validates", result.ok,
      "; ".join(result.errors) if result.errors else "")


# ---------------------------------------------------------------------------
section("Top-level shape errors")
# ---------------------------------------------------------------------------

# Not an object
check("non-object fails", not validate_config(["not", "an", "object"]).ok)

# Unknown top-level field
cfg = _load_default()
cfg["unexpected"] = True
r = validate_config(cfg)
check("unknown top-level field fails", not r.ok)
check("error names the unknown field",
      _has_error(r, "unknown top-level field"), "; ".join(r.errors))

# Missing required field
for f in ("version", "team", "members", "cards", "evidence", "gates"):
    cfg = _load_default()
    cfg.pop(f)
    r = validate_config(cfg)
    check(f"missing top-level {f!r} fails",
          not r.ok and _has_error(r, f"missing required top-level field: {f!r}"),
          f"errors={r.errors}")


# ---------------------------------------------------------------------------
section("Version checks")
# ---------------------------------------------------------------------------

cfg = _load_default(); cfg["version"] = "v999"
r = validate_config(cfg)
check("unsupported version fails", not r.ok and _has_error(r, "unsupported version"),
      "; ".join(r.errors))


# ---------------------------------------------------------------------------
section("Member shape")
# ---------------------------------------------------------------------------

cfg = _load_default(); cfg["members"] = []
r = validate_config(cfg)
check("empty members fails", not r.ok and _has_error(r, "non-empty array"))

cfg = _load_default()
cfg["members"][0].pop("role")
r = validate_config(cfg)
check("member missing role fails", not r.ok and _has_error(r, "missing required field 'role'"))

cfg = _load_default()
cfg["members"][0]["agent"] = "../etc/passwd"
r = validate_config(cfg)
check("agent name with traversal fails", not r.ok and _has_error(r, "agent must"))

cfg = _load_default()
cfg["members"][0]["enabled"] = "yes"
r = validate_config(cfg)
check("enabled non-bool fails", not r.ok and _has_error(r, "enabled must be a boolean"))

cfg = _load_default()
cfg["members"][0]["cardOwnership"] = ["nope"]
r = validate_config(cfg)
check("unknown card in cardOwnership fails",
      not r.ok and _has_error(r, "unknown card 'nope'"))

cfg = _load_default()
cfg["members"][0]["unexpected"] = 1
r = validate_config(cfg)
check("unknown member field fails", not r.ok and _has_error(r, "unknown field"))

cfg = _load_default()
cfg["members"].append(dict(cfg["members"][0]))   # duplicate role
r = validate_config(cfg)
check("duplicate role fails", not r.ok and _has_error(r, "duplicate role"))


# ---------------------------------------------------------------------------
section("Permission mode + model values")
# ---------------------------------------------------------------------------

cfg = _load_default(); cfg["members"][0]["permissionMode"] = "yolo"
r = validate_config(cfg)
check("bad permissionMode fails",
      not r.ok and _has_error(r, "permissionMode 'yolo'"),
      "; ".join(r.errors))

cfg = _load_default(); cfg["members"][0]["model"] = "gpt-4"
r = validate_config(cfg)
check("non-claude model name fails",
      not r.ok and _has_error(r, "model 'gpt-4'"))

cfg = _load_default(); cfg["members"][0]["model"] = "claude-opus-4-5"
r = validate_config(cfg)
check("claude-* full id passes", r.ok, "; ".join(r.errors))


# ---------------------------------------------------------------------------
section("Card requirements + ownership cross-check")
# ---------------------------------------------------------------------------

cfg = _load_default()
cfg["cards"]["required"] = ["intent", "plan", "change", "decision",
                            "risk", "test", "handoff", "made-up"]
r = validate_config(cfg)
check("unknown card in cards.required fails",
      not r.ok and _has_error(r, "made-up"))

cfg = _load_default()
# Remove plan from coordinator's cardOwnership; plan is still in cards.required
cfg["members"][0]["cardOwnership"] = ["intent", "handoff"]
r = validate_config(cfg)
check(
    "card without owner fails",
    not r.ok and _has_error(r, "no enabled member listed as owner"),
    "; ".join(r.errors),
)

# Disabled member's ownership does not count
cfg = _load_default()
cfg["members"][0]["enabled"] = False
r = validate_config(cfg)
check(
    "disabled coordinator leaves intent/plan/handoff orphaned",
    not r.ok and _has_error(r, "no enabled member listed as owner"),
)


# ---------------------------------------------------------------------------
section("Gate strictness")
# ---------------------------------------------------------------------------

cfg = _load_default(); cfg["gates"]["missingCards"] = "loud"
r = validate_config(cfg)
check("bad gate strictness fails",
      not r.ok and _has_error(r, "loud"),
      "; ".join(r.errors))

cfg = _load_default(); cfg["gates"]["customGate"] = "warn"
r = validate_config(cfg)
check("custom gate id with valid strictness passes",
      r.ok, "; ".join(r.errors))


# ---------------------------------------------------------------------------
section("heartbeat / hooks shape")
# ---------------------------------------------------------------------------

cfg = _load_default(); cfg["heartbeat"]["coordinatorRole"] = "no-such-role"
r = validate_config(cfg)
check("heartbeat.coordinatorRole must match a member role",
      not r.ok and _has_error(r, "coordinatorRole"))

cfg = _load_default(); cfg["hooks"]["registry"] = "/etc/hosts"
r = validate_config(cfg)
check("hooks.registry must be relative",
      not r.ok and _has_error(r, "must be a relative path"))

cfg = _load_default(); cfg["hooks"]["registry"] = "../escape.json"
r = validate_config(cfg)
check("hooks.registry rejects '..'",
      not r.ok and _has_error(r, "must be a relative path"))


# ---------------------------------------------------------------------------
section("Agent template cross-check")
# ---------------------------------------------------------------------------

# repo_root=None: no cross-check, default config still valid
result = validate_config(_load_default())
check("default config without repo_root is valid", result.ok)

# repo_root pointing at templates/default — agents directory is templates/default/agents
# When that exists, default config validates, AND a missing agent reference fails.
fake_repo = Path(tempfile.mkdtemp(prefix="rtk-cfg-"))
try:
    (fake_repo / ".claude" / "agents").mkdir(parents=True)
    # Copy real agent files so the cross-check passes
    for f in TEMPLATE_AGENTS.glob("team-*.md"):
        (fake_repo / ".claude" / "agents" / f.name).write_text(
            f.read_text(encoding="utf-8"), encoding="utf-8"
        )
    result = validate_config(_load_default(), repo_root=fake_repo)
    check("config validates against installed agents",
          result.ok, "; ".join(result.errors))

    # Now break a reference
    cfg = _load_default()
    cfg["members"][0]["agent"] = "team-no-such"
    r = validate_config(cfg, repo_root=fake_repo)
    check(
        "missing agent template reference fails",
        not r.ok and _has_error(r, "missing agent template"),
        "; ".join(r.errors),
    )

    # Disabled member with missing agent does NOT fail
    cfg = _load_default()
    cfg["members"][0]["enabled"] = False
    cfg["members"][0]["agent"] = "team-disabled-but-missing"
    # plan/intent/handoff now have no enabled owner — that error will appear, but
    # the agent-missing error must NOT appear because the member is disabled.
    r = validate_config(cfg, repo_root=fake_repo)
    check(
        "disabled member with missing agent does not raise agent error",
        not _has_error(r, "missing agent template"),
        "; ".join(r.errors),
    )
finally:
    shutil.rmtree(fake_repo, ignore_errors=True)


# ---------------------------------------------------------------------------
section("CLI: src/validate_team_config.py")
# ---------------------------------------------------------------------------

proc = subprocess.run(
    [sys.executable, str(VALIDATOR), "--file", str(DEFAULT_CONFIG)],
    capture_output=True, text=True,
)
check("CLI --file on default config exits 0",
      proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}")

# Bad file
tmp = Path(tempfile.mkdtemp(prefix="rtk-cfg-"))
try:
    bad = tmp / "team.config.json"
    bad.write_text("{ not json", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR), "--file", str(bad)],
        capture_output=True, text=True,
    )
    check("CLI --file on malformed JSON exits 1",
          proc.returncode == 1, f"stdout={proc.stdout}\nstderr={proc.stderr}")

    # Missing file
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR),
         "--file", str(tmp / "nope.json")],
        capture_output=True, text=True,
    )
    check("CLI --file on missing file exits 2",
          proc.returncode == 2, f"stdout={proc.stdout}\nstderr={proc.stderr}")
finally:
    shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------
section("CLI: teamkit config-validate end-to-end")
# ---------------------------------------------------------------------------

target = Path(tempfile.mkdtemp(prefix="rtk-cfg-"))
try:
    proc = subprocess.run(
        [sys.executable, str(TEAMKIT), "init", "default",
         "--target-dir", str(target)],
        capture_output=True, text=True,
    )
    check("teamkit init default exits 0", proc.returncode == 0,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
    cfg = target / ".claude" / "teamkit" / "team.config.json"
    check("init installs team.config.json", cfg.exists())

    proc = subprocess.run(
        [sys.executable, str(TEAMKIT),
         "config-validate", "--target-dir", str(target)],
        capture_output=True, text=True,
    )
    check("teamkit config-validate exits 0",
          proc.returncode == 0,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
    check(
        "config-validate prints OK + path",
        "Team config valid" in proc.stdout, proc.stdout,
    )

    # Now break the config and expect exit 1
    bad = json.loads(cfg.read_text(encoding="utf-8"))
    bad["gates"]["missingCards"] = "loud"
    cfg.write_text(json.dumps(bad), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(TEAMKIT),
         "config-validate", "--target-dir", str(target)],
        capture_output=True, text=True,
    )
    check("config-validate on bad strictness exits 1",
          proc.returncode == 1,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
    check(
        "config-validate names the bad strictness value",
        "loud" in (proc.stdout + proc.stderr),
        f"stdout={proc.stdout}\nstderr={proc.stderr}",
    )

    # Missing target dir
    proc = subprocess.run(
        [sys.executable, str(TEAMKIT),
         "config-validate", "--target-dir", "/no/such/dir/xyz"],
        capture_output=True, text=True,
    )
    check("config-validate on missing target exits 2",
          proc.returncode == 2,
          f"stdout={proc.stdout}\nstderr={proc.stderr}")
finally:
    shutil.rmtree(target, ignore_errors=True)


# ---------------------------------------------------------------------------
print(f"\n{'='*50}")
print(f"Results: {PASSED} passed, {FAILED} failed")
print(f"{'='*50}")
sys.exit(0 if FAILED == 0 else 1)
