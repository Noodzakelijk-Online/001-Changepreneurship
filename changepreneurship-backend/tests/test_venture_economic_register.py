"""Arrangement review complements, and never replaces, exact scenario arithmetic."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import TEXT_FIELDS
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_economics import evaluate_economics
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import validate_register, evaluate_discovery, DiscoveryRegisterError
from src.services.foundation_evidence import FoundationEvidence
from tests.venture_builder_client import versioned_post, versioned_put
from tests.test_venture_discovery import COMMON, source
from tests.test_venture_value import catalogue

PATH = '/api/v1/venture-builder/components/economic_model'
SCENARIO = {'unit_label': 'session', 'currency': 'EUR', 'price_per_unit': '20', 'variable_cost_per_unit': '8',
            'monthly_fixed_cost': '1000', 'monthly_sales_units': '100'}
ORIGINAL = ('pricing_basis', 'charging_unit', 'usage_unit', 'metering_method', 'cost_aggregation', 'markup', 'margin',
    'price_floors_and_ceilings', 'minimum_charge', 'free_allowances', 'discounts', 'commissions', 'rebates', 'refunds',
    'prepayment', 'wallet_or_credit_balance', 'payment_methods', 'payment_timing', 'billing_frequency', 'invoicing',
    'payment_terms', 'credit_risk', 'tax_and_vat', 'currency', 'partner_economics', 'revenue_recognition', 'unit_economics',
    'contribution_margin', 'break_even_point', 'customer_acquisition_payback', 'subsidies_donations_or_grants', 'economic_sustainability')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def item(**changes):
    return {**{key: 'Declared ' + key for key in ORIGINAL}, 'id': 'arrangement-one', 'title': 'A declared pricing arrangement',
        'accountable_party': 'Founder', 'pricing_mode': 'mixed', 'conversion_rule': 'Reported conversion between measured and charged units',
        'markup_interpretation': 'Declared multiplier, not a margin percentage', 'commission_base': 'Declared base before adjustments',
        'funding_conditions': 'Reported conditions for funding', 'promised_vs_received': 'Proposed amounts are not received cash',
        'jurisdiction': 'Declared jurisdiction, not a compliance decision', 'accounting_scope': 'A proposed accounting policy',
        'observed_result': 'A founder-reported result', 'observation_method': 'Dated observations', 'observation_limits': 'Synthetic incomplete context',
        'finding': 'supports', 'finding_reason': 'A declared interpretation', 'observed_on': '2026-01-01',
        'review_on': (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat(),
        'evidence_links': [], 'dependency_relation_ids': [], **changes}


def compose(client, values):
    return versioned_post(client, PATH + '/compose', json={'inputs': values})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='economic_model').one()


def test_all_original_topics_are_available_without_forcing_an_optional_calculation(client):
    assert len(ORIGINAL) == 32 and set(ORIGINAL) <= TEXT_FIELDS.get('economic', set())
    response = compose(client, {**COMMON, 'economic_register': {'items': [item()]}})
    assert response.status_code == 200
    result = response.get_json()
    assert result['scenario_review']['status'] == 'not_provided'
    assert result['calculated_metrics'] == {}
    assert all(saved().get_section('inputs', {})['economic_register']['items'][0][key] == item()[key] for key in ORIGINAL)


def test_valid_scenario_metrics_survive_incomplete_arrangement(client):
    response = compose(client, {**COMMON, **SCENARIO, 'economic_register': {'items': [{'id': 'partial'}]}})
    assert response.status_code == 200
    result = response.get_json()
    assert result['calculated_metrics'] == evaluate_economics(SCENARIO)['calculated_metrics']
    assert result['scenario_review']['status'] == 'ready_for_review'
    assert result['discovery_review']['items'][0]['status'] == 'needs_input'


def test_legacy_six_input_calculation_does_not_fabricate_arrangements(client):
    result = compose(client, {**COMMON, **SCENARIO}).get_json()
    assert result['calculated_metrics'] == evaluate_economics(SCENARIO)['calculated_metrics']
    assert 'economic_register' not in saved().get_section('inputs', {})
    assert 'discovery_review' not in result


def snapshot():
    record = saved()
    return record.inputs_json, record.outputs_json, record.brain_context_json, record.version, record.version_history_json


def evaluate(proposed):
    return evaluate_discovery({**COMMON, 'economic_register': {'items': [proposed]}}, 'economic')


def write(client, values, operation):
    return compose(client, values) if operation == 'compose' else versioned_put(client, PATH, json={'inputs': values})


def review(client):
    return catalogue(client, 'economic_model')['last_result']


@pytest.mark.parametrize('field,issue', [
    ('charging_unit', 'economic_usage_context_missing'), ('usage_unit', 'economic_usage_context_missing'),
    ('metering_method', 'economic_usage_context_missing'), ('conversion_rule', 'economic_usage_context_missing'),
    ('cost_aggregation', 'economic_usage_context_missing'), ('markup', 'economic_cost_plus_context_missing'),
    ('markup_interpretation', 'economic_markup_margin_distinction_missing'),
    ('commission_base', 'economic_commission_context_missing'), ('partner_economics', 'economic_commission_context_missing'),
    ('funding_conditions', 'economic_funding_context_missing'), ('promised_vs_received', 'economic_funding_context_missing'),
    ('payment_methods', 'economic_collection_context_missing'), ('payment_timing', 'economic_collection_context_missing'),
    ('billing_frequency', 'economic_collection_context_missing'), ('invoicing', 'economic_collection_context_missing'),
    ('payment_terms', 'economic_collection_context_missing'), ('refunds', 'economic_refund_context_missing'),
    ('jurisdiction', 'economic_tax_context_missing'), ('accounting_scope', 'economic_recognition_context_missing'),
    ('observation_method', 'economic_observation_context_missing'), ('observation_limits', 'economic_observation_context_missing'),
    ('observed_result', 'economic_observed_result_missing')])
def test_context_branches_are_real_bounded_checks(field, issue):
    result = evaluate(item(**{field: ''}))
    assert issue in result['discovery_review']['items'][0]['issues']
    assert not result['discovery_review']['launch_authorized'] and result['calculated_metrics'] == {}


def test_credit_risk_declaration_requires_collection_context_but_does_not_assess_risk():
    partial = item(payment_methods='', payment_timing='', billing_frequency='', invoicing='', payment_terms='',
                   promised_vs_received='')
    result = evaluate(partial)
    assert 'economic_collection_context_missing' in result['discovery_review']['items'][0]['issues']
    assert not any('credit' in concept or 'risk' in concept for concept in result['applied_concepts'])

    complete = evaluate(item())
    assert 'economic_collection_context_missing' not in complete['discovery_review']['items'][0]['issues']


@pytest.mark.parametrize('mode,concepts', [
    ('unknown', set()), ('fixed', set()), ('per_unit', {'usage_based_pricing'}),
    ('cost_plus', {'cost_plus_pricing'}), ('commission', set()), ('funded', set()),
    ('mixed', {'usage_based_pricing', 'cost_plus_pricing'})])
def test_pricing_modes_apply_only_executed_narrative_methods(mode, concepts):
    result = evaluate(item(pricing_mode=mode))
    assert set(result['applied_concepts']) == concepts


@pytest.mark.parametrize('mode', ['', 'subscription', None, True, 1, [], {}])
def test_unknown_pricing_enum_is_not_repaired(mode):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(pricing_mode=mode)]}, 'economic')


@pytest.mark.parametrize('finding', ['unknown', 'supports', 'mixed', 'contradicts'])
def test_numeric_validity_is_independent_of_declared_findings(client, finding):
    result = compose(client, {**COMMON, **SCENARIO, 'economic_register': {'items': [item(finding=finding)]}}).get_json()
    assert result['calculated_metrics']['monthly_operating_result'] == '200'
    assert result['scenario_review']['status'] == 'ready_for_review'
    assert not result['discovery_review']['launch_authorized']
    row = result['discovery_review']['items'][0]
    if finding in {'mixed', 'contradicts'}:
        assert row['issues'][0] == ('mixed_findings' if finding == 'mixed' else 'contradiction_reported')
    assert result['record']['confidence_level'] == 'low'


def test_public_schema_groups_optional_arrangements_and_six_original_inputs(client):
    view = catalogue(client, 'economic_model')
    schema = next(field for field in view['inputs'] if field['key'] == 'economic_register')
    assert not schema['required'] and schema['register_type'] == 'economic'
    assert len(schema['sections']) == 5
    assert {field['key'] for field in view['inputs'] if field.get('group') == 'economic_scenario'} == set(SCENARIO)
    assert not any(name in str(view) for name in ('usage_based_pricing', 'cost_plus_pricing', 'applied_knowledge'))


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_each_optional_part_survives_omitted_inputs(client, operation):
    assert compose(client, {**COMMON, **SCENARIO, 'economic_register': {'items': [item()]}}).status_code == 200
    original = saved().get_section('inputs', {})
    assert write(client, {'economic_register': {'items': [item(title='Changed arrangement')]}}, operation).status_code == 200
    current = saved().get_section('inputs', {})
    assert all(current[key] == original[key] for key in (*COMMON, *SCENARIO))
    assert review(client)['calculated_metrics']['monthly_operating_result'] == '200'
    assert write(client, {'price_per_unit': '21'}, operation).status_code == 200
    assert saved().get_section('inputs', {})['economic_register']['items'][0]['title'] == 'Changed arrangement'
    result = review(client)
    if operation == 'record':
        assert result['scenario_review']['status'] == 'needs_recalculation' and result['calculated_metrics'] == {}
        assert compose(client, {}).status_code == 200
    assert review(client)['calculated_metrics']['monthly_operating_result'] == '300'


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('mode', ['omitted', 'echo', 'replacement'])
def test_raw_legacy_extras_are_storage_only_even_full_ui_echo(client, monkeypatch, operation, mode):
    assert compose(client, {**COMMON, **SCENARIO, 'economic_register': {'items': [item()]}}).status_code == 200
    extras = {'legacy_object': {'a': [None, False, 0]}, 'legacy_list': [], 'legacy_null': None, 'legacy_false': False, 'legacy_zero': 0}
    saved().set_section('inputs', {**saved().get_section('inputs', {}), **extras})
    db.session.commit()
    submitted = dict(catalogue(client, 'economic_model')['draft_inputs']) if mode != 'omitted' else {}
    if mode == 'replacement':
        extras.update(legacy_object=[], legacy_list=None, legacy_null=False, legacy_false=0, legacy_zero=None)
        submitted.update(extras)
    from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
    original = VentureKnowledgeCatalog.context_for
    captured = []
    def capture(component_id, domain, inputs):
        captured.append(inputs)
        return original(component_id, domain, inputs)
    monkeypatch.setattr(VentureKnowledgeCatalog, 'context_for', capture)
    assert write(client, submitted, operation).status_code == 200
    current = saved().get_section('inputs', {})
    for key, value in extras.items():
        assert current[key] == value and type(current[key]) is type(value)
    assert all(not set(extras) & set(values) for values in captured)


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('raw', ['{invalid', 'null', '[]', '"text"'])
def test_malformed_saved_container_blocks_writes_and_clears_stale_read_success(client, operation, raw):
    assert compose(client, {**COMMON, **SCENARIO}).status_code == 200
    saved().inputs_json = raw
    db.session.commit()
    before = snapshot()
    result = review(client)
    assert result['calculated_metrics'] == {} and result['discovery_review']['malformed']
    assert write(client, {**COMMON, **SCENARIO}, operation).status_code == 400
    assert snapshot() == before


@pytest.mark.parametrize('key', ['economic_scenario', 'last_result', 'calculated_metrics', 'next_action', 'decision'])
def test_generic_outputs_cannot_forge_derived_scenario(client, key):
    assert compose(client, {**COMMON, **SCENARIO}).status_code == 200
    before = snapshot()
    response = versioned_put(client, PATH, json={'outputs': {key: {'fake': '999'}}})
    assert response.status_code == 400 and snapshot() == before


@pytest.mark.parametrize('mutation', ['extra_key', 'fake_metric', 'missing_status', 'wrong_inputs', 'raw_list'])
def test_malformed_saved_cache_fails_closed_without_mutation(client, mutation):
    assert compose(client, {**COMMON, **SCENARIO, 'economic_register': {'items': [item()]}}).status_code == 200
    outputs = saved().get_section('outputs', {})
    cache = outputs['economic_scenario']
    if mutation == 'extra_key':
        cache['review']['private_probe'] = 'Do not copy this'
    elif mutation == 'fake_metric':
        cache['review']['calculated_metrics']['monthly_operating_result'] = '999'
    elif mutation == 'missing_status':
        cache['review'].pop('status')
    elif mutation == 'wrong_inputs':
        cache['inputs']['price_per_unit'] = '999'
    else:
        outputs['economic_scenario'] = []
    outputs['last_result']['private_probe'] = 'Do not copy this either'
    saved().set_section('outputs', outputs)
    db.session.commit()
    before = snapshot()
    result = review(client)
    assert result['scenario_review']['status'] == 'needs_recalculation'
    assert result['calculated_metrics'] == {} and 'private_probe' not in str(result)
    assert snapshot() == before


def test_legacy_saved_result_is_validated_before_projection(client):
    assert compose(client, {**COMMON, **SCENARIO}).status_code == 200
    outputs = saved().get_section('outputs', {})
    outputs.pop('economic_scenario')
    outputs['last_result'].pop('scenario_review')
    saved().set_section('outputs', outputs)
    db.session.commit()
    assert review(client)['calculated_metrics']['monthly_operating_result'] == '200'
    outputs['last_result']['calculated_metrics']['monthly_operating_result'] = '999'
    saved().set_section('outputs', outputs)
    db.session.commit()
    assert review(client)['calculated_metrics'] == {}


def test_manual_output_and_metadata_updates_preserve_owned_scenario_cache(client):
    assert compose(client, {**COMMON, **SCENARIO}).status_code == 200
    cache = saved().get_section('outputs', {})['economic_scenario']
    response = versioned_put(client, PATH, json={'outputs': {'owner_note': 'Manual note'}, 'review_date': '2027-01-01'})
    assert response.status_code == 200
    assert saved().get_section('outputs', {})['economic_scenario'] == cache
    assert saved().get_section('outputs', {})['owner_note'] == 'Manual note'
    assert review(client)['calculated_metrics']['monthly_operating_result'] == '200'


@pytest.mark.parametrize('field', list(COMMON))
def test_missing_common_context_does_not_hide_behind_valid_arithmetic(client, field):
    values = {**COMMON, **SCENARIO, field: ''}
    assert compose(client, values).status_code == 200
    result = review(client)
    assert result['calculated_metrics'] == {} and result['scenario_review']['calculated_metrics']['monthly_operating_result'] == '200'
    assert saved().get_section('brain_context', {})['applied_concepts'] == []
    assert 'economic_model' in Service._relation_live_attention(91, None, [saved()])


def test_arrangement_currencies_and_multiple_accounts_never_rewrite_scenario(client):
    first, second = item(currency='USD narrative'), item(id='other', currency='Unpriced contribution', pricing_mode='funded')
    result = compose(client, {**COMMON, **SCENARIO, 'economic_register': {'items': [first, second]}}).get_json()
    assert result['scenario_currency'] == 'EUR' and result['calculated_metrics']['monthly_operating_result'] == '200'
    assert len(result['discovery_review']['items']) == 2
    assert saved().get_section('inputs', {})['economic_register']['items'][1]['currency'] == 'Unpriced contribution'


def test_described_wallet_payment_refund_and_tax_execute_nothing(client, monkeypatch):
    from src.models.credits import CreditAccount, CreditCheckoutIntent, CreditLedgerEntry, MARKUP_MULTIPLIER, CREDIT_VALUE_EUR
    from sqlalchemy import text
    account = CreditAccount(user_id=91, balance=37, monthly_cap=90, monthly_spend=13)
    db.session.add(account)
    db.session.flush()
    db.session.add(CreditLedgerEntry(user_id=91, account_id=account.id, action_type='synthetic_prior_action',
        category='RESEARCH', billed_credits=13, balance_after=37, actual_cost_eur=0.52, status='CHARGED'))
    db.session.commit()
    tables = [table for table in db.metadata.sorted_tables if any(term in table.name for term in ('credit', 'payment', 'billing'))]
    before = {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables}
    account_count = CreditAccount.query.count()
    checkout_count = CreditCheckoutIntent.query.count()
    def forbidden(*_args, **_kwargs):
        raise AssertionError('Scenario analysis must not contact a provider')
    import requests
    monkeypatch.setattr(requests.sessions.Session, 'request', forbidden)
    assert compose(client, {**COMMON, **SCENARIO, 'economic_register': {'items': [item()]}}).status_code == 200
    assert CreditAccount.query.count() == account_count and CreditCheckoutIntent.query.count() == checkout_count
    assert {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables} == before
    assert MARKUP_MULTIPLIER == 2.5 and CREDIT_VALUE_EUR == 0.10


@pytest.mark.parametrize('strength,status', [('DIRECT', 'current'), ('BEHAVIORAL', 'current'), ('DESK_RESEARCH', 'weak'),
    ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_arrangement_sources_retain_direct_evidence_policy(client, strength, status):
    _, links = source(client, strength=strength)
    assert compose(client, {**COMMON, **SCENARIO, 'economic_register': {'items': [item(evidence_links=links)]}}).status_code == 200
    result = review(client)
    assert result['discovery_review']['items'][0]['evidence_status'] == status
    assert result['calculated_metrics']['monthly_operating_result'] == '200'


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_changed_source_409_preserves_calculation_register_and_history(client, operation):
    evidence, links = source(client)
    values = {**COMMON, **SCENARIO, 'economic_register': {'items': [item(evidence_links=links)]}}
    assert compose(client, values).status_code == 200
    before = snapshot()
    evidence.description = 'Changed source facts'
    db.session.commit()
    response = write(client, values, operation)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert snapshot() == before
    current = review(client)
    assert current['calculated_metrics']['monthly_operating_result'] == '200'
    assert current['discovery_review']['items'][0]['evidence_status'] == 'changed'
    links[0]['basis'] = FoundationEvidence.basis(evidence)
    assert write(client, values, operation).status_code == 200


def test_clock_expiry_does_not_recalculate_or_mutate_saved_scenario(client, monkeypatch):
    evidence, links = source(client)
    assert compose(client, {**COMMON, **SCENARIO, 'economic_register': {'items': [item(evidence_links=links)]}}).status_code == 200
    before, basis = snapshot(), FoundationEvidence.basis(evidence)
    future = datetime.now(timezone.utc) + timedelta(days=31)
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return future.astimezone(tz) if tz else future.replace(tzinfo=None)
    monkeypatch.setattr('src.services.foundation_evidence.datetime', Clock)
    current = review(client)
    assert current['discovery_review']['items'][0]['evidence_status'] == 'stale'
    assert current['calculated_metrics']['monthly_operating_result'] == '200'
    assert snapshot() == before and FoundationEvidence.basis(evidence) == basis


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_foreign_venture_owner_or_missing_sources_do_not_cross_scope(client, operation):
    from src.models.venture_record import VentureRecord
    assert compose(client, {**COMMON, **SCENARIO}).status_code == 200
    before = snapshot()
    other = VentureRecord(user_id=91, is_active=False)
    db.session.add(other)
    db.session.commit()
    for links in (source(client, user_id=92)[1], source(client, venture_id=other.id)[1], [{'id': 2147483647, 'basis': '0' * 64}]):
        response = write(client, {'economic_register': {'items': [item(evidence_links=links)]}}, operation)
        assert response.status_code == 400 and snapshot() == before


@pytest.mark.parametrize('patch', [
    {'id': True}, {'id': 'bad id'}, {'id': 'x' * 81}, {'title': 1}, {'title': 'x' * 2001}, {'extra_private': 'x'},
    {'finding': ''}, {'finding': 'verified'}, {'observed_on': '20260201'}, {'observed_on': '2026-W01-1'},
    {'review_on': '2026-02-30'}, {'evidence_links': None}, {'evidence_links': [{'id': True, 'basis': '0' * 64}]},
    {'evidence_links': [{'id': 2147483648, 'basis': '0' * 64}]}, {'dependency_relation_ids': None},
    {'dependency_relation_ids': [True]}, {'dependency_relation_ids': ['a', 'a']}, {'dependency_relation_ids': ['a b']},
    {'dependency_relation_ids': [str(i) for i in range(51)]}])
def test_strict_shapes_never_silently_repair(patch):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**patch)]}, 'economic')


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('bad', [None, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(dependency_relation_ids=None)]}])
def test_malformed_register_cannot_be_erased_by_omission(client, operation, bad):
    assert compose(client, {**COMMON, **SCENARIO}).status_code == 200
    saved().set_section('inputs', {**COMMON, **SCENARIO, 'economic_register': bad})
    db.session.commit()
    before = snapshot()
    assert review(client)['discovery_review']['malformed']
    assert write(client, {}, operation).status_code == 400 and snapshot() == before


def connect(client, target='venture_identity', source_id='economic_model', identifier='context-one', kind='informed_by', venture_id=None):
    from tests.test_component_relations import relation, put
    relation_value = relation(client, target=target, source=source_id, identifier=identifier, kind=kind, venture_id=venture_id)
    response = put(client, [relation_value], source_id, venture_id=venture_id)
    assert response.status_code == 200, response.get_json()
    return relation_value


def current_values(client):
    evidence, links = source(client)
    return evidence, {**COMMON, **SCENARIO, 'economic_register': {'items': [item(evidence_links=links)]}}


def test_dependencies_reference_only_own_economic_source(client):
    _, values = current_values(client)
    assert compose(client, values).status_code == 200
    connect(client, source_id='strategic_choices', identifier='same')
    values['economic_register']['items'][0]['dependency_relation_ids'] = ['same']
    assert compose(client, values).status_code == 400
    connect(client, target='purpose_mission_vision', identifier='same')
    assert compose(client, values).status_code == 200
    own = Service._component_dependency_snapshot(91, None, 'economic_model')['dependency_options'][0]
    strategy = Service._strategy_dependency_snapshot(91, None)['dependency_options'][0]
    assert own['target_component_id'] == 'purpose_mission_vision' and strategy['target_component_id'] == 'venture_identity'


def test_dependency_reference_is_scoped_to_owner_and_venture(client, monkeypatch):
    from src.models.venture import Venture
    _, values = current_values(client)
    assert compose(client, values).status_code == 200
    second = Venture(user_id=91, venture_name='Other owned venture')
    foreign = Venture(user_id=92, venture_name='Other owner private venture')
    db.session.add_all([second, foreign])
    db.session.commit()
    Service.catalogue(91, second.id)
    connect(client, venture_id=second.id, identifier='other-scope')
    before = snapshot()
    values['economic_register']['items'][0]['dependency_relation_ids'] = ['other-scope']
    assert compose(client, values).status_code == 400 and snapshot() == before
    assert client.get(PATH + '/connections', query_string={'venture_id': foreign.id}).status_code == 404
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    schema = next(field for field in catalogue(client, 'economic_model')['inputs'] if field['key'] == 'economic_register')
    assert schema['dependency_options'] == []
    assert compose(client, {**COMMON, 'economic_register': {'items': [item(dependency_relation_ids=['other-scope'])]}}).status_code == 400


@pytest.mark.parametrize('kind', ['informed_by', 'depends_on'])
def test_strategy_economic_cycles_are_finite_and_acknowledgments_do_not_pingpong(client, monkeypatch, kind):
    from tests.test_venture_strategy import current_item as strategy_item, compose as strategy_compose
    from tests.test_component_relations import get
    _, strategic = strategy_item(client)
    _, values = current_values(client)
    assert strategy_compose(client, strategic).status_code == compose(client, values).status_code == 200
    connect(client, 'strategic_choices', kind=kind)
    values['economic_register']['items'][0]['dependency_relation_ids'] = ['context-one']
    assert compose(client, values).status_code == 200
    connect(client, 'economic_model', 'strategic_choices', identifier='back-link', kind=kind)
    strategic['dependency_relation_ids'] = ['back-link']
    assert strategy_compose(client, strategic).status_code == 200
    connect(client, 'strategic_choices', kind=kind)
    connect(client, 'economic_model', 'strategic_choices', identifier='back-link', kind=kind)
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
    before = snapshot()
    bases = {key: get(client, key).get_json()['relations'][0]['current_basis'] for key in ('strategic_choices', 'economic_model')}
    for _ in range(2):
        row = review(client)['discovery_review']['items'][0]['dependency_review']['items'][0]
        assert row['status'] == ('current' if kind == 'informed_by' else 'needs_review')
        for key, value in bases.items():
            assert get(client, key).get_json()['relations'][0]['current_basis'] == value
    assert depth[1] == 1 and snapshot() == before
    assert review(client)['calculated_metrics']['monthly_operating_result'] == '200'


def test_missing_canonical_reference_remains_visible_and_requires_explicit_repair(client, monkeypatch):
    _, values = current_values(client)
    assert compose(client, values).status_code == 200
    def forbidden(*_args, **_kwargs):
        raise AssertionError('Recursive graph construction')
    monkeypatch.setattr(Service, '_relations_graph', forbidden)
    values['economic_register']['items'][0]['dependency_relation_ids'] = ['missing']
    result = Service._discovery_evaluation(91, None, 'economic_model', values, include_dependencies=False)
    assert 'dependency_unavailable' in result['discovery_review']['items'][0]['issues']


@pytest.mark.parametrize('layer', [0, 1, 2])
def test_deep_market_customer_problem_sources_propagate_without_changing_math_or_records(client, layer):
    from tests.test_venture_market import chain, compose as compose_market
    problem, customer, market, proposed_market = chain(client)
    assert compose_market(client, proposed_market).status_code == 200
    _, values = current_values(client)
    assert compose(client, values).status_code == 200
    connect(client, target='market_demand')
    values['economic_register']['items'][0]['dependency_relation_ids'] = ['context-one']
    assert compose(client, values).status_code == 200
    assert review(client)['discovery_review']['items'][0]['dependency_review']['items'][0]['status'] == 'current'
    before = snapshot()
    all_records = {record.id: (record.inputs_json, record.version, record.version_history_json)
                   for record in VentureComponentRecord.query.all()}
    (problem, customer, market)[layer].description = 'Changed independent upstream source'
    db.session.commit()
    result = review(client)
    assert result['calculated_metrics']['monthly_operating_result'] == '200'
    assert result['discovery_review']['items'][0]['evidence_status'] == 'current'
    assert 'target_review_needed' in result['discovery_review']['items'][0]['dependency_review']['items'][0]['issues']
    assert snapshot() == before
    assert {record.id: (record.inputs_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == all_records


def test_connection_version_change_fences_older_economic_draft(client):
    _, values = current_values(client)
    assert compose(client, values).status_code == 200
    old = saved().version
    connect(client)
    before = snapshot()
    for response in (client.post(PATH + '/compose', json={'base_version': old, 'inputs': values}),
                     client.put(PATH, json={'base_version': old, 'inputs': values})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
        assert snapshot() == before


def test_combined_bindings_are_private_and_only_executed_methods(client):
    _, values = current_values(client)
    result = compose(client, values).get_json()
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {
        'contribution_margin', 'break_even_point', 'cost_volume_profit_analysis', 'usage_based_pricing', 'cost_plus_pricing',
        'fixed_cost', 'variable_cost', 'revenue'}
    assert not any(key in str(result) for key in ('applied_concepts', 'applied_knowledge', 'usage_based_pricing', 'cost_plus_pricing'))


def test_all_success_error_and_auth_responses_are_private(client, monkeypatch):
    responses = [compose(client, {**COMMON, **SCENARIO}), client.get('/api/v1/venture-builder/components'),
        compose(client, {'economic_register': None}), client.put(PATH, json={'base_version': 1, 'inputs': {}})]
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    responses.append(client.get('/api/v1/venture-builder/components'))
    assert [response.status_code for response in responses] == [200, 200, 400, 409, 401]
    for response in responses:
        assert response.headers['Cache-Control'] == 'private, no-store'
        assert response.headers['Referrer-Policy'] == 'no-referrer'


def test_acknowledged_dependent_still_sees_missing_economic_context_without_writes(client):
    from tests.test_component_relations import get
    assert compose(client, {**COMMON, **SCENARIO, 'key_assumption': ''}).status_code == 200
    assert versioned_post(client, '/api/v1/venture-builder/components/venture_identity/compose', json={'inputs': COMMON}).status_code == 200
    connect(client, target='economic_model', source_id='venture_identity')
    before = {record.id: (record.inputs_json, record.outputs_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    relation = get(client, 'venture_identity').get_json()['relations'][0]
    assert relation['status'] == 'needs_review' and 'target_review_needed' in relation['issues']
    assert review(client)['scenario_review']['calculated_metrics']['monthly_operating_result'] == '200'
    assert {record.id: (record.inputs_json, record.outputs_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


def test_deleted_canonical_reference_requires_explicit_clear_without_losing_calculation(client):
    from tests.test_component_relations import put
    _, values = current_values(client)
    assert compose(client, values).status_code == 200
    connect(client)
    values['economic_register']['items'][0]['dependency_relation_ids'] = ['context-one']
    assert compose(client, values).status_code == 200
    assert put(client, [], 'economic_model').status_code == 200
    before = snapshot()
    current = review(client)
    assert current['discovery_review']['items'][0]['dependency_review']['items'][0]['status'] == 'unavailable'
    assert current['calculated_metrics']['monthly_operating_result'] == '200'
    for operation in ('compose', 'record'):
        assert write(client, values, operation).status_code == 400 and snapshot() == before
    values['economic_register']['items'][0]['dependency_relation_ids'] = []
    assert compose(client, values).status_code == 200


def test_missing_new_method_binding_rolls_back_entire_combined_write(client, monkeypatch):
    from src.data.venture_knowledge_catalog import DOCUMENTED_KNOWLEDGE
    _, values = current_values(client)
    assert compose(client, values).status_code == 200
    before = snapshot()
    monkeypatch.delitem(DOCUMENTED_KNOWLEDGE, 'usage_based_pricing')
    values['price_per_unit'] = '21'
    # Post directly with the known optimistic version: a catalogue refresh also
    # evaluates the intentionally removed binding and cannot supply a version.
    response = client.post(PATH + '/compose', json={'inputs': values, 'base_version': saved().version})
    assert response.status_code == 500 and response.get_json()['error_code'] == 'VENTURE_BUILDER_OPERATION_FAILED'
    assert snapshot() == before
