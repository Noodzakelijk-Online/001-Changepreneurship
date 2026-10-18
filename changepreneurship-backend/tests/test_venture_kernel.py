from tests.venture_builder_client import versioned_post, versioned_put
"""Foundation gates must reflect current owner-scoped facts, not filled boxes."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord


# Literal source requirement inventory, independent of the implementation.
CRITERIA = [
    "boundary", "accountable_actors", "purpose", "problem", "beneficiaries",
    "value_proposition", "offering", "delivery", "resources", "sustainability",
    "governance", "evidence_feedback", "legitimate_boundary",
]
API = "/api/v1/venture-builder/foundations"


def _today():
    return datetime.now(timezone.utc).date()


@pytest.fixture
def owner(client, monkeypatch):
    monkeypatch.setattr("src.routes.venture_builder.verify_session_token",
                        lambda: (SimpleNamespace(id=91), None, None, 200))
    return client


def _get(client):
    response = client.get(API)
    assert response.status_code == 200
    return response.get_json()


def _payload(item, **changes):
    claim = {
        "statement": "A local repair service with a written operating boundary.",
        "evidence_summary": "The founder reviewed the dated scope decision.",
        "source_reference": "Scope decision in the venture folder",
        "observed_on": _today().isoformat(),
        "review_on": (_today() + timedelta(days=30)).isoformat(),
        "assessment": "supporting",
    }
    claim.update(changes)
    return {"base_version": item["base_version"], "basis": item["basis"], "claim": claim}


def _item(client, criterion="boundary"):
    return next(item for item in _get(client)["criteria"] if item["id"] == criterion)


def test_empty_foundations_report_all_requirements_without_inventing_readiness(owner):
    result = _get(owner)
    assert [item["id"] for item in result["criteria"]] == CRITERIA
    assert {item["status"] for item in result["criteria"]} == {"missing"}
    assert result["status"] == "incomplete"
    assert result["documented_count"] == 0
    assert result["next_action"]["criterion_id"] == "boundary"
    assert result["launch_authorized"] is False


@pytest.mark.parametrize("criterion", CRITERIA)
def test_each_required_foundation_saves_and_resumes_as_reported_not_verified(owner, criterion):
    payload = _payload(_item(owner, criterion))
    response = versioned_put(owner, f"{API}/{criterion}", json=payload)
    assert response.status_code == 200
    db.session.remove()
    saved = _item(owner, criterion)
    assert saved["status"] == "documented"
    assert saved["claim"]["statement"] == payload["claim"]["statement"]
    assert saved["claim"]["recorded_by"] == 91
    assert saved["claim"]["assessment"] == "supporting"
    assert "framework" not in str(response.get_json()).lower()


def test_all_thirteen_documented_still_require_review_not_launch_authorization(owner):
    for criterion in CRITERIA:
        assert versioned_put(owner, f"{API}/{criterion}", json=_payload(_item(owner, criterion))).status_code == 200
    result = _get(owner)
    assert result["documented_count"] == 13
    assert result["status"] == "incomplete"
    assert result['evidence_linked_count'] == 0
    assert result["launch_authorized"] is False
    assert "independent" in result["disclaimer"].lower()


@pytest.mark.parametrize("assessment", ["contradicting", "uncertain"])
def test_contradictions_and_uncertainty_are_not_counted_as_documented(owner, assessment):
    response = versioned_put(owner, f"{API}/boundary", json=_payload(_item(owner), assessment=assessment))
    assert response.status_code == 200
    assert _item(owner)["status"] == "needs_review"
    assert _get(owner)["documented_count"] == 0


def test_linked_component_changes_invalidate_saved_review_and_stale_editor(owner):
    original = _item(owner, "legitimate_boundary")
    assert versioned_put(owner, f"{API}/legitimate_boundary", json=_payload(original)).status_code == 200
    editor = _item(owner, "legitimate_boundary")
    updated = versioned_put(owner, "/api/v1/venture-builder/components/ethics_impact_sustainability",
                        json={"current_state": "We now serve minors and must reassess safeguards."})
    assert updated.status_code == 200
    current = _item(owner, "legitimate_boundary")
    assert current["status"] == "needs_review"
    assert "facts_changed" in current["reasons"]
    assert current["basis"] != editor["basis"]
    assert versioned_put(owner, f"{API}/legitimate_boundary", json=_payload(editor)).status_code == 409
    assert versioned_put(owner, f"{API}/legitimate_boundary", json=_payload(current)).status_code == 200
    assert _item(owner, "legitimate_boundary")["status"] == "documented"


def test_stale_owner_version_cannot_overwrite_newer_review(owner):
    original = _item(owner)
    assert versioned_put(owner, f"{API}/boundary", json=_payload(original)).status_code == 200
    response = versioned_put(owner, f"{API}/boundary", json=_payload(original, statement="Stale overwrite"))
    assert response.status_code == 409
    assert _item(owner)["claim"]["statement"] != "Stale overwrite"


def test_stale_component_writer_cannot_erase_concurrently_saved_claim(owner):
    from sqlalchemy.orm import Session
    from sqlalchemy.orm.exc import StaleDataError
    item = _item(owner)
    with Session(db.engine) as stale_session:
        stale = stale_session.query(VentureComponentRecord).filter_by(
            user_id=91, component_id="venture_identity").one()
        assert versioned_put(owner, f"{API}/boundary", json=_payload(item)).status_code == 200
        stale.set_section("outputs", {"decision": "An older composition result"})
        stale.version += 1
        with pytest.raises(StaleDataError):
            stale_session.commit()
        stale_session.rollback()
    assert _item(owner)["status"] == "documented"


def test_overdue_reviews_are_recomputed_on_read(owner):
    assert versioned_put(owner, f"{API}/boundary", json=_payload(_item(owner))).status_code == 200
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id="venture_identity").one()
    outputs = record.get_section("outputs", {})
    outputs["kernel_claims"]["boundary"]["review_on"] = (_today() - timedelta(days=1)).isoformat()
    record.set_section("outputs", outputs)
    db.session.commit()
    assert "review_due" in _item(owner)["reasons"]
    assert _get(owner)["documented_count"] == 0


@pytest.mark.parametrize("metadata", [{"recorded_by": 999}, {"recorded_at": None}, {"basis_schema": 999}])
def test_invalid_saved_provenance_cannot_be_counted_as_current_documentation(owner, metadata):
    assert versioned_put(owner, f"{API}/boundary", json=_payload(_item(owner))).status_code == 200
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id="venture_identity").one()
    outputs = record.get_section("outputs", {})
    outputs["kernel_claims"]["boundary"].update(metadata)
    record.set_section("outputs", outputs)
    db.session.commit()
    assert _item(owner)["status"] == "needs_review"


def test_unchanged_composition_does_not_invalidate_documented_facts(owner):
    route = "/api/v1/venture-builder/components/venture_identity/compose"
    inputs = {"current_state": "Repair venture", "desired_state": "Clear scope",
              "accountable_owner": "Founder", "key_assumption": "Customers need repairs"}
    assert versioned_post(owner, route, json={"inputs": inputs}).status_code == 200
    assert versioned_put(owner, f"{API}/boundary", json=_payload(_item(owner))).status_code == 200
    assert versioned_post(owner, route, json={"inputs": inputs}).status_code == 200
    assert _item(owner)["status"] == "documented"


def test_due_date_itself_requires_review(owner):
    assert versioned_put(owner, f"{API}/boundary", json=_payload(_item(owner))).status_code == 200
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id="venture_identity").one()
    outputs = record.get_section("outputs", {})
    outputs["kernel_claims"]["boundary"].update(
        observed_on=(_today() - timedelta(days=5)).isoformat(), review_on=_today().isoformat())
    record.set_section("outputs", outputs)
    db.session.commit()
    assert _item(owner)["reasons"] == ["review_due"]


def test_generic_outputs_cannot_forge_or_erase_foundation_reviews(owner):
    assert versioned_put(owner, f"{API}/boundary", json=_payload(_item(owner))).status_code == 200
    route = "/api/v1/venture-builder/components/venture_identity"
    assert versioned_put(owner, route, json={"outputs": {"manual_note": "Keep this"}}).status_code == 200
    assert _item(owner)["status"] == "documented"
    assert versioned_put(owner, route, json={"outputs": {"kernel_claims": {}}}).status_code == 400
    assert _item(owner)["status"] == "documented"
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id="venture_identity").one()
    assert record.get_section("outputs", {})["manual_note"] == "Keep this"
    assert record.get_section("version_history", [])[-1]["snapshot"]["outputs"]["kernel_claims"]


@pytest.mark.parametrize("changes", [
    {"statement": " "}, {"statement": []}, {"statement": "x" * 4001},
    {"source_reference": None}, {"evidence_summary": ""},
    {"observed_on": "2099-01-01"}, {"observed_on": "2026-02-30"},
    {"review_on": "2020-01-01"}, {"review_on": 123},
    {"assessment": "verified"}, {"recorded_by": 666},
])
def test_invalid_claims_do_not_save_partial_reviews(owner, changes):
    response = versioned_put(owner, f"{API}/boundary", json=_payload(_item(owner), **changes))
    assert response.status_code == 400
    assert _item(owner)["status"] == "missing"


@pytest.mark.parametrize("body", [[], [1], "text", 23, True, None, {}, {"claim": {}}])
def test_malformed_foundation_requests_fail_safely(owner, body):
    response = versioned_put(owner, f"{API}/boundary", json=body)
    assert response.status_code == 400
    assert "traceback" not in response.get_data(as_text=True).lower()


def test_foundations_require_authentication(client):
    assert client.get(API).status_code == 401
    assert versioned_put(client, f"{API}/boundary", json={}).status_code == 401


def test_foundation_venture_scope_never_reads_another_owners_records(owner):
    # Foreign and absent venture identifiers must both stay opaque to caller.
    from src.models.assessment import User
    from src.models.venture import Venture
    user = User(username="kernel_foreign", email="kernel_foreign@example.test", password_hash="hash")
    db.session.add(user)
    db.session.flush()
    venture = Venture(user_id=user.id, venture_name="Private")
    db.session.add(venture)
    db.session.commit()
    foreign = owner.get(f"{API}?venture_id={venture.id}")
    absent = owner.get(f"{API}?venture_id={venture.id + 100000}")
    assert foreign.status_code == absent.status_code == 404
    assert foreign.get_json() == absent.get_json()
    assert versioned_put(owner, f"{API}/boundary", json={"venture_id": venture.id}).status_code == 404
