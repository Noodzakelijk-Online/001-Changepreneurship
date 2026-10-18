"""Consent-scoped, coverage-aware calculations for longitudinal impact KPIs."""
from __future__ import annotations

from sqlalchemy import func

from src.models.assessment import Assessment, db
from src.models.data_consent_log import CATEGORY_OUTCOME_AGGREGATE, DataConsentLog
from src.models.founder_profile import FounderReadinessProfile
from src.models.mvp_metrics import HardBlockerMetric, PreventedHarmRecord
from src.models.venture_outcomes import ExitSnapshotRecord, OutcomeFollowUpResponse


class LongitudinalOutcomeMetricsService:
    """Return aggregate-only metrics, never owner-level outcome data."""

    @staticmethod
    def _aggregate_consent_user_ids() -> set[int]:
        latest = (
            db.session.query(
                DataConsentLog.user_id.label("user_id"),
                func.max(DataConsentLog.id).label("latest_id"),
            )
            .filter(DataConsentLog.data_category == CATEGORY_OUTCOME_AGGREGATE)
            .group_by(DataConsentLog.user_id)
            .subquery()
        )
        return {
            row[0]
            for row in db.session.query(DataConsentLog.user_id)
            .join(latest, DataConsentLog.id == latest.c.latest_id)
            .filter(DataConsentLog.consent_given.is_(True))
            .all()
        }

    @staticmethod
    def _eligible_user_ids() -> set[int]:
        """Phase-one assessment completed and a current route profile exists."""
        return {
            row[0]
            for row in db.session.query(Assessment.user_id)
            .join(
                FounderReadinessProfile,
                FounderReadinessProfile.user_id == Assessment.user_id,
            )
            .filter(
                Assessment.phase_id == "self_discovery",
                Assessment.is_completed.is_(True),
                FounderReadinessProfile.is_latest.is_(True),
                FounderReadinessProfile.invalidated_at.is_(None),
                FounderReadinessProfile.recommended_route.isnot(None),
                FounderReadinessProfile.recommended_route != "",
            )
            .distinct()
            .all()
        }

    def calculate(self) -> dict:
        """Compute provisional, consent-scoped metrics with nonresponse explicit.

        Self-reported outcomes are not promoted to verified evidence. Rates are
        accompanied by response coverage and lower/upper bounds so nonresponse
        is never silently classified as failure or success.
        """
        consented = self._aggregate_consent_user_ids()
        eligible = self._eligible_user_ids() & consented

        snapshots = ExitSnapshotRecord.query.filter(
            ExitSnapshotRecord.user_id.in_(eligible or {-1})
        ).all()
        responses = OutcomeFollowUpResponse.query.filter(
            OutcomeFollowUpResponse.user_id.in_(eligible or {-1})
        ).all()
        observed_ids = {
            row.user_id for row in snapshots if row.activation_level is not None
        }
        observed_ids.update(
            row.user_id
            for row in responses
            if row.activation_level is not None
            or row.first_external_commitment is not None
            or row.formal_launch is not None
            or row.revenue_or_funding is not None
        )
        activation_self_reported_ids = {
            row.user_id
            for row in snapshots
            if row.source_kind == "SELF_REPORTED"
            and row.activation_level is not None
            and row.activation_level >= 4
        }
        activation_platform_ids = {
            row.user_id
            for row in snapshots
            if row.source_kind == "PLATFORM_EVENT"
            and row.activation_level is not None
            and row.activation_level >= 4
        }
        activation_self_reported_ids.update(
            row.user_id
            for row in responses
            if row.source_kind == "SELF_REPORTED"
            and (
                (row.activation_level is not None and row.activation_level >= 4)
                or row.first_external_commitment is True
                or row.formal_launch is True
                or row.revenue_or_funding is True
            )
        )
        activation_platform_ids.update(
            row.user_id
            for row in responses
            if row.source_kind == "PLATFORM_EVENT"
            and (
                (row.activation_level is not None and row.activation_level >= 4)
                or row.first_external_commitment is True
                or row.formal_launch is True
                or row.revenue_or_funding is True
            )
        )
        activation_ids = activation_self_reported_ids | activation_platform_ids
        activation_positive = len(activation_ids & eligible)
        activation_observed = len(observed_ids & eligible)
        activation_denominator = len(eligible)
        activation = {
            "formula": "eligible users with a recorded Level 4+ outcome / eligible users with aggregate-impact consent",
            "rate_among_observed": (
                round(activation_positive / activation_observed, 4)
                if activation_observed
                else None
            ),
            "lower_bound": (
                round(activation_positive / activation_denominator, 4)
                if activation_denominator
                else None
            ),
            "upper_bound": (
                round((activation_positive + activation_denominator - activation_observed) / activation_denominator, 4)
                if activation_denominator
                else None
            ),
            "eligible_consented_users": activation_denominator,
            "users_with_outcome_observed": activation_observed,
            "users_unknown": max(0, activation_denominator - activation_observed),
            "users_level_4_or_higher": activation_positive,
            "self_reported_level_4_or_higher": len(activation_self_reported_ids & eligible),
            "platform_observed_level_4_or_higher": len(activation_platform_ids & eligible),
            "evidence_source": "Self-reported and platform-observed sources are counted and reported separately.",
        }

        warnings = HardBlockerMetric.query.filter(
            HardBlockerMetric.user_id.in_(consented or {-1}),
        ).all()
        warning_ids = {row.id for row in warnings}
        prevented = PreventedHarmRecord.query.filter(
            PreventedHarmRecord.user_id.in_(consented or {-1}),
            PreventedHarmRecord.warning_id.in_(warning_ids or {-1}),
        ).all()
        self_reported = sum(row.source_kind == "SELF_REPORTED" for row in prevented)
        platform_observed = sum(row.source_kind == "PLATFORM_OBSERVED" for row in prevented)
        warning_count = len(warning_ids)
        numerator = self_reported + platform_observed
        prevented_harm = {
            "formula": "warnings linked to a completed safer alternative / serious risk warnings",
            "rate": round(numerator / warning_count, 4) if warning_count else None,
            "serious_warnings": warning_count,
            "linked_completed_alternatives": numerator,
            "self_reported": self_reported,
            "platform_observed": platform_observed,
            "evidence_source": "SELF_REPORTED and PLATFORM_OBSERVED reported separately",
        }
        return {
            "scope": "users with current aggregate-impact consent only",
            "activation_rate": activation,
            "prevented_harm_rate": prevented_harm,
            "limitations": [
                "Aggregate-consent coverage must accompany all publication.",
                "Activation nonresponse is shown as unknown and bounded, not imputed.",
                "Self-reported outcomes are not independent verification or causal proof.",
                "Prevented harm requires both a hard-blocker warning and a completed safer action linked to it.",
            ],
        }
