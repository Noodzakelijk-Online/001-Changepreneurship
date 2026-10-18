"""Growth and transition stay founder-chosen, sourced and non-deterministic."""
from datetime import date
import json
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import (REGISTER_KEYS, SCALING_INTENTS, SCALING_LIFECYCLE_FIELDS,
                                       SCALING_PHASES, SCALING_RECORD_TYPES, SCALING_STATES, TEXT_FIELDS)
from src.data.financial_concept_details import SOURCES
from src.data.scaling_lifecycle_concept_details import SCALING_LIFECYCLE_CONCEPT_DETAILS, SCALING_LIFECYCLE_SOURCES
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON, source
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/scaling_lifecycle'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=94), None, None, 200))


def evaluate(*, evidence_by_id=None, **answers):
    result = evaluate_discovery({**COMMON, 'scaling_lifecycle_register': {'items': [{'id': 'change', **answers}]},
        'ownership_rights_register': {'items': []}}, 'scaling_lifecycle', today=date(2026, 10, 14), evidence_by_id=evidence_by_id)
    return result['discovery_review']['items'][0]


def test_register_is_registered_and_uses_explicit_founder_described_choices(client):
    assert set(SCALING_LIFECYCLE_FIELDS) <= TEXT_FIELDS['scaling_lifecycle']
    assert set(SCALING_RECORD_TYPES) == {'plan', 'reported_transition', 'reported_review'}
    assert 'wind_down' in SCALING_INTENTS and 'unknown' in SCALING_PHASES
    assert 'reported_completed' in SCALING_STATES
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components'] if row['id'] == 'scaling_lifecycle')
    register = next(row for row in component['inputs'] if row['key'] == REGISTER_KEYS['scaling_lifecycle'])
    assert register['register_type'] == 'scaling_lifecycle'
    assert register['dependency_connections_writable'] is True


def test_plan_is_not_a_report_and_growth_is_optional_without_scoring_or_forecasting():
    row = evaluate(title='Sustainable operations', record_type='plan', lifecycle_phase='operating', transition_intent='maintain',
        transition_state='planned', venture_scope='Current repair service.', desired_change='Keep service quality steady.',
        decision_triggers='Review if customer access worsens.', horizon_and_sequence='Review quarterly.',
        capacity_and_investment='Use current team capacity.', quality_and_impact_guardrails='Maintain accessible service.',
        accountable_role='Founder role', review_on='2026-12-01')
    review = row['scaling_lifecycle_review']
    assert review['reported_transition'] is False and review['source_review']['evidence_status'] == 'unlinked'
    assert 'scaling_report_needs_evidence' not in row['issues']
    assert review['growth_rate_calculated'] is review['lifecycle_stage_assigned'] is False
    assert review['transition_recommended'] is review['transition_executed'] is False


def test_report_requires_current_evidence_date_finding_and_reported_state(client):
    record, links = source(client)
    row = evaluate(evidence_by_id={record.id: record}, title='Reported service transition', record_type='reported_transition',
        lifecycle_phase='adapting', transition_intent='pivot', transition_state='reported_in_progress', venture_scope='Service offer.',
        desired_change='Serve a different repair segment.', decision_triggers='Customer interviews indicated unmet access needs.',
        horizon_and_sequence='Pilot then review.', capacity_and_investment='One service lead for pilot.',
        quality_and_impact_guardrails='Do not reduce accessibility.', accountable_role='Founder role',
        observed_change='The pilot was reported as underway.', observed_on='2026-10-10', finding='mixed',
        finding_reason='Interviews support the need but delivery remains untested.', review_on='2026-10-20', evidence_links=links)
    assert row['scaling_lifecycle_review']['source_review']['evidence_status'] == 'current'
    assert 'scaling_report_needs_evidence' not in row['issues']
    assert row['scaling_lifecycle_review']['outcome_verified'] is False


def test_future_report_plan_conflicts_and_unknown_fields_fail_closed():
    future = evaluate(title='Future', record_type='reported_review', lifecycle_phase='operating', transition_intent='recover',
        transition_state='reported_completed', venture_scope='Delivery.', desired_change='Stabilize delivery.',
        decision_triggers='Review missed milestones.', horizon_and_sequence='Review next month.', capacity_and_investment='Add backup capacity.',
        quality_and_impact_guardrails='Protect customer safety.', accountable_role='Operations role', observed_change='Reported complete.',
        observed_on='2026-10-15', finding='supports', finding_reason='Synthetic report reason.', review_on='2026-10-20')
    assert 'scaling_report_future' in future['issues']
    assert 'scaling_report_needs_evidence' in future['issues']
    conflict = evaluate(title='Plan', record_type='plan', lifecycle_phase='starting', transition_intent='grow',
        transition_state='reported_completed', venture_scope='Venture.', desired_change='Expand reach.', observed_change='Already expanded.')
    assert 'scaling_plan_contains_report' in conflict['issues']
    assert conflict['field_errors']['transition_state']
    for invalid in ({'record_type': 'automatic_stage'}, {'transition_intent': 'must_grow'}, {'lifecycle_phase': 'mature'}, {'unexpected': 'value'}):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [{'id': 'bad', **invalid}]}, 'scaling_lifecycle')


def test_internal_source_mappings_are_bounded_and_hidden_from_founder_response():
    assert len(SCALING_LIFECYCLE_CONCEPT_DETAILS) == 10
    for key, source_record in SCALING_LIFECYCLE_SOURCES.items():
        assert SOURCES[key] == source_record
    for detail in SCALING_LIFECYCLE_CONCEPT_DETAILS:
        assert detail['components'] == ['scaling_lifecycle']
        assert detail['formula'] is None and detail['formula_status'] == 'not_applicable'
        assert detail['knowledge_id'] in APPLICATION_SCOPES['scaling_lifecycle']
        assert DOCUMENTED_KNOWLEDGE[detail['knowledge_id']]['source_references']
    row = evaluate(title='Small change', record_type='plan', lifecycle_phase='operating', transition_intent='maintain',
        transition_state='planned', venture_scope='Current service.', desired_change='Maintain access.', decision_triggers='Review complaints.',
        horizon_and_sequence='Monthly.', capacity_and_investment='Current team.', quality_and_impact_guardrails='Keep service accessible.',
        accountable_role='Founder role', review_on='2026-12-01')
    serialized = json.dumps(row).lower()
    assert 'knowledge_id' not in serialized and 'applied_knowledge' not in serialized
    assert 'oecd_sme_scale_up_2025' not in serialized


def test_versioned_api_preserves_owner_draft_and_returns_only_bounded_review(client):
    inputs = {**COMMON, 'scaling_lifecycle_register': {'items': [{'id': 'stability', 'title': 'Keep the service resilient', 'record_type': 'plan',
        'lifecycle_phase': 'operating', 'transition_intent': 'maintain', 'transition_state': 'planned',
        'venture_scope': 'Current service.', 'desired_change': 'Maintain reliable access.', 'decision_triggers': 'Review if access changes.',
        'horizon_and_sequence': 'Review monthly.', 'capacity_and_investment': 'Current capacity.',
        'quality_and_impact_guardrails': 'Keep inclusive access.', 'accountable_role': 'Founder role', 'review_on': '2026-12-01'}]}}
    response = versioned_post(client, PATH + '/compose', json={'inputs': inputs})
    assert response.status_code == 200, response.get_data(as_text=True)
    payload = response.get_json()
    review = payload['discovery_review']['items'][0]['scaling_lifecycle_review']
    assert review['scope_defined'] is True and review['growth_rate_calculated'] is False
    serialized = json.dumps(payload).lower()
    assert 'applied_knowledge' not in serialized and 'knowledge_id' not in serialized and 'oecd_sme_scale_up_2025' not in serialized
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components'] if row['id'] == 'scaling_lifecycle')
    assert component['draft_inputs']['scaling_lifecycle_register']['items'][0]['transition_intent'] == 'maintain'
