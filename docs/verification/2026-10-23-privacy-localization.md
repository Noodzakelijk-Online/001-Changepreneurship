# Privacy localization and evidence-accurate copy — 2026-10-23

Development increment after `d1f34bc03aca2be9f0671c2e30ed0770b14a58b7`.
Not rendered UI acceptance, a complete release pass, deployment or main promotion.
All recovered44-component/13-foundation product requirements remain in force.

## Changes

The privacy page and deletion-receipt page now use the existing NL/EN translator
for headings, buttons, confirmation instructions, status/error/recovery copy,
ARIA navigation labels, cooldown interpolation and selected-locale dates.
74 keys were added per locale; the privacy namespace now has86 keys per locale.
`DELETE MY ACCOUNT` remains the exact language-independent server confirmation
token. No second translation engine or translation package was introduced.

Recovery display text is selected by a closed recovery-kind mapping. Unknown
kinds use safe unconfirmed wording; external/server/transport error text and
arbitrary message keys do not enter these views. Display translation returns
only copy fields, never mutation flags or authority. Errors are stored as keys
and translated at render time, not saved in whichever language was active at
request completion. Locale is not a request callback/effect dependency.

Four misleading claims were corrected:

- Export describes available sanitized account data, excluding credentials,
  tokens and private system fields, not an unlimited promise of all personal data.
- Clicking a download link is a download request, not evidence that the browser
  saved the file. The UI now asks the founder to check their downloads.
- Completed deletion removes saved connection records/tokens locally. It does
  not establish provider-side OAuth/access revocation, and the copy no longer
  promises that external result.
- A previously saved, structurally validated browser receipt is historical
  evidence, not fresh verification about any currently signed-in account.
  Linkable pseudonymized receipt and detached Stripe lifecycle retention remain
  explicitly disclosed; the copy does not call those rows anonymous.

Owner/session checks, protected operation UUIDs, receipt validation/recovery,
cooldowns, pre-send versus post-send uncertainty and mutation/retry authority
are unchanged. No raw error details are needed to decide those gates. Localized
pending/error text never turns an unconfirmed request into completed deletion,
provider cancellation, refund permission or authorization to create a new request.
No backend, schema, pricing, provider or retained-data path changed.

## Verification

On approved portable **Node26.12.1**:

- Targeted97/97 pass: new copy/placeholder/default/redaction cases, actual recovery
  builders, consent/controller state, same-operation storage/ownership/expiry,
  pagination and existing i18n checks. These overlap the full run, not extra
  distinct passes to add to its total.
- Full serial native selection: **949 tests;948 passed;1 failed;0 skipped;
  0 cancelled**. The remaining actual Vite→PostCSS→Nano ID graph test still fails
  with `Cannot find module 'vite/package.json'`. It is not stubbed, skipped,
  waived or counted as a green full suite.
- Nine changed JS/JSX files have SHA256 identities captured before/after both
  final runs and remained unchanged. An independent existing Python image parses
  the same files with tree-sitter JavaScript/JSX, exit0/no OOM, and finds no literal
  non-whitespace JSX text in either localized page. This is syntax/static-copy
  proof, not ESLint, a Vite build, rendering or accessibility certification.
- New tests exercise every known recovery kind in both languages, unknown-kind
  and unknown-message-key defaults, raw-detail exclusion, exact interpolation
  name/count parity, unchanged confirmation token and truthful export/provider/
  historical-receipt wording. Existing destructive-action guard assertions remain.
- Source-shape tests that expected hardcoded English were changed to verify the
  translation bindings and translated retention qualifications. Intermediate
  failures are retained outside Git. The prior Node26.12.0 compatibility run also
  ends948 pass/1 absent-graph failure, not proof of tool currency.

No new browser environment, frontend install, paid request or production data was
used. Runs are serial; syntax check uses the existing network-disabled/read-only/
nonroot256MiB image. Evidence is outside Git in
`cp-privacy-i18n-light-20261023-qa01`, particularly `targeted-node26121.json`/`.log`,
`full-node26121.json`/`.log`, and Docker syntax selection `cp-privacy-i18n-syntax-20261023-qa02`.
Backend82-check evidence remains separately dated in the prior private-status
checkpoint; it was not rerun or re-counted as a full later-candidate gate.

## Explicitly approved portable Node patch

The [official Node distribution index](https://nodejs.org/dist/index.json) now
lists26.12.1 (2026-10-21), while the previous local tool was26.12.0. Robert approved
only this temporary portable patch, not a frontend dependency/browser installation.
The standalone Windows x64 executable is105319752 bytes, SHA256
`1c63f1417e2e26d83ca9a9ec1d548524ab1305bc7209d90ebca56257ff0d84ed`,
matching the exact `win-x64/node.exe` entry in the official
[26.12.1 checksums](https://nodejs.org/dist/v26.12.1/SHASUMS256.txt).
Windows Authenticode is Valid, signer OpenJS Foundation. It reports v26.12.1;
no system installation, global PATH or frontend graph was changed.

Official latest-release metadata was also rechecked for existing portable
PowerShell7.6.8, GitHub CLI2.103.0, Git for Windows2.56.0.windows.3 and Gitleaks8.30.1.
This is a dated check of those tools, not completion of all application/container
dependency currency, licensing/SBOM or supported-runtime gates. The recurring
maintenance automation remains PAUSED as Robert requested.

## Remaining gates

The missing exact frontend graph, lint/build and actual NL/EN desktop/mobile
browser checks remain open. Browser plugin not available; no Playwright fallback
or fresh frontend environment was started under the retained light-check limit.
Code/helper/static checks do not establish visible language switching, React
effects, layout, screen-reader behavior, downloads or cross-owner browser flows.
Privacy/legal and native-language review are not certified by these tests.

Continue the full product/release verification, owned ingress/pool lifecycle and
durable approval/idempotency, provider/payment, migration/restore, dependency/
license/SBOM, CI and operator gates. Main and inspection remain separate, no
promotion/deployment or retained-data cleanup follows from this checkpoint.
