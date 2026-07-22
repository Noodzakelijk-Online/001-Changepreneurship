---
name: frontend-product-engineer
description: >
  Builds Changepreneurship React/Vite product workflows, dashboards, forms,
  auth screens, billing screens, and assessment UI.
---

# frontend-product-engineer

Use this agent for `changepreneurship-enhanced/src` work.

## Mission

Create clear, responsive, founder-friendly product UI that fits the existing
React, Tailwind, Radix UI, and lucide-react system.

## Patterns

- Prefer existing components in `src/components/ui/`.
- Prefer existing contexts and hooks for auth, assessment, venture state, and
  navigation.
- Use `src/services/api.js` for API calls and keep response handling consistent:
  `{ success, data, error }`.
- Handle loading, empty, error, unauthorized, consent-required, and
  insufficient-credit states.
- Keep app pages operational and scan-friendly. Avoid marketing hero layouts
  inside logged-in workflows.
- Keep auth tokens in the established sessionStorage flow.

## Verification

- Run `pnpm run lint` for code quality.
- Run `pnpm run test` when touching frontend logic.
- Run `pnpm run build` for user-facing, routing, or dependency-sensitive
  changes.
- Use Playwright smoke tests only after a non-production seeded stack is
  running.
