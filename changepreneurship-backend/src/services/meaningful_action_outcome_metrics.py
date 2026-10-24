"""Consent-scoped, privacy-safe Meaningful Action Outcome reporting.

The business-plan denominator is operationalized as founders who explicitly
approve a Venture-State-derived action. The currently verifiable numerator is
deliberately narrower: a live SMTP send is recorded by the server and its
"SENT" status is linked to a Venture Operating System outreach record.
"""
from __future__ import annotations

from fractions import Fraction

from sqlalchemy import func

from src.models.assessment import db
from src.models.data_consent_log import CATEGORY_OUTCOME_AGGREGATE, DataConsentLog
from src.models.email_send_log import EmailSendLog
from src.models.user_action import UserAction
from src.models.venture import Venture
from src.models.venture_record import VentureRecord
from src.models.vos_records import OutreachRecord
from src.services.action_venture_binding import ActionVentureBinding, ActionVentureBindingError


MAO_TARGET_RATE = 0.40
MAO_MIN_SAMPLE = 5
_OWNER_APPROVAL_PREFIX = "user:"


def _is_venture_id(value) -> bool:
    # Reject bools and values outside SQL integer storage before binding JSON
    # input into an IN query (SQLite otherwise raises an integer overflow).
    return type(value) is int and 0 < value <= (1 << 63) - 1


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

    @staticmethod
    def _action_targets_venture(
        action: UserAction,
        venture_id: int,
        legacy_records: dict[tuple[int, int], int | None],
    ) -> bool:
        """Match current owned linkage, never raw IDs from different tables.

        Explicit dual references must agree. Missing or malformed references
        remain unverified, with no fallback to the owner's latest record.
        """
        data = action.action_data if isinstance(action.action_data, dict) else {}
        if "venture_id" in data:
            canonical_id = data["venture_id"]
            if not _is_venture_id(canonical_id) or canonical_id != venture_id:
                return False
        if "mvp_venture_id" in data:
            legacy_id = data["mvp_venture_id"]
            if not _is_venture_id(legacy_id) or legacy_records.get((legacy_id, action.user_id)) != venture_id:
                return False
        elif "venture_id" not in data:
            return False
        try:
            ActionVentureBinding(venture_id, data.get('mvp_venture_id')).check_approval(action)
        except ActionVentureBindingError:
            return False
        return True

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
                "Business Plan activation: a qualified user accepts the route and prepares an action. "
                "The measurable proxy is a unique user with current aggregate-impact consent who "
                "explicitly approves a Venture-State-derived action with a server-generated source version."
            ),
            "mao_definition": (
                "An approved, non-mock action with a server-recorded live SMTP SENT status "
                "and a matching SENT Venture Operating System outreach record, both linked to "
                "the same venture owned by the action's user."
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
        action_by_id = {action.id: action for action in candidates}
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
            (row.action_id, row.venture_id, row.user_id)
            for row in EmailSendLog.query.filter(
                EmailSendLog.action_id.in_(action_ids),
                EmailSendLog.status == "SENT",
                EmailSendLog.sent_at.isnot(None),
            ).all()
            if row.venture_id is not None
            and owner_by_action.get(row.action_id) == row.user_id
        }
        outreach_action_ids = {
            (row.source_action_id, row.venture_id, row.user_id)
            for row in OutreachRecord.query.filter(
                OutreachRecord.source_action_id.in_(action_ids),
                OutreachRecord.status == "SENT",
                OutreachRecord.outcome_type == "SENT",
                OutreachRecord.sent_at.isnot(None),
            ).all()
            if row.venture_id is not None
            and owner_by_action.get(row.source_action_id) == row.user_id
        }

        shared_receipts = email_action_ids & outreach_action_ids
        venture_ids = {venture_id for _action_id, venture_id, _user_id in shared_receipts}
        venture_owners = set(
            VentureRecord.query.filter(VentureRecord.id.in_(venture_ids))
            .with_entities(VentureRecord.id, VentureRecord.user_id)
            .all()
        ) if venture_ids else set()
        legacy_ids = {
            data["mvp_venture_id"]
            for action_id, _venture_id, _user_id in shared_receipts
            for data in (action_by_id[action_id].action_data,)
            if isinstance(data, dict) and _is_venture_id(data.get("mvp_venture_id"))
        }
        # One bounded-to-candidate lookup, not one query per receipt. Preserve
        # inactive history: active/primary/status do not define an old outcome.
        legacy_records = {
            (legacy_id, user_id): record_id
            for legacy_id, user_id, record_id in Venture.query.filter(
                Venture.id.in_(legacy_ids),
                Venture.user_id.in_({user_id for _, _, user_id in shared_receipts}),
            ).with_entities(Venture.id, Venture.user_id, Venture.venture_record_id).all()
        } if legacy_ids else {}
        verified_action_ids = {
            action_id
            for action_id, venture_id, user_id in shared_receipts
            for action in (action_by_id[action_id],)
            if (venture_id, user_id) in venture_owners
            and self._action_targets_venture(action, venture_id, legacy_records)
        }
        mao_user_ids = {
            owner_by_action[action_id]
            for action_id in verified_action_ids
            if owner_by_action[action_id] in activated_user_ids
        }
        numerator = len(mao_user_ids)
        observed_rate = Fraction(numerator, activated_count)
        # A displayed lower bound must not round up. Assess the existing target
        # from exact counts, not that formatted value or a binary float ratio.
        lower_bound = (numerator * 10_000 // activated_count) / 10_000
        target_met = observed_rate >= Fraction(str(MAO_TARGET_RATE))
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
                if target_met
                else "INDETERMINATE_UNVERIFIED_OR_UNOBSERVED_OUTCOMES"
            ),
            "evidence_provenance": [
                "EmailSendLog.status=SENT with server-recorded sent_at and matching action_id, user_id, and venture_id.",
                "OutreachRecord.status=SENT with server-recorded sent_at and matching source_action_id, user_id, and venture_id.",
                "The linked VentureRecord must exist and belong to the same user; canonical venture_id must match, and legacy mvp_venture_id must resolve through the same owner's Venture.venture_record_id. Explicit dual references must agree.",
                "Owner approval is read from the immutable UserAction audit trail; client outcome_data/result_data is not used as proof.",
            ],
            "limitations": [
                "This is a conservative platform-observed subset, not a claim that the recipient read or responded to the email.",
                "Manual actions, other channels, self-reported replies, and actions without both linked server records remain unknown and are not counted as MAO or failure.",
                "Aggregate consent coverage must be considered when interpreting the report; no non-consenting user data is included.",
                "The metric does not establish that Changepreneurship caused the outcome.",
                "Legacy attribution uses the current owned Venture-to-VentureRecord link, not an immutable snapshot of the link at approval time.",
            ],
        }
