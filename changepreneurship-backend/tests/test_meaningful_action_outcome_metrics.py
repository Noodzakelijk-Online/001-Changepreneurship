from datetime import datetime
from uuid import uuid4

import pytest

from src.models.assessment import User, db
from src.models.data_consent_log import CATEGORY_OUTCOME_AGGREGATE, DataConsentLog
from src.models.email_send_log import EmailSendLog
from src.models.user_action import UserAction
from src.models.venture import Venture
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
            "venture_id": venture.id,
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


def _verified_send(user, action, *, venture_id=None):
    now = datetime.utcnow()
    if venture_id is None:
        venture_id = action.action_data["venture_id"]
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
            venture_id=forged.action_data["venture_id"],
            source_action_id=forged.id,
            status="SENT",
            outcome_type="SENT",
            sent_at=datetime.utcnow(),
        ))
        # A real SMTP receipt for the wrong venture must not satisfy the
        # venture-state join, even when action and owner IDs match.
        other_venture_id = UserAction.query.filter_by(user_id=users[0].id).one().action_data[
            "venture_id"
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


@pytest.mark.parametrize('case,expected', [('matching', 1), ('different_record', 0), ('boolean_version', 0)])
def test_mao_respects_typed_approval_binding_when_recorded(app, case, expected):
    with app.app_context():
        users = [_user(f'audit_binding_{index}') for index in range(MAO_MIN_SAMPLE)]
        actions = []
        for user in users:
            _consent(user)
            actions.append(_action(user))
        action = actions[0]
        _verified_send(users[0], action)
        approval = dict(action.audit_trail[0])
        approval['data'] = {'venture_binding': {
            'version': True if case == 'boolean_version' else 1,
            'venture_id': actions[1].action_data['venture_id'] if case == 'different_record' else action.action_data['venture_id'],
            'mvp_venture_id': None,
        }}
        action.audit_trail = [approval]
        db.session.commit()
        report = MeaningfulActionOutcomeMetricsService().calculate()
        assert report['activated_consented_users'] == MAO_MIN_SAMPLE
        assert report['users_with_platform_observed_mao'] == expected


@pytest.mark.parametrize("case,expected", [
    ("legacy_link", 1),
    ("legacy_collision", 0),
    ("foreign_legacy", 0),
    ("foreign_legacy_qualifying_owner", 1),
    ("missing_legacy", 0),
    ("unlinked_legacy", 0),
    ("foreign_record", 0),
    ("both_match", 1),
    ("both_conflict", 0),
    ("invalid_canonical_with_legacy", 0),
    ("null_legacy_with_canonical", 0),
    ("string_legacy", 0),
    ("boolean_legacy", 0),
    ("negative_legacy", 0),
    ("zero_legacy", 0),
    ("oversized_legacy", 0),
    ("canonical_only", 1),
    ("boolean_canonical", 0),
    ("no_reference", 0),
    ("historical_legacy", 1),
    ("historical_collision", 0),
    ("historical_both_conflict", 0),
    ("historical_canonical", 1),
])
def test_mao_distinguishes_owned_legacy_ventures_from_canonical_records(app, case, expected):
    """Use real persisted receipts and deliberately unequal/colliding ID domains.

    Keep the one-ACTIVE-record-per-owner constraint intact while allowing
    inactive history. These are synthetic receipts, not email deliveries.
    """
    with app.app_context():
        users = [_user(f"identity_{index}") for index in range(MAO_MIN_SAMPLE)]
        actions = []
        for user in users:
            _consent(user)
            actions.append(_action(user))
        owner, action = users[0], actions[0]
        original_id = action.action_data["venture_id"]
        foreign_id = actions[1].action_data["venture_id"]
        # The valid legacy reference is deliberately different from the
        # canonical ID. Other cases collide numerically without a valid bridge.
        legacy = Venture(id=100, user_id=owner.id, venture_record_id=original_id)
        db.session.add(legacy)
        receipt_id = original_id
        reference = {"mvp_venture_id": legacy.id}
        if case == "legacy_collision":
            legacy.id = original_id
            legacy.venture_record_id = foreign_id
            reference["mvp_venture_id"] = original_id
        elif case == "foreign_legacy":
            legacy.id = original_id
            legacy.user_id = users[1].id
            reference["mvp_venture_id"] = original_id
        elif case == "foreign_legacy_qualifying_owner":
            # Both owners now enter the receipt-scoped legacy lookup. A plain
            # legacy-ID dictionary would wrongly attribute the first action.
            legacy.id = original_id
            legacy.user_id = users[1].id
            reference["mvp_venture_id"] = original_id
            _verified_send(users[1], actions[1])
        elif case == "missing_legacy":
            db.session.expunge(legacy)
            reference["mvp_venture_id"] = original_id
        elif case == "unlinked_legacy":
            legacy.id = original_id
            legacy.venture_record_id = None
            reference["mvp_venture_id"] = original_id
        elif case == "foreign_record":
            legacy.venture_record_id = foreign_id
            receipt_id = foreign_id
        elif case == "both_match":
            reference["venture_id"] = original_id
        elif case == "both_conflict":
            legacy.id = original_id
            reference = {"mvp_venture_id": original_id, "venture_id": foreign_id}
        elif case == "invalid_canonical_with_legacy":
            legacy.id = original_id
            reference["mvp_venture_id"] = original_id
            reference["venture_id"] = str(original_id)
        elif case == "null_legacy_with_canonical":
            reference = {"mvp_venture_id": None, "venture_id": original_id}
        elif case == "string_legacy":
            reference = {"mvp_venture_id": str(legacy.id)}
        elif case == "boolean_legacy":
            reference = {"mvp_venture_id": True}
        elif case == "negative_legacy":
            reference = {"mvp_venture_id": -100}
        elif case == "zero_legacy":
            reference = {"mvp_venture_id": 0}
        elif case == "oversized_legacy":
            reference = {"mvp_venture_id": 1 << 100}
        elif case == "canonical_only":
            reference = {"venture_id": original_id}
        elif case == "boolean_canonical":
            reference = {"venture_id": True}
        elif case == "no_reference":
            reference = {}
        elif case.startswith("historical_"):
            original = db.session.get(VentureRecord, original_id)
            original.is_active = False
            db.session.flush()
            newer = VentureRecord(id=100, user_id=owner.id, idea_raw="New active idea")
            db.session.add(newer)
            if case in ("historical_collision", "historical_both_conflict"):
                receipt_id = newer.id
            if case == "historical_both_conflict":
                reference["venture_id"] = newer.id
            if case == "historical_canonical":
                reference = {"venture_id": original_id}
        # Ensure JSON persistence detects this replacement even for True == 1.
        action.action_data = {"derived_from_venture_state": True, "fixture_case": case, **reference}
        _verified_send(owner, action, venture_id=receipt_id)
        db.session.commit()
        db.session.expire(action, ["action_data"])
        for key, value in reference.items():
            assert type(action.action_data[key]) is type(value)
            assert action.action_data[key] == value

        report = MeaningfulActionOutcomeMetricsService().calculate()

        assert report["available"] is True
        assert report["activated_consented_users"] == MAO_MIN_SAMPLE
        assert report["users_with_platform_observed_mao"] == expected
        assert report["users_without_platform_observed_mao"] == MAO_MIN_SAMPLE - expected
        assert report["platform_observed_mao_rate_lower_bound"] == expected / MAO_MIN_SAMPLE
        assert report["platform_observed_mao_rate_upper_bound"] == 1.0
        assert "user_ids" not in report
