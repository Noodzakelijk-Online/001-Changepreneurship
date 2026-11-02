# Local dependency compliance verification — 2026-10-20

Status: dependency gates passed locally; **not approval to promote the application**.
Robert authorized refreshing exact-version technical exceptions after upstream
license verification. Changepreneurship remains `AGPL-3.0-only`. This record is
technical evidence, not legal compatibility certification or deployment acceptance.

## Scope and retained obligations

| Distribution | Reviewed version | Recorded treatment |
| --- | --- | --- |
| Pillow | 13.0.0 | MIT-CMU core plus all native-library notices from the wheel |
| psycopg / psycopg-binary | 3.3.6 | Original LGPL v3 text and incorporated GPL v3, source/replacement obligations retained |
| psycopg2-binary | 2.9.13 | Original LGPL terms, linking exception and file-specific alternatives retained |
| Pyphen | 0.18.1 | LGPL-2.1-or-later selection for code only; separate dictionary terms preserved under an exact-version LicenseRef |

The policy adds five distribution/version exceptions, not global LGPL, GPL,
MIT-CMU or unknown-license approvals. Older version exceptions remain intact.
The four versioned notice bundles preserve 41 upstream license/notice texts,
including Pyphen's four declared license files and 33 dictionary README notices.
Upstream release links and original notices are retained in those bundles.
Pillow's upstream core license matches the prefix of its larger wheel notice;
the larger wheel notice, including bundled-library terms, was preserved.
Three dictionary notices required encoding/newline normalization for comparison;
their installed texts were preserved rather than silently rewritten.

## Actual local results

- Canonical Alpine runtime license/SBOM generator: **198 components, zero findings**
  (134 npm and 64 Python components), using installed distributions rather than
  only manifest metadata or the generator self-test.
- Policy negative checks: five unreviewed future versions and five missing-notice
  distributions correctly rejected; the five reviewed versions accepted.
- Dependency audits: production/full frontend, Playwright and installed Python
  runtime checks passed their configured severity gates.
- Pinned Gitleaks 8.30.1: full reachable history, **434 commits**, zero findings
  after review of four exact synthetic-fixture fingerprints. No global path or
  token allowlist was introduced. Scan output was redacted.
- Trivy **0.76.0**, downloaded database on the verification date, actual image
  archives: zero CRITICAL findings with `ignore-unfixed=false` for backend and
  frontend. The workflow now explicitly selects this scanner binary rather than
  relying on the action's older default.

Scanned Docker manifest IDs:

- Backend: `sha256:7ca7622f7bdfd86a31a55a8ae39d90f2c7e4685634e8948c907ae48ebeaaafbc`.
- Frontend: `sha256:19dd99ab72ce4f9d2cfadd0f0dc123c7ab5d1caf92b4222abc5e60b012fc0780`.

Detailed local evidence includes the generated SBOM/notice output, upstream
verification hashes, negative-policy checks, redacted Gitleaks JSON, and both
Trivy reports. Reports and runtime data remain outside source control.

## Revision boundary and remaining promotion gate

These reports were generated during preparation of the follow-up to candidate
`7fdd6ea2570295d354377cf40f937e3194f8c023`, using the unchanged locked dependency
sets and the reviewed policy/notice files. They are not an exact-final-commit CI
verdict. Later frontend application repairs require a new final image scan;
new commits require a final history scan and final candidate binding.

Hosted Actions could not start because of the account billing restriction.
Robert accepted complete equivalent local verification for the one-time
Nicolai-approved promotion. The broader backend/browser gates have failures and
must be repaired and rerun. **Do not squash `inspection` into `main` on the
strength of this dependency-only record.** Normal later promotions retain the
documented Nicolai-only manual gate.
