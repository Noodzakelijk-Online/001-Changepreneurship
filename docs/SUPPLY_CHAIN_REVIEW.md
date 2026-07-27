# Supply-Chain And Dependency Review

**Review date:** 2026-07-23

## Results

- The frontend production lockfile audit found **0 vulnerabilities** across 206
  production dependencies.
- The backend production requirements audit initially found 41 advisories in
  seven direct pins and an unavailable `psycopg[binary]==3.2.3` artifact.
- The requirement pins now resolve and `pip-audit` reports **no known
  vulnerabilities** for the production dependency graph.

## Remediated Direct Pins

| Package | Old | Current |
| --- | --- | --- |
| click | 8.2.1 | 8.3.3 |
| Flask | 3.1.1 | 3.1.3 |
| gunicorn | 21.2.0 | 22.0.0 |
| Werkzeug | 3.1.3 | 3.1.6 |
| requests | 2.32.3 | 2.33.0 |
| cryptography | 46.0.5 | 48.0.1 |
| pypdf | 5.4.0 | 6.14.2 |
| python-dotenv | 1.0.0 | 1.2.2 |
| psycopg[binary] | 3.2.3 | 3.2.10 |

The only source use of `pypdf` is `PdfReader` in resume parsing, which keeps
the supported import/call shape. The resume regression suite passes; a clean
container install remains the deployment-level confirmation.

## Controls And Remaining Work

- Frontend dependencies are lockfile-based (`pnpm-lock.yaml`); backend direct
  production dependencies are pinned in `requirements.txt`.
- This review did not install or add a project dependency. Audits used existing
  `pnpm audit` and `pip-audit` tooling.
- License and third-party service terms are intentionally tracked in Phase 067;
  they are not inferred from vulnerability tooling.
- Add dependency audits to CI and re-run after every lockfile or requirements
  change. Review provider/Stripe service terms before enabling each processor.

## Evidence

```powershell
pnpm --dir changepreneurship-enhanced audit --prod --json
python -m pip_audit -r changepreneurship-backend/requirements.txt --format json
python -m pytest changepreneurship-backend/tests/test_resume_upload.py -q
```
