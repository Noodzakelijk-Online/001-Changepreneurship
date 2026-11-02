## Summary

Describe the change, why it is useful, and the observable outcome.

## Related issue

Link the issue, or explain why the change has no issue.

## Verification

- [ ] Checks run (include exact commands and results):
- [ ] Not run (explain why):
- [ ] Deployment or external-provider acceptance is claimed only when directly verified.

## Privacy, security, and risk

- [ ] No secrets, credentials, production data, or personal data are included.
- [ ] Authorization, privacy, security, and compatibility effects are described where relevant.

## Data and operations

- [ ] Database migrations and data changes are described, or not applicable.
- [ ] Configuration, external service, deployment, billing, and rollback effects are described, or not applicable.
- [ ] Backup, recovery, and operator steps are described for data or deployment changes, or not applicable.

## Checklist

- [ ] The change follows `AGENTS.md` and is scoped to the stated goal.
- [ ] Each new or changed test names the behavior/regression it would catch and would fail if that behavior broke; trivial assertions are not counted as coverage.
- [ ] This does not add a second implementation of an existing system. If it does, name the existing system and explain why it cannot be extended or reused.
- [ ] Documentation is updated where behavior or operations changed.
- [ ] Generated files and unrelated formatting changes are excluded.
