"""Process definitions and observations never execute a workflow."""
from types import SimpleNamespace
import pytest
from src.data.discovery_fields import TEXT_FIELDS
from src.services.venture_discovery import evaluate_discovery
from tests.test_venture_discovery import COMMON
from tests.venture_builder_client import versioned_post

ORIGINAL = ('end_to_end_value_streams', 'customer_facing_processes', 'management_processes', 'support_processes',
    'process_owners', 'inputs_and_outputs', 'activities', 'hand_offs', 'decision_points', 'dependencies', 'business_rules',
    'standard_operating_procedures', 'exceptions', 'process_controls', 'process_documentation', 'process_metrics',
    'process_automation', 'process_improvement')
PATH = '/api/v1/venture-builder/components/value_streams'

@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))

def test_eighteen_original_topics_are_distinct():
    assert len(ORIGINAL) == 18 and set(ORIGINAL) <= TEXT_FIELDS.get('value_streams', set())

def test_partial_process_saves_without_execution(client):
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'value_streams_register': {'items': [{'id': 'draft'}]}}})
    assert response.status_code == 200
    review = response.get_json()['discovery_review']['items'][0]['value_streams_review']
    assert review['automation_authorized'] is review['workflow_executed'] is False

def test_reported_automation_is_not_an_execution_grant():
    result = evaluate_discovery({**COMMON, 'value_streams_register': {'items': [
        {'id': 'definition', 'automation_state': 'reported_automated'}]}}, 'value_streams')
    assert result['discovery_review']['items'][0]['value_streams_review']['automation_authorized'] is False



from datetime import datetime, timedelta, timezone
from src.data.discovery_fields import VALUE_STREAMS_CHOICES
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import validate_register, DiscoveryRegisterError
from src.services.foundation_evidence import FoundationEvidence
from tests.venture_builder_client import versioned_put
from tests.test_venture_discovery import source
from tests.test_venture_value import catalogue

DATES = ('effective_on', 'ends_on', 'document_reviewed_on', 'control_observed_on', 'exception_observed_on',
    'improvement_observed_on', 'observed_on', 'review_on')
EVENTS = ('document_reviewed_on', 'control_observed_on', 'exception_observed_on', 'improvement_observed_on')
FLAGS = ('workflow_executed', 'automation_authorized', 'control_verified', 'notification_sent')

def item(**changes):
    ordinary = TEXT_FIELDS['value_streams'] - set(VALUE_STREAMS_CHOICES) - set(DATES) - {'id', 'finding', 'finding_reason'}
    return {**{key: 'Declared ' + key for key in ordinary}, **{key: 'unknown' for key in VALUE_STREAMS_CHOICES},
        **{key: '' for key in DATES}, 'id': 'flow-one', 'title': 'One scoped process', 'record_type': 'process',
        'process_category': 'customer_facing', 'document_state': 'reported_reviewed', 'automation_state': 'planned',
        'control_state': 'reported_tested', 'improvement_state': 'proposed', 'dependencies': '',
        'exception_observation': '', 'improvement_result': '', 'effective_on': '2026-01-01', 'ends_on': '2099-01-01',
        'document_reviewed_on': '2026-01-11', 'control_observed_on': '2026-01-11',
        'observed_on': '2026-01-11', 'review_on': '2099-01-01',
        'finding': 'supports', 'finding_reason': 'Reported interpretation with limits', 'evidence_links': [],
        'dependency_relation_ids': [], **changes}

def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'value_streams_register': {'items': [item() if proposed is None else proposed]}}})

def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='value_streams').one()

def current_item(client, **changes):
    evidence, links = source(client)
    return evidence, item(evidence_links=links, **changes)

def row(client):
    return catalogue(client, 'value_streams')['last_result']['discovery_review']['items'][0]

def evaluate(proposed, **kwargs):
    return evaluate_discovery({**COMMON, 'value_streams_register': {'items': [proposed]}}, 'value_streams', **kwargs)

def snapshot():
    record = saved()
    return record.inputs_json, record.dependencies_json, record.outputs_json, record.version, record.version_history_json

def write(client, proposed, operation):
    body = {'inputs': {**COMMON, 'value_streams_register': {'items': [proposed]}}}
    return versioned_post(client, PATH + '/compose', json=body) if operation == 'compose' else versioned_put(client, PATH, json=body)

def plan(**changes):
    return {'id': 'plan', 'record_type': 'process', 'process_category': 'support', 'title': 'Proposed process',
        'accountable_party': 'Founder', 'recipient': 'Declared recipient', 'value_outcome': 'Useful outcome',
        'start_boundary': 'Start condition', 'end_boundary': 'End condition', 'effective_on': '2099-01-01', 'review_on': '2099-02-01', **changes}


def test_private_bindings_are_source_backed_and_public_review_does_not_expose_routing(client):
    _, proposed = current_item(client)
    response = compose(client, proposed)
    assert response.status_code == 200 and row(client)['issues'] == []
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {'process_mapping', 'sipoc', 'process_owner'}
    assert not {'applied_concepts', 'applied_knowledge', 'source_references'} & set(response.get_json())
    assert 'applied_knowledge' not in str(response.get_json())
    assert len(row(client)['value_streams_review']) == 39

@pytest.mark.parametrize('strength,status', [('DIRECT', 'current'), ('BEHAVIORAL', 'current'), ('DESK_RESEARCH', 'weak'),
    ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_sources_keep_observation_quality_policy(client, strength, status):
    _, links = source(client, strength=strength)
    assert compose(client, item(evidence_links=links)).status_code == 200
    assert row(client)['evidence_status'] == status
    assert ('value_streams_observation_needs_evidence' in row(client)['issues']) is (status != 'current')


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_source_changes_conflict_atomically_and_refresh_is_explicit(client, operation):
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    evidence.description = 'Changed customer-care observation source'
    db.session.commit()
    response = write(client, proposed, operation)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert snapshot() == before and row(client)['evidence_status'] == 'changed'
    proposed['evidence_links'][0]['basis'] = FoundationEvidence.basis(evidence)
    assert write(client, proposed, operation).status_code == 200


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_other_owner_other_venture_and_missing_source_cannot_be_linked(client, operation):
    from src.models.venture_record import VentureRecord
    assert compose(client).status_code == 200
    before = snapshot()
    other = VentureRecord(user_id=91, is_active=False)
    db.session.add(other)
    db.session.commit()
    for links in (source(client, user_id=92)[1], source(client, venture_id=other.id)[1], [{'id': 2147483647, 'basis': '0' * 64}]):
        assert write(client, item(evidence_links=links), operation).status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('raw', ['invalid JSON', 'null', '[]', '"legacy"'])
def test_malformed_outer_inputs_block_read_success_and_both_writes(client, operation, raw):
    assert compose(client).status_code == 200
    saved().inputs_json = raw
    db.session.commit()
    before = snapshot()
    assert catalogue(client, 'value_streams')['last_result']['discovery_review']['malformed']
    assert write(client, item(), operation).status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('bad', [None, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(document_state='approved')]}])
def test_malformed_saved_register_survives_omitted_writes_unchanged(client, operation, bad):
    assert compose(client).status_code == 200
    saved().set_section('inputs', {**COMMON, 'value_streams_register': bad})
    db.session.commit()
    before = snapshot()
    response = versioned_post(client, PATH + '/compose', json={'inputs': COMMON}) if operation == 'compose' else versioned_put(client, PATH, json={'inputs': COMMON})
    assert response.status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('mode', ['omitted', 'echo', 'replacement'])
def test_legacy_raw_extras_remain_storage_only_and_preserve_json_types(client, monkeypatch, operation, mode):
    assert compose(client).status_code == 200
    extras = {'legacy_object': {'a': [None, False, 0]}, 'legacy_list': [], 'legacy_null': None, 'legacy_false': False, 'legacy_zero': 0}
    saved().set_section('inputs', {**saved().get_section('inputs', {}), **extras})
    db.session.commit()
    prior_register = saved().get_section('inputs', {})['value_streams_register']
    values = dict(catalogue(client, 'value_streams')['draft_inputs']) if mode != 'omitted' else dict(COMMON)
    if mode == 'replacement':
        extras.update(legacy_object=[], legacy_list=None, legacy_null=False, legacy_false=0, legacy_zero=None)
        values.update(extras)
    from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
    original = VentureKnowledgeCatalog.context_for
    captured = []
    def capture(component_id, domain, inputs):
        captured.append(inputs)
        return original(component_id, domain, inputs)
    monkeypatch.setattr(VentureKnowledgeCatalog, 'context_for', capture)
    response = versioned_post(client, PATH + '/compose', json={'inputs': values}) if operation == 'compose' else versioned_put(client, PATH, json={'inputs': values})
    assert response.status_code == 200
    current = saved().get_section('inputs', {})
    assert current['value_streams_register'] == prior_register
    for key, value in extras.items():
        assert current[key] == value and type(current[key]) is type(value)
    assert all(not set(extras) & set(inputs) for inputs in captured)

def connect(client, target='venture_identity', source_id='value_streams', identifier='context-one', kind='informed_by', venture_id=None):
    from tests.test_component_relations import relation, put
    proposed = relation(client, target=target, source=source_id, identifier=identifier, kind=kind, venture_id=venture_id)
    response = put(client, [proposed], source_id, venture_id=venture_id)
    assert response.status_code == 200, response.get_json()
    return proposed


@pytest.mark.parametrize('kind', ['informed_by', 'depends_on'])
def test_value_stream_brand_cycles_terminate_without_acknowledgment_pingpong(client, monkeypatch, kind):
    from tests.test_venture_brand import current_item as brand_item, compose as compose_brand
    from tests.test_component_relations import get
    _, brand = brand_item(client)
    _, sales = current_item(client)
    assert compose_brand(client, brand).status_code == compose(client, sales).status_code == 200
    connect(client, 'brand_narrative', kind=kind)
    sales['dependency_relation_ids'] = ['context-one']
    assert compose(client, sales).status_code == 200
    connect(client, 'value_streams', 'brand_narrative', identifier='back-link', kind=kind)
    brand['dependency_relation_ids'] = ['back-link']
    assert compose_brand(client, brand).status_code == 200
    connect(client, 'brand_narrative', kind=kind)
    connect(client, 'value_streams', 'brand_narrative', identifier='back-link', kind=kind)
    original = Service._relations_graph
    depth = [0, 0]
    def capture(user_id, venture_id, *args, **kwargs):
        depth[0] += 1
        depth[1] = max(depth[1], depth[0])
        try:
            return original(user_id, venture_id, *args, **kwargs)
        finally:
            depth[0] -= 1
    monkeypatch.setattr(Service, '_relations_graph', capture)
    before = {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    bases = {key: get(client, key).get_json()['relations'][0]['current_basis'] for key in ('brand_narrative', 'value_streams')}
    for _ in range(2):
        current = row(client)['dependency_review']['items'][0]
        assert current['status'] == ('current' if kind == 'informed_by' else 'needs_review')
        assert ('dependency_cycle' in current['issues']) is (kind == 'depends_on')
        for key, value in bases.items():
            assert get(client, key).get_json()['relations'][0]['current_basis'] == value
    assert depth[1] == 1
    assert {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


def test_dependency_id_is_source_component_scoped(client):
    assert compose(client).status_code == 200
    connect(client, source_id='brand_narrative', identifier='same')
    proposed = item(dependency_relation_ids=['same'])
    assert compose(client, proposed).status_code == 400
    connect(client, target='purpose_mission_vision', identifier='same')
    assert compose(client, proposed).status_code == 200
    sales = Service._component_dependency_snapshot(91, None, 'value_streams')['dependency_options'][0]
    brand = Service._component_dependency_snapshot(91, None, 'brand_narrative')['dependency_options'][0]
    assert sales['target_component_id'] == 'purpose_mission_vision' and brand['target_component_id'] == 'venture_identity'


def test_dependency_ids_do_not_cross_owned_ventures_or_owners(client, monkeypatch):
    from src.models.venture import Venture
    assert compose(client).status_code == 200
    other = Venture(user_id=91, venture_name='Other owned venture')
    foreign = Venture(user_id=92, venture_name='Private other owner')
    db.session.add_all([other, foreign])
    db.session.commit()
    Service.catalogue(91, other.id)
    connect(client, venture_id=other.id, identifier='other-scope')
    before = snapshot()
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400 and snapshot() == before
    assert client.get(PATH + '/connections', query_string={'venture_id': foreign.id}).status_code == 404
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    schema = next(field for field in catalogue(client, 'value_streams')['inputs'] if field['key'] == 'value_streams_register')
    assert schema['dependency_options'] == []
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400


def test_deleted_canonical_connection_remains_visible_until_explicit_repair(client):
    from tests.test_component_relations import put
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client)
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert put(client, [], 'value_streams').status_code == 200
    before = snapshot()
    assert row(client)['dependency_review']['items'][0]['status'] == 'unavailable'
    for operation in ('compose', 'record'):
        assert write(client, proposed, operation).status_code == 400 and snapshot() == before
    proposed['dependency_relation_ids'] = []
    assert compose(client, proposed).status_code == 200


def test_base_only_pass_does_not_recurse_into_graph(client, monkeypatch):
    assert compose(client).status_code == 200
    def forbidden(*_args, **_kwargs):
        raise AssertionError('Recursive graph construction')
    monkeypatch.setattr(Service, '_relations_graph', forbidden)
    result = Service._discovery_evaluation(91, None, 'value_streams', {**COMMON,
        'value_streams_register': {'items': [item(dependency_relation_ids=['missing'])]}}, include_dependencies=False)
    assert 'dependency_unavailable' in result['discovery_review']['items'][0]['issues']


def test_record_and_evidence_boundaries_are_enforced_before_storage():
    assert len(validate_register({'items': [{'id': str(index)} for index in range(50)]}, 'value_streams')['items']) == 50
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': str(index)} for index in range(51)]}, 'value_streams')
    links = [{'id': index + 1, 'basis': '0' * 64} for index in range(20)]
    assert len(validate_register({'items': [item(evidence_links=links)]}, 'value_streams')['items'][0]['evidence_links']) == 20
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(evidence_links=links + [{'id': 21, 'basis': '0' * 64}])]}, 'value_streams')


def test_connection_save_fences_older_value_stream_draft_atomically(client):
    assert compose(client).status_code == 200
    previous = saved().version
    connect(client)
    before = snapshot()
    for response in (client.post(PATH + '/compose', json={'base_version': previous, 'inputs': COMMON}),
                     client.put(PATH, json={'base_version': previous, 'inputs': COMMON})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
        assert snapshot() == before


@pytest.mark.parametrize('stage', ['active', 'deprecating', 'retired'])
def test_retired_offering_remains_reviewable_after_explicit_connection_acknowledgement(client, stage):
    from tests.test_component_relations import get
    from tests.test_venture_offering import chain, compose as compose_offering
    *_, offering = chain(client)
    offering.update(lifecycle_stage=stage, retirement_on='2099-01-01' if stage == 'deprecating' else '2026-01-11', transition_plan='Founder-reported transition plan')
    assert compose_offering(client, offering).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='offering_portfolio')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    before = {record.id: (record.inputs_json, record.outputs_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    current = row(client)
    assert current['dependency_review']['items'][0]['status'] == ('current' if stage == 'active' else 'needs_review')
    relation = get(client, 'value_streams').get_json()['relations'][0]
    assert relation['reviewed_basis'] == relation['current_basis']
    assert ('target_review_needed' in relation['issues']) is (stage != 'active')
    assert current['evidence_status'] == 'current' and current['value_streams_review']['document_state'] == 'reported_reviewed'
    assert {record.id: (record.inputs_json, record.outputs_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


@pytest.mark.parametrize('change', ['source', 'current_state', 'key_assumption', 'excluded'])
def test_business_model_context_and_sources_propagate_without_value_stream_write(client, change):
    from tests.test_venture_business_model import chain, compose as compose_model
    *_, model_source, model = chain(client)
    assert compose_model(client, model).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='business_model')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    if change == 'source':
        model_source.description = 'Changed upstream business arrangement source'
        db.session.commit()
    elif change == 'excluded':
        assert versioned_put(client, '/api/v1/venture-builder/components/business_model', json={'applicability': 'not_applicable', 'current_state': 'Explicit synthetic exclusion'}).status_code == 200
    else:
        values = dict(catalogue(client, 'business_model')['draft_inputs'])
        values[change] = 'Changed reported business context'
        assert versioned_put(client, '/api/v1/venture-builder/components/business_model', json={'inputs': values}).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    assert snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('patch', [{'id': True}, {'id': 'bad id'}, {'id': 'x' * 81}, {'title': 1}, {'title': 'x' * 2001},
    {'extra_private': 'x'}, {'finding': 'verified'}, {'evidence_links': None}, {'evidence_links': [{'id': True, 'basis': '0' * 64}]},
    {'evidence_links': [{'id': 2147483648, 'basis': '0' * 64}]}, {'dependency_relation_ids': None},
    {'dependency_relation_ids': ['same', 'same']}, {'dependency_relation_ids': [True]}])
def test_invalid_payloads_are_atomic_without_history_loss(client, operation, patch):
    assert compose(client).status_code == 200
    before = snapshot()
    assert write(client, item(**patch), operation).status_code == 400 and snapshot() == before


def test_private_headers_cover_success_validation_conflict_and_unauthorized(client, monkeypatch):
    responses = [compose(client), client.get('/api/v1/venture-builder/components'),
        compose(client, item(document_state='executed')), client.put(PATH, json={'base_version': 1, 'inputs': {}})]
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    responses.append(client.get('/api/v1/venture-builder/components'))
    assert [response.status_code for response in responses] == [200, 200, 400, 409, 401]
    assert all(response.headers['Cache-Control'] == 'private, no-store' and response.headers['Referrer-Policy'] == 'no-referrer' for response in responses)


def test_value_stream_never_runs_platform_operations_or_mutates_existing_state(client, monkeypatch):
    from sqlalchemy import text
    from src.models.assessment import User
    from src.models.credits import CreditAccount, CreditLedgerEntry
    from src.models.data_consent_log import DataConsentLog
    from src.models.external_connection import ExternalConnection
    from src.models.user_action import UserAction
    from src.services.email_smtp_executor import EmailSmtpExecutor
    from src.services.action_execution_policy import ActionExecutionPolicyService
    db.session.add(User(id=91, username='synthetic-founder', email='founder@example.invalid', password_hash='synthetic-not-a-credential', user_type='STANDARD'))
    db.session.flush()
    account = CreditAccount(user_id=91, balance=37, monthly_cap=90, monthly_spend=13)
    db.session.add(account)
    db.session.flush()
    db.session.add_all([
        CreditLedgerEntry(user_id=91, account_id=account.id, action_type='synthetic_prior_action', category='RESEARCH',
                          billed_credits=13, balance_after=37, actual_cost_eur=0.52, status='CHARGED'),
        DataConsentLog(user_id=91, data_category='EXTERNAL_OUTREACH', consent_given=False, context={'reason': 'Synthetic withdrawal'}),
        DataConsentLog(user_id=91, data_category='ACCOUNT_CONNECTION', consent_given=False),
        ExternalConnection(user_id=91, platform='EMAIL', permission_level='READ_ONLY', connection_status='ACTIVE',
                           external_account_email='synthetic@example.invalid'),
        UserAction(user_id=91, action_type='SEND_OUTREACH', approval_status='APPROVED', source='synthetic_test',
                   action_data={'recipient_email': 'recipient@example.invalid'}, audit_trail=[{'event': 'synthetic_prior_state'}]),
    ])
    from src.models.notification import Notification, NotificationReminder
    from src.models.onboarding import OnboardingSnapshot
    from src.models.ecosystem import VentureStateSnapshot
    from src.models.vos_records import RiskRecord
    db.session.add_all([
        Notification(user_id=91, kind='synthetic_prior_notice', title='Existing founder notice', dedupe_key='prior-flow-test', data={'keep': True}),
        NotificationReminder(user_id=91, title='Existing founder reminder', due_at=datetime(2099, 1, 1), status='SCHEDULED', data={'keep': [False, 0]}),
        OnboardingSnapshot(user_id=91, starting_point='clear_idea', problem_statement='Founder original problem', completed=True,
            raw_intake={'founder': 'untouched'}, do_not_do_yet=['No action'], all_risks=['Original risk']),
        VentureStateSnapshot(user_id=91, snapshot_data={'stage': 'founder-only'}, blockers=['Original blocker'], next_action={'title': 'Original next step'}),
        RiskRecord(user_id=91, risk_text='Original founder risk', severity=4, status='OPEN', source_version='synthetic-prior'),
    ])
    db.session.commit()
    tables = [table for table in db.metadata.sorted_tables if table.name == 'user' or any(term in table.name for term in ('credit', 'payment', 'billing', 'consent', 'action', 'connection', 'outreach', 'notification', 'onboarding', 'risk_record', 'venture_state_snapshot', 'privacy', 'support', 'deletion'))]
    before = {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables}
    def forbidden(*_args, **_kwargs):
        raise AssertionError('A process definition must not execute platform operations or contact external services')
    import requests
    import os
    import subprocess
    monkeypatch.setattr(requests.sessions.Session, 'request', forbidden)
    monkeypatch.setattr(os, 'system', forbidden)
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    monkeypatch.setattr(EmailSmtpExecutor, 'execute', forbidden)
    monkeypatch.setattr(ActionExecutionPolicyService, 'evaluate', forbidden)
    monkeypatch.setattr('src.models.data_consent_log.record_consent', forbidden)
    monkeypatch.setattr(ExternalConnection, 'activate', forbidden)
    monkeypatch.setattr(ExternalConnection, 'revoke', forbidden)
    monkeypatch.setattr(UserAction, 'transition', forbidden)
    from src.services.action_queue_worker import ActionQueueWorker
    from src.services.user_action_service import UserActionService
    monkeypatch.setattr(ActionQueueWorker, 'enqueue', forbidden)
    monkeypatch.setattr(ActionQueueWorker, 'ensure_enqueued', forbidden)
    monkeypatch.setattr(ActionQueueWorker, 'run_once', forbidden)
    from src.services.notification_reminder_worker import NotificationReminderWorker
    monkeypatch.setattr(NotificationReminderWorker, 'run_once', forbidden)
    monkeypatch.setattr(UserActionService, 'propose_action', forbidden)
    monkeypatch.setattr(UserActionService, 'approve_action', forbidden)
    monkeypatch.setattr(UserActionService, 'queue_action', forbidden)
    monkeypatch.setattr(UserActionService, 'mark_executed', forbidden)
    monkeypatch.setattr(UserActionService, 'prepare_execution', forbidden)
    monkeypatch.setattr(UserActionService, 'claim_for_worker', forbidden)
    from src.services.data_privacy_service import DataPrivacyService
    from src.services.notification_service import NotificationService
    from src.services.venture_state_service import VentureStateService
    for name in ('export_user_data', 'delete_account', 'recover_deletion', '_execute_deletion'):
        monkeypatch.setattr(DataPrivacyService, name, forbidden)
    for name in ('emit', 'emit_safely', 'schedule_reminder', 'cancel_reminder', 'retry_reminder', 'mark_read', 'dismiss'):
        monkeypatch.setattr(NotificationService, name, forbidden)
    monkeypatch.setattr(VentureStateService, 'compute', forbidden)
    monkeypatch.setattr('src.routes.onboarding_v1._compute_snapshot', forbidden)
    monkeypatch.setattr('src.routes.onboarding_v1._reconcile_onboarding_risks', forbidden)
    monkeypatch.setattr('src.services.support_bundle_service.create_support_bundle', forbidden)
    proposed = item(document_state='reported_in_use', automation_state='reported_automated', control_state='reported_effective',
        decision_criterion="__import__('os').system('not executed')", business_rules='https://example.invalid/do-not-fetch',
        document_reference='C:/private/do-not-open.docx', exceptions='Do not trigger a worker',
        improvement_result='Reported result without execution', improvement_observed_on='2026-01-11')
    assert compose(client, proposed).status_code == 200
    assert write(client, proposed, 'record').status_code == 200
    assert client.get(PATH + '/history').status_code == 200
    assert client.get(PATH + '/connections').status_code == 200
    assert row(client)['value_streams_review']['document_state'] == 'reported_in_use'
    assert {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables} == before
    assert row(client)['value_streams_review']['workflow_executed'] is False



@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_original_eighteen_topics_roundtrip_as_distinct_fields(client, operation):
    proposed = item(**{key: 'Original topic: ' + key for key in ORIGINAL})
    assert compose(client, proposed).status_code == 200 and write(client, proposed, operation).status_code == 200
    normalized = saved().get_section('inputs', {})['value_streams_register']['items'][0]
    assert all(normalized[key] == proposed[key] for key in ORIGINAL)
    schema = next(field for field in catalogue(client, 'value_streams')['inputs'] if field['key'] == 'value_streams_register')
    fields = [field['key'] for section in schema['sections'] for field in section['fields']]
    assert len(fields) == len(set(fields)) and set(ORIGINAL) <= set(fields) and len(schema['sections']) == 6

@pytest.mark.parametrize('axis,state', [(key, state) for key, states in VALUE_STREAMS_CHOICES.items() for state in states])
def test_document_control_automation_and_improvement_states_are_independent(axis, state):
    proposed = item(**{axis: state})
    current = evaluate(proposed)['discovery_review']['items'][0]['value_streams_review']
    assert all(current[key] == proposed[key] for key in VALUE_STREAMS_CHOICES)
    assert all(current[key] is False for key in FLAGS)

@pytest.mark.parametrize('axis', list(VALUE_STREAMS_CHOICES))
@pytest.mark.parametrize('state', ['', 'executed', None, True])
def test_invalid_state_cannot_be_coerced_into_valid_report(axis, state):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**{axis: state})]}, 'value_streams')

AUXILIARY_CONTEXT = {
    'handoff_context_missing': ('handoff_condition', 'handoff_sender', 'handoff_receiver'),
    'decision_context_missing': ('decision_owner', 'decision_criterion', 'alternative_paths'),
    'control_context_missing': ('control_purpose', 'control_scope', 'control_owner', 'control_method', 'expected_control_condition'),
    'document_context_missing': ('document_owner', 'document_reviewer', 'document_reference', 'review_basis', 'review_scope'),
    'automation_context_missing': ('automation_scope', 'automation_system', 'prerequisite_permissions', 'human_review_boundary', 'failure_condition', 'fallback_owner'),
    'improvement_context_missing': ('proposed_change', 'expected_effect', 'proposed_test', 'change_owner', 'rollback_plan'),
    'measurement_context_missing': ('measurement_definition', 'measurement_window', 'measurement_unit', 'measurement_method'),
    'exception_context_missing': ('exception_trigger', 'exception_route', 'response_owner'),
    'input_output_context_missing': ('input_origin', 'input_description', 'input_acceptance', 'output_description', 'output_recipient', 'output_acceptance'),
}
@pytest.mark.parametrize('issue,field', [(issue, field) for issue, fields in AUXILIARY_CONTEXT.items() for field in fields])
def test_auxiliary_only_plans_activate_context_without_fabricating_observation(issue, field):
    current = evaluate(plan(**{field: 'One planned contextual fact'}))['discovery_review']['items'][0]
    assert 'value_streams_' + issue in current['issues']
    assert 'value_streams_observation_date_missing' not in current['issues']
    assert 'value_streams_observation_needs_evidence' not in current['issues']
    assert all(current['value_streams_review'][key] == 'unknown' for key in ('document_state', 'automation_state', 'control_state', 'exception_state', 'improvement_state'))

def test_version_label_alone_does_not_force_document_or_claim_review():
    current = evaluate(plan(version_label='Draft process version 1'))['discovery_review']['items'][0]
    assert 'value_streams_document_context_missing' not in current['issues']
    assert 'value_streams_document_review_context_missing' not in current['issues']
    assert 'value_streams_document_review_needs_evidence' not in current['issues']

@pytest.mark.parametrize('field,issue', [('handoff_observation', 'handoff_context_missing'), ('decision_observation', 'decision_context_missing'),
    ('control_observation', 'control_context_missing'), ('control_observed_on', 'control_context_missing'),
    ('exception_observation', 'exception_context_missing'), ('exception_observed_on', 'exception_context_missing'),
    ('improvement_result', 'improvement_context_missing'), ('improvement_observed_on', 'improvement_context_missing')])
def test_unknown_state_actual_observations_activate_own_context_and_evidence(field, issue):
    current = evaluate(plan(**{field: '2026-01-11' if field.endswith('_on') else 'A reported observation'}))['discovery_review']['items'][0]
    assert 'value_streams_' + issue in current['issues']
    assert 'value_streams_observation_needs_evidence' in current['issues']
    assert 'value_streams_observation_date_missing' in current['issues']

@pytest.mark.parametrize('field', ['observed_activity', 'observed_outcome', 'observed_on'])
def test_activity_and_output_observations_require_measurement_scope(field):
    current = evaluate(plan(**{field: '2026-01-11' if field.endswith('_on') else 'A reported activity'}))['discovery_review']['items'][0]
    assert 'value_streams_measurement_context_missing' in current['issues']
    assert 'value_streams_observation_needs_evidence' in current['issues']

@pytest.mark.parametrize('field', EVENTS)
def test_future_reported_events_are_saved_blocked_not_rewritten(client, field):
    response = compose(client, item(**{field: '2099-01-01'}))
    assert response.status_code == 200 and response.get_json()['status'] == 'needs_input'
    current = response.get_json()['discovery_review']['items'][0]
    assert field in current['field_errors'] and 'value_streams_' + field.removesuffix('_on') + '_future' in current['issues']
    assert saved().get_section('inputs', {})['value_streams_register']['items'][0][field] == '2099-01-01'

@pytest.mark.parametrize('field', EVENTS)
def test_review_before_each_specific_event_is_saved_blocked(client, field):
    response = compose(client, item(**{field: '2026-02-01', 'review_on': '2026-01-31'}))
    current = response.get_json()['discovery_review']['items'][0]
    assert response.status_code == 200 and 'review_on' in current['field_errors']
    assert 'value_streams_review_before_event' in current['issues']

@pytest.mark.parametrize('field', DATES)
@pytest.mark.parametrize('bad', ['20260101', '2026-W01-1', '2026-02-30', '0000-01-01'])
def test_dates_have_strict_calendar_shape(field, bad):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**{field: bad})]}, 'value_streams')

@pytest.mark.parametrize('state', ['draft', 'reported_reviewed', 'reported_in_use', 'superseded', 'retired'])
@pytest.mark.parametrize('offset', [-1, 0, 1])
def test_effective_end_inclusive_never_transitions_document(state, offset):
    today = datetime.now(timezone.utc).date()
    proposed = item(document_state=state, ends_on=(today + timedelta(days=offset)).isoformat())
    current = evaluate(proposed, today=today)['discovery_review']['items'][0]
    assert current['value_streams_review']['effective_period_ended'] is (offset <= 0)
    assert current['value_streams_review']['document_state'] == state
    assert ('value_streams_effective_period_ended' in current['issues']) is (offset <= 0)

def test_planned_dates_and_responses_do_not_report_execution():
    current = evaluate(plan(effective_on='2099-01-01', ends_on='2099-02-01', exception_route='Planned recovery',
        automation_state='planned', improvement_state='proposed', control_state='planned'))['discovery_review']['items'][0]
    assert 'value_streams_observation_needs_evidence' not in current['issues']
    assert 'value_streams_exception_observation_missing' not in current['issues']
    assert all(current['value_streams_review'][key] is False for key in FLAGS)

@pytest.mark.parametrize('field', ['document_reviewer', 'version_label', 'review_basis', 'review_scope', 'document_reviewed_on'])
def test_reported_document_review_needs_named_scoped_version_context(field):
    current = evaluate(item(**{field: ''}))['discovery_review']['items'][0]
    expected = 'document_context_missing' if field == 'version_label' else 'document_review_context_missing'
    assert 'value_streams_' + expected in current['issues']

@pytest.mark.parametrize('field', ['input_origin', 'input_acceptance', 'output_recipient', 'output_acceptance'])
def test_declared_flow_does_not_supply_missing_directional_requirements(field):
    current = evaluate(item(**{field: ''}))['discovery_review']['items'][0]
    assert 'value_streams_input_output_context_missing' in current['issues']

def test_equal_handoff_roles_request_review_not_automatic_completion():
    current = evaluate(item(handoff_sender='Same role', handoff_receiver='same role'))['discovery_review']['items'][0]
    assert 'value_streams_handoff_roles_review' in current['issues']
    assert current['value_streams_review']['workflow_executed'] is False

@pytest.mark.parametrize('start,end,issue', [('2099-01-01', '2099-02-01', 'observation_before_effective'),
    ('2025-01-01', '2025-02-01', 'observation_after_end')])
def test_actual_observation_outside_declared_window_is_reviewable(start, end, issue):
    current = evaluate(item(effective_on=start, ends_on=end))['discovery_review']['items'][0]
    assert 'value_streams_' + issue in current['issues']
    assert not current['field_errors']

@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption'])
def test_acknowledged_process_missing_common_facts_still_needs_review(client, field):
    from tests.test_component_relations import get
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200 and row(client)['issues'] == []
    values = dict(catalogue(client, 'value_streams')['draft_inputs'])
    values[field] = ''
    assert versioned_put(client, PATH, json={'inputs': values}).status_code == 200 and row(client)['issues'] == []
    connect(client, source_id='venture_identity', target='value_streams')
    before = {record.id: (record.inputs_json, record.outputs_json, record.dependencies_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    relation = get(client, 'venture_identity').get_json()['relations'][0]
    assert relation['reviewed_basis'] == relation['current_basis'] and 'target_review_needed' in relation['issues']
    assert {record.id: (record.inputs_json, record.outputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before

@pytest.mark.parametrize('state', ['reported_reviewed', 'superseded', 'retired'])
def test_document_retirement_remains_attention_after_current_basis_ack(client, state):
    from tests.test_component_relations import get
    _, proposed = current_item(client, document_state=state)
    assert compose(client, proposed).status_code == 200
    connect(client, source_id='venture_identity', target='value_streams')
    before = snapshot()
    relation = get(client, 'venture_identity').get_json()['relations'][0]
    assert relation['reviewed_basis'] == relation['current_basis']
    assert ('target_review_needed' in relation['issues']) is (state != 'reported_reviewed')
    assert row(client)['value_streams_review']['document_state'] == state and snapshot() == before

@pytest.mark.parametrize('condition', ['period', 'source'])
def test_clock_only_expiry_changes_review_not_saved_state(client, monkeypatch, condition):
    from tests.test_component_relations import get
    evidence, proposed = current_item(client, ends_on=(datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat())
    assert compose(client, proposed).status_code == 200 and row(client)['issues'] == []
    connect(client, source_id='venture_identity', target='value_streams')
    assert get(client, 'venture_identity').get_json()['relations'][0]['status'] == 'current'
    before = snapshot()
    if condition == 'period':
        monkeypatch.setattr('src.services.venture_discovery.utc_today', lambda: datetime.now(timezone.utc).date() + timedelta(days=3))
    else:
        future = datetime.now(timezone.utc) + timedelta(days=31)
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return future.astimezone(tz) if tz else future.replace(tzinfo=None)
        monkeypatch.setattr('src.services.foundation_evidence.datetime', Clock)
    assert 'target_review_needed' in get(client, 'venture_identity').get_json()['relations'][0]['issues']
    assert row(client)['value_streams_review']['document_state'] == 'reported_reviewed' and snapshot() == before

@pytest.mark.parametrize('change', ['source', 'acceptance', 'issue', 'privacy', 'current_state'])
def test_customer_success_conditions_propagate_without_process_mutation(client, change):
    from tests.test_venture_customer_success import current_item as care_item, compose as care_compose
    evidence, care = care_item(client)
    assert care_compose(client, care).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='customer_success')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200 and row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    if change == 'source':
        evidence.description = 'Changed customer evidence'
        db.session.commit()
    elif change == 'current_state':
        values = dict(catalogue(client, 'customer_success')['draft_inputs'])
        values['current_state'] = 'Changed customer scope'
        assert versioned_put(client, '/api/v1/venture-builder/components/customer_success', json={'inputs': values}).status_code == 200
    else:
        care[change + '_state'] = 'withdrawn' if change == 'acceptance' else 'disputed'
        assert care_compose(client, care).status_code == 200
    current = row(client)
    assert current['dependency_review']['items'][0]['status'] == 'needs_review' and current['evidence_status'] == 'current'
    assert current['value_streams_review']['automation_authorized'] is False and snapshot() == before

def test_record_evidence_document_review_and_automation_do_not_inherit(client):
    _, complete = current_item(client, automation_state='reported_automated')
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'value_streams_register': {'items': [complete, {'id': 'other'}]}}})
    other = response.get_json()['discovery_review']['items'][1]
    assert other['linked_evidence'] == []
    assert other['value_streams_review']['document_state'] == other['value_streams_review']['automation_state'] == 'unknown'
    assert all(other['value_streams_review'][key] is False for key in FLAGS)


def test_cached_or_caller_supplied_execution_claims_are_not_public_review_truth(client):
    assert compose(client).status_code == 200
    saved().set_section('outputs', {'last_result': {'workflow_executed': True, 'private_probe': 'Do not project',
        'discovery_review': {'items': [{'id': 'flow-one', 'value_streams_review': {'automation_authorized': True}}]}}})
    db.session.commit()
    before = snapshot()
    current = catalogue(client, 'value_streams')['last_result']
    assert current['discovery_review']['items'][0]['value_streams_review']['workflow_executed'] is False
    assert 'private_probe' not in str(current) and snapshot() == before
    assert 'workflow_executed' not in current
    injected = {'last_result': {'workflow_executed': True, 'private_probe': 'Caller-supplied claim'},
                'owner_note': {'keep': False}}
    response = versioned_put(client, PATH, json={'outputs': injected})
    assert response.status_code == 200
    before = snapshot()
    current = catalogue(client, 'value_streams')['last_result']
    assert 'private_probe' not in str(current) and 'workflow_executed' not in current
    assert snapshot() == before and saved().get_section('outputs', {})['owner_note'] == {'keep': False}
    response = compose(client)
    assert response.status_code == 200
    result = response.get_json()
    assert 'private_probe' not in str(result['component']['last_result'])
    assert 'workflow_executed' not in result['component']['last_result']
    assert result['discovery_review']['items'][0]['value_streams_review']['workflow_executed'] is False
