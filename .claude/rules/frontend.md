---
paths:
  - "changepreneurship-enhanced/src/**/*"
---

# Frontend Rules

- Follow existing React, Vite, Tailwind, Radix UI, and lucide-react patterns.
- Use `src/services/api.js` or an established local service for backend calls.
- Handle loading, empty, error, unauthorized, consent-required, and
  insufficient-credit states.
- Preserve sessionStorage-based auth token handling.
- Prefer focused tests, `pnpm run lint`, and `pnpm run build` for user-facing
  changes.
