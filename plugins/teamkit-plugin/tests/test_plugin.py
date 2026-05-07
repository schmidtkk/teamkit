#!/usr/bin/env python3
"""
teamkit plugin self-tests.

Stdlib-only. Validates:
  1. .claude-plugin/plugin.json shape (required `name`, kebab-case, ...).
  2. Each commands/*.md parses as YAML-ish frontmatter + body, has a
     description, and references the expected RTK Python entry points.
  3. Each skills/*/SKILL.md has a `name` matching its directory and a
     description.
  4. hooks/hooks.json is valid JSON and references ${CLAUDE_PLUGIN_ROOT}.
  5. enable_hooks.py --self-test passes.
  6. The full enable/disable round trip works in a /tmp scratch dir.
  7. No relative-path leakage: every command body that invokes RTK uses
     ${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py (or ../../src/...).

Exit 0 = all passed. Non-zero = at least one failure.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent.parent
RTK_REPO = PLUGIN_DIR.parent.parent
ENABLE_HOOKS = PLUGIN_DIR / "scripts" / "enable_hooks.py"
DISABLE_HOOKS = PLUGIN_DIR / "scripts" / "disable_hooks.py"
CLEANUP_PY = PLUGIN_DIR / "scripts" / "cleanup.py"
TEAMKIT_PY = RTK_REPO / "src" / "teamkit.py"

KEBAB_RE = re.compile(r"^[a-z][a-z0-9-]*$")
FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)

passed = 0
failed = 0
failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    global passed, failed
    if ok:
        print(f"  PASS  {name}")
        passed += 1
    else:
        print(f"  FAIL  {name}: {detail}")
        failed += 1
        failures.append(f"{name}: {detail}")


def section(title: str) -> None:
    print(f"\n{title}:")


def parse_frontmatter(text: str) -> "dict[str, str] | None":
    m = FRONTMATTER_RE.match(text)
    if not m:
        return None
    fm: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    return fm


# --------------------------------------------------------------------------
section("plugin.json")
# --------------------------------------------------------------------------

manifest_path = PLUGIN_DIR / ".claude-plugin" / "plugin.json"
check("manifest exists", manifest_path.exists())
manifest = json.loads(manifest_path.read_text())
check("name is kebab-case", bool(KEBAB_RE.match(manifest["name"])),
      f"got: {manifest.get('name')!r}")
check("name == 'teamkit'", manifest["name"] == "teamkit",
      f"got: {manifest.get('name')!r}")
check("version is set", isinstance(manifest.get("version"), str) and manifest["version"],
      f"got: {manifest.get('version')!r}")
check("description present", isinstance(manifest.get("description"), str)
      and len(manifest["description"]) > 20,
      f"len: {len(manifest.get('description',''))}")
check("author is object with name", isinstance(manifest.get("author"), dict)
      and "name" in manifest["author"])
check("license is set", isinstance(manifest.get("license"), str))
check("keywords is non-empty list", isinstance(manifest.get("keywords"), list)
      and len(manifest["keywords"]) > 0)


# --------------------------------------------------------------------------
section("commands/*.md frontmatter + body")
# --------------------------------------------------------------------------

cmd_dir = PLUGIN_DIR / "commands"
expected_commands = {
    "init", "validate", "spawn-prompt", "diff", "upgrade-preview",
    "uninstall", "validate-run", "score-run", "adapter-check",
    "config-validate", "enable-hooks", "disable-hooks", "e2e-auto",
    "cleanup",
}
found_commands = {f.stem for f in cmd_dir.glob("*.md")}
check("all expected commands present",
      expected_commands == found_commands,
      f"missing: {expected_commands - found_commands}; extra: {found_commands - expected_commands}")

for cmd_path in sorted(cmd_dir.glob("*.md")):
    text = cmd_path.read_text()
    fm = parse_frontmatter(text)
    check(f"{cmd_path.name}: has frontmatter", fm is not None)
    if fm is None:
        continue
    check(f"{cmd_path.name}: has description", bool(fm.get("description")))
    body = text[FRONTMATTER_RE.match(text).end():]
    check(f"{cmd_path.name}: body non-empty", len(body.strip()) > 0)


# --------------------------------------------------------------------------
section("commands reference correct RTK entry point")
# --------------------------------------------------------------------------

# Commands that wrap teamkit.py directly use ../../src/teamkit.py.
# enable-hooks.md uses scripts/enable_hooks.py.
# disable-hooks.md uses scripts/disable_hooks.py.
direct_rtk = {
    "init": "../../src/teamkit.py",
    "validate": "../../src/teamkit.py",
    "spawn-prompt": "../../src/teamkit.py",
    "diff": "../../src/teamkit.py",
    "upgrade-preview": "../../src/teamkit.py",
    "uninstall": "../../src/teamkit.py",
    "validate-run": "../../src/teamkit.py",
    "score-run": "../../src/teamkit.py",
    "adapter-check": "../../src/teamkit.py",
    "config-validate": "../../src/teamkit.py",
}
plugin_helpers = {
    "enable-hooks": "scripts/enable_hooks.py",
    "disable-hooks": "scripts/disable_hooks.py",
    "cleanup": "scripts/cleanup.py",
}

for name, ref in direct_rtk.items():
    body = (cmd_dir / f"{name}.md").read_text()
    check(f"{name}.md references {ref}", ref in body)

for name, ref in plugin_helpers.items():
    body = (cmd_dir / f"{name}.md").read_text()
    check(f"{name}.md references {ref}", ref in body)

# e2e-auto chains init -> enable_hooks -> spawn-prompt
e2e_body = (cmd_dir / "e2e-auto.md").read_text()
check("e2e-auto.md chains init", "init default" in e2e_body)
check("e2e-auto.md chains enable_hooks", "enable_hooks.py" in e2e_body)
check("e2e-auto.md chains spawn-prompt", "spawn-prompt" in e2e_body)
check("e2e-auto.md uses && between steps", e2e_body.count("&&") >= 2,
      f"only {e2e_body.count('&&')} && instances")


# --------------------------------------------------------------------------
section("skills/*/SKILL.md")
# --------------------------------------------------------------------------

skills_dir = PLUGIN_DIR / "skills"
expected_skills = {"using-teamkit", "rtk-card-protocol"}
found_skills = {p.name for p in skills_dir.iterdir() if p.is_dir()}
check("all expected skills present", expected_skills == found_skills,
      f"missing: {expected_skills - found_skills}; extra: {found_skills - expected_skills}")

for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
    skill_md = skill_dir / "SKILL.md"
    check(f"{skill_dir.name}/SKILL.md exists", skill_md.exists())
    if not skill_md.exists():
        continue
    text = skill_md.read_text()
    fm = parse_frontmatter(text)
    check(f"{skill_dir.name}: has frontmatter", fm is not None)
    if fm is None:
        continue
    check(f"{skill_dir.name}: name matches dir",
          fm.get("name") == skill_dir.name,
          f"frontmatter name: {fm.get('name')!r}")
    check(f"{skill_dir.name}: has description", bool(fm.get("description")))


# --------------------------------------------------------------------------
section("hooks/hooks.json")
# --------------------------------------------------------------------------

hooks_path = PLUGIN_DIR / "hooks" / "hooks.json"
check("hooks.json exists", hooks_path.exists())
hooks = json.loads(hooks_path.read_text())
check("hooks.SessionStart present",
      "hooks" in hooks and "SessionStart" in hooks["hooks"])
session_start_cmd = hooks["hooks"]["SessionStart"][0]["hooks"][0]["command"]
check("SessionStart references CLAUDE_PLUGIN_ROOT",
      "${CLAUDE_PLUGIN_ROOT}" in session_start_cmd, session_start_cmd)
check("SessionStart references ready_banner.sh",
      "ready_banner.sh" in session_start_cmd, session_start_cmd)


# --------------------------------------------------------------------------
section("scripts/enable_hooks.py --self-test")
# --------------------------------------------------------------------------

cp = subprocess.run(
    [sys.executable, str(ENABLE_HOOKS), "--self-test"],
    capture_output=True, text=True,
)
check("enable_hooks.py --self-test exit 0", cp.returncode == 0,
      f"stdout={cp.stdout}\nstderr={cp.stderr}")
check("enable_hooks.py --self-test prints PASS",
      "PASS" in cp.stdout, cp.stdout)


# --------------------------------------------------------------------------
section("enable + disable round trip in /tmp scratch dir")
# --------------------------------------------------------------------------

scratch = Path(tempfile.mkdtemp(prefix="rtk-plugin-test-"))
try:
    # 1. enable with --run-id
    cp = subprocess.run(
        [sys.executable, str(ENABLE_HOOKS),
         "--target-dir", str(scratch), "--run-id", "plugin_test_001"],
        capture_output=True, text=True,
    )
    check("enable_hooks.py exit 0", cp.returncode == 0,
          f"stdout={cp.stdout}\nstderr={cp.stderr}")

    settings = scratch / ".claude" / "settings.local.json"
    registry = scratch / ".claude" / "teamkit" / "hooks.json"
    check("settings.local.json written", settings.exists())
    check("hooks.json written", registry.exists())

    text = settings.read_text()
    check("absolute hook_enforcer.py path",
          f"{RTK_REPO}/src/hook_enforcer.py" in text,
          f"RTK_REPO={RTK_REPO}")
    check("absolute teamkit.py path",
          f"{RTK_REPO}/src/teamkit.py" in text)
    check("run id substituted",
          "plugin_test_001" in text and "${TEAMKIT_RUN_ID}" not in text)
    check("&& chains preserved (>= 3)",
          text.count(" && ") >= 3,
          f"got {text.count(' && ')}")

    # 2. enable refuses overwrite without --force
    cp = subprocess.run(
        [sys.executable, str(ENABLE_HOOKS),
         "--target-dir", str(scratch), "--run-id", "plugin_test_002"],
        capture_output=True, text=True,
    )
    check("re-enable without --force exits 1", cp.returncode == 1)

    # 3. enable --force backs up + overwrites
    cp = subprocess.run(
        [sys.executable, str(ENABLE_HOOKS),
         "--target-dir", str(scratch), "--run-id", "plugin_test_002", "--force"],
        capture_output=True, text=True,
    )
    check("re-enable with --force exit 0", cp.returncode == 0,
          f"stdout={cp.stdout}\nstderr={cp.stderr}")
    backups = list((scratch / ".claude").glob("settings.local.json.bak.*"))
    check("backup file created", len(backups) == 1, f"got {backups}")
    new_text = settings.read_text()
    check("new run id in place after --force",
          "plugin_test_002" in new_text and "plugin_test_001" not in new_text)

    # 4. disable cleanly
    cp = subprocess.run(
        [sys.executable, str(DISABLE_HOOKS), "--target-dir", str(scratch)],
        capture_output=True, text=True,
    )
    check("disable_hooks.py exit 0", cp.returncode == 0,
          f"stdout={cp.stdout}\nstderr={cp.stderr}")
    check("settings.local.json removed", not settings.exists())
    check("hooks.json removed", not registry.exists())

    # 5. disable refuses on tampered hooks.json
    subprocess.run([sys.executable, str(ENABLE_HOOKS),
                    "--target-dir", str(scratch), "--run-id", "tamper_001"],
                   capture_output=True, check=True)
    registry.write_text("{}")  # tamper
    cp = subprocess.run(
        [sys.executable, str(DISABLE_HOOKS), "--target-dir", str(scratch)],
        capture_output=True, text=True,
    )
    check("disable refuses on tampered registry without --force",
          cp.returncode == 1)
    cp = subprocess.run(
        [sys.executable, str(DISABLE_HOOKS),
         "--target-dir", str(scratch), "--force"],
        capture_output=True, text=True,
    )
    check("disable --force succeeds on tampered registry",
          cp.returncode == 0, f"stdout={cp.stdout}\nstderr={cp.stderr}")

finally:
    shutil.rmtree(scratch, ignore_errors=True)


# --------------------------------------------------------------------------
section("scripts/cleanup.py — dry-run + apply round trip")
# --------------------------------------------------------------------------

scratch = Path(tempfile.mkdtemp(prefix="rtk-cleanup-test-"))
try:
    # Fresh repo with no TeamKit state at all => "Nothing to clean up."
    cp = subprocess.run(
        [sys.executable, str(CLEANUP_PY), "--target-dir", str(scratch)],
        capture_output=True, text=True,
    )
    check("cleanup on empty dir exits 0", cp.returncode == 0,
          f"stdout={cp.stdout}\nstderr={cp.stderr}")
    check("cleanup on empty dir says nothing to do",
          "Nothing to clean up" in cp.stdout, cp.stdout)

    # Install templates, enable hooks, fake a run bundle.
    cp = subprocess.run(
        [sys.executable, str(TEAMKIT_PY), "init", "default",
         "--target-dir", str(scratch)],
        capture_output=True, text=True,
    )
    check("teamkit init default exit 0", cp.returncode == 0,
          f"stdout={cp.stdout}\nstderr={cp.stderr}")
    cp = subprocess.run(
        [sys.executable, str(ENABLE_HOOKS),
         "--target-dir", str(scratch),
         "--rtk-root", str(RTK_REPO),
         "--run-id", "cleanup_test_001"],
        capture_output=True, text=True,
    )
    check("enable_hooks.py exit 0", cp.returncode == 0,
          f"stdout={cp.stdout}\nstderr={cp.stderr}")

    bundle = scratch / ".agent-runs" / "cleanup_test_001"
    (bundle / "cards").mkdir(parents=True)
    (bundle / "gates").mkdir()
    (bundle / "run.json").write_text(json.dumps({"teamId": "default"}))

    # Dry-run preview lists every category and exits 0.
    cp = subprocess.run(
        [sys.executable, str(CLEANUP_PY),
         "--target-dir", str(scratch), "--remove-runs"],
        capture_output=True, text=True,
    )
    check("dry-run exits 0", cp.returncode == 0,
          f"stdout={cp.stdout}\nstderr={cp.stderr}")
    check("dry-run preview names hook artifacts",
          "settings.local.json" in cp.stdout)
    check("dry-run preview names every team-* template",
          all(f"team-{r}.md" in cp.stdout
              for r in ("coordinator", "implementer", "reviewer", "tester")))
    check("dry-run preview names matching run bundle",
          ".agent-runs/cleanup_test_001" in cp.stdout)
    check("dry-run does not remove anything",
          (scratch / ".claude" / "teamkit" / "manifest.json").exists()
          and (scratch / ".claude" / "settings.local.json").exists()
          and bundle.exists())

    # Apply with backup + remove-runs.
    cp = subprocess.run(
        [sys.executable, str(CLEANUP_PY),
         "--target-dir", str(scratch),
         "--apply", "--yes", "--backup", "--remove-runs"],
        capture_output=True, text=True,
    )
    check("apply --yes --backup --remove-runs exit 0",
          cp.returncode == 0, f"stdout={cp.stdout}\nstderr={cp.stderr}")
    check("manifest gone after apply",
          not (scratch / ".claude" / "teamkit" / "manifest.json").exists())
    check("settings.local.json gone after apply",
          not (scratch / ".claude" / "settings.local.json").exists())
    check("agents/ removed (was RTK-only)",
          not (scratch / ".claude" / "agents").exists())
    check("matching run bundle gone after apply",
          not bundle.exists())
    backups = list((scratch / ".claude").glob(".rtk-cleanup-backup.*"))
    check("union backup dir written", len(backups) == 1, f"got {backups}")
    if backups:
        backup_dir = backups[0]
        check("backup contains hooks/", (backup_dir / "hooks").is_dir())
        check("backup contains templates/", (backup_dir / "templates").is_dir())
        check("backup contains runs/", (backup_dir / "runs").is_dir())

    # Re-running on a clean repo is idempotent.
    cp = subprocess.run(
        [sys.executable, str(CLEANUP_PY),
         "--target-dir", str(scratch), "--apply", "--yes"],
        capture_output=True, text=True,
    )
    check("idempotent re-run exits 0", cp.returncode == 0,
          f"stdout={cp.stdout}\nstderr={cp.stderr}")
    check("idempotent re-run says nothing to do",
          "Nothing to clean up" in cp.stdout, cp.stdout)
finally:
    shutil.rmtree(scratch, ignore_errors=True)


# --------------------------------------------------------------------------
section("scripts/cleanup.py — runs are opt-in by default")
# --------------------------------------------------------------------------

scratch = Path(tempfile.mkdtemp(prefix="rtk-cleanup-runs-test-"))
try:
    subprocess.run(
        [sys.executable, str(TEAMKIT_PY), "init", "default",
         "--target-dir", str(scratch)],
        capture_output=True, text=True, check=True,
    )
    bundle = scratch / ".agent-runs" / "default_run"
    (bundle / "cards").mkdir(parents=True)
    (bundle / "gates").mkdir()
    (bundle / "run.json").write_text(json.dumps({"teamId": "default"}))

    # Without --remove-runs the bundle is reported as informational only.
    cp = subprocess.run(
        [sys.executable, str(CLEANUP_PY),
         "--target-dir", str(scratch), "--apply", "--yes"],
        capture_output=True, text=True,
    )
    check("default cleanup leaves run bundles untouched",
          bundle.exists(),
          f"stdout={cp.stdout}\nstderr={cp.stderr}")
    check("default plan mentions --remove-runs hint",
          "--remove-runs" in cp.stdout, cp.stdout)
finally:
    shutil.rmtree(scratch, ignore_errors=True)


# --------------------------------------------------------------------------
section("ready_banner.sh")
# --------------------------------------------------------------------------

banner = PLUGIN_DIR / "scripts" / "ready_banner.sh"
check("ready_banner.sh exists", banner.exists())
check("ready_banner.sh executable", banner.stat().st_mode & 0o111)

# fresh dir => banner prints
scratch = Path(tempfile.mkdtemp(prefix="rtk-banner-test-"))
try:
    cp = subprocess.run(["bash", str(banner)], cwd=str(scratch),
                        capture_output=True, text=True)
    check("banner prints when no manifest",
          "TeamKit available" in cp.stdout, cp.stdout)
    # Add manifest -> silent
    (scratch / ".claude" / "teamkit").mkdir(parents=True)
    (scratch / ".claude" / "teamkit" / "manifest.json").write_text("{}")
    cp = subprocess.run(["bash", str(banner)], cwd=str(scratch),
                        capture_output=True, text=True)
    check("banner silent when manifest exists",
          cp.stdout == "", f"got: {cp.stdout!r}")
finally:
    shutil.rmtree(scratch, ignore_errors=True)


# --------------------------------------------------------------------------
print(f"\n{'=' * 50}")
print(f"Results: {passed} passed, {failed} failed")
print("=" * 50)
sys.exit(0 if failed == 0 else 1)
