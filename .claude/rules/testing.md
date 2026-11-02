# Testing Rules

- Use the smallest check that covers the change, then broaden if shared behavior
  changed.
- For every new or materially changed test, state what observable failure it
  would catch if the implementation regressed. If no concrete failure can be
  described, the test does not count as coverage and should be strengthened or
  removed.
- Backend default: `cd changepreneurship-backend && python -m pytest tests -q`.
- Frontend defaults: `cd changepreneurship-enhanced && pnpm run lint`,
  `pnpm run test`, and `pnpm run build`.
- E2E smoke requires a non-production seeded stack:
  `cd playwright && npm test -- --grep @smoke`.
- Report any check that could not run and why.
