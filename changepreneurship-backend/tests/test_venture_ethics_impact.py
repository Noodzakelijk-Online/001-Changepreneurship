"""Impact questions and reports remain human-owned, sourced and non-certifying."""
from datetime import date
import json
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import ETHICS_IMPACT_FIELDS, ETHICS_RECORD_TYPES, REGISTER_KEYS, TEXT_FIELDS
from src.data.ethics_impact_concept_details import ETHICS_IMPACT_CONCEPT_DETAILS, ETHICS_IMPACT_SOURCES
from src.data.financial_concept_details import SOURCES
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON, source
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/ethics_impact_sustainability'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=96), None, None, 200))


def evaluate(*, evidence_by_id=None, **answers):
    result = evaluate_discovery({**COMMON, 'ethics_impact_register': {'items': [{'id': 'impact', **answers}]},
        'ownership_rights_register': {'items': []}}, 'ethics_impact_sustainability', today=date(2026, 10, 14), evidence_by_id=evidence_by_id)
    return result['discovery_review']['items'][0]


def test_register_is_registered_with_bounded_human_owned_contract(client):
    assert set(ETHICS_IMPACT_FIELDS) <= TEXT_FIELDS['ethics_impact_sustainability']
    assert set(ETHICS_RECORD_TYPES) == {'plan', 'reported_concern', 'reported_review', 'reported_outcome'}
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components'] if row['id'] == 'ethics_impact_sustainability')
    register = next(row for row in component['inputs'] if row['key'] == REGISTER_KEYS['ethics_impact_sustainability'])
    assert register['register_type'] == 'ethics_impact_sustainability'
    assert register['dependency_connections_writable'] is True


def test_plan_does_not_claim_rights_assessment_consent_or_positive_impact():
    row = evaluate(title='Accessible service plan', record_type='plan', focus_area='people_and_rights',
        declared_relevance='potentially_relevant', declared_state='planned', venture_activity_scope='Online repair marketplace.',
        affected_groups='People with limited mobility and small repair providers.', potential_or_observed_effect='Online-only intake may exclude people needing assisted access.',
        input_and_perspectives='Ask affected users about alternative ways to request assistance.', response_or_safeguard='Offer a phone-based route while reviewing accessibility.',
        accountable_role='Service owner role', intended_outcome='More people can request service.', measure_and_baseline='Track assisted requests and unresolved access barriers monthly.', review_on='2026-12-01')
    review = row['ethics_impact_review']
    assert review['reported_observation'] is False
    assert review['impact_calculated'] is review['positive_impact_verified'] is review['rights_assessed'] is False
    assert review['supplier_certified'] is review['consent_established'] is False
    assert 'impact_report_needs_evidence' not in row['issues']


def test_report_requires_dated_observation_reason_and_current_source(client):
    record, links = source(client)
    row = evaluate(evidence_by_id={record.id: record}, title='Reported access concern', record_type='reported_concern',
        focus_area='access_and_inclusion', declared_relevance='declared_by_responsible_human', declared_state='unresolved',
        venture_activity_scope='Customer booking flow.', affected_groups='Users who need a non-digital alternative.',
        potential_or_observed_effect='Several users reported difficulty completing online booking.', accountable_role='Service owner role',
        observed_change='Two people described the same barrier in a feedback session.', observed_on='2026-10-10', finding='mixed',
        finding_reason='The feedback reports a barrier but does not estimate its prevalence or confirm its cause.', review_on='2026-10-20', evidence_links=links)
    assert row['ethics_impact_review']['source_review']['evidence_status'] == 'current'
    assert 'impact_report_needs_evidence' not in row['issues']
    assert row['ethics_impact_review']['positive_impact_verified'] is False


def test_invalid_dates_and_plan_report_conflicts_fail_closed():
    for field in ('observed_on', 'review_on'):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [{'id': 'invalid-date', field: '2026-02-30'}]}, 'ethics_impact_sustainability')
    conflict = evaluate(title='Plan', record_type='plan', focus_area='environment_and_community', declared_state='reported_addressed',
        affected_groups='Residents nearby.', potential_or_observed_effect='Noise could increase.', observed_change='Noise concern reported.')
    assert 'impact_plan_contains_report' in conflict['issues']
    assert conflict['field_errors']['declared_state']
    for invalid in ({'record_type': 'certified', 'focus_area': 'people_and_rights'}, {'focus_area': 'legal_conclusion'}, {'unexpected': 'value'}):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [{'id': 'invalid', **invalid}]}, 'ethics_impact_sustainability')


def test_internal_sources_and_framework_ids_stay_private():
    assert len(ETHICS_IMPACT_CONCEPT_DETAILS) == 6
    for key, source_record in ETHICS_IMPACT_SOURCES.items():
        assert SOURCES[key] == source_record
    for detail in ETHICS_IMPACT_CONCEPT_DETAILS:
        assert detail['knowledge_id'] in APPLICATION_SCOPES['ethics_impact_sustainability']
        assert detail['formula'] is None and detail['formula_status'] == 'not_applicable'
        assert DOCUMENTED_KNOWLEDGE[detail['knowledge_id']]['source_references']
    row = evaluate(title='Potential supplier question', record_type='plan', focus_area='suppliers_and_partners',
        affected_groups='Supplier workers and nearby communities.', potential_or_observed_effect='Possible working-condition and environmental effects.',
        accountable_role='Operations role', review_on='2026-12-01')
    serialized = json.dumps(row).lower()
    assert 'knowledge_id' not in serialized and 'applied_knowledge' not in serialized
    assert 'oecd_rbc_due_diligence_guidance_2018' not in serialized


def test_versioned_api_preserves_founder_draft_without_impact_certification(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'ethics_impact_register': {'items': [{'id': 'access-plan', 'title': 'Review accessible service access', 'record_type': 'plan',
            'focus_area': 'access_and_inclusion', 'declared_relevance': 'potentially_relevant', 'declared_state': 'planned',
            'venture_activity_scope': 'Online repair marketplace.', 'affected_groups': 'People needing assisted booking.',
            'potential_or_observed_effect': 'Online-only booking might exclude some users.', 'input_and_perspectives': 'Ask affected users about alternatives.',
            'response_or_safeguard': 'Consider a phone route.', 'accountable_role': 'Service owner role', 'review_on': '2026-12-01'}]}}})
    assert response.status_code == 200, response.get_data(as_text=True)
    payload = response.get_json(); review = payload['discovery_review']['items'][0]['ethics_impact_review']
    assert review['venture_scope_defined'] is True and review['impact_calculated'] is False
    serialized = json.dumps(payload).lower()
    assert 'applied_knowledge' not in serialized and 'knowledge_id' not in serialized and 'oecd_rbc_due_diligence_guidance_2018' not in serialized
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components'] if row['id'] == 'ethics_impact_sustainability')
    assert component['draft_inputs']['ethics_impact_register']['items'][0]['focus_area'] == 'access_and_inclusion'
