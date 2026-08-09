# Authorized Provider Verification Runbook

Repository-controlled prerequisites must have recorded passing evidence for the
exact candidate commit and deployed artifact SHA-256 before this runbook is
used. This runbook does not establish that evidence. The remaining proof
requires an authorized real
provider account and one deliberately approved request; the runbook must not be
used to imply that such a request has already happened.

## Safe readiness diagnostic (no provider call)

From the repository root:

```powershell
Set-Location changepreneurship-backend
$env:FLASK_SKIP_DOTENV = '1'
python provider_readiness.py
```

The command never contacts a provider and never prints credential values. It
reports:

- provider configured/not configured;
- required variable names present/missing;
- selected/default model state;
- pricing configured/not configured;
- provider feature enabled/disabled by the operator safety stop;
- `account_verification_required: true` because no network proof was made;
- the exact next manual action.

Exit code `0` means only that repository-controlled configuration prerequisites
are present. Exit code `2` means the printed prerequisite must be fixed first.

The current paid application path is the Groq-backed metered insights report.
Generic provider clients are not approved live product paths and must fail
closed; a provider failure must never become synthetic success or unmetered
fallback traffic.
Before an authorized call, the operator must independently confirm in the
provider account that the key is active, the configured model is permitted,
quota/billing is available, and the configured EUR-per-million-token rates
match the approved billing source.

## Preconditions for the one authorized real call

1. Record the source commit and `deployed_artifact_identifier` as
   `sha256:<64 lowercase hex>`. Use the deployed image digest when available;
   otherwise hash the exact immutable platform revision. A mutable tag, branch,
   environment alias, or plain revision string is not evidence. For a local
   execution, require `git status --porcelain` to return no output, record the
   output of `git rev-parse HEAD`, and abort if the working tree is not clean.
2. Use an isolated, access-restricted non-production deployment and verify that
   only the designated tester can send traffic during the activation window. If
   exclusive access cannot be enforced, do not remove the safety stop.
3. Use a disposable non-production founder account containing no real founder
   data.
4. Give that account explicit `AI_PROCESSING` consent through the application.
5. Confirm the account has enough prepaid credits for the quote.
6. Ensure `OPERATOR_SAFETY_STOP` contains `ai_provider` while
   configuration/account checks are being performed. Preserve every other
   active stop token, including `stripe_checkout`; do not replace the whole
   value with `ai_provider`. Apply the same intended set to the backend, action
   worker, and notification-reminder worker, restart every affected service,
   and verify the identical set with `flask operator-safety-stop-status` before
   continuing.
7. Inject the provider credential through the protected deployment secret
   store. Never paste it into a shell transcript, issue, evidence file, or
   repository file.
8. Run `python provider_readiness.py` again. Continue only when it exits `0`.
9. Confirm the account/model permission, quota and billing state in the
   provider console. This is the first irreducibly external check.

## Execute exactly one real request

1. Record the UTC start timestamp, exact commit SHA, and the immutable
   `sha256:<64 lowercase hex>` deployed-artifact identifier.
2. Record only the provider (`groq`), configured model name and request type
   (`metered_insights_report`). Do not record the prompt or founder fields.
3. Record that explicit AI consent is present.
4. Before dispatch, record the sanitized billing boundary: hash the persisted
   operation identity into `operation_reference`; record
   `quoted_credit_amount`, `reserved_credit_amount`, and
   `prior_credit_balance`; and verify exactly one reservation equal to the
   approved quote. Never store the raw operation ID.
5. After confirming exclusive tester access, remove only the `ai_provider`
   token from `OPERATOR_SAFETY_STOP` for the controlled test window. Preserve
   every other active stop token on the backend, action worker, and
   notification-reminder worker, then restart/reload every affected service.
   Run `flask operator-safety-stop-status` from each affected runtime and
   continue only when all report the same valid set with `ai_provider` absent
   and every other recorded token preserved.
6. In the application, sign in as the disposable tester and request one AI
   insights report. Use the normal product endpoint/UI; do not call the provider
   SDK directly because that would bypass consent, reservation and settlement.
7. Categorize the result only as one of: success, authentication/permission
   (401/403), quota/rate-limit (429), timeout/network/DNS, provider 5xx,
   malformed/empty response, or local safety/configuration rejection.
8. Record token counts/usage metadata only. Do not copy response text.
9. Verify a credit reservation existed before the provider boundary and verify
   the final settlement or refund. Hash the final immutable ledger/settlement
   identity into `settlement_reference`; record `settled_credit_amount` from the
   final ledger's `billed_credits`, plus `resulting_credit_balance`,
   `provider_invocation_count`, `reservation_count`, and `settlement_count`.
   This one-call procedure requires exactly one provider invocation, one
   reservation, and one final settlement/refund transition for the persisted
   operation. `settled_credit_amount` must be between zero and the reserved
   amount, and the before/after balance difference must equal that settled
   amount. A success requires positive input/output usage and a positive settled
   amount. A provider failure must settle to zero after the full reservation
   refund, must not produce an AI success result, and must not leave a duplicate
   charge.
10. Do not repeat the request in this one-call procedure. Retry/idempotency
    validation requires separate explicit authorization and a separate evidence
    record. The one-call record must keep `retry_attempted: false` and
    `retry_evidence_reference: null`. If a retry is separately approved, it
    must reuse the same hashed `operation_reference`, set `retry_attempted` to
    `true`, include a `sha256:<64 lowercase hex>`
    `retry_evidence_reference`, and prove the cumulative provider invocation,
    reservation, and settlement counts remain exactly one. Never create a
    second paid operation merely to generate retry evidence.
11. Add `ai_provider` back to `OPERATOR_SAFETY_STOP` immediately after the test
    window on every affected service without removing any other active token.
    Restart those services and verify the identical restored set with
    `flask operator-safety-stop-status`. Live activation is a separate action
    permitted only after the external evidence for the exact deployed artifact
    validates successfully and an activation approval is recorded.
12. Revoke or rotate temporary verification credentials. Record only the
    cleanup status, never the key.

The provider call uses a bounded timeout. Required exact-candidate local evidence
includes passing tests for timeout, malformed/empty data, invalid usage,
provider exceptions, consent revocation, owner deletion, price failure,
reservation/settlement failure, locking, idempotent refund and sanitized
logging. Provider-specific account validity, real quota and real network
behavior remain external until the procedure above is performed.

## Evidence

Copy `docs/evidence/provider-verification-template.json` outside the source tree
or into an approved evidence store. Populate it without prompt/response content
or credential material, set `external_proof_performed` to `true` only after the
real call and cleanup, then validate it. Record-format validation does not by
itself approve live activation; activation also requires a successful provider
result, correct settlement, exact-image matching, and separate approval.

```powershell
Set-Location changepreneurship-backend
$TrustedCommitSha = (Read-Host 'Trusted exact candidate commit SHA').Trim()
if ($TrustedCommitSha -cnotmatch '^[0-9a-f]{40}$') { throw 'Invalid commit SHA' }
python validate_external_evidence.py provider C:\approved-evidence\provider.json `
  --expected-commit-sha $TrustedCommitSha `
  --max-age-seconds 86400
```

Obtain the SHA from the trusted release record and independently confirm it is
the clean, frozen candidate required above; never copy it from the evidence
being validated. The example accepts evidence no more than 24 hours old.

Required evidence: exact commit SHA; `deployed_artifact_identifier` formatted
only as `sha256:<64 lowercase hex>`; UTC timestamp; provider; model; request
type; consent present; credits reserved; provider/HTTP result category;
token/usage metadata; settlement/refund result; cleanup/revocation status; and
these billing-integrity fields:

- `operation_reference`: lowercase SHA-256 reference to the persisted operation;
- `quoted_credit_amount`, `reserved_credit_amount`, and
  `settled_credit_amount`, where the settled amount is the final charged
  `billed_credits` after any unused reservation is refunded;
- `prior_credit_balance` and `resulting_credit_balance`;
- `provider_invocation_count`, `reservation_count`, and `settlement_count`;
- `settlement_reference`: lowercase SHA-256 reference to the immutable final
  ledger/settlement record;
- `retry_attempted`; and
- `retry_evidence_reference`, which is `null` when no retry occurred and a
  lowercase SHA-256 reference only for a separately authorized retry proof.

Hash references outside the source tree without recording raw operation,
founder, prompt, response, or provider identifiers. Record validation remains a
format/sanitization check; a successful provider result, correct counts,
correct balance transition, final settlement/refund, exact-artifact match, and
separate activation approval are all required before live activation.

## Credential rotation/revocation

Use `docs/CREDENTIAL_ROTATION_RUNBOOK.md`. During suspected compromise, activate
the AI provider safety stop before rotation, revoke the old key in the provider
console, replace the protected secret, run the no-network diagnostic, then
perform a separately authorized one-request verification before restoring live
traffic.
