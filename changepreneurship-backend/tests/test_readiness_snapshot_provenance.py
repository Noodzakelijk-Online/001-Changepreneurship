from datetime import UTC, datetime, timedelta
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from src.models.assessment import User, UserSession, db
from src.models.mvp_infrastructure import Venture, VentureReadinessSnapshot
from src.routes import mvp_infrastructure as mvp_routes
from src.services.assessment_to_mvp_adapter import AssessmentToMVPAdapter


def test_fingerprint_is_order_independent_and_does_not_store_source_answers(app):
    with app.app_context():
        first = {
            "phases": [
                {"id": "idea_discovery", "progress": 20},
                {"id": "self_discovery", "progress": 10},
            ],
            "responses": {
                "self_discovery": [
                    {"question_id": "b", "response_value": "private answer B"},
                    {"question_id": "a", "response_value": "private answer A"},
                ],
            },
        }
        reversed_order = {
            "phases": list(reversed(first["phases"])),
            "responses": {
                "self_discovery": list(reversed(first["responses"]["self_discovery"])),
            },
        }

        first_fingerprint = AssessmentToMVPAdapter._assessment_fingerprint(first)

        assert first_fingerprint == AssessmentToMVPAdapter._assessment_fingerprint(reversed_order)
        assert "private answer" not in first_fingerprint


def test_migration_marks_existing_snapshots_owner_maintained(monkeypatch):
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "20261020_01_readiness_snapshot_provenance.py"
    )
    spec = importlib.util.spec_from_file_location(
        "readiness_snapshot_provenance_migration", migration_path,
    )
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine("sqlite://")

    with engine.begin() as connection:
        connection.execute(sa.text(
            "CREATE TABLE mvp_founder_readiness_profile ("
            "id INTEGER PRIMARY KEY, created_at DATETIME, updated_at DATETIME)"
        ))
        connection.execute(sa.text(
            "INSERT INTO mvp_founder_readiness_profile (id, created_at, updated_at) "
            "VALUES (1, '2026-10-18 10:00:00', '2026-10-19 10:00:00')"
        ))
        monkeypatch.setattr(
            migration,
            "op",
            Operations(MigrationContext.configure(connection)),
        )

        migration.upgrade()

        row = connection.execute(sa.text(
            "SELECT source_assessment_fingerprint, observed_assessment_fingerprint, "
            "owner_modified_at FROM mvp_founder_readiness_profile WHERE id = 1"
        )).one()
        assert row.source_assessment_fingerprint is None
        assert row.observed_assessment_fingerprint is None
        assert str(row.owner_modified_at) == "2026-10-19 10:00:00"
    engine.dispose()


def _owner_and_venture():
    owner = User(
        username="readiness-provenance-owner",
        email="readiness-provenance-owner@example.test",
        password_hash="hashed",
    )
    db.session.add(owner)
    db.session.flush()
    venture = Venture(user_id=owner.id, venture_name="Provenance test")
    db.session.add(venture)
    db.session.commit()
    return owner, venture


def _source(answer):
    return {
        "phases": [{"id": "self_discovery", "progress": 10, "completed": False}],
        "responses": {"self_discovery": [{
            "question_id": "capacity",
            "question_text": "How much time can you spend?",
            "response_value": answer,
            "response_type": "text",
        }]},
    }


def test_adapter_refreshes_only_when_its_assessment_source_changes(app):
    with app.app_context():
        owner, venture = _owner_and_venture()
        adapter = AssessmentToMVPAdapter()

        first = adapter._upsert_profile(
            user_id=owner.id,
            venture_id=venture.id,
            assessment_data=_source("5 hours weekly"),
        )
        original_fingerprint = first.source_assessment_fingerprint
        original_dimension = first.get_dimension("time_capacity")
        original_updated_at = first.updated_at
        assert original_fingerprint
        assert first.observed_assessment_fingerprint == original_fingerprint

        unchanged = adapter._upsert_profile(
            user_id=owner.id,
            venture_id=venture.id,
            assessment_data=_source("5 hours weekly"),
        )
        assert unchanged.get_dimension("time_capacity") == original_dimension
        assert unchanged.updated_at == original_updated_at

        refreshed = adapter._upsert_profile(
            user_id=owner.id,
            venture_id=venture.id,
            assessment_data=_source("I have no time"),
        )
        assert refreshed.source_assessment_fingerprint != original_fingerprint
        assert refreshed.observed_assessment_fingerprint == refreshed.source_assessment_fingerprint
        assert refreshed.get_dimension("time_capacity")["status"] == "critical"


def test_adapter_never_overwrites_owner_modified_or_legacy_snapshot(app):
    with app.app_context():
        owner, venture = _owner_and_venture()
        profile = VentureReadinessSnapshot(
            user_id=owner.id,
            venture_id=venture.id,
            owner_modified_at=datetime(2026, 10, 19),
            summary="Owner-maintained summary",
        )
        profile.set_dimension("time_capacity", {
            "status": "adequate",
            "confidence": "high",
            "evidence_note": "Owner-confirmed capacity",
            "blocker_flag": False,
        })
        db.session.add(profile)
        db.session.commit()

        updated = AssessmentToMVPAdapter()._upsert_profile(
            user_id=owner.id,
            venture_id=venture.id,
            assessment_data=_source("I have no time"),
        )

        assert updated.get_dimension("time_capacity")["status"] == "adequate"
        assert updated.summary == "Owner-maintained summary"
        assert updated.source_assessment_fingerprint is None
        assert updated.observed_assessment_fingerprint


def test_owner_readiness_update_marks_profile_as_owner_maintained(app, client):
    with app.app_context():
        owner = User(
            username="readiness-owner-route",
            email="readiness-owner-route@example.test",
            password_hash="hashed",
        )
        db.session.add(owner)
        db.session.flush()
        venture = Venture(user_id=owner.id, venture_name="Owner edit")
        db.session.add(venture)
        db.session.flush()
        token = "readiness-owner-route-token"
        db.session.add(UserSession(
            user_id=owner.id,
            session_token=token,
            expires_at=datetime(2030, 1, 1),
        ))
        db.session.commit()
        user_id = owner.id
        venture_id = venture.id

    response = client.post(
        "/api/mvp/readiness-profile",
        headers={"Authorization": "Bearer readiness-owner-route-token"},
        json={
            "venture_id": venture_id,
            "dimensions": {
                "time_capacity": {
                    "status": "adequate",
                    "confidence": "high",
                    "evidence_note": "Owner-confirmed",
                    "blocker_flag": False,
                },
            },
        },
    )

    assert response.status_code == 200
    with app.app_context():
        profile = VentureReadinessSnapshot.query.filter_by(
            user_id=user_id,
            venture_id=venture_id,
        ).one()
        assert profile.owner_modified_at is not None
    response_body = response.get_data(as_text=True)
    assert "readiness_profile" not in response_body
    assert "time_capacity" not in response_body


def test_legacy_mvp_routes_keep_internal_readiness_diagnostics_server_side(
    app, client, monkeypatch,
):
    with app.app_context():
        owner = User(
            username="readiness-view-owner",
            email="readiness-view-owner@example.test",
            password_hash="hashed",
        )
        db.session.add(owner)
        db.session.flush()
        venture = Venture(user_id=owner.id, venture_name="Founder venture")
        db.session.add(venture)
        db.session.flush()
        token = "readiness-view-owner-token"
        db.session.add(UserSession(
            user_id=owner.id,
            session_token=token,
            expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1),
        ))
        profile = VentureReadinessSnapshot(
            user_id=owner.id,
            venture_id=venture.id,
            summary="internal_summary_should_not_be_returned",
        )
        profile.set_dimension("financial_readiness", {
            "status": "critical",
            "confidence": "medium",
            "evidence_note": "private_internal_evidence",
            "blocker_flag": True,
        })
        db.session.add(profile)
        db.session.commit()
        owner_id, venture_id = owner.id, venture.id

    decision = SimpleNamespace(
        route="INTERNAL_ROUTE_CODE",
        risk_level="INTERNAL_RISK_LEVEL",
        blocker_status="blocked",
        confidence="low",
        explanation="internal_engine_explanation",
        unlock_condition="private_internal_unlock_condition",
        next_action_type="manual",
        recommended_action_title="Review your venture assumptions",
        recommended_action_payload={"internal": "payload"},
    )
    gate = SimpleNamespace(
        to_dict=lambda: {"gate_status": "INTERNAL_GATE_STATUS"},
    )
    monkeypatch.setattr(
        mvp_routes.AssessmentToMVPAdapter,
        "bootstrap",
        lambda _adapter, **_kwargs: (
            Venture.query.filter_by(id=venture_id, user_id=owner_id).one(),
            VentureReadinessSnapshot.query.filter_by(
                user_id=owner_id, venture_id=venture_id,
            ).one(),
            decision,
            gate,
        ),
    )
    monkeypatch.setattr(
        mvp_routes.PathDecisionEngine,
        "decide",
        lambda _engine, _profile: decision,
    )
    monkeypatch.setattr(
        mvp_routes,
        "_propose_canonical_mvp_action",
        lambda **_kwargs: SimpleNamespace(to_dict=lambda *_args, **_inner_kwargs: {
            "id": 12,
            "title": "Review your venture assumptions",
            "approval_status": "PROPOSED",
            "action_data": {"internal": "payload"},
            "rationale": "internal_action_rationale",
        }),
    )

    headers = {"Authorization": f"Bearer {token}"}
    unsafe_values = (
        "readiness_profile",
        "financial_readiness",
        "private_internal_evidence",
        "internal_summary_should_not_be_returned",
        "INTERNAL_ROUTE_CODE",
        "INTERNAL_RISK_LEVEL",
        "internal_engine_explanation",
        "private_internal_unlock_condition",
        "INTERNAL_GATE_STATUS",
        "internal_action_rationale",
        "action_data",
    )

    bootstrap = client.post(
        "/api/mvp/bootstrap-from-assessment",
        headers=headers,
        json={"venture_id": venture_id, "create_action": True},
    )
    assert bootstrap.status_code == 200
    bootstrap_body = bootstrap.get_data(as_text=True)
    assert bootstrap.json["venture"] == {"id": venture_id, "name": "Founder venture"}
    assert bootstrap.json["action"] == {
        "id": 12,
        "title": "Review your venture assumptions",
        "approval_status": "PROPOSED",
    }
    assert all(value not in bootstrap_body for value in unsafe_values)

    read_profile = client.get(
        f"/api/mvp/readiness-profile?venture_id={venture_id}",
        headers=headers,
    )
    assert read_profile.status_code == 200
    assert "available" in read_profile.json
    assert all(value not in read_profile.get_data(as_text=True) for value in unsafe_values)

    decision_response = client.post(
        "/api/mvp/decide-next-step",
        headers=headers,
        json={"venture_id": venture_id},
    )
    assert decision_response.status_code == 200
    assert decision_response.json["next_step"]["title"] == "Review your venture assumptions"
    assert all(value not in decision_response.get_data(as_text=True) for value in unsafe_values)
