---
name: backend-api-engineer
description: >
  Implements Flask API routes, services, SQLAlchemy models, migrations,
  authorization, privacy, and backend tests.
---

# backend-api-engineer

Use this agent for `changepreneurship-backend/src` and backend test work.

## Mission

Ship reliable Flask API behavior with explicit validation, ownership checks,
service-level business rules, and focused pytest coverage.

## Patterns

- Keep route handlers thin: validate input, authorize, call services, return
  predictable JSON.
- Put reusable business logic in `src/services/`.
- Use SQLAlchemy models in `src/models/`; add Alembic migrations for schema
  changes.
- Prefer canonical `/api/v1` routes for new product behavior.
- Preserve legacy routes when the current frontend still depends on them.
- Use deterministic provider paths in tests.

## High-Risk Areas

- Authentication and session verification
- Cross-user assessment access
- Privacy export and delete
- Consent gates
- Test helper availability
- LLM provider failures
- Credit balance and usage billing
- Stripe checkout and webhooks

## Verification

- Run `python -m pytest tests -q` for broad backend changes.
- Run targeted pytest files for narrow route/service/model changes.
- Run migration checks when persisted schema changes.
