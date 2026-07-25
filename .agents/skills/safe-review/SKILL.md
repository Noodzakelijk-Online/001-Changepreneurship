---
name: safe-review
description: Review a Changepreneurship diff for correctness, security, privacy, billing, AI-provider, production-safety, and missing-test risks.
---

# Safe Review

Use when asked to review local changes, a branch, a PR, or a risky feature.

1. Stay read-only.
2. Inspect the diff and touched execution paths.
3. Verify relevant framework/API behavior through Context7 or official docs when
   the diff depends on version-specific behavior.
4. Prioritize findings by severity.
5. Include file:line references and concrete reproduction or failure scenarios.
6. Avoid style-only findings unless they hide a real risk.
