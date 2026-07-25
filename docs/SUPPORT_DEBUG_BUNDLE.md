# Support And Debug Bundle Design

PDF phase: 101 — Support/debug bundle design

Generate a bundle only through an authenticated support/operator workflow after founder consent. Exclude passwords, session/bearer tokens, provider/Stripe credentials, assessment answers, resume text, and raw prompts/responses.

Include only bundle timestamp/version, redacted correlation IDs, safe error codes, feature/route name, readiness result, dependency status, and a user-approved contact reference. Store it outside the repository with restricted access and retention/deletion controls.

Do not automate collection until role authorization, consent UX, retention, and secure storage are approved. `TROUBLESHOOTING.md` remains the safe manual alternative.
