"""Risk records stay contextual, human-reviewed and non-certifying."""
from datetime import date
import json
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import REGISTER_KEYS, RISK_CONTEXT_FIELDS, TEXT_FIELDS
from src.data.risk_concept_details import RISK_CONCEPT_DETAILS, RISK_SOURCES
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON, source
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/risk_control_audit'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def review_for(*, evidence_by_id=None, **answers):
    return evaluate_discovery({**COMMON, 'risk_control_audit_register': {'items': [{'id': 'risk', **answers}]}},
        'risk_control_audit', today=date(2026, 10, 14), evidence_by_id=evidence_by_id)['discovery_review']['items'][0]


def test_risk_fields_and_component_connection_contract_are_registered(client):
    assert set(RISK_CONTEXT_FIELDS) <= TEXT_FIELDS['risk_control_audit']
    result = client.get('/api/v1/venture-builder/components').get_json()
    component = next(row for row in result['components'] if row['id'] == 'risk_control_audit')
    register = next(row for row in component['inputs'] if row['key'] == REGISTER_KEYS['risk_control_audit'])
    assert register['dependency_connections_writable'] is True


def test_partial_risk_record_has_no_score_or_certification_claim():
    row = review_for(title='Supplier interruption', risk_statement='A key supplier may stop delivery.')
    data = row['risk_control_review']
    assert data['status'] == 'needs_input'
    assert 'affected_scope' in row['field_errors']
    assert data['risk_score_calculated'] is False
    assert data['control_effectiveness_verified'] is False
    assert data['compliance_determined'] is False
    assert data['risk_acceptance_authorized'] is False


def test_risk_plan_is_not_mistaken_for_a_report_and_needs_no_evidence():
    row = review_for(title='Supplier interruption', risk_statement='A key supplier may stop delivery.',
        affected_scope='Repair-kit delivery to pilot users.', possible_consequences='Delivery could pause.',
        existing_controls='Identify an alternative supplier.', control_owner_role='Operations lead',
        response_or_contingency='Review temporary substitute options.')
    data = row['risk_control_review']
    assert data['reported_observation'] is False
    assert data['risk_defined'] is True
    assert data['status'] == 'needs_review'
    assert 'risk_report_needs_evidence' not in row['issues']
    assert 'finding_not_established' not in row['issues']


def test_report_requires_own_source_date_scope_and_uncertainty(client):
    record, links = source(client)
    row = review_for(evidence_by_id={record.id: record}, title='Supplier interruption',
        risk_statement='A key supplier paused delivery.', affected_scope='Repair kits in the pilot.',
        possible_consequences='Several requests may be delayed.', observed_condition='The supplier reported a two-week pause.',
        observed_on='2026-10-10', finding='supports', finding_reason='A supplier email described the pause; timing may change.',
        evidence_links=links, review_on='2026-10-20')
    data = row['risk_control_review']
    assert data['reported_observation'] is True
    assert data['source_review']['evidence_status'] == 'current'
    assert data['risk_score_calculated'] is False
    assert 'risk_report_needs_evidence' not in row['issues']


def test_future_observation_invalid_dates_and_personal_appraisals_fail_closed():
    row = review_for(title='Risk', risk_statement='Potential interruption.', affected_scope='Service.',
        observed_condition='Reported interruption.', observed_on='2026-10-15', finding='supports',
        finding_reason='Owner report, not verified.', evidence_links=[])
    assert 'risk_observation_future' in row['issues']
    assert 'observed_on' in row['field_errors']
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'risk', 'observed_on': '2026-02-31'}]}, 'risk_control_audit')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'risk', 'employee_performance': 'Individual score'}]}, 'risk_control_audit')


def test_exact_concepts_are_source_checked_and_private():
    assert RISK_SOURCES['iso_31000_2018']['checked_on'] == '2026-10-14'
    assert len(RISK_CONCEPT_DETAILS) == 4
    for detail in RISK_CONCEPT_DETAILS:
        assert detail['components'] == ['risk_control_audit']
        assert detail['formula'] is None
        assert detail['knowledge_id'] in APPLICATION_SCOPES['risk_control_audit']
        assert detail['knowledge_id'] in DOCUMENTED_KNOWLEDGE
        assert all(source['url'] in {entry['url'] for entry in RISK_SOURCES.values()}
            for source in DOCUMENTED_KNOWLEDGE[detail['knowledge_id']]['source_references'])
    assert RISK_SOURCES['nist_rmframework_small_enterprise']['access_scope'] == 'information_security_and_privacy_risk_guidance_only'


def test_versioned_risk_round_trip_keeps_framework_and_source_ids_private(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'risk_control_audit_register': {'items': [{'id': 'risk', 'title': 'Supplier interruption',
            'risk_statement': 'A key supplier may stop delivery.', 'affected_scope': 'Pilot repair kits.',
            'possible_consequences': 'Requests could be delayed.', 'existing_controls': 'Ask about alternatives.',
            'control_owner_role': 'Operations lead', 'response_or_contingency': 'Review a temporary alternative.',
            'risk_boundary': 'Any disruption to an active repair request should be reviewed.'}]}}})
    assert response.status_code == 200
    item = response.get_json()['discovery_review']['items'][0]
    assert item['risk_control_review']['risk_defined'] is True
    public_payload = json.dumps(response.get_json()).lower()
    assert 'applied_knowledge' not in public_payload
    assert 'knowledge_id' not in public_payload
    assert 'iso_31000_2018' not in public_payload
    assert 'nist_rmframework_small_enterprise' not in public_payload
    state = client.get('/api/v1/venture-builder/components').get_json()
    component = next(row for row in state['components'] if row['id'] == 'risk_control_audit')
    assert component['draft_inputs']['risk_control_audit_register']['items'][0]['risk_statement'] == 'A key supplier may stop delivery.'
