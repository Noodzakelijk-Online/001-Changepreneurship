# Saving venture components safely

All component writes require the saved component version the caller actually
reviewed. This is an intentional tightening of the existing API contract;
outdated clients must be updated alongside the backend.

## Read, edit, then save

1. Authenticate and load `GET /api/v1/venture-builder/components`.
2. Capture the selected component's `state.version` with the displayed draft.
3. Send that captured integer as `base_version` when saving:

```json
{
  "base_version": 3,
  "inputs": {
    "current_state": "Our current scope",
    "desired_state": "Our next test",
    "accountable_owner": "Founder",
    "key_assumption": "Demand needs testing"
  }
}
```

Use that body for
`POST /api/v1/venture-builder/components/venture_identity/compose`.
For `PUT /api/v1/venture-builder/components/venture_identity`, send
`base_version` alongside the record fields being edited. The dedicated
`.../coverage` endpoint likewise retains its required version contract.
Foundation review separately requires both `base_version` and `basis`.

The example version is illustrative; do not hard-code it. The optional
`venture_id` must identify a venture owned by the authenticated user and must
be the same on the read and write. Without it, the user's default architecture
is used. These Builder routes are registered under `/api/v1`; this change does
not create an unversioned `/api` alias.

## Handle the result

- Success returns the new `component.state.version`. Capture it only for the
  editor whose write was confirmed; keep newer unsaved user input distinct.
- Missing, boolean, non-integer or nonpositive versions return HTTP400 with
  `INVALID_COMPONENT_VERSION` from compose/general PUT, without creating or
  modifying records. Malformed request bodies also return safe HTTP400 errors.
- A version mismatch or overlapping database write returns HTTP409 with
  `VENTURE_COMPONENT_CONFLICT`. Do not treat the response as a saved analysis.
- Authentication and ownership still apply. A version number grants no access.

On conflict, retain the user's draft and ask them to review the latest saved
facts. **Do not automatically fetch a newer version and retry the old body.**
That would turn the protection into an overwrite mechanism. An ambiguous
network failure also requires reconciliation; a replay after a successful
but unacknowledged write will normally conflict.

The Builder provides “Reload saved analysis (replaces this draft)”. It loads
saved facts and their version together, and leaves the old draft intact when
the reload fails. A management reload does not silently advance an older
analysis editor's version. Successful founder foundation reports also change
the owning component version, so an already-open analysis may need review.

## Assurance boundary

The service checks versions before evaluation/mutation, retains the checked ORM
record through the transaction and rechecks a record found during concurrent
initialization. SQLAlchemy's optimistic write check then detects competing
writes after the read. Local two-session regressions cover these interleavings.

This protects component writes, not every application subsystem. It does not
provide offline draft storage, automatic field merging, an immutable audit
archive, independently verified evidence, or production/PostgreSQL acceptance.
