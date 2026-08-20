# Independent Non-Technical User Validation Protocol

Only a genuine independent non-technical person can perform this protocol.
Automated tests, developer walkthroughs and Codex/persona simulations can
prepare it but cannot satisfy that proof. The PDF phase is **Not applicable**
solely under the approved independent-human exclusion; this protocol defines
the evidence required if that excluded external activity is later authorized.

## Tester setup

Give the tester only:

- the approved test-environment URL;
- a statement that they are evaluating whether the product explains itself;
- permission to stop if they are uncomfortable or think data is real;
- sanitized workspace/team fixtures for the required role-boundary task;
- an approved provider-unavailable state that the tester can encounter without
  a real provider charge or secret;
- this task list, without repository terminology or expected answers.

Use a disposable environment/account. Do not preload developer explanations.
The facilitator may observe silently and record time/errors, but must not teach
the workflow. If the tester asks for help, record that help was needed before
answering.

## Plain-language tester script

Tell the tester:

> Imagine you are exploring whether this product can help you think through a
> new venture. Please use it as you naturally would. Say what you expect before
> important clicks and tell us whenever something is confusing, surprising or
> looks more complete than it really is. There are no right answers and we are
> testing the product, not you.

Ask them, without hints about where controls live, to:

1. Create an account and sign in.
2. Complete whatever first-run setup the product asks for.
3. Start the assessment and explain what they think the phases/progress mean.
4. Enter a small amount of disposable test content, save, leave the assessment,
   return, and confirm they can resume.
5. Identify any blocker or next action and explain what they think it means.
6. Find an evidence/confidence indicator and explain, in their own words, what
   it does and does not prove.
7. Visit AI insights, distinguish AI-backed behavior from deterministic product
   behavior, and use the prepared provider-unavailable state. Explain what that
   state means without being told the expected interpretation.
8. Use the dashboard and identify what they would do next.
9. Open an external action, review it before approval, and explain whether the
   product says it is pending, manual, approved, sent, or completed. Do not
   actually send a real external action for this usability test.
10. Create or inspect a notification/reminder and find its current state.
11. Join or switch to the provided sanitized workspace/team fixture and explain
    what they believe their role permits.
12. Find privacy controls and export their disposable account data.
13. Find account deletion, explain what they think is irreversible, then delete
    only the disposable account if the facilitator has approved this test step.
14. Find help/troubleshooting without being told where it is.
15. Change language where available and note any place where the language
    control or mixed-language scope is confusing.
16. Repeat the critical navigation/save/resume/dashboard/help tasks on a mobile
    viewport/device and report anything they cannot comfortably use.

Do not ask leading questions such as “Was the fallback label clear?” Ask “What
do you think happened?” and “What would you do next?”

All 16 tasks are required. If the workspace fixture or provider-unavailable
state is absent or unusable, record the affected task as not completed. An
incomplete or failed protocol leaves the external proof unaccepted and
unclaimed. Do not omit or mark an individual protocol task not applicable. The
PDF phase remains **Not applicable** solely under the approved
independent-human exclusion.

## Result form

For every task, record:

| Field | Value |
| --- | --- |
| Task attempted | |
| Completed without assistance | yes / no |
| Time taken | |
| Confusing text | |
| Misleading state | |
| Missing explanation | |
| Unexpected error | |
| Needed developer assistance | yes / no |
| Severity | blocker / high / medium / low / none |
| Screenshot/evidence reference | sanitized reference only |
| Tester recommendation | |

The facilitator also records the exact 40-character lowercase `commit_sha` for
the tested deployment, environment identifier, UTC timestamp, tester
identifier/pseudonym, whether the tester is genuinely independent and
non-technical, and a final free-text recommendation. Keep `commit_sha` null in
the repository's unperformed template; populate it only after the protocol was
actually performed against that exact commit. The
[machine-readable result template](evidence/non-technical-user-result-template.json)
preallocates the exact 16 task numbers and result fields expected by the
fail-closed evidence validator. Fill those entries in place; do not remove
tasks, mark them not applicable, or add free-form fields that could bypass the
shared sanitization contract.

## Acceptance criteria

The independent result is acceptable only when all critical criteria hold:

- no demo/test state is mistaken for production;
- no deterministic fallback is mistaken for a real AI/provider result;
- no external/manual action appears completed before the human/provider has
  actually completed it;
- the tester can identify the next action on the core path;
- the tester can recover from a failed save/request without developer
  intervention;
- privacy export and deletion controls can be found and understood;
- irreversible actions are clearly recognized before confirmation;
- registration → onboarding → assessment save/resume → deterministic
  recommendation → dashboard completes without developer intervention;
- provider-unavailable behavior is understood as unavailable/no real AI result;
- workspace switching and role boundaries are understood without attempting an
  unauthorized action;
- evidence/confidence indicators are not interpreted as proof stronger than
  their stated source;
- mobile navigation and the critical path remain usable;
- help/troubleshooting can be discovered without repository knowledge.

Any blocker/high failure on a critical criterion leaves the individual external
result unaccepted and unclaimed. Developer assistance on a critical-path task
also means that result is not passing. Neither outcome changes the PDF phase's
**Not applicable** classification; that classification exists solely because of
the approved independent-human exclusion.

## Validate the sanitized result

Copy the template to an approved evidence store outside the source tree, fill
all 16 task entries truthfully, and set `external_proof_performed` to `true`
only after the genuine independent session is complete. From the clean, frozen
candidate checkout, run:

```powershell
Set-Location changepreneurship-backend
$TrustedCommitSha = (Read-Host 'Trusted exact candidate commit SHA').Trim()
if ($TrustedCommitSha -cnotmatch '^[0-9a-f]{40}$') { throw 'Invalid commit SHA' }
python validate_external_evidence.py non_technical_user C:\approved-evidence\non-technical-user.json `
  --expected-commit-sha $TrustedCommitSha `
  --max-age-seconds 86400
```

Obtain the SHA from the trusted release record and independently confirm it is
the clean, frozen candidate; never copy it from the evidence being validated.
The example accepts evidence no more than 24 hours old. A passing command checks
schema, sanitization, internal consistency, candidate binding and freshness; it
does not independently prove the tester's identity, independence, observations
or provenance.

## Remediation loop

1. Collect the independent tester's original results without editing them into
   expected answers.
2. Convert each repository-controlled failure into a minimal reproducible issue
   with sanitized evidence.
3. Fix repository-controlled failures.
4. Rerun relevant automated/backend/frontend/browser/accessibility checks.
5. Ask the same independent tester (or another qualifying tester) to repeat only
   failed tasks, without coaching them through the fix.
6. Record the final independent result and preserve the earlier failed result as
   history.

The independent-human result remains externally unclaimed until this protocol
has been performed by a genuine independent non-technical tester and the
sanitized record has passed validation against trusted commit and freshness
context.
