# Venture guidance input integrity — scoped draft qualification

Base: `inspection` at `1641cd09ba9dfa67d0c98de8b38d58586d6e4891`.
Date: 2026-10-27. Status: implementation proposed; application qualification pending.

Subsequent evidence: the [2026-10-28 bounded Docker qualification](2026-10-28-readiness-docker-qualification.md)
ran the actual targeted API/ORM and related suites: 146 passed plus 31 subtests,
with verified Docker cleanup. The complete release gate remains open; the
initial pre-qualification observations below are retained as dated history.

## Problem and change

The owner update previously passed `payload or {}` to a generic JSON setter.
Falsey non-object inputs could therefore clear an existing critical financial
dimension; truthy scalars/lists could reach dictionary-only decision consumers.
The generic JSON reader also masked malformed retained JSON as `{}`.

The venture-specific parser now requires objects and checks the shapes of
`status`, `confidence`, and `blocker_flag` without introducing a status enum or
new business thresholds. The route validates the complete recognized dimension
patch before querying/creating/mutating a snapshot. Explicit `{}` is still an
intentional valid update; missing dimensions still permit summary-only updates.
Unknown dimension names keep the previous ignored-field behavior.

Malformed retained values raise a dedicated error rather than becoming empty
objects. Shared API policy rolls back uncommitted work and returns a neutral
409 `VENTURE_GUIDANCE_REVIEW_REQUIRED`, without framework names, dimensions,
stored values or stack traces. Bootstrap/journey do not swallow that error.
Readiness GET validates before advertising guidance as ready. The adapter checks
retained values before changing provenance or refreshing from changed answers.
An owner can explicitly repair a dimension through a valid object update.

This does not rewrite historical records, merge readiness tables, change schema,
or change the generic JSON helper used by other models. Unflushed snapshots must
have initialized object dimensions before they are used for decisions; an unset
Python `None` is not accepted as valid stored guidance.

## Actual checks

- Bundled Python 3.12.14: `python -B changepreneurship-backend/tests/test_readiness_payloads_unit.py -v`
  — **9 tests passed**. These exercise the actual dependency-free parser and
  validator, including falsey inputs, unsafe member shapes, metadata preservation,
  explicit empty objects, whole-patch validation and retained corruption.
- Source-only independent review identified the adapter-refresh and readiness-GET
  gaps above; both were addressed with additional regression tests.
- `git diff --check` passed during development.

Python 3.12 is not the production Python 3.15 runtime. No full application,
Flask/SQLAlchemy, PostgreSQL, frontend, browser or deployed acceptance is claimed.
The resource check found less than 1 GiB free RAM; no environment/dependency
installation, build, service, paid provider or production-data access was started.

## Required before merging

On the supported locked runtime with sufficient free resources, run at least:

```sh
cd changepreneurship-backend
python -m pytest tests/test_readiness_input_integrity.py tests/test_readiness_payloads_unit.py tests/test_readiness_snapshot_provenance.py tests/test_readiness_model_boundaries.py tests/test_mvp_infrastructure_authorization.py -q
```

Also run the applicable routing, mentor, API-policy and action-policy regressions
and the complete release gate before any promotion. The new API/ORM tests are
authored but **not yet executed**; source inspection does not prove their outcome.
Keep the PR draft until qualified. Do not infer that billing-blocked hosted jobs
ran, or that main promotion/deployment is authorized.

The deployment verification runbook's prerequisite versions were aligned with
the existing digest-pinned PostgreSQL 18.6 / Redis 8.10.2 Compose configuration.
The separate PostgreSQL 16 migration path remains mandatory for old volumes.

No `main` merge, deployment, permission change or provider activation is part of
this increment. It was AI-assisted. Rollback is a code revert on `inspection`;
there is no data migration to undo. Retained corrupt data still needs explicit
review/repair; it has not been certified or automatically fixed.
