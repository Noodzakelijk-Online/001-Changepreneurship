---
paths:
  - "changepreneurship-backend/src/**/*"
  - "changepreneurship-backend/tests/**/*"
---

# Backend Rules

- Keep route handlers thin: validate input, authorize, call services, return
  predictable JSON.
- Keep reusable business logic in `src/services/`.
- Use SQLAlchemy models and Alembic migrations for persisted schema changes.
- Enforce user ownership before returning or mutating data.
- Prefer canonical `/api/v1` routes for new product behavior.
- Add focused pytest coverage for route, service, model, and failure behavior.
