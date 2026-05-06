---
description: Compute the explainability score and suggested final status for a run bundle.
allowed-tools: Bash(python3:*)
argument-hint: <bundle-path>
---

If `$ARGUMENTS` is empty, ask the user which bundle to score (typical:
`.agent-runs/<runId>/`). Otherwise run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" score-run "$ARGUMENTS"
```

Report the stdout. The "Suggested status" line at the bottom is the
human-meaningful verdict:

- `merge_ready` — all 7 cards present, all gates pass.
- `review_ready` — cards present but no `merge-ready` gate is set.
- `blocked_by_drift` / `blocked_by_missing_cards` — surface the blocking gate.
- `completed_partially_explained` / `completed_unexplained` — coverage gaps.
