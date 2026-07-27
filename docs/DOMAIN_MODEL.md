# Domain Model

This is a map of the persisted SQLAlchemy model, not a replacement schema.
The authoritative column definitions and migrations remain in
`changepreneurship-backend/src/models/` and `changepreneurship-backend/migrations/`.

## Ownership root

`User` is the tenant root. Founder-facing reads and mutations must be scoped by
the authenticated `user_id`; an object ID alone is never authority. Indirect
ownership is used only for `AssessmentResponse` (through `Assessment`) and
credit ledger entries (through `CreditAccount` as well as `user_id`).

| Domain | Primary models | Purpose |
| --- | --- | --- |
| Identity and access | `User`, `UserSession`, `EntrepreneurProfile`, `DataConsentLog` | Account identity, sessions, profile, and consent history. |
| Assessment journey | `Assessment`, `AssessmentResponse`, `OnboardingSnapshot`, `FounderReadinessProfile`, `PhaseGate` | Answers, progress, founder readiness, and phase gating. |
| Venture record | `VentureRecord`, `EvidenceItem`, `VentureStateSnapshot`, `PhaseInvalidationLog`, `EvidenceLedgerEntry` | Canonical founder venture hypotheses, evidence, derived state, and invalidation history. |
| Operating system | `AssumptionRecord`, `ContactRecord`, `OutreachRecord`, `RiskRecord`, `DecisionRecord`, `RelationshipRecord`, `TaskRecord`, `DocumentRecord`, `MetricRecord`, `IntegrationRecord`, `ApprovalRecord`, `VersionRecord` | Owner/venture-scoped operating records. |
| Trusted actions | `UserAction`, `BlockerEvent`, `ActionOutcome`, `ActionPermissionPolicy`, `ProfessionalReviewRequirement` | Founder-approved action lifecycle, blockers, outcomes, permissions, and reviews. |
| External execution | `ExternalConnection`, `EmailSendLog`, `SandboxExecutionLog`, `SandboxReceipt` | Connected-account state and delivery/audit receipts. Sandbox records are non-production controls. |
| Metering and billing | `CreditAccount`, `CreditLedgerEntry`, `UserSubscription` | Transparent prepaid credit balance, immutable metered receipts, and subscription state. |
| Venture artifacts | `MarketContext`, `CompetitorEntry`, `MarketValidityReport`, `BusinessPillarsData`, `BusinessPillarsBlueprint`, `ConceptTestData`, `ConceptTestResult`, `BusinessDevData`, `VentureEnvironment`, `PrototypeTestData`, `PrototypeTestResult` | Phase-specific venture inputs and outputs. |
| Benchmarks and metrics | `BenchmarkData`, `BenchmarkEvent`, `CostEstimate`, `SpendingCap`, readiness/commercial/impact snapshots | Derived benchmark and operating measurements. |

## Canonical boundaries

- `VentureRecord` / `EvidenceItem` and `UserAction` are the canonical
  founder-facing venture/evidence/action records.
- `CreditLedgerEntry` is the authoritative metered-event history;
  `CreditAccount.balance` and `monthly_spend` are denormalized read values and
  are reconciled from the ledger.
- `UserAction.audit_trail`, consent logs, execution logs, and ledger entries
  are historical records: append events instead of editing past events.
- Sensitive credentials belong only in the encrypted/secret-bearing fields of
  `ExternalConnection`; API responses and privacy exports must redact them.

## Deliberate compatibility boundary

`mvp_infrastructure.py` owns distinct `mvp_*` tables (including its own action,
readiness, phase-gate, connection, and consent records). `mvp_logic.py`,
`mvp_metrics.py`, and `mvp_success_metrics.py` also own separate MVP tables.
They are compatibility/test-helper workflows, not aliases of the canonical
founder model. Do not join or migrate them into the canonical tables without a
written data migration, owner mapping, and retention decision.

## Constraint and lifecycle references

- Action transition rules: `docs/ACTION_STATE_MACHINE.md`.
- Privacy export/deletion coverage: `docs/SECURITY.md` and the privacy routes.
- Migration history: `changepreneurship-backend/migrations/`.

Phase 061 owns the constraint/invariant audit; this document does not claim
that every relationship has a database constraint or every legacy table is
fully normalized. It does enforce one active `VentureRecord` and one latest
`FounderReadinessProfile` per user through partial unique indexes.
