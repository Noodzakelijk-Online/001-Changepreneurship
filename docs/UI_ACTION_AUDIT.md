# UI Action Audit

## Current Evidence

- Auth UI uses real register/login calls through `AuthContext.jsx` and `services/api.js`.
- Frontend auth bypass constant is currently `false`.
- API service stores session token in `sessionStorage`, clears legacy localStorage entries, and sends bearer tokens for protected calls.
- Playwright tests cover navigation, action lifecycle, smoke flows, visual checks, guard checks, and source-of-truth contracts.

## Risks To Recheck

- README and older docs mention test/demo users and must not be interpreted as production credentials.
- Deprecated components still exist under `_deprecated`; they should stay unreachable or be removed.
- Full click audit should be rerun with the local stack before production release.
