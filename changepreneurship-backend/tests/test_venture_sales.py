"""Sales declarations remain independent from approvals, agreements and payments."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import TEXT_FIELDS
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import validate_register, evaluate_discovery, DiscoveryRegisterError
from src.services.foundation_evidence import FoundationEvidence
from tests.venture_builder_client import versioned_post, versioned_put
from tests.test_venture_discovery import COMMON, source
from tests.test_venture_value import catalogue

PATH = '/api/v1/venture-builder/components/sales_operations'
ORIGINAL = ('sales_model', 'self_service_sales', 'inside_sales', 'field_sales', 'enterprise_sales', 'partner_sales',
    'lead_qualification', 'discovery', 'pipeline', 'sales_stages', 'proposals', 'tendering', 'negotiation', 'pricing_approval',
    'discount_approval', 'contracting', 'forecasting', 'territories', 'quotas', 'sales_compensation', 'sales_enablement',
    'account_management', 'renewals', 'expansion', 'commercial_reporting')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def item(**changes):
    future = (datetime.now(timezone.utc) + timedelta(days=45)).date().isoformat()
    text_fields = ('accountable_party', 'audience_context', 'offer_scope', 'commercial_purpose', 'party_role',
        'stage_entry_conditions', 'stage_exit_conditions', 'next_step', 'handoff_owner', 'handoff_context',
        'qualification_criteria', 'qualification_observation', 'contact_basis', 'contact_scope', 'contact_origin',
        'proposed_price', 'proposed_discount', 'terms_scope', 'price_approval_approver', 'price_approval_scope',
        'price_approval_origin', 'discount_approval_approver', 'discount_approval_scope', 'discount_approval_origin',
        'agreement_scope', 'agreement_origin', 'outcome_observation', 'payment_observation', 'observed_progress',
        'observation_period', 'measurement_method', 'observation_limits', 'forecast_scope', 'forecast_method',
        'forecast_assumptions', 'compensation_scope')
    return {**{key: 'Declared ' + key for key in (*ORIGINAL, *text_fields)}, 'id': 'sale-one', 'title': 'One scoped opportunity',
        'record_type': 'opportunity', 'process_state': 'unknown', 'opportunity_stage': 'reported_closed',
        'qualification_state': 'reported_fit', 'contact_status': 'reported_basis', 'price_approval_status': 'reported_approved',
        'discount_approval_status': 'reported_approved', 'agreement_state': 'reported_signed', 'outcome_state': 'reported_won',
        'payment_state': 'reported_received', 'starts_on': '2026-01-01', 'expected_close_on': '2026-01-11',
        'observed_on': '2026-01-11', 'review_on': future, 'contact_until': future, 'price_approved_on': '2026-01-10',
        'price_approval_until': future, 'discount_approved_on': '2026-01-10', 'discount_approval_until': future,
        'agreement_on': '2026-01-11', 'outcome_on': '2026-01-11', 'payment_on': '2026-01-11',
        'finding': 'supports', 'finding_reason': 'Founder reported interpretation only', 'evidence_links': [], 'dependency_relation_ids': [], **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'sales_register': {'items': [item() if proposed is None else proposed]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='sales_operations').one()


def current_item(client, **changes):
    evidence, links = source(client)
    return evidence, item(evidence_links=links, **changes)


def row(client):
    return catalogue(client, 'sales_operations')['last_result']['discovery_review']['items'][0]


def evaluate(proposed, **kwargs):
    return evaluate_discovery({**COMMON, 'sales_register': {'items': [proposed]}}, 'sales', **kwargs)


def snapshot():
    record = saved()
    return record.inputs_json, record.dependencies_json, record.outputs_json, record.version, record.version_history_json


def write(client, proposed, operation):
    body = {'inputs': {**COMMON, 'sales_register': {'items': [proposed]}}}
    return versioned_post(client, PATH + '/compose', json=body) if operation == 'compose' else versioned_put(client, PATH, json=body)


def test_original_twenty_five_topics_are_distinct_and_persisted(client):
    assert len(ORIGINAL) == 25 and set(ORIGINAL) <= TEXT_FIELDS.get('sales', set())
    assert compose(client).status_code == 200
    current = saved().get_section('inputs', {})['sales_register']['items'][0]
    assert all(current[key] == item()[key] for key in ORIGINAL)


def test_declared_sales_approvals_and_outcomes_never_authorize_execution(client):
    result = compose(client).get_json()
    review = result['discovery_review']['items'][0]['sales_review']
    assert review['send_authorized'] is review['agreement_executed'] is review['payment_executed'] is review['monitoring_active'] is False
    assert result['calculated_metrics'] == {} and result['record']['confidence_level'] == 'low'


def test_partial_record_never_selects_type_or_approval_implicitly(client):
    response = compose(client, {'id': 'draft'})
    assert response.status_code == 200 and response.get_json()['discovery_review']['items'][0]['status'] == 'needs_input'
    current = saved().get_section('inputs', {})['sales_register']['items'][0]
    assert all(current[key] == 'unknown' for key in ('record_type', 'price_approval_status', 'discount_approval_status', 'outcome_state', 'payment_state'))


def process_item(**changes):
    return {'id': 'process', 'record_type': 'process', 'process_state': 'planned', 'title': 'Self-service process',
        'accountable_party': 'Founder', 'audience_context': 'A stated audience', 'offer_scope': 'A stated offer',
        'commercial_purpose': 'Self-service purchase path', 'self_service_sales': 'A proposed self-service process',
        'stage_entry_conditions': 'Declared starting conditions', 'stage_exit_conditions': 'Declared next conditions',
        'next_step': 'Review a proposed process', 'starts_on': '2099-01-01', 'review_on': '2099-01-02', **changes}


@pytest.mark.parametrize('qualification', ['unknown', 'reported_fit', 'not_fit', 'mixed'])
@pytest.mark.parametrize('contact', ['unknown', 'reported_basis', 'restricted', 'withdrawn', 'not_applicable'])
def test_qualification_never_supplies_contact_rights(qualification, contact):
    current = evaluate(item(qualification_state=qualification, contact_status=contact))['discovery_review']['items'][0]
    assert current['sales_review']['qualification_state'] == qualification and current['sales_review']['contact_status'] == contact
    assert current['sales_review']['send_authorized'] is False
    if contact in {'restricted', 'withdrawn'}:
        assert 'sales_contact_' + contact in current['issues'] and 'record-specific contact' in current['next_action']


@pytest.mark.parametrize('price', ['unknown', 'requested', 'reported_approved', 'restricted', 'withdrawn', 'not_required'])
@pytest.mark.parametrize('discount', ['unknown', 'requested', 'reported_approved', 'restricted', 'withdrawn', 'not_required'])
def test_price_and_discount_approvals_stay_independent(price, discount):
    current = evaluate(item(price_approval_status=price, discount_approval_status=discount))['discovery_review']['items'][0]
    assert current['sales_review']['price_approval_status'] == price and current['sales_review']['discount_approval_status'] == discount
    assert current['sales_review']['agreement_executed'] is False
    for prefix, status in (('price', price), ('discount', discount)):
        if status in {'restricted', 'withdrawn'}:
            assert 'sales_' + prefix + '_approval_' + status in current['issues']


@pytest.mark.parametrize('agreement', ['unknown', 'proposed', 'reported_agreed', 'reported_signed', 'disputed', 'withdrawn'])
@pytest.mark.parametrize('payment', ['unknown', 'not_requested', 'requested', 'reported_received', 'disputed', 'refunded'])
def test_agreement_outcome_and_payment_do_not_reclassify_each_other(agreement, payment):
    current = evaluate(item(agreement_state=agreement, payment_state=payment, outcome_state='reported_won'))['discovery_review']['items'][0]
    assert current['sales_review']['agreement_state'] == agreement and current['sales_review']['payment_state'] == payment
    assert current['sales_review']['outcome_state'] == 'reported_won'
    assert current['sales_review']['payment_executed'] is False
    assert ('sales_won_agreement_needs_review' in current['issues']) is (agreement not in {'reported_agreed', 'reported_signed'})


def test_self_service_process_does_not_require_enterprise_tender_approval_or_actual_outcome(client):
    response = compose(client, process_item())
    assert response.status_code == 200
    current = row(client)
    assert current['sales_review']['record_type'] == 'process'
    assert all(current['sales_review'][key] == 'unknown' for key in ('opportunity_stage', 'agreement_state', 'payment_state', 'outcome_state'))
    assert not any(issue.startswith(('sales_price_', 'sales_discount_', 'sales_agreement_', 'sales_payment_', 'sales_outcome_')) for issue in current['issues'])
    assert 'sales_observation_context_missing' not in current['issues']
    assert evaluate(process_item())['applied_concepts'] == ['sales_process']


@pytest.mark.parametrize('field', ['party_role', 'handoff_owner', 'handoff_context', 'contact_scope', 'terms_scope', 'observation_limits'])
def test_partner_sales_requires_scope_without_inventing_agency(field):
    current = evaluate(item(**{field: ''}))['discovery_review']['items'][0]
    assert 'sales_partner_context_missing' in current['issues']


@pytest.mark.parametrize('prefix', ['price', 'discount'])
@pytest.mark.parametrize('field', ['approval_approver', 'approval_scope', 'approval_origin'])
def test_not_required_is_a_declared_exception_requiring_own_context(prefix, field):
    current = evaluate(item(**{prefix + '_approval_status': 'not_required', prefix + '_' + field: ''}))['discovery_review']['items'][0]
    assert 'sales_' + prefix + '_approval_context_missing' in current['issues']
    assert current['sales_review'][prefix + '_approval_status'] == 'not_required'


@pytest.mark.parametrize('field', ['observed_progress', 'qualification_observation', 'outcome_observation', 'payment_observation',
    'observed_on', 'price_approved_on', 'discount_approved_on', 'agreement_on', 'outcome_on', 'payment_on'])
def test_explicit_observations_under_unknown_states_need_own_dated_evidence(field):
    proposed = process_item(**{field: '2026-01-11' if field.endswith('_on') else 'A founder-reported observation'})
    current = evaluate(proposed)['discovery_review']['items'][0]
    assert 'sales_observation_context_missing' in current['issues'] and 'sales_observation_needs_evidence' in current['issues']
    assert current['sales_review']['payment_state'] == current['sales_review']['agreement_state'] == 'unknown'


@pytest.mark.parametrize('field', ['price_approved_on', 'discount_approved_on', 'agreement_on', 'outcome_on', 'payment_on'])
def test_review_date_cannot_precede_explicit_event_but_raw_event_is_preserved(client, field):
    proposed = item(observed_on='2025-01-01', review_on='2025-02-01', **{field: '2026-01-01'})
    response = compose(client, proposed)
    assert response.status_code == 200
    current = response.get_json()['discovery_review']['items'][0]
    assert 'sales_review_before_event' in current['issues'] and 'review_on' in current['field_errors']
    assert saved().get_section('inputs', {})['sales_register']['items'][0][field] == '2026-01-01'


@pytest.mark.parametrize('changes', [{'agreement_state': 'reported_signed'}, {'payment_state': 'reported_received'},
    {'outcome_observation': 'Reported outcome'}, {'payment_on': '2026-01-11'}])
def test_actual_process_agreement_or_payment_requests_scope_reconciliation(changes):
    current = evaluate(process_item(**changes))['discovery_review']['items'][0]
    assert 'sales_record_scope_needs_review' in current['issues'] and current['sales_review']['record_type'] == 'process'
    planned = evaluate(process_item(agreement_state='proposed', payment_state='requested'))['discovery_review']['items'][0]
    assert 'sales_record_scope_needs_review' not in planned['issues']


@pytest.mark.parametrize('prefix', ['price', 'discount'])
@pytest.mark.parametrize('offset', [-1, 0, 1])
def test_approval_expiry_is_inclusive_and_keeps_reported_approval(client, prefix, offset):
    today = datetime.now(timezone.utc).date()
    _, proposed = current_item(client, **{prefix + '_approval_until': (today + timedelta(days=offset)).isoformat()})
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    current = row(client)
    assert current['sales_review'][prefix + '_approval_expired'] is (offset <= 0)
    assert current['sales_review'][prefix + '_approval_status'] == 'reported_approved'
    assert snapshot() == before


@pytest.mark.parametrize('field', ['price_approved_on', 'discount_approved_on', 'agreement_on', 'outcome_on', 'payment_on', 'observed_on'])
def test_future_reported_events_save_blocked_without_execution(client, field):
    response = compose(client, item(**{field: '2099-01-01'}))
    assert response.status_code == 200 and response.get_json()['status'] == 'needs_input'
    assert field in response.get_json()['discovery_review']['items'][0]['field_errors']
    assert saved().get_section('inputs', {})['sales_register']['items'][0][field] == '2099-01-01'


def test_expected_close_date_does_not_manufacture_win_loss_or_payment(client):
    for expected in ('2025-01-01', '2099-01-01'):
        proposed = process_item(record_type='opportunity', process_state='unknown', opportunity_stage='proposal',
            outcome_state='open', expected_close_on=expected)
        assert compose(client, proposed).status_code == 200
        current = row(client)
        assert current['sales_review']['outcome_state'] == 'open' and current['sales_review']['payment_state'] == 'unknown'
        assert ('sales_expected_close_review_due' in current['issues']) is (expected == '2025-01-01')


def test_private_bindings_are_source_backed_and_public_review_does_not_expose_routing(client):
    _, proposed = current_item(client)
    response = compose(client, proposed)
    assert response.status_code == 200 and row(client)['issues'] == []
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {'sales_process', 'lead_qualification', 'forecasting'}
    assert not {'applied_concepts', 'applied_knowledge', 'source_references'} & set(response.get_json())
    assert 'applied_knowledge' not in str(response.get_json())
    assert len(row(client)['sales_review']) == 51

@pytest.mark.parametrize('strength,status', [('DIRECT', 'current'), ('BEHAVIORAL', 'current'), ('DESK_RESEARCH', 'weak'),
    ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_sources_keep_observation_quality_policy(client, strength, status):
    _, links = source(client, strength=strength)
    assert compose(client, item(evidence_links=links)).status_code == 200
    assert row(client)['evidence_status'] == status
    assert ('sales_observation_needs_evidence' in row(client)['issues']) is (status != 'current')


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_source_changes_conflict_atomically_and_refresh_is_explicit(client, operation):
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    evidence.description = 'Changed sales observation or contact source'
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


@pytest.mark.parametrize('patch', [
    {'id': True}, {'id': 'bad id'}, {'id': 'x' * 81}, {'title': 1}, {'title': 'x' * 2001}, {'extra_private': 'x'},
    {'finding': ''}, {'finding': 'verified'}, {'observed_on': '20260201'}, {'contact_until': '2026-W01-1'},
    {'contact_until': '2026-02-30'}, {'payment_on': '0000-01-01'}, {'evidence_links': None},
    {'evidence_links': [{'id': True, 'basis': '0' * 64}]}, {'evidence_links': [{'id': 2147483648, 'basis': '0' * 64}]},
    {'dependency_relation_ids': None}, {'dependency_relation_ids': [True]}, {'dependency_relation_ids': ['a', 'a']},
    {'dependency_relation_ids': ['a b']}, {'dependency_relation_ids': [str(i) for i in range(51)]},
    {'process_state': ''}, {'process_state': 'executed'}, {'process_state': None}, {'record_type': 'email'},
    {'record_type': ''}, {'record_type': True}, {'contact_status': 'approved'}, {'contact_status': ''},
    {'contact_status': True}, {'qualification_state': 'detected'}, {'qualification_state': ''}])
def test_strict_sales_schema_never_coerces_invalid_states_dates_or_references(patch):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**patch)]}, 'sales')


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('raw', ['invalid JSON', 'null', '[]', '"legacy"'])
def test_malformed_outer_inputs_block_read_success_and_both_writes(client, operation, raw):
    assert compose(client).status_code == 200
    saved().inputs_json = raw
    db.session.commit()
    before = snapshot()
    assert catalogue(client, 'sales_operations')['last_result']['discovery_review']['malformed']
    assert write(client, item(), operation).status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('bad', [None, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(contact_status='approved')]}])
def test_malformed_saved_register_survives_omitted_writes_unchanged(client, operation, bad):
    assert compose(client).status_code == 200
    saved().set_section('inputs', {**COMMON, 'sales_register': bad})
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
    prior_register = saved().get_section('inputs', {})['sales_register']
    values = dict(catalogue(client, 'sales_operations')['draft_inputs']) if mode != 'omitted' else dict(COMMON)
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
    assert current['sales_register'] == prior_register
    for key, value in extras.items():
        assert current[key] == value and type(current[key]) is type(value)
    assert all(not set(extras) & set(inputs) for inputs in captured)

def connect(client, target='venture_identity', source_id='sales_operations', identifier='context-one', kind='informed_by', venture_id=None):
    from tests.test_component_relations import relation, put
    proposed = relation(client, target=target, source=source_id, identifier=identifier, kind=kind, venture_id=venture_id)
    response = put(client, [proposed], source_id, venture_id=venture_id)
    assert response.status_code == 200, response.get_json()
    return proposed


@pytest.mark.parametrize('kind', ['informed_by', 'depends_on'])
def test_sales_brand_cycles_terminate_without_acknowledgment_pingpong(client, monkeypatch, kind):
    from tests.test_venture_brand import current_item as brand_item, compose as compose_brand
    from tests.test_component_relations import get
    _, brand = brand_item(client)
    _, sales = current_item(client)
    assert compose_brand(client, brand).status_code == compose(client, sales).status_code == 200
    connect(client, 'brand_narrative', kind=kind)
    sales['dependency_relation_ids'] = ['context-one']
    assert compose(client, sales).status_code == 200
    connect(client, 'sales_operations', 'brand_narrative', identifier='back-link', kind=kind)
    brand['dependency_relation_ids'] = ['back-link']
    assert compose_brand(client, brand).status_code == 200
    connect(client, 'brand_narrative', kind=kind)
    connect(client, 'sales_operations', 'brand_narrative', identifier='back-link', kind=kind)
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
    bases = {key: get(client, key).get_json()['relations'][0]['current_basis'] for key in ('brand_narrative', 'sales_operations')}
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
    sales = Service._component_dependency_snapshot(91, None, 'sales_operations')['dependency_options'][0]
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
    schema = next(field for field in catalogue(client, 'sales_operations')['inputs'] if field['key'] == 'sales_register')
    assert schema['dependency_options'] == []
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400


def test_deleted_canonical_connection_remains_visible_until_explicit_repair(client):
    from tests.test_component_relations import put
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client)
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert put(client, [], 'sales_operations').status_code == 200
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
    result = Service._discovery_evaluation(91, None, 'sales_operations', {**COMMON,
        'sales_register': {'items': [item(dependency_relation_ids=['missing'])]}}, include_dependencies=False)
    assert 'dependency_unavailable' in result['discovery_review']['items'][0]['issues']


def test_sales_does_not_touch_existing_consents_actions_connections_ledger_or_smtp(client, monkeypatch):
    from sqlalchemy import text
    from src.models.credits import CreditAccount, CreditLedgerEntry
    from src.models.data_consent_log import DataConsentLog
    from src.models.external_connection import ExternalConnection
    from src.models.user_action import UserAction
    from src.services.email_smtp_executor import EmailSmtpExecutor
    from src.services.action_execution_policy import ActionExecutionPolicyService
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
    db.session.commit()
    tables = [table for table in db.metadata.sorted_tables if any(term in table.name for term in ('credit', 'payment', 'billing', 'consent', 'action', 'connection', 'outreach'))]
    before = {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables}
    def forbidden(*_args, **_kwargs):
        raise AssertionError('A sales record must not execute, grant consent or contact an external service')
    import requests
    monkeypatch.setattr(requests.sessions.Session, 'request', forbidden)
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
    monkeypatch.setattr(UserActionService, 'propose_action', forbidden)
    monkeypatch.setattr(UserActionService, 'approve_action', forbidden)
    monkeypatch.setattr(UserActionService, 'queue_action', forbidden)
    monkeypatch.setattr(UserActionService, 'mark_executed', forbidden)
    assert compose(client, item()).status_code == 200
    assert {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables} == before
    assert row(client)['sales_review']['send_authorized'] is False


def test_progressive_schema_has_six_groups_and_all_original_fields(client):
    schema = next(field for field in catalogue(client, 'sales_operations')['inputs'] if field['key'] == 'sales_register')
    assert schema['register_type'] == 'sales' and len(schema['sections']) == 6
    keys = [field['key'] for section in schema['sections'] for field in section['fields']]
    assert len(keys) == len(set(keys)) and set(ORIGINAL) <= set(keys)
    assert schema['dependency_options'] == [] and schema['dependency_connections_writable'] is True


def test_private_headers_cover_success_validation_conflict_and_unauthorized(client, monkeypatch):
    responses = [compose(client), client.get('/api/v1/venture-builder/components'),
        compose(client, item(contact_status='approved')), client.put(PATH, json={'base_version': 1, 'inputs': {}})]
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    responses.append(client.get('/api/v1/venture-builder/components'))
    assert [response.status_code for response in responses] == [200, 200, 400, 409, 401]
    for response in responses:
        assert response.headers['Cache-Control'] == 'private, no-store' and response.headers['Referrer-Policy'] == 'no-referrer'


@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption'])
def test_acknowledged_channel_with_missing_common_context_still_requests_review(client, field):
    from tests.test_component_relations import get
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    values = dict(catalogue(client, 'sales_operations')['draft_inputs'])
    values[field] = ''
    assert versioned_put(client, PATH, json={'inputs': values}).status_code == 200
    review = catalogue(client, 'sales_operations')['last_result']
    assert review['missing_inputs'] and review['discovery_review']['items'][0]['issues'] == []
    connect(client, source_id='venture_identity', target='sales_operations')
    before = {record.id: (record.inputs_json, record.outputs_json, record.dependencies_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    relation = get(client, 'venture_identity').get_json()['relations'][0]
    assert relation['reviewed_basis'] == relation['current_basis'] and 'target_review_needed' in relation['issues']
    assert {record.id: (record.inputs_json, record.outputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


@pytest.mark.parametrize('field', ['contact_until', 'price_approval_until', 'discount_approval_until', 'source'])
def test_clock_only_expiry_is_visible_to_acknowledged_dependents_without_writes(client, monkeypatch, field):
    from tests.test_component_relations import get
    evidence, proposed = current_item(client)
    if field != 'source':
        proposed[field] = (datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat()
    assert compose(client, proposed).status_code == 200
    connect(client, source_id='venture_identity', target='sales_operations')
    assert get(client, 'venture_identity').get_json()['relations'][0]['status'] == 'current'
    before = {record.id: (record.inputs_json, record.outputs_json, record.dependencies_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    if field != 'source':
        monkeypatch.setattr('src.services.venture_discovery.utc_today', lambda: datetime.now(timezone.utc).date() + timedelta(days=3))
    else:
        future = datetime.now(timezone.utc) + timedelta(days=31)
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return future.astimezone(tz) if tz else future.replace(tzinfo=None)
        monkeypatch.setattr('src.services.foundation_evidence.datetime', Clock)
    relation = get(client, 'venture_identity').get_json()['relations'][0]
    assert relation['reviewed_basis'] == relation['current_basis'] and 'target_review_needed' in relation['issues']
    assert row(client)['sales_review']['price_approval_status'] == 'reported_approved'
    assert {record.id: (record.inputs_json, record.outputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


@pytest.mark.parametrize('change', ['withdrawn', 'unavailable', 'source'])
def test_channel_rights_availability_and_sources_propagate_without_sales_mutation(client, change):
    from tests.test_venture_channels import current_item as channel_item, compose as compose_channel
    evidence, channel = channel_item(client)
    assert compose_channel(client, channel).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='channels_distribution')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200 and row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    if change == 'source':
        evidence.description = 'Changed channel source'
        db.session.commit()
    else:
        channel['access_status' if change == 'withdrawn' else 'availability_state'] = change
        assert compose_channel(client, channel).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    assert snapshot() == before


def test_economic_common_context_remains_attention_after_sales_acknowledges_current_basis(client):
    from tests.test_venture_economic_register import SCENARIO
    route = '/api/v1/venture-builder/components/economic_model'
    assert versioned_post(client, route + '/compose', json={'inputs': {**COMMON, **SCENARIO, 'key_assumption': ''}}).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='economic_model')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    assert row(client)['dependency_review']['items'][0]['status'] == 'needs_review' and snapshot() == before


def test_sales_observations_and_permissions_are_not_inherited_from_another_record(client):
    _, complete = current_item(client)
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'sales_register': {'items': [complete, {'id': 'other'}]}}})
    assert response.status_code == 200
    other = next(entry for entry in response.get_json()['discovery_review']['items'] if entry['id'] == 'other')
    assert other['linked_evidence'] == [] and other['sales_review']['contact_status'] == 'unknown'
    assert other['sales_review']['price_approval_status'] == other['sales_review']['discount_approval_status'] == 'unknown'


def test_record_and_evidence_boundaries_are_enforced_before_storage():
    assert len(validate_register({'items': [{'id': str(index)} for index in range(50)]}, 'sales')['items']) == 50
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': str(index)} for index in range(51)]}, 'sales')
    links = [{'id': index + 1, 'basis': '0' * 64} for index in range(20)]
    assert len(validate_register({'items': [item(evidence_links=links)]}, 'sales')['items'][0]['evidence_links']) == 20
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(evidence_links=links + [{'id': 21, 'basis': '0' * 64}])]}, 'sales')


@pytest.mark.parametrize('prefix', ['price', 'discount'])
def test_approval_end_before_approval_is_saved_as_error_without_reclassifying_state(client, prefix):
    proposed = item(**{prefix + '_approved_on': '2026-01-11', prefix + '_approval_until': '2026-01-10'})
    response = compose(client, proposed)
    assert response.status_code == 200
    current = response.get_json()['discovery_review']['items'][0]
    assert prefix + '_approval_until' in current['field_errors']
    assert 'sales_' + prefix + '_approval_end_before_approval' in current['issues']
    assert current['sales_review'][prefix + '_approval_status'] == 'reported_approved'


def test_connection_save_fences_older_sales_draft_atomically(client):
    assert compose(client).status_code == 200
    previous = saved().version
    connect(client)
    before = snapshot()
    for response in (client.post(PATH + '/compose', json={'base_version': previous, 'inputs': COMMON}),
                     client.put(PATH, json={'base_version': previous, 'inputs': COMMON})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
        assert snapshot() == before


@pytest.mark.parametrize('change', ['withdrawn', 'clock', 'source'])
def test_marketing_access_conditions_propagate_without_inheriting_contact_rights(client, monkeypatch, change):
    from tests.test_venture_marketing import current_item as marketing_item, compose as compose_marketing
    evidence, marketing = marketing_item(client, contact_until=(datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat())
    assert compose_marketing(client, marketing).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='marketing_demand')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    if change == 'withdrawn':
        marketing['contact_status'] = 'withdrawn'
        assert compose_marketing(client, marketing).status_code == 200
    elif change == 'clock':
        monkeypatch.setattr('src.services.venture_discovery.utc_today', lambda: datetime.now(timezone.utc).date() + timedelta(days=3))
    else:
        evidence.description = 'Changed upstream marketing source'
        db.session.commit()
    current = row(client)
    assert current['evidence_status'] == 'current' and current['dependency_review']['items'][0]['status'] == 'needs_review'
    assert current['sales_review']['contact_status'] == 'reported_basis' and snapshot() == before


@pytest.mark.parametrize('change', ['source', 'current_state', 'key_assumption', 'excluded'])
def test_business_model_context_and_sources_propagate_without_channel_write(client, change):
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


def test_cost_and_performance_prose_does_not_change_existing_decimal_scenario(client):
    from tests.test_venture_economic_register import SCENARIO
    economic_path = '/api/v1/venture-builder/components/economic_model'
    assert versioned_post(client, economic_path + '/compose', json={'inputs': {**COMMON, **SCENARIO}}).status_code == 200
    economic = VentureComponentRecord.query.filter_by(user_id=91, component_id='economic_model', venture_id=None).one()
    before = economic.inputs_json, economic.outputs_json, economic.version, economic.version_history_json
    result = compose(client, item(proposed_price='USD 99999999999', proposed_discount='EUR 1200', terms_scope='Intentionally different scopes',
        forecasting='100/0', commercial_reporting='Guaranteed sales')).get_json()
    assert result['calculated_metrics'] == {}
    assert (economic.inputs_json, economic.outputs_json, economic.version, economic.version_history_json) == before
    assert catalogue(client, 'economic_model')['last_result']['calculated_metrics']['monthly_operating_result'] == '200'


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
    relation = get(client, 'sales_operations').get_json()['relations'][0]
    assert relation['reviewed_basis'] == relation['current_basis']
    assert ('target_review_needed' in relation['issues']) is (stage != 'active')
    assert current['evidence_status'] == 'current' and current['sales_review']['opportunity_stage'] == 'reported_closed'
    assert {record.id: (record.inputs_json, record.outputs_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before
