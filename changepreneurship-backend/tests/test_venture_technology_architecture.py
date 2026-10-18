"""Technology planning remains scoped, evidenced and non-executing."""
from datetime import date
from types import SimpleNamespace
import pytest

from src.data.discovery_fields import TEXT_FIELDS, TECHNOLOGY_ARCHITECTURE_TOPICS, TECHNOLOGY_ARCHITECTURE_EVIDENCE_FIELDS
from src.data.technology_architecture_concept_details import TECHNOLOGY_ARCHITECTURE_CONCEPT_DETAILS, TECHNOLOGY_ARCHITECTURE_SOURCES
from src.data.venture_knowledge_catalog import DOCUMENTED_KNOWLEDGE, VentureKnowledgeCatalog
from src.services.venture_discovery import DiscoveryRegisterError, evaluate_discovery, validate_register
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

PATH='/api/v1/venture-builder/components/technology_architecture'
TOPICS=('technology_outcomes','system_scope','users_and_service_boundaries','technical_constraints','system_components',
    'architecture_choices','design_rationale','technical_standards','critical_dependencies','system_integrations',
    'data_flows_and_boundaries','information_responsibilities','interoperability_needs','technology_partners',
    'hosting_and_environment_choices','release_and_change_approach','operational_observability','support_and_maintenance',
    'continuity_assumptions','technology_cost_context','technical_debt_and_tradeoffs','technology_risks_and_constraints',
    'architecture_review_triggers')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',lambda:(SimpleNamespace(id=91),None,None,200))


def review_for(**answers):
    result=evaluate_discovery({**COMMON,'technology_architecture_register':{'items':[{'id':'draft',**answers}]}},
        'technology_architecture',today=date(2026,9,23))
    return result,result['discovery_review']['items'][0]


def test_all_technology_topics_are_progressive_scoped_questions():
    actual=tuple(topic for group in TECHNOLOGY_ARCHITECTURE_TOPICS.values() for topic in group)
    assert actual==TOPICS and len(actual)==23 and len(TECHNOLOGY_ARCHITECTURE_EVIDENCE_FIELDS)==5
    assert set(TOPICS)<=TEXT_FIELDS['technology_architecture']
    assert not {'password','api_key','security_vulnerability','supplier_credentials','architecture_approved'}&TEXT_FIELDS['technology_architecture']


def test_component_catalogue_exposes_the_scoped_register_and_connections(client):
    response=client.get('/api/v1/venture-builder/components')
    assert response.status_code==200
    component=next(row for row in response.get_json()['components'] if row['id']=='technology_architecture')
    register=next(row for row in component['inputs'] if row['key']=='technology_architecture_register')
    assert register['register_type']=='technology_architecture'
    assert register['dependency_connections_writable'] is True
    assert len(register['sections'])==5


def test_reported_technology_needs_its_own_dated_scoped_source():
    _,row=review_for(title='Integration plan',venture_scope='First release',accountable_role='Product role',
        data_and_integration_state='reported_in_place',system_integrations='A partner connection is used',review_on='2026-10-01')
    assert 'technology_architecture_data_and_integration_needs_evidence' in row['issues']
    assert 'data_and_integration_on' in row['field_errors']
    assert row['technology_architecture_review']['areas']['data_and_integration']['source_review']['evidence_status']=='unlinked'


def test_plans_do_not_claim_architecture_approval_or_security_readiness():
    result,row=review_for(title='Initial system plan',venture_scope='First service',accountable_role='Technical lead',
        design_and_dependencies_state='planned',architecture_choices='Use a hosted application service',review_on='2026-10-01')
    review=row['technology_architecture_review']
    assert review['areas']['design_and_dependencies']['status']=='planned'
    assert review['architecture_approved'] is False
    assert review['security_or_privacy_certified'] is False
    assert review['supplier_access_or_configuration_changed'] is False
    assert review['technical_readiness_score_calculated'] is False
    assert result['discovery_review']['launch_authorized'] is False


def test_invalid_private_or_unbounded_fields_fail_closed():
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'draft','api_key':'secret'}]},'technology_architecture')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'draft','delivery_and_operation_state':'deployed'}]},'technology_architecture')
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items':[{'id':'draft','design_and_dependencies_on':'2026-02-31'}]},'technology_architecture')


def test_only_executed_systems_concepts_bind_to_the_private_brain():
    values={**COMMON,'technology_architecture_register':{'items':[{'id':'plan','title':'Integration plan',
        'venture_scope':'First release','accountable_role':'Technical role','data_and_integration_state':'planned',
        'system_integrations':'A partner connection exchanges service events'}]}}
    result=evaluate_discovery(values,'technology_architecture',today=date(2026,9,23))
    bound=VentureKnowledgeCatalog.bind_evaluation('technology_architecture',result)
    ids={row['knowledge_id'] for row in bound['applied_knowledge']}
    assert ids=={'venture_systems_integration'}
    assert all(row['source_references'] for row in bound['applied_knowledge'])
    assert {entry['knowledge_id'] for entry in TECHNOLOGY_ARCHITECTURE_CONCEPT_DETAILS}<=set(DOCUMENTED_KNOWLEDGE)
    assert {'nist_systems_security_engineering','aws_well_architected_pillars','aws_well_architected_definitions'}<=TECHNOLOGY_ARCHITECTURE_SOURCES.keys()


def test_real_component_write_round_trips_the_register_and_private_review(client):
    response=versioned_post(client,PATH+'/compose',json={'inputs':{**COMMON,'technology_architecture_register':{'items':[{
        'id':'plan','title':'System plan','venture_scope':'Initial release','accountable_role':'Technical role',
        'purpose_and_scope_state':'planned','technology_outcomes':'Support first users','review_on':'2026-10-01'}]}}})
    assert response.status_code==200
    body=response.get_json()
    assert body['component']['draft_inputs']['technology_architecture_register']['items'][0]['technology_outcomes']=='Support first users'
    assert body['discovery_review']['kind']=='technology_architecture'
    assert body['discovery_review']['items'][0]['technology_architecture_review']['architecture_approved'] is False
