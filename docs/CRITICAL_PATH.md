# Critical Path

The platform-critical path is:

1. User registers.
2. User logs in.
3. User starts an assessment phase.
4. User responses are saved under the authenticated user's assessment.
5. Progress persists across requests.
6. Recommendations are generated through configured LLM providers or deterministic fallback paths that are labelled as non-production/test-only where applicable.
7. Dashboard and analytics endpoints read user-owned data.
8. User exports or deletes personal data.
9. Operator verifies health/readiness.

## Evidence In Code

- Auth: `changepreneurship-backend/src/routes/auth.py`, `changepreneurship-enhanced/src/contexts/AuthContext.jsx`.
- Assessment start/save/progress: `changepreneurship-backend/src/routes/assessment.py`.
- Ownership checks: assessment routes query by both `id` and `user_id`; user response access rejects cross-user reads.
- Privacy export/delete: `changepreneurship-backend/src/routes/privacy.py`.
- Health: `/api/health` in `changepreneurship-backend/src/main.py`.
- Security headers and production CORS/origin guards: `changepreneurship-backend/src/main.py`.
- E2E/contract coverage: `playwright/tests/` plus backend tests under `changepreneurship-backend/tests/`.
- The backend E2E test verifies registration, all seven assessment submissions, persisted dashboard progress, recommendations, response retrieval, authenticated privacy export, and `/api/health`.
- Phase 085 maps each critical-path requirement to its implementation, tests, documentation, and remaining operational proof in `docs/REQUIREMENTS_TRACEABILITY.md`.

## Manual Smoke Path

Run backend tests first, then start the stack and verify:

```powershell
cd changepreneurship-backend
python -m pytest tests -q
cd ..
docker compose up -d --build
curl http://127.0.0.1:5000/api/health
```

Then in the UI:

- Register a new user.
- Log in.
- Open assessment phase 1.
- Save answers and refresh.
- Confirm the progress state remains.
- Open dashboard/analytics.
- Export data from the privacy page.
- Confirm `/api/health` returns `{"status":"ok"}`.

Do not use demo/test helper users in production verification.
