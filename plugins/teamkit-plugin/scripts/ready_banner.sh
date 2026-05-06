#!/usr/bin/env bash
# SessionStart hook — print a one-line discoverability banner if the cwd
# does not yet have RTK installed. Silent if .claude/teamkit/manifest.json
# exists (RTK already in this repo).
#
# Invoked by hooks/hooks.json. Stdout flows into the Claude Code session.
set -eu

cwd="$(pwd)"
manifest="$cwd/.claude/teamkit/manifest.json"

if [ -f "$manifest" ]; then
  exit 0
fi

cat <<'EOF'
TeamKit available — run /teamkit:init to install a 4-role agent team
in this repo, or /teamkit:e2e-auto for one-shot setup with hooks.
EOF
