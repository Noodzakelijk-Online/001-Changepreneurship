from tests.venture_builder_client import versioned_post, versioned_put
from types import SimpleNamespace

import pytest

from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord


ROUTE = "/api/v1/venture-builder/components/economic_model"
INPUTS = {
    "current_state": "One service offering, with prices still to be tested.",
    "desired_state": "Cover monthly operating costs without relying on funding.",
    "accountable_owner": "Founder",
    "key_assumption": "Customers will buy 100 service units per month.",
    "unit_label": "service session",
    "currency": "EUR",
    "price_per_unit": "20",
    "variable_cost_per_unit": "8",
    "monthly_fixed_cost": "1000",
    "monthly_sales_units": "100",
}


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr("src.routes.venture_builder.verify_session_token", lambda: (SimpleNamespace(id=91), None, None, 200))


def test_economic_inputs_calculate_and_persist_a_scenario_without_claiming_evidence(client):
    response = versioned_post(client, ROUTE + "/compose", json={"inputs": INPUTS})
    assert response.status_code == 200
    data = response.get_json()
    assert data["calculated_metrics"] == {
        "contribution_per_unit": "12", "monthly_revenue": "2000",
        "monthly_variable_cost": "800", "monthly_operating_result": "200",
        "minimum_whole_units_to_cover_costs": "84",
    }
    assert data["record"]["confidence_level"] == "low"
    assert "assumptions" in data["decision"].lower()
    assert data["analysis_notes"]
    assert data["record"]["outputs"]["calculated_metrics"] == data["calculated_metrics"]
    db.session.remove()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id="economic_model").one()
    assert record.get_section("outputs", {})["calculated_metrics"]["monthly_operating_result"] == "200"
    assert record.get_section("brain_context", {})["applied_concepts"]
    assert "applied_concepts" not in str(data)


@pytest.mark.parametrize("price,volume,result,action", [
    ("7", "100", "-1100", "Review price and variable costs"),
    ("8", "100", "-1000", "Review price and variable costs"),
    ("20", "50", "-400", "Test the sales volume needed to cover costs"),
    ("20", "100", "200", "Validate the price, costs and sales assumptions"),
])
def test_real_economic_inputs_change_the_decision_and_next_action(client, price, volume, result, action):
    data = versioned_post(client, ROUTE + "/compose", json={"inputs": {
        **INPUTS, "price_per_unit": price, "monthly_sales_units": volume,
    }}).get_json()
    assert data["calculated_metrics"]["monthly_operating_result"] == result
    assert data["action_card"]["title"] == action
    if price in {"7", "8"}:
        assert data["calculated_metrics"]["minimum_whole_units_to_cover_costs"] is None
        assert data["status"] == "needs_review"


@pytest.mark.parametrize("value", ["", "-1", "NaN", "Infinity", "1e1000000", "1,000", True, [], {}, "1000000000001"])
def test_invalid_amounts_do_not_create_a_calculation_or_reuse_a_stale_result(client, value):
    assert versioned_post(client, ROUTE + "/compose", json={"inputs": INPUTS}).status_code == 200
    response = versioned_post(client, ROUTE + "/compose", json={"inputs": {**INPUTS, "price_per_unit": value}})
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "needs_input"
    assert data["field_errors"]["price_per_unit"]
    assert data["calculated_metrics"] == {}
    assert data["record"]["outputs"]["calculated_metrics"] == {}


def test_decimal_arithmetic_and_zero_cost_zero_sales_are_valid(client):
    data = versioned_post(client, ROUTE + "/compose", json={"inputs": {
        **INPUTS, "price_per_unit": "0.30", "variable_cost_per_unit": "0.10",
        "monthly_fixed_cost": "0.60", "monthly_sales_units": "3",
    }}).get_json()
    assert data["calculated_metrics"]["contribution_per_unit"] == "0.2"
    assert data["calculated_metrics"]["minimum_whole_units_to_cover_costs"] == "3"
    assert data["calculated_metrics"]["monthly_operating_result"] == "0"
    zero = versioned_post(client, ROUTE + "/compose", json={"inputs": {
        **INPUTS, "price_per_unit": "0", "variable_cost_per_unit": "0",
        "monthly_fixed_cost": "0", "monthly_sales_units": "0",
    }}).get_json()
    assert zero["calculated_metrics"]["monthly_operating_result"] == "0"
    assert zero["calculated_metrics"]["minimum_whole_units_to_cover_costs"] == "0"
    assert zero["status"] == "needs_review"


def test_recomposition_preserves_founder_records_and_keeps_reviewable_history(client):
    prior = {
        "assumptions": ["Prior cost assumption"],
        "dependencies": ["finance_capital"],
        "actions": [{"title": "Obtain a supplier quote", "status": "done"}],
        "decisions": [{"summary": "Keep the initial offering small"}],
        "outputs": {"owner_note": "Keep this manual note"},
    }
    assert versioned_put(client, ROUTE, json=prior).status_code == 200
    for _ in range(2):
        response = versioned_post(client, ROUTE + "/compose", json={"inputs": INPUTS})
        assert response.status_code == 200
    record = response.get_json()["record"]
    assert "Prior cost assumption" in record["assumptions"]
    assert "finance_capital" in record["dependencies"]
    assert prior["actions"][0] in record["actions"]
    assert prior["decisions"][0] in record["decisions"]
    assert record["outputs"]["owner_note"] == "Keep this manual note"
    assert len([action for action in record["actions"] if action["title"] == "Validate the price, costs and sales assumptions"]) == 1
    saved = record["version_history"][0]["snapshot"]
    assert saved["outputs"]["owner_note"] == "Keep this manual note"
    assert "version_history" not in saved
    assert "brain_context" not in str(saved)


def test_catalog_exposes_economic_inputs_and_saved_evaluation_for_resume(client):
    versioned_post(client, ROUTE + "/compose", json={"inputs": INPUTS})
    data = client.get("/api/v1/venture-builder/components").get_json()
    component = next(item for item in data["components"] if item["id"] == "economic_model")
    assert "price_per_unit" in [field["key"] for field in component["inputs"]]
    assert component["draft_inputs"]["price_per_unit"] == "20"
    assert component["last_result"]["calculated_metrics"]["monthly_operating_result"] == "200"
    assert "brain_context" not in str(component)


def test_large_whole_unit_counts_survive_json_consumers_exactly(client):
    data = versioned_post(client, ROUTE + "/compose", json={"inputs": {
        **INPUTS, "price_per_unit": "0.000001", "variable_cost_per_unit": "0",
        "monthly_fixed_cost": "999999999999.999999", "monthly_sales_units": "1",
    }}).get_json()
    assert data["calculated_metrics"]["minimum_whole_units_to_cover_costs"] == "999999999999999999"


def test_editing_inputs_invalidates_previous_calculations_but_keeps_manual_outputs(client):
    versioned_put(client, ROUTE, json={"outputs": {"owner_note": "Keep this note"}})
    versioned_post(client, ROUTE + "/compose", json={"inputs": INPUTS})
    assert versioned_put(client, ROUTE, json={"review_date": "2026-12-01"}).status_code == 200
    data = client.get("/api/v1/venture-builder/components").get_json()
    component = next(item for item in data["components"] if item["id"] == "economic_model")
    assert component["last_result"]["calculated_metrics"]["monthly_operating_result"] == "200"
    response = versioned_put(client, ROUTE, json={"inputs": {**INPUTS, "price_per_unit": "7"}})
    assert response.status_code == 200
    assert response.get_json()["record"]["outputs"]["owner_note"] == "Keep this note"
    data = client.get("/api/v1/venture-builder/components").get_json()
    component = next(item for item in data["components"] if item["id"] == "economic_model")
    assert component["draft_inputs"]["price_per_unit"] == "7"
    assert component["last_result"]
    assert component["analysis_review"]["status"] == "needs_review"


@pytest.mark.parametrize("field,new_value", [
    ("accountable_owner", "New accountable founder"),
    ("current_state", "Delivery capacity has changed"),
    ("desired_state", "Reduce the operating commitment"),
])
def test_record_edits_are_not_undone_by_resuming_and_recomposing_old_drafts(client, field, new_value):
    versioned_post(client, ROUTE + "/compose", json={"inputs": INPUTS})
    response = versioned_put(client, ROUTE, json={field: new_value})
    assert response.status_code == 200
    component = next(item for item in client.get("/api/v1/venture-builder/components").get_json()["components"] if item["id"] == "economic_model")
    assert component["draft_inputs"][field] == new_value
    recomposed = versioned_post(client, ROUTE + "/compose", json={"inputs": component["draft_inputs"]}).get_json()
    assert recomposed["record"][field] == new_value


def test_a_scenario_does_not_claim_operations_or_experiments_have_started(client):
    invalid = versioned_post(client, ROUTE + "/compose", json={"inputs": {**INPUTS, "price_per_unit": "NaN"}}).get_json()
    assert invalid["record"]["maturity_level"] == "unknown"
    assert invalid["record"]["applicability"] == "unknown"
    valid = versioned_post(client, ROUTE + "/compose", json={"inputs": INPUTS}).get_json()
    assert valid["record"]["maturity_level"] == "defined"
    assert valid["record"]["applicability"] == "unknown"
