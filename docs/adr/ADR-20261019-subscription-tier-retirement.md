# ADR: Retire subscription tiers from product access

- Status: Accepted; runtime access service retired; legacy-record handling retained
- Date: 2026-10-19
- Related issue: [#46 — Resolve the dead subscription-tier system](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/46)

## Context

The repository previously included `FREE`, `EXPLORER`, `BUILDER`, and `PRO`
subscription tiers and a service that could grant access by tier. That model
conflicted with the current product and commercial design: founders should use
the venture-building system without a flat subscription entitlement, while
resource-consuming provider work uses transparent, attributable usage credits.
Journey progression is governed by evidence and phase gates, not a subscription
tier.

The subscription table can also contain historical provider identifiers and
must be considered during account erasure. Deleting the table or its records
without a separate financial-retention and migration review could lose
information needed to recognize a legacy recurring agreement.

## Decision

- Do not sell or enforce product-access tiers through `UserSubscription`.
- Keep credit-ledger usage billing as the commercial model for attributable
  provider usage. A subscription row must never bypass a phase gate, grant a
  feature, or alter the credit multiplier.
- Retire `subscription_service.py` and subscription entitlement logic. The
  compatibility `/billing/subscription` route returns the same usage-based
  payload as `/billing/usage`; it does not create or report a tier.
- Preserve the legacy `UserSubscription` model and existing rows for
  account-erasure safety checks and historical financial retention until a
  separately reviewed retention/migration plan authorizes their removal. This
  is historical record handling, not an active subscription feature.

## Consequences and verification

The billing page states that the product does not sell access through
subscription tiers. `tests/test_subscription_tier_retirement.py` asserts that
the entitlement service is absent while the historical model remains without
feature-tier definitions. The model docstring, usage billing route, and
data-privacy erasure flow reflect this separation. Existing subscription rows
are not migrated, deleted, or changed by this decision.
