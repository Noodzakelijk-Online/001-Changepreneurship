"""Capability and asset planning stays qualitative, scoped and non-executing."""
from datetime import date
from types import SimpleNamespace
import pytest

from src.data.discovery_fields import CAPABILITIES_ASSETS_EVIDENCE_FIELDS, CAPABILITIES_ASSETS_TOPICS, TEXT_FIELDS
from src.data.capabilities_assets_concept_details import CAPABILITIES_ASSETS_CONCEPT_DETAILS, CAPABILITIES_ASSETS_SOURCES
from src.data.venture_knowledge_catalog import DOCUMENTED_KNOWLEDGE, VentureKnowledgeCatalog
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH='/api/v1/venture-builder/components/capabilities_assets'
ORIGINAL=('capability_needs','distinctive_capabilities','capability_dependencies','capability_evolution','time_and_capacity',
    'knowledge_and_skills','technology_and_tools','data_and_information','cash_and_funding_context','physical_resources',
    'partner_and_network_access','tangible_assets','intangible_assets','asset_control_basis','asset_access_limits',
    'asset_condition_and_continuity','capability_gaps','resource_gaps','develop_or_acquire_options','shared_or_partner_options',
    'dependency_constraints','resource_sufficiency_review','capability_learning_review','asset_retirement_or_transition')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',lambda:(SimpleNamespace(id=91),None,None,200))


def review_for(**answers):
    return evaluate_discovery({**COMMON,'capabilities_assets_register':{'items':[{'id':'draft',**answers}]}},
        'capabilities_assets',today=date(2026,9,23))['discovery_review']['items'][0]


def test_all_declared_topics_are_visible_as_scoped_qualitative_inputs():
    actual=tuple(topic for group in CAPABILITIES_ASSETS_TOPICS.values() for topic in group)
    assert actual==ORIGINAL and len(actual)==24
    assert set(ORIGINAL)<=TEXT_FIELDS['capabilities_assets']
    assert len(CAPABILITIES_ASSETS_EVIDENCE_FIELDS)==5
    assert not {'asset_value','purchase_order','account_password','employee_name','legal_owner_confirmed'}&TEXT_FIELDS['capabilities_assets']


def test_component_catalogue_exposes_the_plan_and_reviewed_connections(client):
    response=client.get('/api/v1/venture-builder/components')
    assert response.status_code==200
    component=next(row for row in response.get_json()['components'] if row['id']=='capabilities_assets')
    register=next(row for row in component['inputs'] if row['key']=='capabilities_assets_register')
    assert register['register_type']=='capabilities_assets' and register['dependency_connections_writable'] is True


def test_partial_plan_is_safe_and_makes_no_valuation_ownership_or_purchase_decision(client):
    response=versioned_post(client,PATH+'/compose',json={'inputs':{**COMMON,'capabilities_assets_register':{'items':[{'id':'draft'}]}}})
    assert response.status_code==200
    row=response.get_json()['discovery_review']['items'][0]
    review=row['capabilities_assets_review']
    assert review['status']=='not_provided' and review['areas']=={}
    assert review['asset_valuation_made'] is False
    assert review['legal_ownership_determined'] is False
    assert review['procurement_or_access_action_taken'] is False
    assert review['quantitative_readiness_score_calculated'] is False
    assert row['dependency_review']=={'status':'not_provided','items':[]}


def test_reported_resource_needs_its_own_date_source_and_reviewable_scope():
    row=review_for(title='Delivery capability',venture_scope='Initial service delivery',accountable_role='Operations role',
        resource_access_state='reported_in_place',technology_and_tools='Shared software access',
        resource_access_observation='A role reported access is active.',review_on='2026-10-01')
    assert 'capabilities_assets_resource_access_needs_evidence' in row['issues']
    assert 'resource_access_on' in row['field_errors']
    assert row['capabilities_assets_review']['areas']['resource_access']['source_review']['evidence_status']=='unlinked'


def test_unknown_status_does_not_claim_a_resource_and_invalid_private_fields_fail_closed():
    row=review_for(title='Early plan',venture_scope='Pilot',accountable_role='Founder role',resource_access_state='unknown',
        technology_and_tools='Potential tool',review_on='2026-10-01')
    assert row['capabilities_assets_review']['areas']['resource_access']['status']=='planned'
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'draft','asset_value':'5000'}]},'capabilities_assets')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'draft','resource_access_state':'purchased'}]},'capabilities_assets')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'draft','resource_access_on':'2026-02-31'}]},'capabilities_assets')


def test_internal_knowledge_binding_uses_only_executed_concepts_and_checked_sources():
    values={**COMMON,'capabilities_assets_register':{'items':[{'id':'plan','title':'Delivery capabilities',
        'venture_scope':'First service release','accountable_role':'Product role','capability_direction_state':'planned',
        'capability_needs':'Integrate and support the service'}]}}
    result=evaluate_discovery(values,'capabilities_assets',today=date(2026,9,23))
    bound=VentureKnowledgeCatalog.bind_evaluation('capabilities_assets',result)
    ids={row['knowledge_id'] for row in bound['applied_knowledge']}
    assert ids=={'venture_capability','resource_based_view','distinctive_capability','dynamic_capability'}
    assert all(row['source_references'] for row in bound['applied_knowledge'])
    assert all('homework' not in row['application_scope'].lower() for row in bound['applied_knowledge'])
    assert {entry['knowledge_id'] for entry in CAPABILITIES_ASSETS_CONCEPT_DETAILS}<=set(DOCUMENTED_KNOWLEDGE)
    assert {'barney_1991','teece_pisano_shuen_1997','oecd_intangible_assets_2012'}<=CAPABILITIES_ASSETS_SOURCES.keys()
