from types import SimpleNamespace

import pytest

from src.models.founder_profile import FounderReadinessProfile
from src.services.macro_dimension_scoring import (
    DIMENSION_COMPONENTS,
    RULE_VERSION,
    SOURCE_KIND,
    assess_macro_dimensions,
    composite_inputs,
)


class ComponentRecord:
    def __init__(self, component_id, *, maturity="testing", applicability="experimenting", id=1):
        self.id = id
        self.component_id = component_id
        self.maturity_level = maturity
        self.applicability = applicability
        self.current_state = "Current documented state"
        self.desired_state = "Target state"
        self.accountable_owner = "Founder"
        self.sections = {
            "evidence": [{"source": "founder_record", "summary": "Source identified"}],
            "metrics": [{"name": "review cadence"}],
            "risks_controls": [],
        }

    def get_section(self, name, fallback):
        return self.sections.get(name, fallback)


@pytest.mark.parametrize("dimension", [key for key in DIMENSION_COMPONENTS if key != "evidence_quality"])
def test_each_macro_dimension_is_scored_from_its_canonical_component_mapping(dimension):
    component_id = DIMENSION_COMPONENTS[dimension][0]
    assessment = assess_macro_dimensions([ComponentRecord(component_id)])[dimension]

    assert assessment["status"] == "ASSESSED"
    assert 0 <= assessment["score"] <= 100
    assert assessment["source_kind"] == SOURCE_KIND
    assert assessment["source_record_ids"] == [1]
    assert assessment["source_records"] == [{
        "record_id": 1,
        "component_id": component_id,
        "updated_at": None,
    }]
    assert assessment["component_ids"] == [component_id]
    assert assessment["evidence_item_count"] == 1
    assert assessment["confidence"] == "LOW"
    assert assessment["rule_version"] == RULE_VERSION


def test_evidence_quality_uses_the_existing_source_strength_weights():
    entries = [
        SimpleNamespace(id=5, strength="DIRECT", evidence_type="interview", created_at=None),
        SimpleNamespace(id=6, strength="BEHAVIORAL", evidence_type="payment", created_at=None),
    ]

    assessment = assess_macro_dimensions([], entries)["evidence_quality"]

    assert assessment["score"] == 90
    assert assessment["source_kind"] == "EVIDENCE_LEDGER_ENTRY"
    assert assessment["source_record_ids"] == [5, 6]
    assert assessment["evidence_item_count"] == 2
    assert assessment["rule_version"] == "evidence_strength_weight_v1"


def test_evidence_quality_is_unassessed_when_no_ledger_entries_exist():
    assert "evidence_quality" not in assess_macro_dimensions([])


def test_evidence_quality_is_not_an_alias_for_health_energy():
    profile = FounderReadinessProfile(
        health_energy_score=73,
        health_energy_level=1,
        macro_dimension_assessments={
            "evidence_quality": {"score": 40, "level": 2},
        },
    )

    dimensions = profile.to_dict()["dimensions"]

    assert dimensions["evidence_quality"] == {"score": 40, "level": 2}
    assert dimensions["health_energy"] == {"score": 73, "level": 1}


def test_empty_or_default_component_records_remain_unassessed():
    unknown = ComponentRecord("competition_ecosystem", maturity="unknown", applicability="unknown")
    unknown.current_state = None
    unknown.desired_state = None
    unknown.accountable_owner = None
    unknown.sections = {"evidence": [], "metrics": [], "risks_controls": []}
    planned = ComponentRecord("risk_control_audit", maturity="unknown", applicability="planned")
    planned.current_state = None
    planned.desired_state = None
    planned.accountable_owner = None
    planned.sections = {"evidence": [], "metrics": [], "risks_controls": []}
    records = [unknown, planned]

    assert assess_macro_dimensions(records) == {}


def test_deferred_or_not_applicable_components_do_not_dilute_coverage_score():
    records = [
        ComponentRecord("technology_architecture", id=1),
        ComponentRecord("data_knowledge", maturity="unknown", applicability="not_applicable", id=2),
    ]

    assessment = assess_macro_dimensions(records)["technology"]

    assert assessment["component_ids"] == ["technology_architecture"]
    assert assessment["source_record_ids"] == [1]


def test_composite_adapter_caps_provisional_coverage_at_nonblocking_warning():
    mapped = composite_inputs({
        "misuse_risk": {"status": "ASSESSED", "score": 0, "level": 5},
        "unknown_dimension": {"status": "ASSESSED", "score": 100, "level": 0},
        "technology": {"status": "UNASSESSED", "score": None, "level": None},
    })

    assert set(mapped) == {"misuse_risk"}
    assert mapped["misuse_risk"].level == 2


def test_assessment_ignores_objects_without_a_canonical_component_id():
    assert assess_macro_dimensions([SimpleNamespace(component_id="not_a_dimension")]) == {}
