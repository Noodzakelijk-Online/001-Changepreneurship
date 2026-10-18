"""Industry context routes questions to human specialists, not rulebooks."""
from datetime import date
import json
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import INDUSTRY_MODULE_FIELDS, INDUSTRY_STATES, REGISTER_KEYS, TEXT_FIELDS, COMPONENT_KINDS
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE, VentureKnowledgeCatalog
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON, source
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/industry_modules'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=98), None, None, 200))


def evaluate(**answers):
    return evaluate_result(**answers)['discovery_review']['items'][0]


def evaluate_result(**answers):
    return evaluate_discovery({**COMMON, 'industry_modules_register': {'items': [{'id': 'sector-question', **answers}]}},
        'industry_modules', today=date(2026, 10, 14))


def test_register_is_a_founder_facing_context_input_with_relations(client):
    assert COMPONENT_KINDS['industry_modules'] == 'industry_modules'
    assert set(INDUSTRY_MODULE_FIELDS) <= TEXT_FIELDS['industry_modules']
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components'] if row['id'] == 'industry_modules')
    register = next(row for row in component['inputs'] if row['key'] == REGISTER_KEYS['industry_modules'])
    assert register['register_type'] == 'industry_modules'
    assert register['dependency_connections_writable'] is True
    assert any(field['key'] == 'dependency_relation_ids' for section in register['sections'] for field in section['fields'])


def test_plan_routes_context_without_determining_requirements_or_safety():
    row = evaluate(title='Food production question', record_type='plan', declared_state='needs_specialist_review',
        industry_or_sector='Small-batch food production', geography_scope='Netherlands, initial operating region to confirm.',
        activity_scope='Preparing packaged products for sale.', specialist_question='Which product and operating topics require specialist review?',
        reference_source='Relevant national authority source to be checked.', accountable_role='Operations owner role',
        specialist_role='Qualified food-safety adviser', review_on='2026-12-01')
    review = row['industry_modules_review']
    assert review['industry_scope_defined'] and review['activity_scope_defined']
    assert review['sector_requirements_determined'] is False
    assert review['legal_compliance_verified'] is False and review['safety_assessed'] is False
    assert review['operation_authorized'] is False
    assert 'industry_modules' in row['next_action'] or 'specialist' in row['next_action'].lower()


def test_explicit_human_rights_question_selects_private_source_context_only():
    generic = evaluate_result(title='Sector question', record_type='plan', declared_state='needs_specialist_review',
        industry_or_sector='Small-batch food production', geography_scope='Netherlands.',
        activity_scope='Preparing packaged products for sale.', specialist_question='Which topics need a specialist?',
        reference_source='Current authority source to be checked.', accountable_role='Operations owner role',
        specialist_role='Qualified adviser', review_on='2026-12-01')
    explicit = evaluate_result(title='Workplace rights question', record_type='plan', declared_state='needs_specialist_review',
        industry_or_sector='Food production', geography_scope='Netherlands.',
        activity_scope='Packaging by supplier workers.', specialist_question='Which human-rights questions need responsible review?',
        reference_source='Current authority source to be checked.', accountable_role='Operations owner role',
        specialist_role='Qualified adviser', review_on='2026-12-01')

    assert generic['applied_concepts'] == []
    assert explicit['applied_concepts'] == ['business_human_rights']
    bound = VentureKnowledgeCatalog.bind_evaluation('industry_modules', explicit)
    assert bound['applied_knowledge'][0]['knowledge_id'] == 'business_human_rights'
    assert bound['applied_knowledge'][0]['source_references']
    assert 'human-rights' in APPLICATION_SCOPES['industry_modules']['business_human_rights']
    assert DOCUMENTED_KNOWLEDGE['business_human_rights']['source_references']
    public_review = explicit['discovery_review']['items'][0]['industry_modules_review']
    assert 'business_human_rights' not in json.dumps(public_review).lower()
    assert public_review['sector_requirements_determined'] is False
    assert public_review['legal_compliance_verified'] is False
    assert public_review['safety_assessed'] is False


def test_reported_review_requires_complete_human_report_and_plan_report_separation(client):
    conflict = evaluate(title='Plan only', record_type='plan', declared_state='routed_to_legal_or_risk', reported_decision='A review was done.')
    assert 'industry_plan_contains_report' in conflict['issues']
    assert 'industry_report_state_unresolved' not in conflict['issues']
    record, links = source(client)
    reported = evaluate_discovery({**COMMON, 'industry_modules_register': {'items': [{'id': 'sector-review', 'title': 'Food-sector specialist review',
        'record_type': 'reported_review', 'declared_state': 'routed_to_legal_or_risk', 'industry_or_sector': 'Food production',
        'geography_scope': 'Netherlands.', 'activity_scope': 'Packaged products for sale.', 'specialist_question': 'Which specialist work should follow?',
        'reference_source': 'Official authority source.', 'accountable_role': 'Operations owner role', 'specialist_role': 'Qualified adviser',
        'review_on': '2026-12-01', 'reported_decision': 'The adviser recommended a separate legal review.', 'observed_on': '2026-10-10',
        'finding': 'supports', 'finding_reason': 'This report describes the adviser recommendation, not a legal conclusion.', 'evidence_links': links}]}},
        'industry_modules', today=date(2026, 10, 14), evidence_by_id={record.id: record})['discovery_review']['items'][0]
    assert reported['industry_modules_review']['reported_review'] is True
    assert reported['industry_modules_review']['source_review']['evidence_status'] == 'current'
    assert reported['industry_modules_review']['sector_requirements_determined'] is False
    for invalid in ({'declared_state': 'compliant'}, {'record_type': 'approved_module'}, {'unexpected': 'value'}):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [{'id': 'invalid', **invalid}]}, 'industry_modules')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'bad-date', 'review_on': '2026-02-30'}]}, 'industry_modules')
    assert set(INDUSTRY_STATES) == {'unknown', 'potentially_relevant', 'needs_specialist_review', 'routed_to_legal_or_risk', 'not_relevant_by_responsible_human', 'disputed_or_unclear'}


def test_api_persists_context_but_never_exposes_hidden_framework_ids(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'industry_modules_register': {'items': [{'id': 'sector-question', 'title': 'Food production question', 'record_type': 'plan',
            'declared_state': 'needs_specialist_review', 'industry_or_sector': 'Food production', 'geography_scope': 'Netherlands.',
            'activity_scope': 'Preparing packaged products for sale.',
            'reference_source': 'Official national authority source.', 'accountable_role': 'Operations owner role',
            'specialist_role': 'Qualified adviser', 'review_on': '2026-12-01',
            'specialist_question': 'Do human rights issues require qualified review?'}]}}})
    assert response.status_code == 200, response.get_data(as_text=True)
    payload = response.get_json()
    review = payload['discovery_review']['items'][0]['industry_modules_review']
    assert review['sector_requirements_determined'] is False and review['operation_authorized'] is False
    serialized = json.dumps(payload).lower()
    assert 'knowledge_id' not in serialized and 'applied_knowledge' not in serialized
    assert 'business_human_rights' not in serialized and 'ohchr_un_guiding_principles_business_human_rights' not in serialized
