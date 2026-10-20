# Longitudinal Venture Outcome System — design spike

Status: partial implementation; consent-gated baseline capture, owner-scoped
series history, checkpoint scheduling, in-app reminders, founder responses,
and an aggregate calculator for activation/prevented-harm metrics exist. The
CEO headline ten-year bankruptcy/insolvency-reduction KPI is not computable
from the current calculator, its denominator/comparator is not established,
and no authorized operator reporting path is available. Do not infer a
bankruptcy reduction from nonresponse or unobserved status.

Source: `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`, §6.4 and its outcome
measurement sections (activation levels, KPI formulas, follow-up cadence,
survey principles, and limitations). This spike translates that product source
into a safe implementation boundary; it is not legal or statistical approval.

## Purpose and guardrails

Measure whether people make better, safer venture decisions over time—not only
whether they start a company. A responsible delay, pivot, or stop must not be
counted as a failed outcome. Separate observed platform events from self-report,
connected-account evidence, and public-record matches. Do not claim that the
product caused an outcome from an association alone.

Sensitive follow-up answers must be optional, purpose-specific, and collected
only after the user sees a clear explanation. Prefer bounded ranges and short
choices; make narrative fields optional and warn users not to include details
they do not want retained. Do not infer personal debt, wellbeing, bankruptcy,
or closure reasons from activity or third-party data. Do not connect accounting,
email, calendar, or public-record sources as part of this system without a
separate permission and source-specific review.

## Proposed measurement definitions

### Entrepreneurial activation

The CEO source defines levels 0–8. Only Level 4+ counts in the headline
activation numerator: a first external commitment, formal launch/registration,
revenue/funding/delivery, 12+ months of sustained activity, or a sustainable
venture. Idea ownership and assessment completion do not count as activation.

`Activation rate at horizon H = eligible cohort members with a confirmed
Level 4+ outcome by H / eligible cohort members invited into a route.`

Report the invitation/assessment cohort and denominator rule, horizon, response
coverage, and evidence source. Do not silently replace nonresponders with
non-entrepreneurs. Distinguish “not active”, “responsible non-start”, “unknown /
no response”, and “not applicable”.

### Venture survival and financial harm

Use mutually exclusive venture status at each checkpoint: active, paused,
pivoted, closed responsibly, closed with loss/debt, sold/merged, or unknown.
Formal insolvency/bankruptcy is a separately confirmed event, not inferred from
closure. Report one-, three-, five-, and ten-year survival only for ventures
whose eligible start date and follow-up horizon are known; always show
follow-up coverage and censoring/unknown counts. A responsible stop is not a
survival failure.

`10-year formal insolvency rate = eligible launched ventures with a confirmed
formal insolvency event by year 10 / eligible launched ventures with an
observable 10-year outcome.`

Also report closure-with-debt, closure-without-debt, active-but-strained,
responsible-stop, founder-reported harm, and active status separately. Do not
collapse these into a single failure score.

### Prevented harm (internal leading indicator)

The CEO source defines this as users who avoided a flagged high-risk action and
completed a safer alternative divided by users who triggered a serious risk
warning. The initial implementation must require a recorded serious warning,
the user's explicit confirmation of the safer alternative, and an auditable
link to the relevant action/warning. Report “self-reported prevented harm”
separately from system-observed blocked actions. This is not causal proof.

## Follow-up schedule

Use one idempotent due item per user/venture and checkpoint: 30 days, 90 days,
6 months, 1 year, 2 years, 3 years, 5 years, 7 years, and 10 years. Early
check-ins are brief re-entry/status checks; later surveys may include expanded
outcome choices. Insolvency reporting is available only in the 10-year
check-in and only after its separate optional consent. Ask only questions
relevant to the venture's current status. Do not send email by default: create
an in-product reminder only when notifications are enabled; channel expansion
needs separate authorization.

Every due item needs `scheduled_for`, `sent_at` (nullable), `completed_at`
(nullable), `status`, `attempt_count`, `last_error_code` (non-sensitive), and a
unique `(venture_id, checkpoint)` key. The scheduler must be safe to rerun,
bounded, observable, and must not duplicate reminders or expose answers in
logs. A missed checkpoint stays missed/unknown; it is not fabricated later.

## Proposed data model

- `VentureOutcomeFollowUp`: owner/venture reference, checkpoint, schedule and
  delivery state, survey/schema version, and idempotency key. Owner-scoped and
  deletable with the account/venture under existing retention rules.
- `VentureOutcomeSnapshot`: one response per checkpoint, status and activation
  level, bounded revenue/funding/customer/debt ranges, registration/launch
  flags, decision-quality answers, optional usefulness feedback, source
  (`SELF_REPORTED`, `PLATFORM_EVENT`, `CONNECTED_SOURCE`, `PUBLIC_RECORD`),
  source timestamp, and verification state. Store sensitive fields separately
  from public/benchmark aggregates and never in ordinary logs.
- `VentureOutcomeEvent`: append-only, minimally identifying formal outcome
  events (for example closure or confirmed insolvency) with source/provenance,
  correction/supersession linkage, and access restrictions. Do not make a hash
  of user identity the only protection: longitudinal linkage is intentional
  while outcomes remain attributable to the user's venture.
- Aggregate tables/materialized views are downstream, consent-aware products;
  they must not contain `user_id`, direct identifiers, free text, or small-cell
  disclosures. Keep aggregation separate from the owner-linked source records.

## Consent, access, and retention gates

Keep distinct consent purposes and text versions for in-product follow-up,
aggregate reporting, and the optional insolvency self-report. Withdrawal stops
the consented future processing; it does not itself define record deletion or
retention. Deletion, retention, correction, and already-published aggregate
treatment still require an approved retention policy and privacy review.
Connected sources remain off unless explicitly authorized per source and
field.

Use existing owner-scoped API conventions, account export/deletion plumbing,
append-only consent evidence, and rate limiting. Authorize staff access to
individual responses narrowly; analytics users receive aggregates only. Audit
administrative access. Keep data minimization, access, retention periods,
regional handling, subprocessors, and legal basis as launch gates—not assumed
resolved by code.

## Rollout and acceptance sequence

1. Confirm the eligible cohort, Level 4 evidence rules, status choices,
   survey wording, retention, and contact channel. (Data/measure definition
   remains open for the ten-year rate.)
2. Add nullable schema and owner-scoped model/service tests; verify forward and
   downgrade migration behavior against isolated SQLite and PostgreSQL.
   (SQLite migration and capture tests exist locally; PostgreSQL rehearsal is
   still open.)
3. Implement opt-in capture and user review/export/deletion before reminders.
   (Owner export/account deletion and optional capture exist locally; operator
   review remains open.)
4. Add idempotent reminder scheduling with a dry-run mode, then verify one
   synthetic cohort end-to-end without contacting real users.
5. Add aggregate calculations only after source/provenance, missingness,
   minimum-cell, and consent rules are tested.
6. Publish KPI views only with denominator, response coverage, evidence source,
   confidence/maturity limitations, and no unsupported causal claims.

This spike satisfies the recommended design-first step in issue #63. A local
schema foundation exists for exit snapshots, follow-up schedules and
responses, and provenance-labelled insolvency/bankruptcy events. An owner-
scoped API accepts a bounded self-reported baseline only after explicit
follow-up consent, stores a hashed idempotency key, and creates the nine
configured checkpoint rows in the same transaction. Activation eligibility is
not accepted from client input. Separate, append-only consent preferences for
in-product follow-up, aggregate impact reporting, and the optional 10-year
insolvency self-report are available in the bilingual privacy settings; all
default to off. The insolvency choice is not requested or accepted without its
separate consent, is restricted to the 10-year checkpoint, and is stored as a
bounded self-report. A positive event creates an unverified
`BankruptcyInsolvencyRecord`; “no known event”, “unknown”, and “prefer not to
say” are distinct response values and never create an event record. An optional
event date is checked for valid ISO format and cannot be in the future. This
capture does not verify formal status or support a ten-year incidence rate:
there is still no authoritative venture launch date/cohort definition, and the
existing ten-year schedule is anchored to the user's baseline rather than a
verified launch date. The field is excluded from KPI claims until those
definitions and mature observations exist. Revoking follow-up consent cancels
pending checkpoints and in-app reminders in the same transaction.
The reminder worker rechecks current consent and owner/checkpoint linkage under
the owner lock immediately before emitting a notification, then marks a
delivered checkpoint due. An owner-scoped response endpoint now stores one
bounded self-reported response per due checkpoint, allows identical retries,
rejects changed resubmissions, and marks the checkpoint completed atomically.
An aggregate-only calculator now reports activation-rate coverage and bounds,
plus prevented-harm counts/rates, for users with the separate aggregate-sharing
consent. Nonresponse remains unknown; self-reported and platform-observed
sources are separated. Prevented-harm capture requires an owner-linked
hard-blocker warning, the owner's confirmation that they did not proceed with
the warned action, and an owner-linked safer action in a completed state. The
current capture path is self-reported; platform-observed claims are not
generated yet. The calculations have no public report endpoint or UI yet. No
email or external notification is sent.
Connected sources and external contact remain disabled. The remaining
product/privacy decisions, PostgreSQL rehearsal, and legal review are still
launch gates.
