"""Role-based venture governance records remain plans and reports, not legal findings."""
from datetime import date
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import (
    COMPONENT_KINDS, GOVERNANCE_DECISION_STATES, GOVERNANCE_EVIDENCE_FIELDS,
    GOVERNANCE_TOPICS, TEXT_FIELDS, public_input,
)
from src.data.governance_decision_concept_details import (
    GOVERNANCE_DECISION_CONCEPT_DETAILS, GOVERNANCE_DECISION_SOURCES,
)
from src.data.venture_knowledge_catalog import DOCUMENTED_KNOWLEDGE, VentureKnowledgeCatalog
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/governance_decisions'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def review_for(**answers):
    return evaluate_discovery({**COMMON, 'governance_decisions_register': {'items': [{
        'id': 'governance', 'title': 'Decision roles', 'venture_scope': 'Product and spending choices', **answers,
    }]}}, 'governance_decisions', today=date(2026, 10, 14))


def test_component_exposes_progressive_role_based_questions_and_scoped_sources():
    assert COMPONENT_KINDS['governance_decisions'] == 'governance_decisions'
    schema = public_input('governance_decisions')
    assert schema['key'] == 'governance_decisions_register'
    assert [section['key'] for section in schema['sections']] == [
        'scope_and_principles', 'authority_and_decisions', 'oversight_and_accountability',
        'decision_record', 'implementation_observation', 'review_and_learning',
    ]
    fields = [field['key'] for section in schema['sections'] for field in section['fields']]
    assert len(fields) == len(set(fields))
    assert set(GOVERNANCE_EVIDENCE_FIELDS) <= set(fields)
    assert {'decision_record_observation', 'implementation_observation', 'implementation_observation_on',
        'reviewed_on', 'review_on', 'dependency_relation_ids'} <= set(fields)
    assert not {'framework_name', 'methodology', 'board_score', 'compliance_score',
        'legal_authority_established', 'legal_validity', 'personal_profile'} & TEXT_FIELDS['governance_decisions']


def test_planned_roles_and_proposed_decisions_do_not_claim_authority_or_execution():
    row = review_for(governance_purpose='Make spending choices clear', governing_roles='Founder role',
        scope_and_principles_state='planned', decision_status='proposed')['discovery_review']['items'][0]
    review = row['governance_decision_review']
    assert review['areas']['scope_and_principles']['status'] == 'planned'
    assert review['legal_authority_established'] is False
    assert review['compliance_determined'] is False
    assert review['governance_effectiveness_verified'] is False
    assert review['decision_execution_verified'] is False
    assert 'governance_decisions_scope_and_principles_needs_evidence' not in row['issues']


def test_reported_decision_needs_separate_role_rationale_date_and_source():
    row = review_for(decision_status='made_reported', decision_question='Approve a product pilot?',
        decision_rationale='Scope fits available capacity', decision_record='The pilot was approved',
        decision_on='2026-10-10', review_on='2026-11-01')['discovery_review']['items'][0]
    assert 'governance_decisions_decision_record_needs_evidence' in row['issues']
    assert row['governance_decision_review']['decision_source_review']['evidence_status'] == 'unlinked'
    assert row['governance_decision_review']['legal_authority_established'] is False


def test_implementation_is_separate_and_requires_a_reported_implemented_decision():
    row = review_for(implementation_scope='Pilot launch', implementation_observation='Pilot began',
        implementation_observation_on='2026-10-10')['discovery_review']['items'][0]
    assert 'governance_decisions_implementation_without_reported_decision' in row['issues']
    assert 'governance_decisions_implementation_observation_needs_evidence' in row['issues']
    assert row['governance_decision_review']['areas']['implementation_observation']['observation_on'] == '2026-10-10'
    assert row['governance_decision_review']['decision_execution_verified'] is False


def test_unknown_or_future_report_states_and_private_fields_fail_closed():
    for raw in (
        {'decision_status': 'legally_authorized'},
        {'legal_validity': 'yes'},
        {'decision_on': '2026-02-31'},
        {'decision_on': 20261014},
    ):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [{'id': 'record', **raw}]}, 'governance_decisions')
    row = review_for(decision_status='made_reported', decision_on='2026-10-20', decision_question='Approve?')['discovery_review']['items'][0]
    assert row['field_errors']['decision_on']
    assert 'governance_decisions_decision_future' in row['issues']
    assert set(GOVERNANCE_DECISION_STATES) == {'unknown', 'proposed', 'made_reported', 'implemented_reported',
        'deferred_reported', 'withdrawn_reported', 'superseded_reported'}


def test_governance_knowledge_is_bounded_and_has_primary_source_provenance():
    result = review_for(authority_and_decisions_state='planned', decision_rights='Founder role proposes; founder role decides')
    bound = VentureKnowledgeCatalog.bind_evaluation('governance_decisions', result)
    assert {'venture_governance_design', 'venture_decision_rights'} <= {row['knowledge_id'] for row in bound['applied_knowledge']}
    assert all(row['source_references'] for row in bound['applied_knowledge'])
    assert {'venture_governance_design', 'venture_decision_rights', 'venture_startup_governance'} <= set(DOCUMENTED_KNOWLEDGE)
    assert 'oecd_corporate_governance_2023' in GOVERNANCE_DECISION_SOURCES
    assert {row['knowledge_id'] for row in GOVERNANCE_DECISION_CONCEPT_DETAILS} >= {
        'venture_governance_design', 'venture_decision_rights', 'venture_startup_governance'}


def test_versioned_component_write_saves_plan_without_claiming_authority_or_execution(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'governance_decisions_register': {'items': [{
        'id': 'draft-governance', 'title': 'Decision roles', 'venture_scope': 'Product decisions',
        'governance_purpose': 'Keep decisions clear', 'governing_roles': 'Founder role',
        'scope_and_principles_state': 'planned', 'decision_status': 'proposed', 'dependency_relation_ids': [],
    }]}}})
    assert response.status_code == 200
    body = response.get_json()
    item = body['component']['draft_inputs']['governance_decisions_register']['items'][0]
    assert item['decision_status'] == 'proposed'
    review = body['discovery_review']['items'][0]['governance_decision_review']
    assert review['legal_authority_established'] is False
    assert review['decision_execution_verified'] is False
