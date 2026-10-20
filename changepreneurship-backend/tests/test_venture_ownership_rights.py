"""Ownership arrangements stay founder-described and non-determinative."""
from datetime import date
import json
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import OWNERSHIP_FIELDS, OWNERSHIP_RECORD_TYPES, OWNERSHIP_STATES, REGISTER_KEYS, TEXT_FIELDS
from src.data.financial_concept_details import SOURCES
from src.data.ownership_rights_concept_details import OWNERSHIP_RIGHTS_CONCEPT_DETAILS, OWNERSHIP_RIGHTS_SOURCES
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON, source
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/ownership_rights'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=93), None, None, 200))


def evaluate(*, evidence_by_id=None, **answers):
    result = evaluate_discovery({**COMMON, 'ownership_rights_register': {'items': [{'id': 'rights', **answers}]}},
        'ownership_rights', today=date(2026, 10, 14), evidence_by_id=evidence_by_id)
    return result['discovery_review']['items'][0]


def test_ownership_register_is_registered_and_relatable_to_governance_finance_and_identity(client):
    assert set(OWNERSHIP_FIELDS) <= TEXT_FIELDS['ownership_rights']
    assert set(OWNERSHIP_RECORD_TYPES) == {'plan', 'reported_arrangement', 'reported_change'}
    assert set(OWNERSHIP_STATES) == {'unknown', 'being_discussed', 'proposed', 'reported_agreed', 'under_review', 'disputed', 'ended'}
    result = client.get('/api/v1/venture-builder/components').get_json()
    component = next(row for row in result['components'] if row['id'] == 'ownership_rights')
    register = next(row for row in component['inputs'] if row['key'] == REGISTER_KEYS['ownership_rights'])
    assert register['register_type'] == 'ownership_rights'
    assert register['dependency_connections_writable'] is True
    assert component['state']['version'] >= 1


def test_plan_and_report_are_distinct_and_plans_do_not_claim_agreement_evidence():
    plan = evaluate(title='Founder arrangement', record_type='plan', ownership_state='proposed',
        venture_scope='Proposed founder arrangement for the venture.', parties_or_roles='Founder role and future co-founder role.',
        contribution_summary='Roles and time contributions are still being discussed.',
        economic_rights_summary='Economic rights and their basis need review.',
        decision_rights_summary='Decision arrangements will be designed separately.',
        change_and_transfer_terms='Review changes if a new contributor joins.', accountable_role='Founder role', review_on='2026-12-01')
    assert plan['ownership_review']['status'] == 'needs_review'
    assert plan['ownership_review']['reported_observation'] is False
    assert plan['ownership_review']['source_review']['evidence_status'] == 'unlinked'
    assert 'ownership_report_needs_evidence' not in plan['issues']
    assert plan['ownership_review']['legal_title_verified'] is False

    mixed = evaluate(title='Reported arrangement', record_type='reported_arrangement', ownership_state='reported_agreed',
        venture_scope='Founder arrangement.', parties_or_roles='Founder role and co-founder role.',
        observed_condition='A working arrangement was reported.', observed_on='2026-10-10', finding='mixed',
        finding_reason='The record describes an arrangement, but its legal form has not been reviewed.', review_on='2026-10-20')
    assert mixed['ownership_review']['reported_observation'] is True
    assert 'ownership_report_needs_evidence' in mixed['issues']
    assert mixed['ownership_review']['cap_table_calculated'] is False


def test_report_requires_current_source_date_reason_and_matching_reported_state(client):
    record, links = source(client)
    evidence_by_id = {record.id: record}
    row = evaluate(evidence_by_id=evidence_by_id, title='Reported arrangement', record_type='reported_arrangement',
        ownership_state='reported_agreed', venture_scope='Founder arrangement.', parties_or_roles='Founder role and co-founder role.',
        contribution_summary='Roles and time contributions were described.', economic_rights_summary='Economic terms were reported.',
        decision_rights_summary='Decision arrangements are separately reviewed.', change_and_transfer_terms='Change conditions were reported.',
        accountable_role='Founder role', observed_condition='A draft arrangement was reported as agreed.', observed_on='2026-10-10',
        finding='mixed', finding_reason='The linked note records discussion; signature and legal status are unknown.',
        review_on='2026-10-20', evidence_links=links)
    assert row['ownership_review']['source_review']['evidence_status'] == 'current'
    assert 'ownership_report_needs_evidence' not in row['issues']
    assert row['ownership_review']['agreement_execution_verified'] is False


def test_future_dates_plan_report_conflicts_and_unexpected_fields_fail_closed():
    future = evaluate(title='Future report', record_type='reported_change', ownership_state='reported_agreed',
        venture_scope='Scope.', parties_or_roles='Founder role.', observed_condition='A change was reported.',
        observed_on='2026-10-15', finding='supports', finding_reason='Reported reason.', review_on='2026-10-20')
    assert 'ownership_observation_future' in future['issues']
    assert 'ownership_report_needs_evidence' in future['issues']

    plan_with_report = evaluate(title='Plan', record_type='plan', ownership_state='reported_agreed', venture_scope='Scope.',
        parties_or_roles='Founder role.', accountable_role='Founder role', observed_condition='Reported as agreed.')
    assert 'ownership_plan_contains_report' in plan_with_report['issues']
    assert plan_with_report['field_errors']['ownership_state']

    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'bad', 'record_type': 'legal_opinion'}]}, 'ownership_rights')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'bad', 'ownership_state': 'verified'}]}, 'ownership_rights')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': 'bad', 'private_person_data': 'unexpected'}]}, 'ownership_rights')


def test_internal_source_mapping_is_bounded_and_never_returned_as_a_legal_determination():
    assert len(OWNERSHIP_RIGHTS_CONCEPT_DETAILS) == 2
    source = OWNERSHIP_RIGHTS_SOURCES['oecd_shareholder_rights_2023']
    assert source['url'].endswith('/component-5.html')
    assert source['access_scope'] == 'corporate_shareholder_context_not_local_law_or_universal_venture_structure'
    assert SOURCES['oecd_shareholder_rights_2023'] == source
    for detail in OWNERSHIP_RIGHTS_CONCEPT_DETAILS:
        assert detail['components'] == ['ownership_rights']
        assert detail['formula'] is None
        assert detail['knowledge_id'] in APPLICATION_SCOPES['ownership_rights']
        assert DOCUMENTED_KNOWLEDGE[detail['knowledge_id']]['source_references'][0]['url'] == source['url']


def test_versioned_api_round_trip_preserves_owner_draft_without_private_brain_context(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'ownership_rights_register': {'items': [{'id': 'founders', 'title': 'Founder arrangement', 'record_type': 'plan',
            'ownership_state': 'proposed', 'venture_scope': 'Proposed founder arrangement.',
            'parties_or_roles': 'Founder role and a possible co-founder role.',
            'contribution_summary': 'Roles and expected contribution still need discussion.',
            'economic_rights_summary': 'The economic terms and basis still need review.',
            'decision_rights_summary': 'Decision rights remain under design.',
            'change_and_transfer_terms': 'Revisit the proposal before adding an owner.',
            'accountable_role': 'Founder role', 'review_on': '2026-12-01'}]}}})
    assert response.status_code == 200
    payload = response.get_json()
    item = payload['discovery_review']['items'][0]
    assert item['ownership_review']['scope_defined'] is True
    assert item['ownership_review']['legal_entitlement_determined'] is False
    serialized = json.dumps(payload).lower()
    assert 'applied_knowledge' not in serialized
    assert 'knowledge_id' not in serialized
    assert 'oecd_shareholder_rights_2023' not in serialized
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components']
        if row['id'] == 'ownership_rights')
    assert component['draft_inputs']['ownership_rights_register']['items'][0]['ownership_state'] == 'proposed'
