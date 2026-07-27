# UI Action Audit

## Current Evidence

- Auth UI uses real register/login calls through `AuthContext.jsx` and `services/api.js`.
- The former frontend auth-bypass/demo-user branch was removed; routed product
  pages are protected by the authenticated layout.
- API service stores session token in `sessionStorage`, clears legacy localStorage entries, and sends bearer tokens for protected calls.
- Playwright tests cover navigation, action lifecycle, smoke flows, visual checks, guard checks, and source-of-truth contracts.
- Route inspection confirms the primary authenticated action surfaces are
  Assessment, Action Center, AI Insights, Evidence Ledger, Assumptions,
  Billing, Privacy, and Consent. Legacy paths are redirects, not separate
  action implementations.
- The Action Center keeps approval, execution, manual-confirmation, and
  outcome controls as separate states; Privacy keeps export and deletion as
  separate deliberate controls.

## Risks To Recheck

- README and older docs mention test/demo users and must not be interpreted as production credentials.
- Deprecated components still exist under `_deprecated`; they should stay unreachable or be removed.
- Full click audit should be rerun with the local stack before production release.
