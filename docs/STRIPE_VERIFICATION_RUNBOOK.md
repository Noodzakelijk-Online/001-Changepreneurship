# Authorized Stripe Real-Event Verification Runbook

The repository defines locally testable Stripe controls. Treat them as verified
only when passing evidence is recorded for the exact candidate commit and
deployed artifact SHA-256. This runbook does not establish that local evidence.
A real Stripe event is not claimed until this runbook is performed against an
authorized Stripe account.

## Repository contract

- Checkout is Stripe-hosted and one-time (`mode=payment`).
- A `CreditCheckoutIntent` is committed before Stripe is contacted.
- The hosted Session uses a stable idempotency key tied to that intent.
- Amount, currency, credit quantity, Checkout Session, PaymentIntent, Charge,
  and live/test mode are revalidated from durable local state; the browser
  redirect never grants credits. Stripe receives an opaque purchase reference,
  not the internal user ID.
- Only signed webhook events reconcile payment state.
- Completion, delayed success/failure and expiration are monotonic; duplicate
  and out-of-order events cannot double-credit.
- Refunds and disputes are keyed by their semantic Stripe object IDs. Pending
  refunds hold credits, succeeded refunds revoke them permanently, failed or
  canceled refunds release the hold, and dispute balance changes occur only on
  `funds_withdrawn` / `funds_reinstated`. Reversals are capped at the purchase.
- `charge.refunded` is only an aggregate reconciliation signal. Its embedded
  Refund list can be paginated and is never treated as the exhaustive source
  of debit amounts; the semantic `refund.*` events remain required.
- A paid event for an erased owner becomes `RECONCILIATION_REQUIRED`; the
  account is not recreated or credited.
- Keeping `stripe_checkout` in `OPERATOR_SAFETY_STOP` blocks new checkout
  creation while allowing already-paid signed webhooks to reconcile. Add or
  remove only that token; preserve every other active capability stop.
- Ambiguous provider creation remains `CREATING` for reconciliation rather than
  being reported as success.

## Legacy purchase identity gate

After migrating and before starting any web or worker process, run the
provider-free release gate:

```powershell
Set-Location changepreneurship-backend
python -m flask --app src.main backfill-stripe-purchase-identities
```

Exit status `0` means every settled purchase or unresolved legacy payment
obligation has at least one persisted PaymentIntent or Charge routing
identity. A nonzero exit blocks release; it does not contact Stripe or change
the database. For a trusted legacy database, an authorized operator can
perform the resumable repair explicitly:

```powershell
python -m flask --app src.main backfill-stripe-purchase-identities --apply --confirm BACKFILL_STRIPE_PURCHASE_IDENTITIES
python -m flask --app src.main backfill-stripe-purchase-identities
```

Apply mode retrieves each stored Checkout Session, verifies its opaque local
reference, credits, amount, currency, paid state, test/live mode, expanded
PaymentIntent, and latest Charge, then persists only the provider identities.
It emits aggregate counts, never owner or provider identifiers. Production
apply mode requires the authorized live key. A test-mode Session or an unpaid
ambiguous obligation found in a production database remains a release-blocking
operator reconciliation case; normal production validation must not be
weakened and `FLASK_ENV` must not be changed to bypass it. Resolve/expire/refund
that provider-side obligation under incident approval, then rerun the gate.
Never run this repair against an untrusted database or bypass the final
dry-run gate.

## Authorized real-event procedure

Before opening the test window, record the source commit and
`deployed_artifact_identifier` as `sha256:<64 lowercase hex>`. Use the deployed
image digest when available; otherwise hash the exact immutable platform
revision. A mutable tag, branch, environment alias, or plain revision string is
not evidence. For a local execution, require `git status --porcelain` to return
no output, record `git rev-parse HEAD`, and abort if the working tree is not
clean. Use an isolated, access-restricted non-production deployment and verify
that only the designated tester can send traffic; if exclusive access cannot be
enforced, keep checkout stopped.

1. **Mode:** begin in Stripe test mode. Live mode requires a separate release
   authorization; do not use real card data for this proof.
2. **Webhook endpoint:** configure
   `https://YOUR_DOMAIN/api/v1/billing/stripe/webhook` in Stripe Workbench.
3. **Events:** subscribe to `checkout.session.completed`,
   `checkout.session.async_payment_succeeded`,
   `checkout.session.async_payment_failed`, `checkout.session.expired`,
   `refund.created`, `refund.updated`, `refund.failed`, `charge.refunded`,
   `charge.dispute.created`, `charge.dispute.updated`,
   `charge.dispute.closed`, `charge.dispute.funds_withdrawn`, and
   `charge.dispute.funds_reinstated`.
4. **Signing secret:** inject the endpoint signing secret into the protected
   deployment store as `STRIPE_WEBHOOK_SECRET`. Do not record it in evidence.
5. **Safety stop:** keep `stripe_checkout` in `OPERATOR_SAFETY_STOP` while
   verifying configuration. Signed webhooks remain enabled for reconciliation.
   Remove only `stripe_checkout` for the controlled, access-restricted window
   on the backend, action worker, and notification-reminder worker; preserve
   every other active stop token. Restart every affected service, then run
   `flask operator-safety-stop-status` from each affected runtime. Continue only
   when each reports the same valid set with `stripe_checkout` absent and every
   other recorded token preserved.
6. **Test user:** create a disposable founder with no real PII and record its
   starting credit balance.
7. **Checkout initiation:** request a small allowed credit replenishment from
   the product UI. Confirm a durable local checkout intent exists before
   continuing.
8. **Hosted completion:** complete the Stripe-hosted Checkout using Stripe's
   documented test payment method. Never enter card data into Changepreneurship.
9. **Webhook receipt:** observe the application accepting a signed
   `checkout.session.completed` or
   `checkout.session.async_payment_succeeded` event. These are the only
   canonical paid event types permitted in the top-level evidence record.
10. **Signature:** record `webhook_signature_verified: true` only for a request
    that passed Stripe signature verification; do not save the signature header.
11. **Persisted identity:** hash the local checkout-intent identity into
    `checkout_intent_reference` and the Stripe event ID into
    `event_id_reference`; both must be `sha256:<64 lowercase hex>`. Do not store
    raw Stripe, checkout, customer, or founder identifiers.
12. **Credit application:** record `expected_purchased_credits` plus the prior
    and resulting credit balances. Confirm the observed balance delta equals
    the expected purchase and the ledger grants it exactly once.
13. **Duplicate replay:** use Stripe's retry/resend mechanism for the same
    signed event. This is a mandatory launch case: populate the structured
    `idempotency_replay_result` proof and require `outcome: PASS`. Confirm the
    resulting credit balance does not change a second time.
14. **Delayed/out-of-order case:** exercise a delayed method or resend an older
    failure/expiration after a stronger paid event. This is mandatory when
    delayed methods are enabled for launch: populate the structured
    `delayed_or_out_of_order_result` proof and require `outcome: PASS`. Confirm
    terminal paid evidence is not downgraded and no duplicate credit is
    created. If the intended live configuration does not support delayed
    methods, the release owner must classify the case as conditional before the
    window and separately approve its documented risk; an operator cannot make
    that decision while populating evidence.
15. **Reversal lifecycle:** create an authorized partial test refund and verify
    every observed transition for the same Refund ID is idempotent: pending
    creates one hold; succeeded finalizes the reversal without an additional
    debit; failed or canceled releases the hold. Stripe reports cancellation as
    an updated Refund, so validate the status carried by `refund.updated`; do not
    wait for a separate cancellation event. Replay every observed transition
    and confirm it has no additional ledger effect. Where the account supports
    test disputes, verify `funds_withdrawn` and `funds_reinstated` separately;
    workflow-only dispute events must not debit credits. The refund lifecycle is
    a mandatory launch case and requires a passing
    `refund_lifecycle_result.outcome`. A provider-limited dispute-funds case may use
    `NOT_PERFORMED_WITH_APPROVED_RISK` only with a separately approved hashed
    risk-acceptance reference; an unavailable case without that approval blocks
    activation.
16. **Cleanup:** add `stripe_checkout` back to `OPERATOR_SAFETY_STOP` without
    removing any other active token on the backend, action worker, and
    notification-reminder worker. Restart every affected service and verify the
    identical restored set with `flask operator-safety-stop-status` before
    continuing. Expire/remove disposable test resources as appropriate, retain
    the audit/ledger proof required by policy, and rotate/revoke temporary
    verification credentials if they were created solely for this test. Live
    activation is a separate action permitted only after the external evidence
    for the exact deployed artifact validates successfully and an activation
    approval is recorded.

If Stripe accepted Session creation but the application lost the response, do
not create an unrelated replacement intent. Reconcile the existing `CREATING`
record by its stable idempotency key and signed event. For a paid erased-owner
liability, use the approved refund/support reconciliation process; never repair
it by recreating the user or directly editing the credit balance.

## Structured case evidence contract

The four case fields—`idempotency_replay_result`,
`delayed_or_out_of_order_result`, `refund_lifecycle_result`, and
`dispute_funds_result`—are objects with exactly these keys:

- `outcome`
- `reason`
- `evidence_reference`
- `risk_acceptance_reference`
- `event_types`
- `event_references`
- `object_reference`
- `expected_credit_delta`
- `observed_credit_delta`
- `prior_status`
- `resulting_status`
- `prior_credit_balance`
- `resulting_credit_balance`
- `replay_count`
- `replay_result`

For `outcome: PASS` or `outcome: FAIL`, use only canonical event types from the
event family below and provide one corresponding `sha256:<64 lowercase hex>`
entry in `event_references` for every entry in `event_types`. Both
`evidence_reference` and `object_reference` must also be lowercase SHA-256
references; never store raw provider IDs. Record truthful before/after status
and balances, set `observed_credit_delta` to resulting balance minus prior
balance, and record the independently expected delta. Set `replay_count` to at
least `2` and `replay_result` to `PASS` or `FAIL`. A case may have a passing
`outcome` only when its replay result passes and its observed delta equals its
expected delta. A passing case keeps `reason` and
`risk_acceptance_reference` null. A failing case requires a non-empty sanitized
`reason`, keeps `risk_acceptance_reference` null, and records the real mismatch.
Use `outcome: FAIL` to preserve a truthful mismatch; never change failed
evidence to a skip.

Canonical case event families are:

- idempotency replay: `checkout.session.completed` or
  `checkout.session.async_payment_succeeded`;
- delayed/out-of-order: `checkout.session.completed`,
  `checkout.session.async_payment_succeeded`,
  `checkout.session.async_payment_failed`, or `checkout.session.expired`;
- refund lifecycle: `refund.created`, `refund.updated`, `refund.failed`, or
  `charge.refunded` (the aggregate signal never replaces semantic Refund
  events); and
- dispute funds: `charge.dispute.created`, `charge.dispute.updated`,
  `charge.dispute.closed`, `charge.dispute.funds_withdrawn`, or
  `charge.dispute.funds_reinstated`.

A passing idempotency case must include the exact top-level event hash, reuse
the exact top-level checkout-intent hash as its object reference, and match the
expected purchased-credit delta. A delayed/out-of-order case must reuse that
same checkout-intent hash; a passing result must pair at least one paid event
with an older failure/expiration reference and show zero additional credit
delta. A passing refund case must include `refund.created`
plus a terminal/update event with at least two distinct event references. A
passing dispute case must include a workflow event plus both
`charge.dispute.funds_withdrawn` and
`charge.dispute.funds_reinstated`, use at least three distinct event references,
and show zero net credit delta.

`outcome: NOT_PERFORMED_WITH_APPROVED_RISK` is allowed only for a case that was
classified as conditional before the window and could not be exercised. It
requires a non-empty sanitized `reason` and a separately approved
`risk_acceptance_reference` formatted as `sha256:<64 lowercase hex>`. Keep all
proof-only fields at the template's empty/null values; never fabricate event,
object, status, balance, delta, or replay proof for a skipped case. Any `FAIL`,
an unapproved skip, or a non-passing mandatory case blocks live activation.

## Evidence

Copy `docs/evidence/stripe-verification-template.json` outside the source tree
or into an approved evidence store and populate the copy. Required fields are:
exact commit SHA; `deployed_artifact_identifier` formatted as
`sha256:<64 lowercase hex>` only; Stripe mode; a top-level paid event type of
`checkout.session.completed` or
`checkout.session.async_payment_succeeded`; SHA-256 event and checkout-intent
references; signature result; `expected_purchased_credits`; prior/resulting
credit balances;
`idempotency_replay_result`; `delayed_or_out_of_order_result`;
`refund_lifecycle_result`; `dispute_funds_result`; UTC timestamp; and cleanup
result. Each case object must follow the structured contract above. The record
intentionally contains no raw Checkout Session, PaymentIntent, Charge, Refund,
Dispute, event, or local intent ID; card data; client/payment secret; raw signing
header; signing secret; or unnecessary PII. Never populate or commit the
repository template.

Validate the sanitized record:

```powershell
Set-Location changepreneurship-backend
$TrustedCommitSha = (Read-Host 'Trusted exact candidate commit SHA').Trim()
if ($TrustedCommitSha -cnotmatch '^[0-9a-f]{40}$') { throw 'Invalid commit SHA' }
python validate_external_evidence.py stripe C:\approved-evidence\stripe.json `
  --expected-commit-sha $TrustedCommitSha `
  --max-age-seconds 86400
```

Obtain the SHA from the trusted release record and independently confirm it is
the clean, frozen candidate required above; never copy it from the evidence
being validated. The example accepts evidence no more than 24 hours old.

After a genuine signed canonical paid event is received, record every required
structured result and complete cleanup. Set `external_proof_performed` to
`true` only then and run the validator. Do not approve live activation unless:

- validation passes for the exact deployed SHA-256 artifact;
- webhook signature verification and the top-level purchased-credit delta pass;
- every mandatory case has `outcome: PASS`;
- no case has `outcome: FAIL`;
- every `NOT_PERFORMED_WITH_APPROVED_RISK` case was conditional before the
  window and carries its separate approved SHA-256 risk reference;
- customer communication and refund/support ownership are approved; and
- a separate activation approval is recorded.

Record validation alone never converts a failed or skipped case into activation
approval.
