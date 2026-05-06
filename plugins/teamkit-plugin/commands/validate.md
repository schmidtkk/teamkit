---
description: Run the 9-check RTK installation health check on this repo.
allowed-tools: Bash(python3:*)
---

Run:

```
python3 "${CLAUDE_PLUGIN_ROOT}/../../src/teamkit.py" validate --target-dir .
```

Report the stdout. Exit code 0 means all 9 checks pass. A non-zero exit means
one or more checks failed — surface the first ERROR line and recommend a
specific fix (e.g. "manifest sha256 drift on `<file>`: re-run `/teamkit:init
--force` to overwrite, or revert the local edit").
