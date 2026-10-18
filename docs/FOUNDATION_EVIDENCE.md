# Foundation reports and current source records

The thirteen foundation reports can cite the authoritative evidence ledger.
A source link records the selected ledger ID and a digest of its reviewed
contents. It is not proof that the source is true, relevant or sufficient.

## User flow

In Venture Builder, open **Review foundations** and **Choose source records**.
Select observations relevant to the current answer, describe their meaning,
and save. The saved selection resumes with the report. Older records remain
available through **Load more source records**; saved references outside the
first page remain visible. Up to twenty records may inform one report.

Text-only reports remain available and editable. They may be documented, but
do not count as having current linked sources. Expired, changed, missing,
undated or weak linked sources require renewed review of the report. A failed
save preserves the current draft. An explicit reload replaces it with the
saved report; accepting a changed source version is an explicit editor action.

There are two distinct counts:

- `documented_count`: current founder reports without a known review problem.
- `evidence_linked_count`: documented reports whose linked sources are current.

All thirteen must meet the second condition for `ready_for_review`.
`launch_authorized` remains false in every state. This is an invitation for
human review, not certification, legal advice or permission to operate.

## Identity and source scope

Ledger entries refer to `VentureRecord`; component records refer to `Venture`.
Their numeric IDs must never be equated. An explicitly selected venture uses
its owned `venture_record_id` relationship. A missing or foreign relationship
does not fall back to another record. The existing unscoped Builder uses the
owner's active venture record, matching the evidence-register entry flow. If
there is no active record, it uses unassigned evidence. Switching the active
record makes old out-of-scope references unavailable rather than transferring
their authority to the new idea.

Both candidate queries and saved-reference lookups filter by the authenticated
owner and resolved record scope. Unavailable and foreign submitted IDs receive
the same safe error. Source descriptions are not copied into report history:
history retains the reference and digest, while current source contents are
read from the authorized ledger. A removed or inaccessible source therefore
does not reappear through a cached foundation-source snapshot.

## API contract

The existing authenticated `GET /api/v1/venture-builder/foundations` response
adds `evidence_options`, `next_evidence_cursor`, and `evidence_linked_count`.
Each criterion adds `evidence_status` and `linked_evidence`.

Candidates use descending ID keyset pagination, fifty per page. Pass the
returned cursor as `evidence_after` to retrieve older records. The optional
`venture_id` retains its existing meaning. Invalid cursors return HTTP 400.
Pagination does not silently replace the editor's selected source versions.

The existing foundation PUT accepts optional `claim.evidence_links`:

```json
[{ "id": 123, "basis": "<64-character digest returned with the source>" }]
```

The illustration is a schema example, not a valid request. IDs must be unique
positive integers, not booleans or coercible strings. Digests must be the
reviewed lowercase SHA-256 value. Extra fields and more than twenty references
are rejected. Omitting the field preserves compatibility with text-only reports.

An unavailable source returns HTTP 400 without writing the report. A changed
digest returns HTTP 409 `FOUNDATION_EVIDENCE_CONFLICT`. Existing component
version/basis checks and report-history protection remain in force.

The digest covers source identity, ownership/scope, type, strength, description,
URL, observation/expiry dates, source action, creation date and inert legacy
validation metadata. Derived impact summaries do not invalidate source content.

## Evidence conditions and limits

Current sources must have a non-future observation date and an unexpired
expiry timestamp. Undated records remain visible but do not count as current.
Beliefs, opinions and unknown strength categories are weak. Existing research,
indirect, direct and behavioral categories are eligible for a current-source
link; their labels are still founder-reported, not trusted external validation.
One problematic source prevents a mixed source set from counting as current.

Read-time checks detect changed, expired and unavailable sources without
rewriting the founder's report. New observations and expiry are not treated
as proof of causal relevance, sample quality, semantic agreement, legal
sufficiency or venture readiness. Contradictions are currently declared in
the founder's assessment, not automatically inferred from arbitrary prose.

SQLite route tests cover ownership, relationship collisions, persistence,
history, input validation, stale-editor rejection, scope changes and pagination.
The browser suite `playwright/tests/foundation-evidence.spec.js` requires an
explicit isolated loopback `FOUNDATIONS_API_BASE`; it does not silently create
accounts against a configured production backend. It is tagged `@foundations`
and requires the dedicated profile, not an assumption that generic CI ran it.

PostgreSQL concurrent-source-change acceptance, full component confidence and
lifecycle propagation, complete venture-selection UI, independent source
review and the broader production gates remain open.
