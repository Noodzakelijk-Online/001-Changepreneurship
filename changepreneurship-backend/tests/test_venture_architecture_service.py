from types import SimpleNamespace
from uuid import uuid4

from src.data.venture_knowledge_catalog import MBA_KNOWLEDGE_INDEX, MBA_MASTER_CONCEPTS, VentureKnowledgeCatalog
from src.models.assessment import User, db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.services.data_privacy_service import DataPrivacyService
from src.services.venture_architecture_service import VentureArchitectureService


def _session():
    return SimpleNamespace(id=91), None, None, 200


def test_architecture_creates_all_44_persistent_components(client, monkeypatch):
    monkeypatch.setattr("src.routes.venture_builder.verify_session_token", _session)
    response = client.get("/api/v1/venture-builder/components")
    assert response.status_code == 200
    data = response.get_json()
    assert data["summary"]["total"] == 44
    assert len(data["components"]) == 44
    assert "framework_stack" not in data["components"][0]
    assert data["components"][0]["state"]["maturity_level"] == "unknown"
    assert VentureKnowledgeCatalog.coverage_count() == 2454
    assert VentureKnowledgeCatalog.discipline_count() == 30
    assert len(MBA_KNOWLEDGE_INDEX) == 30
    assert len(MBA_MASTER_CONCEPTS) == 2454
    db.session.remove()
    assert VentureComponentRecord.query.filter_by(user_id=91).count() == 44


def test_compose_persists_a_component_and_keeps_frameworks_private(client, monkeypatch):
    monkeypatch.setattr("src.routes.venture_builder.verify_session_token", _session)
    payload = {
        "inputs": {
            "current_state": "We have a working name and operate in the Netherlands.",
            "desired_state": "A clear boundary for the first launch.",
            "accountable_owner": "Founder",
            "key_assumption": "The first target segment recognises the stated problem.",
        }
    }
    response = client.post("/api/v1/venture-builder/components/venture_identity/compose", json=payload)
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ready_for_review"
    assert data["record"]["lifecycle_status"] == "unknown"  # status is represented by applicability
    assert data["record"]["applicability"] == "active_internally"
    assert data["record"]["maturity_level"] == "testing"
    assert data["record"]["inputs"]["current_state"].startswith("We have")
    assert data["record"]["definition"] == "Define what this venture is, where it operates and what is inside its scope."
    assert "boundaries" in data["record"]
    assert "capabilities_resources" in data["record"]
    assert "processes" in data["record"]
    assert "activities" in data["record"]
    assert "business_rules" in data["record"]
    assert "metric_thresholds" in data["record"]
    catalogue = client.get("/api/v1/venture-builder/components").get_json()
    component = next(item for item in catalogue["components"] if item["id"] == "venture_identity")
    assert component["draft_inputs"]["current_state"].startswith("We have")
    assert data["next_focus"] == "purpose_mission_vision"
    assert "framework" not in str(data).lower()
    assert "brain_context" not in str(data).lower()

    record = VentureComponentRecord.query.filter_by(user_id=91, component_id="venture_identity").one()
    private_context = record.get_section("brain_context", {})
    assert private_context["knowledge_unit_ids"]
    assert private_context["catalogue_coverage"] == 2454
    assert private_context["master_concept_count"] == 12
    assert private_context["master_concept_ids"]


def test_full_master_index_is_used_for_private_component_routing():
    context = VentureKnowledgeCatalog.context_for(
        "economic_model", "value",
        {"current_state": "We are testing usage-based pricing and contribution margin."},
    )
    assert context["catalogue_coverage"] == 2454
    assert context["master_concept_count"] == 12
    assert any("usage_based_pricing" in concept_id for concept_id in context["master_concept_ids"])
    assert any("contribution_margin" in concept_id for concept_id in context["master_concept_ids"])


def test_component_record_can_be_updated_with_an_explicit_status(client, monkeypatch):
    monkeypatch.setattr("src.routes.venture_builder.verify_session_token", _session)
    client.get("/api/v1/venture-builder/components")
    response = client.put("/api/v1/venture-builder/components/physical_footprint", json={
        "applicability": "not_applicable", "current_state": "Remote-first with no leased premises.",
        "desired_state": "Keep this decision under quarterly review.", "maturity_level": "defined",
    })
    assert response.status_code == 200
    data = response.get_json()
    assert data["record"]["applicability"] == "not_applicable"
    assert data["record"]["maturity_level"] == "defined"


def test_component_record_preserves_the_complete_standard_contract(client, monkeypatch):
    monkeypatch.setattr("src.routes.venture_builder.verify_session_token", _session)
    client.get("/api/v1/venture-builder/components")
    response = client.put("/api/v1/venture-builder/components/value_streams", json={
        "boundaries": ["From qualified demand through successful handover"],
        "activities": ["Qualify", "Deliver", "Confirm outcome"],
        "business_rules": ["Do not start delivery before acceptance criteria are agreed"],
        "metric_thresholds": [{"metric": "handover success", "target": ">= 95%"}],
        "target_date": "2026-12-31",
        "review_date": "2026-10-01T09:30:00",
    })
    assert response.status_code == 200
    record = response.get_json()["record"]
    assert record["boundaries"] == ["From qualified demand through successful handover"]
    assert record["activities"] == ["Qualify", "Deliver", "Confirm outcome"]
    assert record["business_rules"] == ["Do not start delivery before acceptance criteria are agreed"]
    assert record["metric_thresholds"][0]["target"] == ">= 95%"
    assert record["target_date"].startswith("2026-12-31")
    assert record["review_date"].startswith("2026-10-01T09:30:00")


def test_venture_builder_hides_foreign_venture_and_does_not_block_owner_deletion(
    app,
    client,
    monkeypatch,
):
    suffix = uuid4().hex
    with app.app_context():
        owner = User(
            username=f"venture-owner-{suffix}",
            email=f"venture-owner-{suffix}@example.test",
            password_hash="hashed",
        )
        caller = User(
            username=f"venture-caller-{suffix}",
            email=f"venture-caller-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add_all((owner, caller))
        db.session.flush()
        venture = Venture(user_id=owner.id, venture_name="Private venture")
        db.session.add(venture)
        db.session.commit()
        owner_id = owner.id
        caller_id = caller.id
        venture_id = venture.id

    monkeypatch.setattr(
        "src.routes.venture_builder.verify_session_token",
        lambda: (SimpleNamespace(id=caller_id), None, None, 200),
    )
    missing_id = venture_id + 1_000_000
    requests = (
        lambda candidate: client.get(
            f"/api/v1/venture-builder/components?venture_id={candidate}"
        ),
        lambda candidate: client.post(
            "/api/v1/venture-builder/components/venture_identity/compose",
            json={"venture_id": candidate, "inputs": {}},
        ),
        lambda candidate: client.put(
            "/api/v1/venture-builder/components/venture_identity",
            json={"venture_id": candidate, "maturity_level": "defined"},
        ),
    )

    for invoke in requests:
        foreign = invoke(venture_id)
        missing = invoke(missing_id)
        assert foreign.status_code == missing.status_code == 404
        assert foreign.get_json() == missing.get_json() == {
            "error": "Venture not found",
            "error_code": "VENTURE_NOT_FOUND",
            "success": False,
        }

    with app.app_context():
        assert VentureComponentRecord.query.filter_by(
            user_id=caller_id,
            venture_id=venture_id,
        ).count() == 0
        receipt = DataPrivacyService().delete_account(owner_id, str(uuid4()))
        assert receipt["is_complete"] is True
        assert db.session.get(Venture, venture_id) is None


def test_venture_builder_rejects_malformed_venture_ids_without_creating_records(
    app,
    client,
    monkeypatch,
):
    suffix = uuid4().hex
    with app.app_context():
        caller = User(
            username=f"venture-invalid-{suffix}",
            email=f"venture-invalid-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(caller)
        db.session.commit()
        caller_id = caller.id

    monkeypatch.setattr(
        "src.routes.venture_builder.verify_session_token",
        lambda: (SimpleNamespace(id=caller_id), None, None, 200),
    )
    responses = (
        client.get("/api/v1/venture-builder/components?venture_id=not-an-id"),
        client.post(
            "/api/v1/venture-builder/components/venture_identity/compose",
            json={"venture_id": True, "inputs": {}},
        ),
        client.put(
            "/api/v1/venture-builder/components/venture_identity",
            json={"venture_id": 1.5, "maturity_level": "defined"},
        ),
    )

    for response in responses:
        assert response.status_code == 400
        assert response.get_json() == {
            "error": "Invalid venture ID",
            "error_code": "INVALID_VENTURE_ID",
            "success": False,
        }

    with app.app_context():
        assert VentureComponentRecord.query.filter_by(user_id=caller_id).count() == 0
