"""Legal obligations remain founder-reported questions, never app determinations."""
from datetime import date
import json
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import LEGAL_COMPLIANCE_FIELDS, LEGAL_RECORD_TYPES, REGISTER_KEYS, TEXT_FIELDS
from src.data.financial_concept_details import SOURCES
from src.data.legal_compliance_concept_details import LEGAL_COMPLIANCE_CONCEPT_DETAILS, LEGAL_COMPLIANCE_SOURCES
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON, source
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/legal_compliance'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=95), None, None, 200))


def evaluate(*, evidence_by_id=None, **answers):
    result = evaluate_discovery({**COMMON, 'legal_compliance_register': {'items': [{'id': 'obligation', **answers}]},
        'ownership_rights_register': {'items': []}}, 'legal_compliance', today=date(2026, 10, 14), evidence_by_id=evidence_by_id)
    return result['discovery_review']['items'][0]


def test_register_is_registered_with_explicit_human_owned_choices(client):
    assert set(LEGAL_COMPLIANCE_FIELDS) <= TEXT_FIELDS['legal_compliance']
    assert set(LEGAL_RECORD_TYPES) == {'plan', 'reported_obligation', 'reported_review'}
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components'] if row['id'] == 'legal_compliance')
    register = next(row for row in component['inputs'] if row['key'] == REGISTER_KEYS['legal_compliance'])
    assert register['register_type'] == 'legal_compliance'
    assert register['dependency_connections_writable'] is True


def test_plan_does_not_decide_applicability_or_verify_compliance():
    row = evaluate(title='Check activity requirements', record_type='plan', requirement_area='permits_and_sector_rules',
        declared_applicability='unknown', declared_state='researching', venture_and_activity_scope='Online marketplace for local repair services.',
        jurisdiction_scope='Netherlands; activity scope to be confirmed.', authority_or_source='Business.gov.nl permits information; ask the responsible role to confirm.',
        obligation_or_question='Which requirements should be checked for these activities?', planned_response='Ask qualified local adviser.',
        accountable_role='Founder role', review_on='2026-12-01')
    review = row['legal_compliance_review']
    assert review['reported_obligation'] is False
    assert review['obligation_applicability_determined'] is review['compliance_verified'] is False
    assert review['permit_authorized'] is review['filing_submitted'] is review['legal_advice_provided'] is False
    assert 'legal_report_needs_evidence' not in row['issues']
    assert 'legal_compliance' in row['next_action'].lower() or 'jurisdiction-specific' in row['next_action'].lower()


def test_report_requires_current_source_dated_observation_and_reason(client):
    record, links = source(client)
    row = evaluate(evidence_by_id={record.id: record}, title='Reported authority review', record_type='reported_review',
        requirement_area='data_and_privacy', declared_applicability='disputed_or_unclear', declared_state='disputed',
        venture_and_activity_scope='Customer account information for a Dutch service.', jurisdiction_scope='Netherlands.',
        authority_or_source='Official authority guidance linked below.', obligation_or_question='What review remains for this activity?',
        accountable_role='Privacy lead role', observed_obligation_or_change='A review was reported; applicability is unresolved.',
        observed_on='2026-10-10', finding='mixed', finding_reason='The source identifies topics to review but does not determine the venture-specific answer.',
        review_on='2026-10-20', evidence_links=links)
    assert row['legal_compliance_review']['source_review']['evidence_status'] == 'current'
    assert 'legal_report_needs_evidence' not in row['issues']
    assert row['legal_compliance_review']['compliance_verified'] is False


def test_invalid_dates_plan_report_conflicts_and_unknown_fields_fail_closed():
    for field in ('due_on', 'observed_on', 'review_on'):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [{'id': 'invalid-date', field: '2026-02-30'}]}, 'legal_compliance')
    conflict = evaluate(title='Plan', record_type='plan', requirement_area='tax_and_accounting', declared_state='reported_complete',
        jurisdiction_scope='Netherlands.', obligation_or_question='Check reporting expectations.', observed_obligation_or_change='Review reported complete.')
    assert 'legal_plan_contains_report' in conflict['issues']
    assert conflict['field_errors']['declared_state']
    for invalid in ({'declared_applicability': 'legally_required'}, {'requirement_area': 'automatic_permit'}, {'unexpected': 'value'}):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [{'id': 'invalid', **invalid}]}, 'legal_compliance')


def test_internal_sources_and_concepts_stay_hidden_from_founder_response():
    assert len(LEGAL_COMPLIANCE_CONCEPT_DETAILS) == 3
    for key, source_record in LEGAL_COMPLIANCE_SOURCES.items():
        assert SOURCES[key] == source_record
    for detail in LEGAL_COMPLIANCE_CONCEPT_DETAILS:
        assert detail['components'] == ['legal_compliance']
        assert detail['formula'] is None and detail['formula_status'] == 'not_applicable'
        assert detail['knowledge_id'] in APPLICATION_SCOPES['legal_compliance']
        assert DOCUMENTED_KNOWLEDGE[detail['knowledge_id']]['source_references']
    row = evaluate(title='Possible activity requirement', record_type='plan', requirement_area='permits_and_sector_rules',
        jurisdiction_scope='Netherlands.', authority_or_source='Official source.', obligation_or_question='What applies?', accountable_role='Founder role', review_on='2026-12-01')
    serialized = json.dumps(row).lower()
    assert 'knowledge_id' not in serialized and 'applied_knowledge' not in serialized
    assert 'oecd_responsible_business_due_diligence' not in serialized


def test_versioned_api_preserves_draft_without_claiming_a_legal_outcome(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'legal_compliance_register': {'items': [{'id': 'permit-question', 'title': 'Check activity requirements', 'record_type': 'plan',
            'requirement_area': 'permits_and_sector_rules', 'declared_applicability': 'unknown', 'declared_state': 'researching',
            'venture_and_activity_scope': 'Marketplace connecting local repair services with customers.', 'jurisdiction_scope': 'Netherlands.',
            'authority_or_source': 'Business.gov.nl; responsible role to review.', 'obligation_or_question': 'Which activity-specific requirements need human review?',
            'planned_response': 'Consult the relevant official source and adviser.', 'accountable_role': 'Founder role', 'review_on': '2026-12-01'}]}}})
    assert response.status_code == 200, response.get_data(as_text=True)
    payload = response.get_json()
    review = payload['discovery_review']['items'][0]['legal_compliance_review']
    assert review['jurisdiction_scope_defined'] is True and review['compliance_verified'] is False
    assert review['obligation_applicability_determined'] is False and review['legal_advice_provided'] is False
    serialized = json.dumps(payload).lower()
    assert 'applied_knowledge' not in serialized and 'knowledge_id' not in serialized and 'oecd_responsible_business_due_diligence' not in serialized
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components'] if row['id'] == 'legal_compliance')
    assert component['draft_inputs']['legal_compliance_register']['items'][0]['requirement_area'] == 'permits_and_sector_rules'
