---
description: Report the highest RTK harness compatibility level (0..4) a run bundle satisfies.
allowed-tools: Bash(python3:*)
argument-hint: <bundle-path>
---

If `$ARGUMENTS` is empty, ask the user which bundle to check (typical:
`.agent-runs/<runId>/`). Otherwise run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" adapter-check "$ARGUMENTS"
```

Report the stdout. The output names the highest level the bundle reaches:

- **Level 0** Manual compatible — minimal.
- **Level 1** Prompt compatible — all 7 cards present.
- **Level 2** Artifact compatible — cards + evidence + gates resolvable.
- **Level 3** Event compatible — adds `events.jsonl`.
- **Level 4** Panel compatible — adds `panelLinks` in `run.json`.

A failing gate does NOT downgrade the structural level — it shows up as
"Explainability status: blocked by failing gates" instead.
