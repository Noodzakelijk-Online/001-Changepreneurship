# Test-quality spot audit — 2026-10-15

Issue: [#75](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/75)

## Method

Reviewed 20 tests from the full Phase 1–7 journey, phase gates and persistence,
credits, action authorization/execution, AI context, privacy deletion, and
benchmark consent. For each, checked whether a reviewer can identify the
behavioral failure from the setup and assertions. This is a test-quality
review, not a claim that each selected test passed in the full suite; see the
regression run separately.

## Sample and disposition

| # | Test | Failure the test would catch | Review |
|---:|---|---|---|
| 1 | `test_phase3_validation_gaps_are_system_hypotheses` (`test_phase_assumption_provenance.py`) | Phase 3 gaps are not persisted as sourced hypotheses or repeated assumptions lose provenance. | Meaningful state/provenance assertions. |
| 2 | `test_new_user_complete_flow` (`test_e2e.py`) | A founder cannot complete the real phase 1–7 gate chain, including the Phase 5–7 deliverable path, or the dashboard reports the wrong completed state. | Meaningful end-to-end gates, saved outputs, and final journey assertions. |
| 3 | `test_phase_gate_response_fails_closed_when_evaluation_is_unavailable` (`test_phase_assumption_provenance.py`) | Gate evaluator failure is reported as a pass or hidden as a successful evaluation. | Meaningful fail-closed contract assertion. |
| 4 | `test_repeated_phase_submit_upserts_instead_of_appending` (`test_assessment_collection_hardening.py`) | A second submission duplicates a phase assessment instead of updating its existing response. | Meaningful API/persistence behavior assertion. |
| 5 | `test_billed_credits_matches_ceo_worked_examples` (`test_credit_service.py`) | Credit conversion drifts from the CEO pricing examples. | Meaningful explicit business-rule examples. |
| 6 | `test_invalid_cost_does_not_create_or_mutate_a_credit_account` (`test_credit_service.py`) | Invalid/non-finite input creates or changes a financial account before rejection. | Meaningful side-effect assertion. |
| 7 | `test_charge_blocks_when_balance_insufficient_and_does_not_deduct` (`test_credit_service.py`) | Insufficient balance is charged or a ledger receipt is written despite rejection. | Meaningful balance/ledger assertions. |
| 8 | `test_charge_blocks_when_monthly_cap_reached_even_with_balance` (`test_credit_service.py`) | A large balance bypasses an already-reached spending cap. | Meaningful policy and no-mutation assertions. |
| 9 | `test_refund_is_not_double_spendable` (`test_credit_service.py`) | Repeating a refund creates duplicate spendable credits. | Meaningful idempotency/balance assertion. |
| 10 | `test_canonical_context_failure_blocks_cache_billing_and_provider` (`test_insights_provider_failure.py`) | Missing canonical founder context still permits a cache hit, provider call, or credit side effect. | Meaningful fail-closed and no-side-effect assertions. |
| 11 | `test_action_mutation_gates_are_owner_scoped` (`test_action_authorization.py`) | Another user can approve, execute, or write outcomes for an owner’s action. | Meaningful cross-user API and unchanged-state assertions. |
| 12 | `test_cancel_route_is_owner_scoped_and_stops_only_open_actions` (`test_action_authorization.py`) | Unauthorized users cancel actions, or terminal actions are changed by cancellation. | Meaningful authorization/state-transition assertions. |
| 13 | `test_outcome_evidence_failure_rolls_back_action` (`test_action_authorization.py`) | Evidence persistence fails but the action still commits a success outcome. | Meaningful transaction rollback assertion. |
| 14 | `test_outcome_projection_failure_rolls_back_action_and_evidence` (`test_action_authorization.py`) | Projection failure leaves a partial action/evidence write. | Meaningful transaction boundary assertion. |
| 15 | `test_approval_is_inert_and_execute_enqueues_live_action_once` (`test_action_authorization.py`) | Approval dispatches externally, or explicit execution is not durably/idempotently queued. | Meaningful boundary and queue assertions. |
| 16 | `test_no_connection_blocks_with_missing_connection` (`test_action_execution_policy.py`) | A live external action is allowed without a connected account. | Meaningful execution-policy contract assertion. |
| 17 | `test_missing_outreach_consent_blocks_live_execution` (`test_action_execution_policy.py`) | Live outreach proceeds without current outreach consent. | Meaningful consent and execution-mode assertions. |
| 18 | `test_ai_context_builder_checks_locked_sensitive_consent_before_reads` (`test_ai_context_consent.py`) | Sensitive founder context is read when consent is absent or the consent lock is not acquired first. | Meaningful read-order and no-sensitive-read assertions. |
| 19 | `test_privacy_delete_purges_every_mapped_user_owned_model_and_child_rows` (`test_privacy.py`) | Account erasure leaves mapped user-owned records or child evidence behind. | Meaningful end-to-end database purge assertion. |
| 20 | `test_record_outcome_skips_aggregate_write_without_consent` (`test_benchmark_consent.py`) | An outcome is contributed to benchmark aggregates without sharing consent. | Meaningful no-write contract assertion. |

## Result

All 20 sampled tests have a specific, reviewer-visible failure criterion and
assert behavior, persisted state, or side effects rather than merely asserting
that a helper was called. No sampled test was deleted or changed. This spot
sample does not establish coverage of every route or invariant. The AI
guardrail call-site gap remains tracked separately in the CEO-spec audit. The
sample predates the longitudinal outcome APIs and does not assess their test
quality; see the updated CEO-spec audit for their focused and full-suite test
results and remaining acceptance gaps.

## Scope limitation

This cross-sprint sample covers Sprint 1's real Phase 1–7 journey, Sprint 2's
credit rules, Sprint 3's approved/live action boundaries, Sprint 4's canonical
AI-context/provider boundary, Sprint 5's consent and privacy controls, Sprint
6's persistence and regression invariants, and Sprint 7's sensitive-context
consent boundary. Sprint 7 attribution is corroborated by the `S7-1` comments
in the AI-context/evidence code and the `S7-03` scope in the Phase 6 document
architecture decision. `SPRINT_TASKS.md` itself currently documents Sprints
1–6 only, so that file is not the source for Sprint 7 attribution.

The CEO-spec audit also records a separate 18-backend/2-frontend focused test
run; that execution evidence is not this S0-10 quality sample and does not
replace the sample dispositions above.

## Supplemental current-domain sample — 2026-10-17

To cover high-risk work added after the original sample, I reviewed these 20
recent tests against the same question: can a reviewer state the concrete
regression that the assertions would catch?

| # | Test | Failure the test would catch | Review |
|---:|---|---|---|
| 1 | `test_financial_records_are_source_labelled_owner_scoped_and_summarized` (`test_vos_financial_records.py`) | Financial entries leak across owners, lose source/basis labels, or combine forecast and actual counts. | Meaningful API, isolation, and summary assertions. |
| 2 | `test_financial_corrections_append_a_successor_without_mutating_source` | A correction overwrites history or permits multiple successors. | Meaningful append-only and conflict assertions. |
| 3 | `test_financial_record_rejects_ambiguous_or_malformed_money_and_periods` | Invalid currency, amount, period, basis, or unit is accepted or persisted. | Meaningful rejection plus no-row assertion. |
| 4 | `test_financial_correction_cannot_cross_owner_boundary` | One founder can supersede another founder's financial record. | Meaningful 404 and unchanged-row assertions. |
| 5 | `test_runway_is_explicitly_recorded_in_months` | A runway amount is accepted without the required MONTHS unit across supported bases. | Meaningful parametrized contract assertion. |
| 6 | `test_outcome_records_are_owner_exportable_and_keep_evidence_provenance` (`test_longitudinal_outcome_models.py`) | Outcome records lose provenance or are omitted from the owner's privacy export. | Meaningful serialized-field and export-resource assertions. |
| 7 | `test_outcome_constraints_reject_unverifiable_claims_and_duplicate_checkpoints` | Duplicate checkpoints or unsupported verification claims bypass database constraints. | Meaningful expected-integrity-failure assertions. |
| 8 | `test_insolvency_event_corrections_allow_only_one_successor` | More than one correction can branch from an immutable sensitive event. | Meaningful database uniqueness assertion. |
| 9 | `test_account_erasure_removes_all_longitudinal_outcome_records` | Account deletion leaves outcome, follow-up, response, or insolvency rows behind. | Meaningful end-to-end erasure state assertions. |
| 10 | `test_follow_up_consent_is_separate_and_revocation_cancels_pending_checkpoints` | Follow-up consent silently grants aggregate consent, or revocation leaves reminders active. | Meaningful consent-state and cancellation assertions. |
| 11 | `test_outcome_capture_requires_consent_and_is_owner_scoped_and_idempotent` | Snapshot capture proceeds without consent, duplicates on replay, or is readable by another owner. | Meaningful no-write, replay, conflict, and cross-owner assertions. |
| 12 | `test_outcome_follow_up_response_is_consent_gated_owner_scoped_and_immutable` | A response can be changed, replayed inconsistently, or written/read by another owner. | Meaningful lifecycle, replay, conflict, and isolation assertions. |
| 13 | `test_longitudinal_kpis_report_consent_coverage_unknowns_and_sources` (`test_longitudinal_outcome_metrics.py`) | Nonresponse is imputed as failure/success, revoked consent is counted, or self-report is conflated with platform observation. | Meaningful denominator, bounds, and source-separated assertions. |
| 14 | `test_prevented_harm_capture_requires_owner_warning_and_completed_action` | A prevented-harm claim is counted without the owner's warning and completed safer action. | Meaningful eligibility, ownership, and state assertions. |
| 15 | `test_each_macro_dimension_is_scored_from_its_canonical_component_mapping` (`test_macro_dimension_scoring.py`) | A macro score has no canonical source record, provenance, confidence, or rule version. | Meaningful parametrized mapping and source-identity assertions. |
| 16 | `test_evidence_quality_uses_the_existing_source_strength_weights` | Evidence quality drifts from the established evidence-strength weights. | Meaningful expected score and source provenance assertions. |
| 17 | `test_evidence_quality_is_not_an_alias_for_health_energy` | Evidence strength overwrites or is reported as founder health/energy. | Meaningful separate-dimension serialization assertion. |
| 18 | `test_empty_or_default_component_records_remain_unassessed` | Default/unknown component rows become false zero scores or blockers. | Meaningful missing-data contract assertion. |
| 19 | `test_deferred_or_not_applicable_components_do_not_dilute_coverage_score` | Excluded components reduce another dimension's coverage or appear as sources. | Meaningful denominator and provenance assertions. |
| 20 | `test_specific_cohort_is_insufficient_until_twenty_and_hides_peer_values` (`test_benchmark_confidence_tiers.py`) | A specific-cohort peer metric is disclosed below its confidence threshold. | Meaningful privacy threshold and hidden-value assertion. |

All 20 sampled test functions have concrete failure conditions and assert
observable behavior, persisted state, provenance, or privacy boundaries. The
covering focused run (including neighboring cases in those modules) passed
**48 tests, 0 failed**; this execution is recorded separately from the manual
quality review. No sampled test was removed or edited as part of this review.
The sample still does not certify every test or establish PostgreSQL, hosted
CI, legal/privacy, or live-founder acceptance.
