"""Real app/ORM regressions: malformed guidance must not unblock decisions."""

from datetime import datetime

import pytest

from src.models.assessment import User, UserSession, db
from src.models.mvp_infrastructure import PhaseGate, Venture, VentureReadinessSnapshot
from src.models.user_action import UserAction
from src.services.assessment_to_mvp_adapter import AssessmentToMVPAdapter
from src.utils.readiness_payloads import ReadinessDataError


@pytest.fixture
def readiness_owner(app):
    with app.app_context():
        owner = User(username="integrity-owner", email="integrity@example.test",
                     password_hash="synthetic-hash")
        db.session.add(owner)
        db.session.flush()
        venture = Venture(user_id=owner.id, venture_name="Synthetic integrity venture")
        db.session.add(venture)
        db.session.flush()
        db.session.add(UserSession(user_id=owner.id, session_token="integrity-token",
                                   expires_at=datetime(2030, 1, 1)))
        snapshot = VentureReadinessSnapshot(
            user_id=owner.id, venture_id=venture.id,
            owner_modified_at=datetime(2026, 1, 1), summary="Keep this summary",
        )
        for dimension in snapshot.DIMENSIONS:
            snapshot.set_dimension(dimension, {"status": "adequate", "confidence": "high"})
        snapshot.set_dimension("financial_readiness", {"status": "critical", "confidence": "high"})
        db.session.add(snapshot)
        db.session.commit()
        return {"id": snapshot.id, "venture_id": venture.id, "owner_id": owner.id,
                "headers": {"Authorization": "Bearer integrity-token"}}


@pytest.mark.parametrize("payload", [
    None, False, True, 0, 1, "", "private", [], ["private"],
    {"status": []}, {"status": None}, {"confidence": {}}, {"blocker_flag": "false"},
])
def test_invalid_dimension_does_not_clear_financial_block_or_partially_write(
    app, client, readiness_owner, payload,
):
    owner = readiness_owner
    response = client.post("/api/mvp/readiness-profile", headers=owner["headers"], json={
        "venture_id": owner["venture_id"], "summary": "Must not be written",
        "dimensions": {"time_capacity": {"status": "weak"}, "financial_readiness": payload},
    })
    assert response.status_code == 400
    with app.app_context():
        snapshot = db.session.get(VentureReadinessSnapshot, owner["id"])
        assert snapshot.get_dimension("financial_readiness")["status"] == "critical"
        assert snapshot.get_dimension("time_capacity")["status"] == "adequate"
        assert snapshot.owner_modified_at == datetime(2026, 1, 1)
        assert snapshot.summary == "Keep this summary"
    decision = client.post("/api/mvp/decide-next-step", headers=owner["headers"],
                           json={"venture_id": owner["venture_id"]})
    assert decision.status_code == 200
    assert decision.json["next_step"]["blocked"] is True


@pytest.mark.parametrize("dimensions", [None, False, 0, "", [], ["private"]])
def test_invalid_dimensions_container_is_rejected_before_creation(app, client, readiness_owner, dimensions):
    owner = readiness_owner
    with app.app_context():
        db.session.delete(db.session.get(VentureReadinessSnapshot, owner["id"]))
        db.session.commit()
    response = client.post("/api/mvp/readiness-profile", headers=owner["headers"],
                           json={"venture_id": owner["venture_id"], "dimensions": dimensions})
    assert response.status_code == 400
    with app.app_context():
        assert VentureReadinessSnapshot.query.count() == 0


@pytest.mark.parametrize("raw", ["null", "false", "0", '"private"', "[]", "not-json private"])
@pytest.mark.parametrize("path", [
    "/api/mvp/decide-next-step",
    "/api/mvp/bootstrap-from-assessment",
    "/api/mvp/journey-state",
    "/api/mvp/logic/founder-type",
    "/api/mvp/mentor-sources/recommend",
    "/api/v1/routing/evaluate",
])
def test_corrupt_retained_data_returns_redacted_hold_without_creating_actions_or_gates(
    app, client, readiness_owner, raw, path,
):
    owner = readiness_owner
    with app.app_context():
        snapshot = db.session.get(VentureReadinessSnapshot, owner["id"])
        snapshot.financial_readiness = raw
        db.session.commit()
        actions_before, gates_before = UserAction.query.count(), PhaseGate.query.count()
    response = client.post(path, headers=owner["headers"],
                           json={"venture_id": owner["venture_id"], "create_action": True})
    assert response.status_code == 409
    assert response.json["error_code"] == "VENTURE_GUIDANCE_REVIEW_REQUIRED"
    text = response.get_data(as_text=True)
    for internal in ("financial_readiness", "private", "Traceback", "ReadinessDataError"):
        assert internal not in text
    with app.app_context():
        assert UserAction.query.count() == actions_before
        assert PhaseGate.query.count() == gates_before
        assert db.session.get(VentureReadinessSnapshot, owner["id"]).financial_readiness == raw


def test_owner_can_repair_corrupt_dimension_without_losing_others(app, client, readiness_owner):
    owner = readiness_owner
    with app.app_context():
        snapshot = db.session.get(VentureReadinessSnapshot, owner["id"])
        snapshot.financial_readiness = "not-json"
        db.session.commit()
        with pytest.raises(ReadinessDataError):
            snapshot.get_dimension("financial_readiness")
    response = client.post("/api/mvp/readiness-profile", headers=owner["headers"], json={
        "venture_id": owner["venture_id"],
        "dimensions": {"financial_readiness": {"status": "critical", "confidence": "high"}},
    })
    assert response.status_code == 200
    with app.app_context():
        snapshot = db.session.get(VentureReadinessSnapshot, owner["id"])
        assert snapshot.get_dimension("financial_readiness")["status"] == "critical"
        assert snapshot.get_dimension("time_capacity")["status"] == "adequate"
        assert snapshot.owner_modified_at > datetime(2026, 1, 1)


@pytest.mark.parametrize("body", ["null", "false", "0", '"private"', "[]"])
def test_update_requires_object_root(client, readiness_owner, body):
    response = client.post("/api/mvp/readiness-profile", headers=readiness_owner["headers"],
                           data=body, content_type="application/json")
    assert response.status_code == 400


def test_corrupt_snapshot_is_not_advertised_as_ready(app, client, readiness_owner):
    owner = readiness_owner
    with app.app_context():
        snapshot = db.session.get(VentureReadinessSnapshot, owner["id"])
        snapshot.financial_readiness = "not-json private"
        db.session.commit()
    response = client.get("/api/mvp/readiness-profile", headers=owner["headers"],
                          query_string={"venture_id": owner["venture_id"]})
    assert response.status_code == 409
    assert response.json["error_code"] == "VENTURE_GUIDANCE_REVIEW_REQUIRED"
    assert "available" not in response.json
    assert "private" not in response.get_data(as_text=True)


def test_changed_assessment_does_not_silently_repair_adapter_owned_corruption(app, readiness_owner):
    owner = readiness_owner
    with app.app_context():
        snapshot = db.session.get(VentureReadinessSnapshot, owner["id"])
        snapshot.owner_modified_at = None
        snapshot.source_assessment_fingerprint = "a" * 64
        snapshot.observed_assessment_fingerprint = "a" * 64
        snapshot.financial_readiness = "not-json"
        db.session.commit()
        with pytest.raises(ReadinessDataError):
            AssessmentToMVPAdapter()._upsert_profile(
                user_id=owner["owner_id"], venture_id=owner["venture_id"],
                assessment_data={"phases": [], "responses": {}},
            )
        # Even committing after this refused operation must not change values
        # or provenance; validation is before the first mutation.
        db.session.commit()
        db.session.expire_all()
        snapshot = db.session.get(VentureReadinessSnapshot, owner["id"])
        assert snapshot.financial_readiness == "not-json"
        assert snapshot.source_assessment_fingerprint == "a" * 64
        assert snapshot.observed_assessment_fingerprint == "a" * 64
