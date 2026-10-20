"""Consent-scoped, privacy-safe Meaningful Action Outcome reporting.

The business-plan denominator is operationalized as founders who explicitly
approve a Venture-State-derived action. The currently verifiable numerator is
deliberately narrower: a live SMTP send is recorded by the server and its
"SENT" status is linked to a Venture Operating System outreach record.
"""
from __future__ import annotations

from sqlalchemy import func

from src.models.assessment import db
from src.models.data_consent_log import CATEGORY_OUTCOME_AGGREGATE, DataConsentLog
from src.models.email_send_log import EmailSendLog
from src.models.user_action import UserAction
from src.models.vos_records import OutreachRecord


MAO_TARGET_RATE = 0.40
MAO_MIN_SAMPLE = 5
_OWNER_APPROVAL_PREFIX = "user:"


class MeaningfulActionOutcomeMetricsService:
    """Calculate the business-plan MAO target without exposing founder rows."""

    @staticmethod
    def _consented_user_ids() -> set[int]:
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
    def _is_explicit_route_acceptance(action: UserAction) -> bool:
        data = action.action_data if isinstance(action.action_data, dict) else {}
        if (
            data.get("derived_from_venture_state") is not True
            or not action.source_version
        ):
            return False

        expected_actor = f"{_OWNER_APPROVAL_PREFIX}{action.user_id}"
        trail = action.audit_trail if isinstance(action.audit_trail, list) else []
        return any(
            isinstance(event, dict)
            and event.get("event") == "APPROVED"
            and event.get("by") == expected_actor
            for event in trail
        )

    def calculate(self) -> dict:
        """Return an all-time, consenting activated-cohort MAO report.

        Non-qualifying and unobserved outcomes remain unknown; they are not
        silently counted as failures. The report suppresses the entire cohort
        below five consented activated users.
        """
        consented_ids = self._consented_user_ids()
        accepted_actions: dict[int, set[int]] = {}

        if not consented_ids:
            candidates = []
        else:
            candidates = UserAction.query.filter(
                UserAction.user_id.in_(consented_ids),
                UserAction.approved_at.isnot(None),
                UserAction.source_version.isnot(None),
            ).all()
        for action in candidates:
            if action.user_id not in consented_ids:
                continue
            if self._is_explicit_route_acceptance(action):
                accepted_actions.setdefault(action.user_id, set()).add(action.id)

        activated_user_ids = set(accepted_actions)
        activated_count = len(activated_user_ids)
        base = {
            "definition_version": "business-plan-mao-v1",
            "target_rate": MAO_TARGET_RATE,
            "target_source": "Business Plan §§9.5, 12.2, 15.3–15.4",
            "activation_definition": (
                "A unique user with current aggregate-impact consent who explicitly "
                "approved a Venture-State-derived action with a server-generated source version."
            ),
            "mao_definition": (
                "An approved, non-mock action with a server-recorded live SMTP SENT status "
                "and a matching SENT Venture Operating System outreach record."
            ),
            "reporting_window": "All retained records; no rolling period is defined by the business plan.",
            "consent_scope": "Current CATEGORY_OUTCOME_AGGREGATE consent only.",
            "minimum_sample": MAO_MIN_SAMPLE,
        }

        if activated_count < MAO_MIN_SAMPLE:
            return {
                **base,
                "available": False,
                "suppressed": activated_count > 0,
                "reason": (
                    "No consented activated users are currently measurable."
                    if activated_count == 0
                    else "Cohort suppressed until at least five consented users are activated."
                ),
            }

        owner_by_action = {
            action_id: user_id
            for user_id, action_ids in accepted_actions.items()
            for action_id in action_ids
        }
        action_ids = {
            action.id
            for action in candidates
            if action.id in owner_by_action
            and action.approval_status == "OUTCOME_RECORDED"
            and action.executed_at is not None
            and action.outcome_recorded_at is not None
            and action.execution_is_mock is False
            and action.executor_type == "EMAIL_SMTP"
        }
        owner_by_action = {
            action_id: owner_by_action[action_id] for action_id in action_ids
        }
        email_action_ids = {
            row.action_id
            for row in EmailSendLog.query.filter(
                EmailSendLog.action_id.in_(action_ids),
                EmailSendLog.status == "SENT",
                EmailSendLog.sent_at.isnot(None),
            ).all()
            if owner_by_action.get(row.action_id) == row.user_id
        }
        outreach_action_ids = {
            row.source_action_id
            for row in OutreachRecord.query.filter(
                OutreachRecord.source_action_id.in_(action_ids),
                OutreachRecord.status == "SENT",
                OutreachRecord.outcome_type == "SENT",
                OutreachRecord.sent_at.isnot(None),
            ).all()
            if owner_by_action.get(row.source_action_id) == row.user_id
        }

        verified_action_ids = email_action_ids & outreach_action_ids
        mao_user_ids = {
            owner_by_action[action_id]
            for action_id in verified_action_ids
            if owner_by_action[action_id] in activated_user_ids
        }
        numerator = len(mao_user_ids)
        lower_bound = round(numerator / activated_count, 4)
        upper_bound = 1.0  # all non-qualifying outcomes remain unknown, not failures
        return {
            **base,
            "available": True,
            "suppressed": False,
            "activated_consented_users": activated_count,
            "users_with_platform_observed_mao": numerator,
            "users_without_platform_observed_mao": activated_count - numerator,
            "platform_observed_mao_rate_lower_bound": lower_bound,
            "platform_observed_mao_rate_upper_bound": upper_bound,
            "target_assessment": (
                "LOWER_BOUND_MEETS_TARGET"
                if lower_bound >= MAO_TARGET_RATE
                else "INDETERMINATE_UNVERIFIED_OR_UNOBSERVED_OUTCOMES"
            ),
            "evidence_provenance": [
                "EmailSendLog.status=SENT with server-recorded sent_at and matching action_id/user_id.",
                "OutreachRecord.status=SENT with server-recorded sent_at and matching source_action_id/user_id.",
                "Owner approval is read from the immutable UserAction audit trail; client outcome_data/result_data is not used as proof.",
            ],
            "limitations": [
                "This is a conservative platform-observed subset, not a claim that the recipient read or responded to the email.",
                "Manual actions, other channels, self-reported replies, and actions without both linked server records remain unknown and are not counted as MAO or failure.",
                "Aggregate consent coverage must be considered when interpreting the report; no non-consenting user data is included.",
                "The metric does not establish that Changepreneurship caused the outcome.",
            ],
        }
