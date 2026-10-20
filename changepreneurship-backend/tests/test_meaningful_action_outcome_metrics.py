from datetime import datetime
from uuid import uuid4

from src.models.assessment import User, db
from src.models.data_consent_log import CATEGORY_OUTCOME_AGGREGATE, DataConsentLog
from src.models.email_send_log import EmailSendLog
from src.models.user_action import UserAction
from src.models.venture_record import VentureRecord
from src.models.vos_records import OutreachRecord
from src.services.meaningful_action_outcome_metrics import (
    MAO_MIN_SAMPLE,
    MeaningfulActionOutcomeMetricsService,
)


def _user(label):
    suffix = uuid4().hex[:10]
    user = User(
        username=f"mao_{label}_{suffix}",
        email=f"mao_{label}_{suffix}@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    return user


def _consent(user, granted=True):
    db.session.add(DataConsentLog(
        user_id=user.id,
        data_category=CATEGORY_OUTCOME_AGGREGATE,
        consent_given=granted,
        consent_text_version="v1.0",
        legal_basis="CONSENT",
    ))


def _action(user, *, result_data=None, executor_type="EMAIL_SMTP", accepted=True):
    now = datetime.utcnow()
    venture = VentureRecord(user_id=user.id, idea_raw="Test venture")
    db.session.add(venture)
    db.session.flush()
    action = UserAction(
        user_id=user.id,
        action_type="VALIDATION_OUTREACH",
        action_data={
            "derived_from_venture_state": True,
            "mvp_venture_id": venture.id,
        },
        source="venture_state",
        source_version="state-input-hash:action_contract_v1",
        approval_status="OUTCOME_RECORDED" if accepted else "PROPOSED",
        approved_at=now if accepted else None,
        executed_at=now if accepted else None,
        outcome_recorded_at=now if accepted else None,
        execution_finished_at=now,
        execution_is_mock=False,
        executor_type=executor_type,
        result_data=result_data or {},
        audit_trail=([
            {"event": "APPROVED", "at": now.isoformat(), "by": f"user:{user.id}"}
        ] if accepted else []),
    )
    db.session.add(action)
    db.session.flush()
    return action


def _verified_send(user, action):
    now = datetime.utcnow()
    venture_id = action.action_data["mvp_venture_id"]
    db.session.add(EmailSendLog(
        user_id=user.id,
        venture_id=venture_id,
        action_id=action.id,
        recipient_email=f"recipient-{user.id}@example.test",
        subject="Validation request",
        content_hash="a" * 64,
        status="SENT",
        smtp_response="SMTP_ACCEPTED",
        sent_at=now,
    ))
    db.session.add(OutreachRecord(
        user_id=user.id,
        venture_id=venture_id,
        source_action_id=action.id,
        status="SENT",
        outcome_type="SENT",
        sent_at=now,
    ))


def test_mao_uses_only_consented_owner_approved_routes_and_linked_smtp_records(app):
    with app.app_context():
        users = [_user(str(index)) for index in range(6)]
        for user in users:
            _consent(user)
            _action(user)

        for user in users[:2]:
            action = UserAction.query.filter_by(user_id=user.id).one()
            _verified_send(user, action)

        # A forged action.result_data and a founder-entered outreach row are
        # insufficient without the server-side SMTP send log.
        forged = UserAction.query.filter_by(user_id=users[2].id).one()
        forged.result_data = {
            "delivery_status": "SENT",
            "external_receipt_id": "founder-supplied-fake-receipt",
        }
        db.session.add(OutreachRecord(
            user_id=users[2].id,
            venture_id=forged.action_data["mvp_venture_id"],
            source_action_id=forged.id,
            status="SENT",
            outcome_type="SENT",
            sent_at=datetime.utcnow(),
        ))
        # A real SMTP receipt for the wrong venture must not satisfy the
        # venture-state join, even when action and owner IDs match.
        other_venture_id = UserAction.query.filter_by(user_id=users[0].id).one().action_data[
            "mvp_venture_id"
        ]
        db.session.add(EmailSendLog(
            user_id=users[2].id,
            venture_id=other_venture_id,
            action_id=forged.id,
            recipient_email=f"recipient-{users[2].id}@example.test",
            subject="Validation request",
            content_hash="b" * 64,
            status="SENT",
            smtp_response="SMTP_ACCEPTED",
            sent_at=datetime.utcnow(),
        ))

        # A manually confirmed action is activated but not in the verified
        # SMTP numerator.
        manual = UserAction.query.filter_by(user_id=users[3].id).one()
        manual.executor_type = "MANUAL"

        # Latest consent revocation removes this founder even with matching
        # activity records.
        _consent(users[5], granted=False)
        _verified_send(users[5], UserAction.query.filter_by(user_id=users[5].id).one())
        db.session.commit()

        result = MeaningfulActionOutcomeMetricsService().calculate()

        assert result["available"] is True
        assert result["suppressed"] is False
        assert result["activated_consented_users"] == MAO_MIN_SAMPLE
        assert result["users_with_platform_observed_mao"] == 2
        assert result["users_without_platform_observed_mao"] == 3
        assert result["platform_observed_mao_rate_lower_bound"] == 0.4
        assert result["platform_observed_mao_rate_upper_bound"] == 1.0
        assert result["target_assessment"] == "LOWER_BOUND_MEETS_TARGET"
        assert "accepts the route and prepares an action" in result["activation_definition"]
        assert "same venture owned by the action's user" in result["mao_definition"]
        assert "user_id" not in result
        assert "user_ids" not in result


def test_mao_suppresses_cohorts_below_five_and_does_not_publish_counts(app):
    with app.app_context():
        for index in range(MAO_MIN_SAMPLE - 1):
            user = _user(f"small_{index}")
            _consent(user)
            _action(user)
        db.session.commit()

        result = MeaningfulActionOutcomeMetricsService().calculate()

        assert result["available"] is False
        assert result["suppressed"] is True
        assert result["minimum_sample"] == MAO_MIN_SAMPLE
        assert "activated_consented_users" not in result
        assert "users_with_platform_observed_mao" not in result
        assert "user_ids" not in result


def test_proposed_action_without_route_acceptance_does_not_activate_user(app):
    with app.app_context():
        for index in range(MAO_MIN_SAMPLE):
            user = _user(f"proposed_{index}")
            _consent(user)
            _action(user, accepted=index < MAO_MIN_SAMPLE - 1)
        db.session.commit()

        result = MeaningfulActionOutcomeMetricsService().calculate()

        assert result["available"] is False
        assert result["suppressed"] is True
        assert "activated_consented_users" not in result
