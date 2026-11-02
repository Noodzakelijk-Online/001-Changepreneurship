# Meaningful Action Outcome (MAO) metric

The business plan defines a MAO as an approved venture action that is actually
executed, produces a verifiable status or response, and changes the venture
record. Its initial target is at least 40% of activated users (Business Plan
§§9.5, 12.2, 15.3–15.4).

## Operational cohort and calculation

- **Activation denominator:** unique users with current `CATEGORY_OUTCOME_AGGREGATE`
  consent who explicitly approved an action generated from Venture State. The
  action must carry the server-created `derived_from_venture_state` marker and
  source version, and its audit trail must record approval by that action's
  owner. This is the product event used for “accepts the route and prepares an
  action.”
- **Currently measurable MAO numerator:** a denominator user with at least one
  matching action that is `OUTCOME_RECORDED`, has an execution timestamp, is
  non-mock and uses `EMAIL_SMTP`; a server-side `EmailSendLog` for the same
  action and owner records `SENT` with `sent_at`; and a corresponding
  `OutreachRecord` records `SENT` with the same action and owner.
- **Rate and unknowns:** the numerator is unique users with this platform-
  observed status; the denominator is unique consented activated users. The
  lower bound is numerator / denominator. Users without this linked proof are
  reported as not platform-observed and remain unknown, not failures. The
  upper bound is therefore 1.0 until broader outcome observability exists.
- **Target assessment:** `LOWER_BOUND_MEETS_TARGET` only when the observed lower
  bound is at least 40%; otherwise the result is indeterminate, not “failed.”
- **Reporting window:** all retained records. The business plan does not
  specify a rolling measurement window.

The report does not use client-supplied `outcome_data` or `result_data` as
verification. It does not count manual actions, other channels, self-reported
replies, or an email without its linked venture record as a verified outcome.
An SMTP `SENT` record verifies acceptance by the configured SMTP server; it
does not prove the recipient read or replied to the message, nor that
Changepreneurship caused an outcome.

## Privacy and access

`GET /api/v1/metrics/platform-mao` is authenticated and fails closed unless
the signed-in numeric account ID appears in the deployment's
`MAO_REPORT_USER_IDS` comma-separated allowlist. No owner ID is set by default.
The report uses only users whose latest aggregate-impact consent is granted,
returns no individual identifiers, and suppresses cohort counts/rates below
five consented activated users.

The service currently measures only the server-observable SMTP subset. Broader
channel receipts and trusted customer-response ingestion are still needed
before the report can be described as a complete measure of all qualifying
venture actions.
