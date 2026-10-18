from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from src.models.assessment import User, db
from src.models.notification import NotificationReminder
from src.models.venture_outcomes import (
    BankruptcyInsolvencyRecord,
    ExitSnapshotRecord,
    FollowUpRecord,
    OutcomeFollowUpResponse,
)
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import InsightsReportService


def test_outcome_records_are_owner_exportable_and_keep_evidence_provenance(app):
    with app.app_context():
        user = User(
            username="outcome_owner",
            email="outcome_owner@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        snapshot = ExitSnapshotRecord(
            user_id=user.id,
            last_active_phase=7,
            outcome_status="PAUSED",
            activation_level=2,
            eligible_for_activation=True,
            source_kind="SELF_REPORTED",
            survey_version="outcome-v1",
        )
        db.session.add(snapshot)
        db.session.flush()
        follow_up = FollowUpRecord(
            user_id=user.id,
            exit_snapshot_id=snapshot.id,
            checkpoint="90D",
            scheduled_for=datetime.utcnow() + timedelta(days=90),
        )
        db.session.add(follow_up)
        db.session.flush()
        response = OutcomeFollowUpResponse(
            user_id=user.id,
            follow_up_id=follow_up.id,
            source_kind="SELF_REPORTED",
            venture_status="PAUSED",
            activation_level=2,
            responsible_stop=False,
            debt_increased=False,
            founder_reported_harm=False,
            survey_version="outcome-v1",
        )
        event = BankruptcyInsolvencyRecord(
            user_id=user.id,
            event_kind="BANKRUPTCY",
            source_kind="SELF_REPORTED",
            verification_state="UNVERIFIED",
            source_version="outcome-v1",
        )
        db.session.add_all([response, event])
        db.session.commit()

        assert snapshot.to_dict()["activation_level"] == 2
        assert follow_up.to_dict()["checkpoint"] == "90D"
        assert response.to_dict()["source_kind"] == "SELF_REPORTED"
        assert event.verification_state == "UNVERIFIED"

        exported = DataPrivacyService().export_user_data(user.id)
        resources = exported["resources"]
        assert len(resources["exit_snapshot_record"]) == 1
        assert len(resources["venture_outcome_follow_up"]) == 1
        assert len(resources["venture_outcome_follow_up_response"]) == 1
        assert len(resources["bankruptcy_insolvency_record"]) == 1


def test_outcome_constraints_reject_unverifiable_claims_and_duplicate_checkpoints(app):
    with app.app_context():
        user = User(
            username="outcome_constraints",
            email="outcome_constraints@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        snapshot = ExitSnapshotRecord(
            user_id=user.id,
            outcome_status="UNKNOWN",
            source_kind="SELF_REPORTED",
            survey_version="outcome-v1",
        )
        db.session.add(snapshot)
        db.session.flush()
        due_at = datetime.utcnow() + timedelta(days=30)
        db.session.add(FollowUpRecord(
            user_id=user.id,
            exit_snapshot_id=snapshot.id,
            checkpoint="30D",
            scheduled_for=due_at,
        ))
        db.session.commit()

        db.session.add(FollowUpRecord(
            user_id=user.id,
            exit_snapshot_id=snapshot.id,
            checkpoint="30D",
            scheduled_for=due_at,
        ))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        db.session.add(BankruptcyInsolvencyRecord(
            user_id=user.id,
            event_kind="BANKRUPTCY",
            source_kind="DOCUMENT_REVIEWED",
            verification_state="EVIDENCE_REVIEWED",
            source_version="outcome-v1",
        ))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        invalid_snapshot = ExitSnapshotRecord(
            user_id=user.id,
            activation_level=9,
            outcome_status="UNKNOWN",
            source_kind="SELF_REPORTED",
            survey_version="outcome-v1",
        )
        db.session.add(invalid_snapshot)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_insolvency_event_corrections_allow_only_one_successor(app):
    with app.app_context():
        user = User(
            username="outcome_correction",
            email="outcome_correction@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        original = BankruptcyInsolvencyRecord(
            user_id=user.id,
            event_kind="INSOLVENCY",
            source_kind="SELF_REPORTED",
            verification_state="UNVERIFIED",
            source_version="outcome-v1",
        )
        db.session.add(original)
        db.session.commit()

        db.session.add(BankruptcyInsolvencyRecord(
            user_id=user.id,
            event_kind="INSOLVENCY",
            source_kind="SELF_REPORTED",
            verification_state="UNVERIFIED",
            source_version="outcome-v2",
            supersedes_record_id=original.id,
        ))
        db.session.commit()

        db.session.add(BankruptcyInsolvencyRecord(
            user_id=user.id,
            event_kind="BANKRUPTCY",
            source_kind="SELF_REPORTED",
            verification_state="UNVERIFIED",
            source_version="outcome-v3",
            supersedes_record_id=original.id,
        ))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_account_erasure_removes_all_longitudinal_outcome_records(app, monkeypatch):
    monkeypatch.setattr(InsightsReportService, "invalidate_cache", lambda *_: True)
    with app.app_context():
        user = User(
            username="outcome_erasure",
            email="outcome_erasure@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        snapshot = ExitSnapshotRecord(
            user_id=user.id,
            outcome_status="ACTIVE",
            source_kind="SELF_REPORTED",
            survey_version="outcome-v1",
        )
        db.session.add(snapshot)
        db.session.flush()
        follow_up = FollowUpRecord(
            user_id=user.id,
            exit_snapshot_id=snapshot.id,
            checkpoint="30D",
            scheduled_for=datetime.utcnow() + timedelta(days=30),
        )
        db.session.add(follow_up)
        db.session.flush()
        db.session.add_all([
            OutcomeFollowUpResponse(
                user_id=user.id,
                follow_up_id=follow_up.id,
                survey_version="outcome-v1",
            ),
            BankruptcyInsolvencyRecord(
                user_id=user.id,
                event_kind="INSOLVENCY",
                source_kind="SELF_REPORTED",
                verification_state="UNVERIFIED",
                source_version="outcome-v1",
            ),
        ])
        db.session.commit()
        user_id = user.id

        result = DataPrivacyService().delete_account(user_id, str(uuid4()))

        assert result["is_complete"] is True
        assert ExitSnapshotRecord.query.filter_by(user_id=user_id).count() == 0
        assert FollowUpRecord.query.filter_by(user_id=user_id).count() == 0
        assert OutcomeFollowUpResponse.query.filter_by(user_id=user_id).count() == 0
        assert BankruptcyInsolvencyRecord.query.filter_by(user_id=user_id).count() == 0


def test_follow_up_consent_is_separate_and_revocation_cancels_pending_checkpoints(
    client, monkeypatch
):
    from src.models.data_consent_log import (
        CATEGORY_OUTCOME_AGGREGATE,
        CATEGORY_OUTCOME_FOLLOWUP,
        get_user_consent_status,
    )

    user = User(
        username=f"outcome_consent_{uuid4().hex[:8]}",
        email=f"outcome_consent_{uuid4().hex}@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.commit()
    monkeypatch.setattr("src.routes.safety.verify_session_token", lambda: (user, None, None, 200))

    status = client.get("/api/v1/consent/status").get_json()["consent"]
    assert status[CATEGORY_OUTCOME_FOLLOWUP]["granted"] is False
    assert status[CATEGORY_OUTCOME_AGGREGATE]["granted"] is False

    granted = client.post(
        "/api/v1/consent/grant",
        json={"categories": [CATEGORY_OUTCOME_FOLLOWUP]},
    )
    assert granted.status_code == 201
    assert get_user_consent_status(user.id)[CATEGORY_OUTCOME_FOLLOWUP] is True
    assert get_user_consent_status(user.id)[CATEGORY_OUTCOME_AGGREGATE] is False
    aggregate_granted = client.post(
        "/api/v1/consent/grant",
        json={"categories": [CATEGORY_OUTCOME_AGGREGATE]},
    )
    assert aggregate_granted.status_code == 201
    assert get_user_consent_status(user.id)[CATEGORY_OUTCOME_AGGREGATE] is True

    snapshot = ExitSnapshotRecord(
        user_id=user.id,
        outcome_status="ACTIVE",
        source_kind="SELF_REPORTED",
        survey_version="outcome-v1",
    )
    db.session.add(snapshot)
    db.session.flush()
    pending = FollowUpRecord(
        user_id=user.id,
        exit_snapshot_id=snapshot.id,
        checkpoint="30D",
        scheduled_for=datetime.utcnow() + timedelta(days=30),
    )
    due = FollowUpRecord(
        user_id=user.id,
        exit_snapshot_id=snapshot.id,
        checkpoint="90D",
        scheduled_for=datetime.utcnow(),
        status="DUE",
    )
    pending_reminder = NotificationReminder(
        user_id=user.id,
        title="Outcome check-in",
        due_at=pending.scheduled_for,
        data={"purpose": "OUTCOME_FOLLOWUP", "follow_up_id": 0, "checkpoint": "30D"},
    )
    due_reminder = NotificationReminder(
        user_id=user.id,
        title="Outcome check-in",
        due_at=due.scheduled_for,
        data={"purpose": "OUTCOME_FOLLOWUP", "follow_up_id": 0, "checkpoint": "90D"},
    )
    db.session.add_all([pending, due])
    db.session.flush()
    pending_reminder.data["follow_up_id"] = pending.id
    due_reminder.data["follow_up_id"] = due.id
    db.session.add_all([pending_reminder, due_reminder])
    db.session.commit()

    revoked = client.post(
        "/api/v1/consent/revoke",
        json={"categories": [CATEGORY_OUTCOME_FOLLOWUP]},
    )
    assert revoked.status_code == 200
    assert get_user_consent_status(user.id)[CATEGORY_OUTCOME_FOLLOWUP] is False
    assert FollowUpRecord.query.filter_by(user_id=user.id, status="CANCELLED").count() == 2
    assert NotificationReminder.query.filter_by(user_id=user.id, status="CANCELLED").count() == 2
    assert get_user_consent_status(user.id)[CATEGORY_OUTCOME_AGGREGATE] is True


def test_outcome_capture_requires_consent_and_is_owner_scoped_and_idempotent(
    client, monkeypatch
):
    from src.models.data_consent_log import CATEGORY_OUTCOME_FOLLOWUP

    owner = User(
        username=f"outcome_capture_{uuid4().hex[:8]}",
        email=f"outcome_capture_{uuid4().hex}@example.test",
        password_hash="hashed",
    )
    other = User(
        username=f"outcome_other_{uuid4().hex[:8]}",
        email=f"outcome_other_{uuid4().hex}@example.test",
        password_hash="hashed",
    )
    db.session.add_all([owner, other])
    db.session.commit()
    current_user = [owner]
    auth = lambda: (current_user[0], None, None, 200)
    monkeypatch.setattr("src.routes.safety.verify_session_token", auth)
    monkeypatch.setattr("src.routes.venture_outcomes.verify_session_token", auth)

    headers = {"Idempotency-Key": "outcome-start-0001"}
    payload = {
        "venture_id": None,
        "last_active_phase": 3,
        "outcome_status": "PAUSED",
        "activation_level": 2,
    }
    denied = client.post("/api/v1/outcome-snapshots", json=payload, headers=headers)
    assert denied.status_code == 403
    assert ExitSnapshotRecord.query.filter_by(user_id=owner.id).count() == 0

    consent = client.post(
        "/api/v1/consent/grant",
        json={"categories": [CATEGORY_OUTCOME_FOLLOWUP]},
    )
    assert consent.status_code == 201
    created = client.post("/api/v1/outcome-snapshots", json=payload, headers=headers)
    assert created.status_code == 201
    snapshot_id = created.get_json()["snapshot"]["id"]
    assert created.get_json()["snapshot"]["eligible_for_activation"] is False
    assert created.get_json()["scheduled_checkpoints"] == 9
    assert {
        record.checkpoint
        for record in FollowUpRecord.query.filter_by(
            user_id=owner.id, exit_snapshot_id=snapshot_id
        ).all()
    } == {"30D", "90D", "6M", "1Y", "2Y", "3Y", "5Y", "7Y", "10Y"}
    assert FollowUpRecord.query.filter_by(
        user_id=owner.id, exit_snapshot_id=snapshot_id
    ).count() == 9
    assert NotificationReminder.query.filter(
        NotificationReminder.user_id == owner.id,
        NotificationReminder.data["purpose"].as_string() == "OUTCOME_FOLLOWUP",
    ).count() == 9
    first_checkpoint = FollowUpRecord.query.filter_by(
        user_id=owner.id, exit_snapshot_id=snapshot_id, checkpoint="30D"
    ).first()
    reminder = NotificationReminder.query.filter(
        NotificationReminder.user_id == owner.id,
        NotificationReminder.data["follow_up_id"].as_integer() == first_checkpoint.id,
    ).first()
    assert reminder.data["path"] == f"/outcome-follow-up?followUpId={first_checkpoint.id}"
    detail = client.get(f"/api/v1/outcome-follow-ups/{first_checkpoint.id}")
    assert detail.status_code == 200
    assert detail.get_json()["follow_up"]["checkpoint"] == "30D"
    assert detail.get_json()["response"] is None

    series = client.get("/api/v1/outcome-snapshots?per_page=1")
    assert series.status_code == 200
    assert series.get_json()["total"] == 1
    assert series.get_json()["snapshots"][0]["snapshot"]["id"] == snapshot_id
    assert len(series.get_json()["snapshots"][0]["checkpoints"]) == 9
    assert "response" not in series.get_json()["snapshots"][0]
    assert client.get("/api/v1/outcome-snapshots?venture_id=invalid").status_code == 400

    replay = client.post("/api/v1/outcome-snapshots", json=payload, headers=headers)
    assert replay.status_code == 200
    assert replay.get_json()["snapshot"]["id"] == snapshot_id
    assert replay.get_json()["replayed"] is True

    conflict = client.post(
        "/api/v1/outcome-snapshots",
        json={**payload, "outcome_status": "ACTIVE"},
        headers=headers,
    )
    assert conflict.status_code == 409

    assert client.get(f"/api/v1/outcome-snapshots/{snapshot_id}").status_code == 200
    current_user[0] = other
    assert client.get(f"/api/v1/outcome-snapshots/{snapshot_id}").status_code == 404
    assert client.get("/api/v1/outcome-snapshots").status_code == 403
    assert client.post(
        "/api/v1/consent/grant", json={"categories": [CATEGORY_OUTCOME_FOLLOWUP]}
    ).status_code == 201
    assert client.get("/api/v1/outcome-snapshots").status_code == 200
    assert client.get("/api/v1/outcome-snapshots").get_json()["total"] == 0
    assert client.get(f"/api/v1/outcome-follow-ups/{first_checkpoint.id}").status_code == 404


def test_outcome_follow_up_response_is_consent_gated_owner_scoped_and_immutable(
    client, monkeypatch
):
    from src.models.data_consent_log import CATEGORY_OUTCOME_FOLLOWUP

    owner = User(
        username=f"outcome_response_{uuid4().hex[:8]}",
        email=f"outcome_response_{uuid4().hex}@example.test",
        password_hash="hashed",
    )
    other = User(
        username=f"outcome_response_other_{uuid4().hex[:8]}",
        email=f"outcome_response_other_{uuid4().hex}@example.test",
        password_hash="hashed",
    )
    db.session.add_all([owner, other])
    db.session.commit()
    current_user = [owner]
    auth = lambda: (current_user[0], None, None, 200)
    monkeypatch.setattr("src.routes.safety.verify_session_token", auth)
    monkeypatch.setattr("src.routes.venture_outcomes.verify_session_token", auth)
    assert client.post(
        "/api/v1/consent/grant", json={"categories": [CATEGORY_OUTCOME_FOLLOWUP]}
    ).status_code == 201

    start = client.post(
        "/api/v1/outcome-snapshots",
        json={"outcome_status": "ACTIVE"},
        headers={"Idempotency-Key": "response-start-0001"},
    )
    assert start.status_code == 201
    snapshot_id = start.get_json()["snapshot"]["id"]
    checkpoint = FollowUpRecord.query.filter_by(
        user_id=owner.id, exit_snapshot_id=snapshot_id, checkpoint="30D"
    ).first()
    checkpoint.status = "DUE"
    db.session.commit()

    path = f"/api/v1/outcome-follow-ups/{checkpoint.id}/responses"
    payload = {"venture_status": "ACTIVE", "activation_level": 4, "formal_launch": False}
    created = client.post(path, json=payload)
    assert created.status_code == 201
    assert created.get_json()["response"]["source_kind"] == "SELF_REPORTED"
    assert created.get_json()["replayed"] is False
    assert FollowUpRecord.query.get(checkpoint.id).status == "COMPLETED"

    replay = client.post(path, json=payload)
    assert replay.status_code == 200
    assert replay.get_json()["replayed"] is True
    assert client.post(path, json={"venture_status": "PAUSED"}).status_code == 409

    current_user[0] = other
    assert client.post(path, json=payload).status_code == 404


def test_10_year_insolvency_capture_requires_separate_consent_and_is_self_reported(
    client, monkeypatch
):
    from src.models.data_consent_log import (
        CATEGORY_OUTCOME_AGGREGATE,
        CATEGORY_OUTCOME_FOLLOWUP,
        CATEGORY_OUTCOME_INSOLVENCY,
        get_user_consent_status,
    )

    owner = User(
        username=f"insolvency_owner_{uuid4().hex[:8]}",
        email=f"insolvency_owner_{uuid4().hex}@example.test",
        password_hash="hashed",
    )
    other = User(
        username=f"insolvency_other_{uuid4().hex[:8]}",
        email=f"insolvency_other_{uuid4().hex}@example.test",
        password_hash="hashed",
    )
    db.session.add_all([owner, other])
    db.session.commit()
    current_user = [owner]
    auth = lambda: (current_user[0], None, None, 200)
    monkeypatch.setattr("src.routes.safety.verify_session_token", auth)
    monkeypatch.setattr("src.routes.venture_outcomes.verify_session_token", auth)
    assert client.post(
        "/api/v1/consent/grant", json={"categories": [CATEGORY_OUTCOME_FOLLOWUP]}
    ).status_code == 201

    snapshot_response = client.post(
        "/api/v1/outcome-snapshots",
        json={"outcome_status": "ACTIVE"},
        headers={"Idempotency-Key": "insolvency-start-0001"},
    )
    assert snapshot_response.status_code == 201
    snapshot_id = snapshot_response.get_json()["snapshot"]["id"]
    ten_year = FollowUpRecord.query.filter_by(
        exit_snapshot_id=snapshot_id, checkpoint="10Y"
    ).first()
    earlier = FollowUpRecord.query.filter_by(
        exit_snapshot_id=snapshot_id, checkpoint="1Y"
    ).first()
    ten_year.status = "DUE"
    earlier.status = "DUE"
    db.session.commit()
    ten_year_path = f"/api/v1/outcome-follow-ups/{ten_year.id}/responses"
    event_payload = {
        "venture_status": "CLOSED_WITH_LOSS",
        "insolvency_status": "BANKRUPTCY",
        "insolvency_event_date": "2025-04-12",
    }

    detail = client.get(f"/api/v1/outcome-follow-ups/{ten_year.id}")
    assert detail.status_code == 200
    assert detail.get_json()["insolvency_reporting_consent"] is False
    assert client.post(ten_year_path, json=event_payload).status_code == 403
    assert BankruptcyInsolvencyRecord.query.filter_by(user_id=owner.id).count() == 0
    assert client.post(
        f"/api/v1/outcome-follow-ups/{earlier.id}/responses",
        json={"insolvency_status": "NO_KNOWN_EVENT"},
    ).status_code == 400
    assert client.post(ten_year_path, json={
        "insolvency_status": "BANKRUPTCY",
        "insolvency_event_date": "2999-01-01",
    }).status_code == 400
    assert client.post(ten_year_path, json={
        "insolvency_status": "NO_KNOWN_EVENT",
        "insolvency_event_date": "2025-04-12",
    }).status_code == 400

    consent = client.post(
        "/api/v1/consent/grant",
        json={
            "categories": [CATEGORY_OUTCOME_INSOLVENCY],
            "consent_text_version": "insolvency-v1",
        },
    )
    assert consent.status_code == 201
    assert get_user_consent_status(owner.id)[CATEGORY_OUTCOME_INSOLVENCY] is True
    assert get_user_consent_status(owner.id)[CATEGORY_OUTCOME_AGGREGATE] is False
    assert client.get(f"/api/v1/outcome-follow-ups/{ten_year.id}").get_json()[
        "insolvency_reporting_consent"
    ] is True

    created = client.post(ten_year_path, json=event_payload)
    assert created.status_code == 201
    assert created.get_json()["response"]["insolvency_status"] == "BANKRUPTCY"
    assert created.get_json()["response"]["insolvency_event_date"] == "2025-04-12"
    event = BankruptcyInsolvencyRecord.query.filter_by(user_id=owner.id).one()
    assert event.event_kind == "BANKRUPTCY"
    assert event.event_date.isoformat() == "2025-04-12"
    assert event.source_kind == "SELF_REPORTED"
    assert event.verification_state == "UNVERIFIED"
    assert event.source_evidence_id is None

    replay = client.post(ten_year_path, json=event_payload)
    assert replay.status_code == 200
    assert replay.get_json()["replayed"] is True
    assert BankruptcyInsolvencyRecord.query.filter_by(user_id=owner.id).count() == 1
    assert client.post(
        ten_year_path,
        json={"insolvency_status": "INSOLVENCY"},
    ).status_code == 409

    second_snapshot = client.post(
        "/api/v1/outcome-snapshots",
        json={"outcome_status": "ACTIVE"},
        headers={"Idempotency-Key": "insolvency-start-0002"},
    )
    assert second_snapshot.status_code == 201
    no_event_checkpoint = FollowUpRecord.query.filter_by(
        exit_snapshot_id=second_snapshot.get_json()["snapshot"]["id"],
        checkpoint="10Y",
    ).first()
    no_event_checkpoint.status = "DUE"
    db.session.commit()
    no_event = client.post(
        f"/api/v1/outcome-follow-ups/{no_event_checkpoint.id}/responses",
        json={"insolvency_status": "NO_KNOWN_EVENT"},
    )
    assert no_event.status_code == 201
    assert BankruptcyInsolvencyRecord.query.filter_by(user_id=owner.id).count() == 1

    current_user[0] = other
    assert client.post(ten_year_path, json=event_payload).status_code == 404
