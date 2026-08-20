# Data Retention And Archival Policy

PDF phase: 102 — Data retention and archival policy

Retain founder data only for the active service relationship; honor authenticated export and deletion requests; never place uploads, logs, backups, support bundles, or provider material in the repository.

Before production, approve explicit schedules for account/assessment data, uploads, audit metadata, backups, support bundles, provider/Stripe receipts, and legal holds. Each schedule needs an owner, storage location, access control, deletion method, and restoration-versus-erasure process. Run a backup restore/deletion drill before claiming compliance.

## Operational register

The current product deliberately has **no unattended broad founder-data purge
job**. It provides an operator-invoked, dry-run-first `retention-cleanup`
command for three approved transient classes. Applying changes requires
`--apply --confirm DELETE-EXPIRED-TRANSIENT-DATA`, processes bounded locked
pages, honours legal holds, and commits each successful page separately so
locks and transactions remain bounded. A first-page failure exits nonzero with
`status=failed` and zero committed counts. A later-page failure rolls back only
that page, exits nonzero with `status=partial`, and reports already committed
exact counts plus a non-sensitive failure type. Reserved `legal_hold` and
`retention_hold_until` fields fail closed when present but empty, malformed, or
ambiguous; release requires an explicit JSON `false` value or an expired
timezone-aware deadline. The command is rerun-safe and idempotent; a successful
run reports `status=completed`,
`batches_committed`, `rerun_safe=true`, the observed unlocked-candidate scope,
and `verification_required=true`. Broader schedules cannot be activated until
a data owner, applicable law, backup provider, and
restoration-versus-erasure process have been recorded outside the repository.

Authenticated account erasure is a separate transactional control, not a
retention-cleanup schedule. Owner lifecycle audit events exist for the lifetime
of the active account and are deleted in that same erasure transaction. The
application has no legal-hold switch or other exception that may retain those
owner-linked events after erasure. A legal preservation obligation that cannot
follow this contract requires a separately reviewed system and data model; it
must not be improvised through application metadata.

| Data class | Current behavior | Before enabling a schedule |
| --- | --- | --- |
| Founder account, assessment, venture, evidence, action, and workspace records | Authenticated export/delete paths exist; no unattended time-based purge runs. | Approve retention period, legal-hold override, backup erasure process, and deletion verification query before adding a class. |
| Read/dismissed notifications and terminal reminders | The operator command previews or deletes records older than 365/90 days respectively; unread/current and held records remain. | Schedule only after the operator owner and exact release environment are approved; retain aggregate dry-run/apply evidence. |
| Expired pending workspace invitations | The operator command marks them expired and redacts email/token digests; it does not expose invitation secrets. | Preserve audit requirements and verify no active invitation is selected. |
| Resume uploads | Bounded in-memory processing; no application upload directory is retained. | Confirm proxy/object-storage behavior before adding storage or a schedule. |
| Owner lifecycle audit events | Append-only while the account exists; deleted with the owner during authenticated account erasure. No application legal-hold exception exists. | Do not add a retention exception without a separately reviewed lawful basis, non-identifying design, and erasure contract. |
| Account-erasure receipts | Retain one immutable minimal receipt linked only to the anonymized retained account row: a high-entropy random receipt ID, deletion time, and bounded integer record counts. A browser-generated UUIDv4 can recover that proof after a lost response, but only its SHA-256 hash is stored. The unauthenticated recovery response is rate-limited, non-enumerating for invalid/unknown bearers, and returns only the receipt ID, deletion time, and completion state. The receipt contains no identity, answer, credential, free text, or recovery bearer and is outside transient cleanup. | Approve an eventual receipt-destruction schedule only if erasure proof is no longer required; never enrich the receipt with personal data. Schema downgrade is deliberately refused while either an erasure receipt or owner lifecycle audit event remains, so operators must not destroy evidence merely to roll code back. |
| Consent, delivery, and payment/credit receipts | Kept as operational records; immutable evidence is never edited by a retention task. | Approve minimum retention, access owner, redaction rule, and regulator/provider preservation requirements. |
| Backups and support/debug bundles | Must remain outside the checkout in encrypted access-controlled storage. | Record storage location, encryption owner, expiry/deletion mechanism, restore drill, and evidence of deletion. |
| LLM/provider and Stripe metadata | Provider payloads/credentials are not repository artifacts; live provider/Stripe verification is separately excluded. | Obtain processor terms, region/retention terms, incident contact, and any required data-processing approval. |

For each approved schedule, record: scope query, dry-run count, approver,
legal-hold result, backup age, execution timestamp, deletion result, and a
post-run export/delete regression. Do not log founder identifiers in that
record. A restore/deletion drill is required before a schedule can be called
effective.

This is an implemented operating control and policy boundary. Its focused and
PostgreSQL integration tests are not proof that a production schedule or
backup-erasure process ran.

The destructive PostgreSQL integration test requires an explicit
`POSTGRES_RETENTION_TEST_ADMIN_URL` ending in `/postgres` plus a confirmation
phrase. It creates and migrates a UUID-named database, captures and verifies
that database's OID before `DROP DATABASE WITH (FORCE)`, and leaves the admin
database untouched. The expanded 28-case selection passed against isolated
PostgreSQL 16; without the explicit destructive-test boundary, the PostgreSQL
case is skipped. The admin cluster contained only `postgres`, `template0`, and
`template1` afterward, with zero public tables in `postgres`.
