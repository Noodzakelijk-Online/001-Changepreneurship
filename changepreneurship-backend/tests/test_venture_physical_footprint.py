"""Physical operating context stays founder-described and non-certifying."""
from datetime import date
import json
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import PHYSICAL_CONTROL_CONTEXTS, PHYSICAL_FOOTPRINT_FIELDS, PHYSICAL_RECORD_TYPES, PHYSICAL_SETTINGS, PHYSICAL_STATES, REGISTER_KEYS, TEXT_FIELDS
from src.data.financial_concept_details import SOURCES
from src.data.physical_footprint_concept_details import PHYSICAL_FOOTPRINT_CONCEPT_DETAILS, PHYSICAL_FOOTPRINT_SOURCES
from src.data.venture_knowledge_catalog import APPLICATION_SCOPES, DOCUMENTED_KNOWLEDGE
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON, source
from tests.venture_builder_client import versioned_post

PATH = '/api/v1/venture-builder/components/physical_footprint'


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=93), None, None, 200))


def evaluate(*, evidence_by_id=None, **answers):
    result = evaluate_discovery({**COMMON, 'physical_footprint_register': {'items': [{'id': 'site', **answers}]},
        'ownership_rights_register': {'items': []}}, 'physical_footprint', today=date(2026, 10, 14), evidence_by_id=evidence_by_id)
    return result['discovery_review']['items'][0]


def test_register_is_registered_and_has_explicit_enum_boundaries(client):
    assert set(PHYSICAL_FOOTPRINT_FIELDS) <= TEXT_FIELDS['physical_footprint']
    assert set(PHYSICAL_RECORD_TYPES) == {'plan', 'reported_observation', 'reported_change'}
    assert 'remote_or_distributed' in PHYSICAL_SETTINGS
    assert 'third_party_control' in PHYSICAL_CONTROL_CONTEXTS
    assert 'disrupted' in PHYSICAL_STATES
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components'] if row['id'] == 'physical_footprint')
    register = next(row for row in component['inputs'] if row['key'] == REGISTER_KEYS['physical_footprint'])
    assert register['register_type'] == 'physical_footprint'
    assert register['dependency_connections_writable'] is True


def test_plan_is_not_report_and_holds_privacy_and_calculation_boundaries():
    row = evaluate(title='Distributed working plan', record_type='plan', footprint_state='planned', setting_type='remote_or_distributed',
        operating_scope='Design and customer support.', geographic_scope='Netherlands.', control_context='not_applicable',
        work_pattern='Team works remotely with occasional shared meeting rooms.', access_and_inclusion='Offer accessible remote collaboration and step-free meeting venues.',
        resource_needs='Laptops and meeting space.', energy_and_utilities='Provider electricity information may be relevant later.',
        materials_and_waste='Equipment reuse needs a plan.', physical_continuity='Use another provider if a workspace or network is unavailable.',
        community_or_environment_context='Review supplier and travel assumptions.', accountable_role='Operations lead', review_on='2026-12-01')
    review = row['physical_footprint_review']
    assert review['reported_observation'] is False and review['source_review']['evidence_status'] == 'unlinked'
    assert 'physical_report_needs_evidence' not in row['issues']
    assert review['footprint_calculated'] is review['emissions_calculated'] is False
    assert review['site_address_collected'] is False


def test_report_requires_current_evidence_date_reason_and_report_state(client):
    record, links = source(client)
    row = evaluate(evidence_by_id={record.id: record}, title='Workspace observation', record_type='reported_observation',
        footprint_state='reported_active', setting_type='shared_workspace', operating_scope='Two weekly design sessions.', geographic_scope='Utrecht region.',
        control_context='third_party_control', work_pattern='Team meets on Wednesdays.', access_and_inclusion='Step-free access was reported.', resource_needs='Meeting room and Wi-Fi.',
        physical_continuity='Use a remote meeting if the site is unavailable.', accountable_role='Operations lead', observed_condition='The provider reports that the shared room remains available.',
        observed_on='2026-10-10', finding='mixed', finding_reason='The note confirms booking access but does not verify physical accessibility.', review_on='2026-10-20', evidence_links=links)
    assert row['physical_footprint_review']['source_review']['evidence_status'] == 'current'
    assert 'physical_report_needs_evidence' not in row['issues']
    assert row['physical_footprint_review']['safety_verified'] is False


def test_future_dates_plan_report_conflicts_and_unknown_fields_fail_closed():
    future = evaluate(title='Future report', record_type='reported_change', footprint_state='changed', setting_type='leased_workspace',
        operating_scope='Work sessions.', geographic_scope='Amsterdam area.', observed_condition='A change was reported.', observed_on='2026-10-15',
        finding='supports', finding_reason='Reported reason.', accountable_role='Operations lead', review_on='2026-10-20')
    assert 'physical_observation_future' in future['issues']
    assert 'physical_report_needs_evidence' in future['issues']
    conflict = evaluate(title='Plan', record_type='plan', footprint_state='reported_active', setting_type='owned_workspace', operating_scope='Work.',
        accountable_role='Founder role', observed_condition='Reported active.')
    assert 'physical_plan_contains_report' in conflict['issues']
    assert conflict['field_errors']['footprint_state']
    for invalid in ({'record_type': 'environmental_certificate'}, {'footprint_state': 'verified'}, {'setting_type': 'private_address'}, {'unexpected': 'value'}):
        with pytest.raises(DiscoveryRegisterError):
            validate_register({'items': [{'id': 'bad', **invalid}]}, 'physical_footprint')


def test_source_mapping_is_bounded_and_not_returned_as_calculation_or_authority():
    assert len(PHYSICAL_FOOTPRINT_CONCEPT_DETAILS) == 6
    assert SOURCES['ghg_protocol_corporate_suite_update_2026'] == PHYSICAL_FOOTPRINT_SOURCES['ghg_protocol_corporate_suite_update_2026']
    assert PHYSICAL_FOOTPRINT_SOURCES['ghg_protocol_scope_2_guidance']['checked_on'] == '2026-10-14'
    for detail in PHYSICAL_FOOTPRINT_CONCEPT_DETAILS:
        assert detail['components'] == ['physical_footprint']
        assert detail['formula'] is None and detail['formula_status'] == 'not_applicable'
        assert detail['knowledge_id'] in APPLICATION_SCOPES['physical_footprint']
        assert DOCUMENTED_KNOWLEDGE[detail['knowledge_id']]['source_references']


def test_versioned_api_preserves_owner_draft_without_private_brain_context(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'physical_footprint_register': {'items': [{'id': 'distributed', 'title': 'Distributed operating plan', 'record_type': 'plan',
            'footprint_state': 'planned', 'setting_type': 'remote_or_distributed', 'operating_scope': 'Design and support.',
            'geographic_scope': 'Netherlands.', 'control_context': 'not_applicable', 'work_pattern': 'Remote first.',
            'access_and_inclusion': 'Offer accessible collaboration and meeting options.', 'resource_needs': 'Equipment and meeting space.',
            'physical_continuity': 'Use remote work when a workspace is unavailable.', 'accountable_role': 'Operations role', 'review_on': '2026-12-01'}]}}})
    assert response.status_code == 200
    payload = response.get_json(); review = payload['discovery_review']['items'][0]['physical_footprint_review']
    assert review['scope_defined'] is True and review['environmental_compliance_determined'] is False
    serialized = json.dumps(payload).lower()
    assert 'applied_knowledge' not in serialized and 'knowledge_id' not in serialized and 'ghg_protocol_scope_2_guidance' not in serialized
    component = next(row for row in client.get('/api/v1/venture-builder/components').get_json()['components'] if row['id'] == 'physical_footprint')
    assert component['draft_inputs']['physical_footprint_register']['items'][0]['setting_type'] == 'remote_or_distributed'
