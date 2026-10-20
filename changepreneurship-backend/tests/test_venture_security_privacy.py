"""Protection plans stay founder-described, scoped and non-certifying."""
from datetime import date
import json
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import REGISTER_KEYS, SECURITY_PRIVACY_FIELDS, TEXT_FIELDS
from src.data.security_privacy_concept_details import SECURITY_PRIVACY_CONCEPT_DETAILS, SECURITY_PRIVACY_SOURCES
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON, source
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/security_privacy_resilience'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def evaluate(*, evidence_by_id=None, **answers):
    result = evaluate_discovery({**COMMON, 'security_privacy_resilience_register': {'items': [{'id': 'protection', **answers}]}},
        'security_privacy_resilience', today=date(2026, 10, 14), evidence_by_id=evidence_by_id)
    return result['discovery_review']['items'][0]


def test_security_register_is_registered_and_has_typed_component_links(client):
    assert set(SECURITY_PRIVACY_FIELDS) <= TEXT_FIELDS['security_privacy_resilience']
    result = client.get('/api/v1/venture-builder/components').get_json()
    component = next(row for row in result['components'] if row['id'] == 'security_privacy_resilience')
    register = next(row for row in component['inputs'] if row['key'] == REGISTER_KEYS['security_privacy_resilience'])
    assert register['dependency_connections_writable'] is True
    assert component['state']['version'] >= 1


def test_plan_is_not_a_report_and_does_not_require_evidence():
    row = evaluate(title='Customer service', record_type='plan', protection_scope='Customer-facing account service.',
        information_or_service='Account information and service availability.', security_objective='Keep account access private and available.',
        planned_safeguards='Review access responsibilities and service dependencies.', accountable_role='Service owner',
        warning_signal='Unexpected account-access reports.', response_and_recovery='Review the incident route and fallback options.', review_on='2026-12-01')
    data = row['security_privacy_review']
    assert data['reported_observation'] is False
    assert data['status'] == 'needs_review'
    assert data['source_review']['evidence_status'] == 'unlinked'
    assert 'security_report_needs_evidence' not in row['issues']
    assert 'finding_not_established' not in row['issues']
    assert data['security_readiness_certified'] is False


def test_reported_event_requires_its_own_date_source_and_interpretation(client):
    record, links = source(client)
    evidence_by_id = {record.id: record}
    row = evaluate(evidence_by_id=evidence_by_id, title='Service access report', record_type='reported_event',
        protection_scope='Customer-facing account service.', information_or_service='Account access.',
        security_objective='Maintain expected access boundaries.', planned_safeguards='Review role-based access.',
        accountable_role='Service owner', warning_signal='Unexpected access report.', response_and_recovery='Review the incident with the service owner.',
        observed_condition='A user reported that access was unavailable for part of the morning.', observed_on='2026-10-10',
        finding='supports', finding_reason='The support summary describes the interruption; its extent remains uncertain.',
        review_on='2026-10-20', evidence_links=links)
    data = row['security_privacy_review']
    assert data['reported_observation'] is True
    assert data['source_review']['evidence_status'] == 'current'
    assert 'security_report_needs_evidence' not in row['issues']
    assert data['incident_response_executed'] is False


def test_exercise_is_not_proof_and_future_or_malformed_reports_fail_closed():
    row = evaluate(title='Recovery exercise', record_type='reported_exercise', protection_scope='Account service.',
        security_objective='Restore access within the declared service context.', accountable_role='Service owner',
        observed_condition='A planned exercise was reported.', observed_on='2026-10-15', finding='supports',
        finding_reason='The report describes one exercise, not a general recovery guarantee.', review_on='2026-10-20')
    data = row['security_privacy_review']
    assert 'security_observation_future' in row['issues']
    assert data['recovery_test_verified'] is False
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'bad', 'record_type': 'certified', 'unexpected': 'secret'}]}, 'security_privacy_resilience')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'bad', 'observed_on': '2026-02-31'}]}, 'security_privacy_resilience')


def test_source_checked_concepts_remain_internal_and_scoped():
    assert len(SECURITY_PRIVACY_CONCEPT_DETAILS) == 4
    assert SECURITY_PRIVACY_SOURCES['nist_csf_2_0']['access_scope'] == 'high_level_cybersecurity_outcomes_not_controls_or_certification'
    assert SECURITY_PRIVACY_SOURCES['nist_sp800_34r1']['access_scope'] == 'bounded_legacy_federal_it_contingency_reference_not_current_universal_standard'
    for detail in SECURITY_PRIVACY_CONCEPT_DETAILS:
        assert detail['components'] == ['security_privacy_resilience']
        assert detail['formula'] is None
        assert detail['knowledge_id'] in APPLICATION_SCOPES['security_privacy_resilience']
        assert detail['knowledge_id'] in DOCUMENTED_KNOWLEDGE
        references = DOCUMENTED_KNOWLEDGE[detail['knowledge_id']]['source_references']
        assert all(reference['url'] in {source['url'] for source in SECURITY_PRIVACY_SOURCES.values()} for reference in references)


def test_versioned_round_trip_keeps_framework_sources_and_secrets_out_of_public_output(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'security_privacy_resilience_register': {'items': [{'id': 'plan', 'title': 'Customer service', 'record_type': 'plan',
            'protection_scope': 'Customer-facing account service.', 'information_or_service': 'Account information and availability.',
            'security_objective': 'Maintain private account access.', 'planned_safeguards': 'Review access responsibilities.',
            'accountable_role': 'Service owner', 'warning_signal': 'Unexpected access report.',
            'response_and_recovery': 'Review response ownership and a recovery option.', 'review_on': '2026-12-01'}]}}})
    assert response.status_code == 200
    item = response.get_json()['discovery_review']['items'][0]
    assert item['security_privacy_review']['scope_defined'] is True
    public_payload = json.dumps(response.get_json()).lower()
    assert 'applied_knowledge' not in public_payload
    assert 'knowledge_id' not in public_payload
    assert 'nist_csf_2_0' not in public_payload
    assert 'security certification' not in public_payload
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components']
        if row['id'] == 'security_privacy_resilience')
    assert component['draft_inputs']['security_privacy_resilience_register']['items'][0]['record_type'] == 'plan'
