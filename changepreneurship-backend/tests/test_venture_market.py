"""Original market scope, decimal estimate arithmetic and live scoped evidence."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import random

import pytest

from src.data.discovery_fields import TEXT_FIELDS, MARKET_TOPICS
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import evaluate_discovery, validate_register, validate_market_estimate, review_market_estimate, DiscoveryRegisterError, problem_basis
from tests.venture_builder_client import versioned_post, versioned_put
from tests.test_venture_discovery import COMMON, source
from tests.test_venture_value import catalogue, customer_chain, customer_options

PATH = '/api/v1/venture-builder/components/market_demand'
# Original22topics, TAM/SAM/SOM deliberately represented by three separate fields.
ORIGINAL = ('market_definition', 'category_definition', 'market_boundaries', 'tam_scope', 'sam_scope', 'som_scope',
    'market_segments', 'market_size', 'growth_rate', 'demand_drivers', 'demand_constraints', 'buying_frequency',
    'market_maturity', 'seasonality', 'geographic_variation', 'customer_concentration', 'market_accessibility',
    'route_to_market_availability', 'pricing_norms', 'market_standards', 'category_language', 'market_evidence',
    'adoption_curve', 'emerging_opportunities')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
        lambda: (SimpleNamespace(id=91), None, None, 200))


def estimate(**changes):
    return {'unit': 'organisations', 'currency': '', 'geography': 'Declared local region',
        'period': '2026 calendar year', 'population': 'Independent workshops in this declared scope',
        'source': 'Founder-reported synthetic register', 'method': 'Declared filtered estimate',
        'assumptions': 'Shared population and period; not independently verified',
        'tam': '300', 'sam': '100', 'som': '25', **changes}


def item(**changes):
    now = datetime.now(timezone.utc)
    return {**{key: 'Declared ' + key for key in ORIGINAL}, 'id': 'repair-market', 'title': 'Local repair context',
        'observed_demand': 'Reported direct observations, not inferred from the size estimate',
        'observation_method': 'Observe a bounded scheduling trial', 'observation_limits': 'Synthetic small context only',
        'finding': 'supports', 'finding_reason': 'Founder interpretation requiring review',
        'observed_on': (now - timedelta(days=1)).date().isoformat(),
        'review_on': (now + timedelta(days=14)).date().isoformat(),
        'evidence_links': [], 'customer_links': [], 'market_estimate': estimate(), **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'market_register': {'items': [proposed or item()]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='market_demand').one()


def test_all_original_market_topics_remain_separate_persisted_fields(client):
    assert len(MARKET_TOPICS) == 22
    assert tuple(key for _name, keys in MARKET_TOPICS for key in keys) == ORIGINAL
    assert set(ORIGINAL) <= TEXT_FIELDS.get('market', set())
    assert compose(client).status_code == 200
    stored = saved().get_section('inputs', {})['market_register']['items'][0]
    assert all(stored[key] == item()[key] for key in ORIGINAL)
    schema = next(question for question in catalogue(client, 'market_demand')['inputs'] if question['key'] == 'market_register')
    assert schema['register_type'] == 'market' and len(schema['sections']) == 5
    assert {field['key'] for section in schema['sections'] for field in section['fields']} == (
        TEXT_FIELDS['market'] - {'id'}) | {'market_estimate'}


def test_declared_decimal_estimate_produces_only_bounded_estimated_ratios(client):
    response = compose(client)
    assert response.status_code == 200
    assert 'discovery_review' in response.get_json()
    review = response.get_json()['discovery_review']['items'][0]['market_estimate']
    assert review['ratios'] == {'sam_of_tam_percent': '33.33', 'som_of_sam_percent': '25.00', 'som_of_tam_percent': '8.33'}
    assert review['is_estimate'] is True


def chain(client):
    problem_source, linked_value = customer_chain(client)
    customer_source, customer_evidence = source(client)
    customer = catalogue(client, 'customer_system')['draft_inputs']
    customer['customer_register']['items'][0]['evidence_links'] = customer_evidence
    assert versioned_put(client, '/api/v1/venture-builder/components/customer_system', json={'inputs': customer}).status_code == 200
    current = customer_options(client)[0]
    market_source, market_evidence = source(client)
    return problem_source, customer_source, market_source, item(evidence_links=market_evidence,
        customer_links=[{'id': current['id'], 'basis': current['basis']}])


def row(client):
    return catalogue(client, 'market_demand')['last_result']['discovery_review']['items'][0]


def choices(client, venture_id=None):
    return next(question for question in catalogue(client, 'market_demand', venture_id)['inputs']
        if question['key'] == 'market_register')['customer_options']


def estimate_review(**patch):
    return review_market_estimate(validate_market_estimate(estimate(**patch)))


def test_complete_current_market_records_only_five_executed_private_checks_without_approval(client):
    *_, proposed = chain(client)
    response = compose(client, proposed)
    assert response.status_code == 200
    data = response.get_json()
    assert row(client)['issues'] == []
    assert row(client)['customer_status'] == row(client)['evidence_status'] == 'current'
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {
        'total_addressable_market', 'serviceable_available_market', 'serviceable_obtainable_market',
        'market_segmentation', 'market_potential'}
    assert all(binding['source_references'] for binding in saved().get_section('brain_context', {})['applied_knowledge'])
    assert 'applied_concepts' not in str(data) and 'applied_knowledge' not in str(data)
    assert data['status'] == 'needs_review' and data['calculated_metrics'] == {}
    assert not data['discovery_review']['launch_authorized'] and saved().confidence_level == 'low'


@pytest.mark.parametrize('amount', ['0', '0.000001', '1', '1.000000', '999999999999999.999999', '1000000000000000', '1000000000000000.000000'])
def test_decimal_boundaries_are_exact_and_preserve_original_decimal_text(amount):
    result = validate_market_estimate(estimate(tam=amount, sam=amount, som=amount))
    assert result['tam'] == result['sam'] == result['som'] == amount
    assert estimate_review(tam=amount, sam=amount, som=amount)['status'] == 'needs_review'


@pytest.mark.parametrize('key', ['tam', 'sam', 'som'])
@pytest.mark.parametrize('bad', ['1000000000000000.000001', '1000000000000001', '-1', '-0', '+1', 'NaN', 'Infinity',
    '1e3', '1E3', '1,000', '1,2', '01', '00', '01.2', '.5', '1.', '1.0000001', ' 1', '1 ', ' ', '١', '１',
    '1' * 41, 1, 0, True, False, None])
def test_each_amount_rejects_noncanonical_or_unsafe_numbers_without_float_coercion(key, bad):
    with pytest.raises(DiscoveryRegisterError):
        validate_market_estimate(estimate(**{key: bad}))


@pytest.mark.parametrize('bad', [None, [], 'legacy', {'unexpected': 'x'}, {'unit': 'users'}, {'unit': ''},
    {'geography': 1}, {'period': None}, {'source': True}, {'method': 'x' * 2001}, {'currency': 'EUR'},
    {'unit': 'currency', 'currency': 'eur'}, {'unit': 'currency', 'currency': ' EURO '},
    {'unit': 'currency', 'currency': 'EU'}, {'unit': 'currency', 'currency': '123'}])
def test_estimate_shape_context_and_currency_are_strict(bad):
    with pytest.raises(DiscoveryRegisterError):
        validate_market_estimate(bad)


@pytest.mark.parametrize('unit', ['people', 'organisations', 'transactions', 'currency'])
def test_estimate_units_never_imply_conversion_or_integral_population(unit):
    review = estimate_review(unit=unit, currency='EUR' if unit == 'currency' else '', tam='1.5', sam='0.5', som='0.1')
    assert review['context']['unit'] == unit
    assert review['ratios'] == {'sam_of_tam_percent': '33.33', 'som_of_sam_percent': '20.00', 'som_of_tam_percent': '6.67'}


@pytest.mark.parametrize('key', ['unit', 'geography', 'period', 'population', 'source', 'method', 'assumptions', 'tam', 'sam', 'som', 'currency'])
def test_every_required_estimate_context_and_amount_suppresses_arithmetic_until_complete(key):
    proposed = estimate(unit='currency', currency='EUR')
    proposed[key] = 'unknown' if key == 'unit' else ''
    if key == 'unit':
        proposed['currency'] = ''
    result = evaluate_discovery({'market_register': {'items': [item(market_estimate=proposed)]}}, 'market')
    review = result['discovery_review']['items'][0]['market_estimate']
    assert review['status'] == 'needs_input' and key in review['missing_fields']
    assert all(value is None for value in review['ratios'].values())
    assert 'market_estimate' in result['discovery_review']['items'][0]['field_errors']
    assert result['applied_concepts'] == []


@pytest.mark.parametrize('patch', [{'tam': '1', 'sam': '2', 'som': '0'}, {'tam': '3', 'sam': '1', 'som': '2'},
                                  {'tam': '0', 'sam': '0.000001', 'som': '0'}])
def test_invalid_estimate_hierarchy_is_reviewable_but_never_calculated(patch):
    review = estimate_review(**patch)
    assert review['status'] == 'needs_review'
    assert review['issues'] == ['market_estimate_hierarchy_invalid']
    assert all(value is None for value in review['ratios'].values())


@pytest.mark.parametrize('tam,sam,som,ratios', [
    ('0', '0', '0', {'sam_of_tam_percent': None, 'som_of_sam_percent': None, 'som_of_tam_percent': None}),
    ('1', '0', '0', {'sam_of_tam_percent': '0.00', 'som_of_sam_percent': None, 'som_of_tam_percent': '0.00'}),
])
def test_zero_denominators_remain_undefined_not_fabricated_zero(tam, sam, som, ratios):
    review = estimate_review(tam=tam, sam=sam, som=som)
    assert review['ratios'] == ratios and 'market_estimate_zero_denominator' in review['issues']


def test_explicit_decimal_half_up_tie_and_near_cap_arithmetic():
    assert estimate_review(tam='20000', sam='1', som='1')['ratios']['sam_of_tam_percent'] == '0.01'
    assert estimate_review(tam='1000000000000000', sam='999999999999999.999999', som='0.000001')['ratios'] == {
        'sam_of_tam_percent': '100.00', 'som_of_sam_percent': '0.00', 'som_of_tam_percent': '0.00'}


def test_random_ordered_decimal_ratios_match_independent_integer_rounding_oracle():
    rng = random.Random(9202026)
    for _ in range(120):
        som, sam, tam = sorted(rng.randrange(1, 10**20) for _ in range(3))
        text = lambda value: f'{value // 1000000}.{value % 1000000:06d}'
        review = estimate_review(tam=text(tam), sam=text(sam), som=text(som))
        for name, numerator, denominator in [('sam_of_tam_percent', sam, tam), ('som_of_sam_percent', som, sam), ('som_of_tam_percent', som, tam)]:
            whole, remainder = divmod(numerator * 10000, denominator)
            rounded = whole + (2 * remainder >= denominator)
            assert review['ratios'][name] == f'{rounded // 100}.{rounded % 100:02d}'


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_optional_absent_estimate_never_forces_numeric_sizing_for_qualitative_market(client, write):
    proposed = item()
    proposed.pop('market_estimate')
    proposed.update(market_size='An unknown social market size; not a number', observed_demand='')
    body = {'inputs': {**COMMON, 'market_register': {'items': [proposed]}}}
    response = versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 200
    stored = saved().get_section('inputs', {})['market_register']['items'][0]
    assert stored['market_estimate'] == {}
    review = row(client)['market_estimate']
    assert review['status'] == 'not_provided' and review['missing_fields'] == [] and review['issues'] == []
    assert all(value is None for value in review['ratios'].values())


def test_partial_estimate_is_saveable_and_distinct_from_absence(client):
    assert compose(client, item(market_estimate={'tam': '0'})).status_code == 200
    estimate_row = row(client)['market_estimate']
    assert estimate_row['status'] == 'needs_input'
    assert 'sam' in estimate_row['missing_fields'] and 'tam' not in estimate_row['missing_fields']
    assert estimate_row['values']['tam'] == '0'


@pytest.mark.parametrize('patch', [{'market_estimate': None}, {'market_estimate': estimate(tam='NaN')},
    {'market_estimate': estimate(sam=10)}, {'market_estimate': estimate(som=True)},
    {'market_estimate': estimate(tam='1000000000000000.000001')}, {'market_estimate': {'secret': 'private'}},
    {'market_estimate': estimate(unit='currency', currency='usd')}, {'market_estimate': estimate(tam='01')}])
def test_invalid_estimates_reject_both_write_paths_without_replacing_original(client, patch):
    assert compose(client, {'id': 'original'}).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    body = {'inputs': {**COMMON, 'market_register': {'items': [item(**patch)]}}}
    for response in (versioned_post(client, PATH + '/compose', json=body), versioned_put(client, PATH, json=body)):
        assert response.status_code == 400 and response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
        assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('key', ['title', 'market_definition', 'category_definition', 'market_boundaries', 'market_segments'])
def test_each_core_market_scope_field_is_checked_individually(key):
    result = evaluate_discovery({'market_register': {'items': [item(**{key: ''})]}}, 'market')
    assert key in result['discovery_review']['items'][0]['field_errors']


@pytest.mark.parametrize('patch,issue', [({'sam_scope': ''}, 'market_scope_needs_review'),
    ({'demand_drivers': ''}, 'demand_context_missing'), ({'demand_constraints': ''}, 'demand_context_missing'),
    ({'market_accessibility': ''}, 'market_access_context_missing'), ({'route_to_market_availability': ''}, 'market_access_context_missing'),
    ({'observation_method': ''}, 'market_observation_context_missing'), ({'observation_limits': ''}, 'market_observation_context_missing')])
def test_bounded_market_observation_and_scope_checks_do_not_infer_demand(patch, issue):
    result = evaluate_discovery({'market_register': {'items': [item(**patch)]}}, 'market')
    assert issue in result['discovery_review']['items'][0]['issues']
    assert 'observed_demand_needs_evidence' in result['discovery_review']['items'][0]['issues']
    assert result['calculated_metrics'] == {} and not result['discovery_review']['launch_authorized']


def test_narrative_numbers_and_distinct_market_rows_are_never_inferred_or_aggregated():
    first = item(id='one', market_size='€1000000000 and 300 users; not structured', growth_rate='50%', market_estimate={})
    second = item(id='two', market_estimate=estimate(unit='currency', currency='USD', geography='Other place', period='2030', tam='1000', sam='100', som='10'))
    result = evaluate_discovery({'market_register': {'items': [first, second]}}, 'market')
    rows = {entry['id']: entry['market_estimate'] for entry in result['discovery_review']['items']}
    assert rows['one']['status'] == 'not_provided'
    assert rows['two']['ratios'] == {'sam_of_tam_percent': '10.00', 'som_of_sam_percent': '10.00', 'som_of_tam_percent': '1.00'}
    assert rows['two']['context']['currency'] == 'USD'
    assert result['calculated_metrics'] == {}


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_omitted_whole_register_retains_all_original_answers_and_decimal_text(client, write):
    assert compose(client).status_code == 200
    before = saved().get_section('inputs', {})['market_register']
    body = {'inputs': {'current_state': 'Changed common fact'}}
    response = versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 200
    assert saved().get_section('inputs', {})['market_register'] == before


@pytest.mark.parametrize('bad', [None, [], {'items': [{'id': 'x'}, {'id': 'x'}]},
    {'items': [item(market_estimate=None)]}, {'items': [item(market_estimate=estimate(tam='legacy narrative'))]}])
def test_malformed_saved_estimate_or_register_is_visible_and_omission_cannot_repair_it(client, bad):
    assert compose(client, {'id': 'keep'}).status_code == 200
    record = saved()
    values = record.get_section('inputs', {})
    values['market_register'] = bad
    record.set_section('inputs', values)
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    assert catalogue(client, 'market_demand')['last_result']['discovery_review']['malformed']
    for response in (versioned_post(client, PATH + '/compose', json={'inputs': {'current_state': 'Other'}}),
                     versioned_put(client, PATH, json={'inputs': {'current_state': 'Other'}})):
        assert response.status_code == 400
        assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_customer_snapshot_changes_are_reviewable_and_require_explicit_acknowledgment(client, field):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    original = choices(client)[0]
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    values = catalogue(client, 'customer_system')['draft_inputs']
    values[field] = 'Changed customer fact'
    body = {'applicability': 'not_applicable', 'current_state': 'Excluded segment'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/customer_system', json=body).status_code == 200
    option = choices(client)[0]
    assert option['basis'] != original['basis'] and row(client)['customer_status'] == 'changed'
    assert compose(client, proposed).status_code == 409
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before
    proposed['customer_links'] = [{'id': option['id'], 'basis': option['basis']}]
    assert compose(client, proposed).status_code == 200
    assert row(client)['customer_status'] == ('needs_review' if field == 'applicability' else 'current')


@pytest.mark.parametrize('layer', ['problem', 'customer'])
@pytest.mark.parametrize('change', ['content', 'expiry'])
def test_deeper_source_changes_are_live_without_rewriting_market_or_inventing_observed_demand(client, layer, change):
    problem, customer, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    target = problem if layer == 'problem' else customer
    original = choices(client)[0]
    before = {record.id: (record.inputs_json, record.version, record.version_history_json) for record in VentureComponentRecord.query.all()}
    if change == 'content':
        target.description = 'Changed upstream source only'
    else:
        target.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    assert choices(client)[0]['basis'] == original['basis']
    assert row(client)['customer_status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    for record in VentureComponentRecord.query.all():
        assert (record.inputs_json, record.version, record.version_history_json) == before[record.id]


@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_underlying_problem_common_context_or_exclusion_propagates_without_market_rewrite(client, field):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    values = catalogue(client, 'problem_opportunity')['draft_inputs']
    values[field] = 'Different underlying problem fact'
    body = {'applicability': 'not_applicable', 'current_state': 'Excluded problem'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/problem_opportunity', json=body).status_code == 200
    assert row(client)['customer_status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


def test_customer_scope_and_unknown_preview_fields_remain_private(client, monkeypatch):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    target = VentureComponentRecord.query.filter_by(component_id='customer_system').one()
    values = target.get_section('inputs', {})
    values['brain_context'] = 'Private method'
    target.set_section('inputs', values)
    db.session.commit()
    assert 'Private method' not in str(choices(client))
    original = saved()
    before = (original.inputs_json, original.version, original.version_history_json)
    second = Venture(user_id=91, venture_name='Separate market')
    foreign = Venture(user_id=92, venture_name='Foreign market')
    db.session.add_all([second, foreign])
    db.session.commit()
    assert choices(client, second.id) == []
    proposed['evidence_links'] = []
    body = {'venture_id': second.id, 'inputs': {**COMMON, 'market_register': {'items': [proposed]}}}
    assert versioned_post(client, PATH + '/compose', json=body).status_code == 400
    body.update(venture_id=foreign.id, base_version=1)
    assert client.post(PATH + '/compose', json=body).status_code == 404
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    assert choices(client) == [] and compose(client, proposed).status_code == 400
    db.session.refresh(original)
    assert (original.inputs_json, original.version, original.version_history_json) == before


@pytest.mark.parametrize('bad', [None, {'items': []}, {'items': [{'id': 'duplicate'}, {'id': 'duplicate'}]}])
def test_unavailable_or_corrupt_customer_targets_cannot_be_silently_selected(client, bad):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    target = VentureComponentRecord.query.filter_by(component_id='customer_system').one()
    values = target.get_section('inputs', {})
    values['customer_register'] = bad
    target.set_section('inputs', values)
    db.session.commit()
    before = (target.inputs_json, saved().inputs_json, saved().version_history_json)
    assert choices(client) == [] and row(client)['customer_status'] == 'unavailable'
    assert compose(client, proposed).status_code == 400
    assert (target.inputs_json, saved().inputs_json, saved().version_history_json) == before


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_changed_own_source_rejects_both_paths_without_mutation(client, write):
    _, _, evidence, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    evidence.description = 'Changed market source'
    db.session.commit()
    body = {'inputs': {**COMMON, 'market_register': {'items': [proposed]}}}
    response = versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


def test_source_record_version_conflict_is_distinct_from_link_conflict(client):
    assert compose(client, {'id': 'keep'}).status_code == 200
    before = saved().inputs_json
    response = client.post(PATH + '/compose', json={'base_version': 1, 'inputs': {'market_register': {'items': [{'id': 'overwrite'}]}}})
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
    assert saved().inputs_json == before


@pytest.mark.parametrize('raw', ['legacy invalid JSON', 'null', '[]', '"legacy narrative"'])
def test_raw_malformed_input_is_blocked_in_read_and_write_without_loss(client, raw):
    assert compose(client, {'id': 'original'}).status_code == 200
    record = saved()
    record.inputs_json = raw
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    result = catalogue(client, 'market_demand')['last_result']
    assert result['discovery_review']['malformed'] and result['action_card']['status'] == 'blocked'
    for response in (client.post(PATH + '/compose', json={'base_version': record.version, 'inputs': {}}),
                     client.put(PATH, json={'base_version': record.version, 'current_state': 'Other'})):
        assert response.status_code == 400
        assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('finding,issue', [('mixed', 'mixed_findings'), ('contradicts', 'contradiction_reported')])
def test_reported_market_findings_remain_first_even_with_missing_context(client, finding, issue):
    response = compose(client, {'id': 'disputed', 'finding': finding, 'market_estimate': {'tam': '0'}})
    assert response.status_code == 200 and row(client)['issues'][0] == issue
    assert Service.catalogue(91)['summary']['next_focus'] == 'market_demand'


def test_market_conditions_flow_into_component_connections_without_writes(client):
    _, _, evidence, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    path = '/api/v1/venture-builder/components/venture_identity/connections'
    snapshot = client.get(path).get_json()
    target = next(option for option in snapshot['targets'] if option['component_id'] == 'market_demand')
    relation = {'id': 'market', 'type': 'depends_on', 'target_component_id': 'market_demand',
        'rationale': 'Depends on market conditions', 'review_on': '', 'reviewed_basis': target['basis']}
    assert client.put(path, json={'base_version': snapshot['base_version'], 'relations': [relation]}).status_code == 200
    assert client.get(path).get_json()['relations'][0]['issues'] == []
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    evidence.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    assert 'target_review_needed' in client.get(path).get_json()['relations'][0]['issues']
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


def test_success_error_and_unauthenticated_market_responses_are_private(client, monkeypatch):
    for response in (compose(client), client.get('/api/v1/venture-builder/components'),
                     versioned_put(client, PATH, json={'inputs': {'market_register': None}})):
        assert response.status_code in {200, 400}
        assert response.headers['Cache-Control'] == 'private, no-store'
        assert response.headers['Referrer-Policy'] == 'no-referrer'
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Authentication required'}, 401))
    assert client.post(PATH + '/compose', json={}).status_code == 401
    assert client.put(PATH, json={}).status_code == 401


def test_existing_same_customer_identity_in_another_venture_and_wrong_kind_hash_are_rejected(client):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    original = choices(client)[0]
    second = Venture(user_id=91, venture_name='Another customer market')
    db.session.add(second)
    db.session.commit()
    Service.catalogue(91, second.id)
    source_record = VentureComponentRecord.query.filter_by(component_id='customer_system', venture_id=None).one()
    target_record = VentureComponentRecord.query.filter_by(component_id='customer_system', venture_id=second.id).one()
    target_record.inputs_json = source_record.inputs_json
    db.session.commit()
    second_option = choices(client, second.id)[0]
    assert second_option['id'] == original['id'] and second_option['basis'] != original['basis']
    proposed['evidence_links'] = []
    body = {'venture_id': second.id, 'inputs': {**COMMON, 'market_register': {'items': [proposed]}}}
    response = versioned_post(client, PATH + '/compose', json=body)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    customer = validate_register(source_record.get_section('inputs', {})['customer_register'], 'customer')['items'][0]
    proposed['customer_links'][0]['basis'] = problem_basis(customer, user_id=91, venture_id=None,
        component_context=COMMON, applicability=source_record.applicability)
    response = compose(client, proposed)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'


@pytest.mark.parametrize('write', ['compose', 'record'])
@pytest.mark.parametrize('include_register', [False, True])
def test_legacy_unknown_top_level_notes_survive_market_writes_without_import_or_reinterpretation(client, monkeypatch, write, include_register):
    assert compose(client, {'id': 'new-scope'}).status_code == 200
    record = saved()
    values = record.get_section('inputs', {})
    legacy = {'narrative': 'Estimated before this structured workflow; do not reinterpret', 'amount': '1 million', 'tags': ['old', 'unverified']}
    values['legacy_market_notes'] = legacy
    values.update(market_size_note='1000000 legacy estimate, not current evidence', old_null=None,
                  old_list=['preserve', 3, None], old_flag=False)
    record.set_section('inputs', values)
    db.session.commit()
    previous_register = values['market_register']
    body = {'base_version': record.version, 'inputs': {'current_state': 'Only this common fact changed'}}
    if include_register:
        body['inputs']['market_register'] = {'items': [{'id': 'new-scope', 'title': 'An explicitly updated draft'}]}
    from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
    prior_context = VentureKnowledgeCatalog.context_for
    interpreted = []
    def capture_context(component_id, domain, inputs):
        interpreted.append(inputs)
        return prior_context(component_id, domain, inputs)
    monkeypatch.setattr(VentureKnowledgeCatalog, 'context_for', capture_context)
    response = client.post(PATH + '/compose', json=body) if write == 'compose' else client.put(PATH, json=body)
    assert response.status_code == 200
    current = saved().get_section('inputs', {})
    assert current['legacy_market_notes'] == legacy
    for key in ('market_size_note', 'old_null', 'old_list', 'old_flag'):
        assert current[key] == values[key] and type(current[key]) is type(values[key])
    if include_register:
        assert current['market_register']['items'][0]['title'] == 'An explicitly updated draft'
    else:
        assert current['market_register'] == previous_register
    assert all('legacy_market_notes' not in supplied and 'market_size_note' not in supplied for supplied in interpreted)
    assert row(client)['market_estimate']['status'] == 'not_provided'


@pytest.mark.parametrize('write', ['compose', 'record'])
@pytest.mark.parametrize('change_unknown', [False, True])
def test_real_ui_echo_preserves_raw_market_notes_without_interpreting_them(client, monkeypatch, write, change_unknown):
    assert compose(client, {'id': 'echo-scope'}).status_code == 200
    record = saved()
    legacy = {'legacy_object': {'nested': [None, False, 0, {'note': 'Keep raw'}]},
              'legacy_list': ['old', 0, None], 'legacy_null': None,
              'legacy_flag': False, 'legacy_zero': 0}
    values = {**record.get_section('inputs', {}), **legacy}
    record.set_section('inputs', values)
    db.session.commit()
    # Real UI reloads all draft_inputs, then submits the entire draft object.
    echoed = {**catalogue(client, 'market_demand')['draft_inputs'], 'current_state': 'Edited common context'}
    if change_unknown:
        legacy = {**legacy, 'legacy_object': ['Explicit raw replacement'], 'legacy_null': False,
                  'legacy_flag': 0, 'legacy_zero': None, 'new_legacy_value': {'raw': True}}
        echoed.update(legacy)
    from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
    prior_context = VentureKnowledgeCatalog.context_for
    interpreted = []
    def capture_context(component_id, domain, inputs):
        interpreted.append(inputs)
        return prior_context(component_id, domain, inputs)
    monkeypatch.setattr(VentureKnowledgeCatalog, 'context_for', capture_context)
    body = {'base_version': record.version, 'inputs': echoed}
    response = client.post(PATH + '/compose', json=body) if write == 'compose' else client.put(PATH, json=body)
    assert response.status_code == 200
    current = saved().get_section('inputs', {})
    for key, expected in legacy.items():
        assert current[key] == expected and type(current[key]) is type(expected)
    assert current['current_state'] == 'Edited common context'
    assert current['market_register'] == values['market_register']
    assert all(not (set(legacy) & set(supplied)) for supplied in interpreted)
