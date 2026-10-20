"""Competition accounts preserve original scope without inferred superiority."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import TEXT_FIELDS, COMPETITION_TOPICS, ALTERNATIVE_KINDS
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import validate_register, evaluate_discovery, DiscoveryRegisterError, customer_basis, market_basis
from tests.venture_builder_client import versioned_post, versioned_put
from tests.test_venture_discovery import COMMON, source
from tests.test_venture_value import catalogue
from tests.test_venture_market import chain as market_chain, compose as compose_market

PATH = '/api/v1/venture-builder/components/competition_ecosystem'
ORIGINAL = ('direct_competitors', 'indirect_competitors', 'substitutes', 'internal_customer_solutions',
    'do_nothing_alternative', 'complementors', 'platforms', 'ecosystem_actors', 'competitive_groups',
    'competitor_positioning', 'competitor_capabilities', 'competitor_economics',
    'competitor_strengths_and_weaknesses', 'market_shares', 'entry_barriers', 'exit_barriers',
    'switching_costs', 'network_effects', 'supplier_power', 'buyer_power', 'rivalry', 'threat_of_entry',
    'competitive_responses', 'white_spaces')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
        lambda: (SimpleNamespace(id=91), None, None, 200))


def comparison(**changes):
    return {'id': 'alternative-one', 'name': 'Reported alternative', 'kind': 'substitute',
        'criterion': 'Reported support availability', 'own_offer': 'A reported arrangement',
        'alternative_offer': 'Another reported arrangement', 'comparison': 'different',
        'source': 'Founder-reported observation', 'observed_on': '2026-01-01',
        'limitations': 'Synthetic and not independently verified', **changes}


def item(**changes):
    return {**{key: 'Declared ' + key for key in ORIGINAL}, 'id': 'alternatives', 'title': 'Options for local repairs',
        'stakeholder_job': 'Arrange a repair', 'comparison_scope': 'Declared scope only',
        'observation_method': 'Reported observation', 'observation_limits': 'Incomplete synthetic sample',
        'finding': 'supports', 'finding_reason': 'Founder interpretation only', 'observed_on': '2026-01-01',
        'review_on': (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat(),
        'evidence_links': [], 'market_links': [], 'alternative_comparisons': [comparison()], **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'competition_register': {'items': [proposed if proposed is not None else item()]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='competition_ecosystem').one()


def row(client):
    return catalogue(client, 'competition_ecosystem')['last_result']['discovery_review']['items'][0]


def choices(client, venture_id=None):
    return next(field for field in catalogue(client, 'competition_ecosystem', venture_id)['inputs']
        if field['key'] == 'competition_register')['market_options']


def test_all_original_competition_topics_are_separate_persisted_fields(client):
    assert len(ORIGINAL) == 24 and set(ORIGINAL) <= TEXT_FIELDS.get('competition', set())
    assert tuple(key for _label, keys in COMPETITION_TOPICS for key in keys) == ORIGINAL
    assert compose(client).status_code == 200
    current = saved().get_section('inputs', {})['competition_register']['items'][0]
    assert all(current[key] == item()[key] for key in ORIGINAL)
    schema = next(field for field in catalogue(client, 'competition_ecosystem')['inputs'] if field['key'] == 'competition_register')
    assert schema['register_type'] == 'competition' and len(schema['sections']) == 5


def test_comparison_review_is_reported_context_not_ranking(client):
    response = compose(client)
    assert response.status_code == 200 and 'discovery_review' in response.get_json()
    result = row(client)
    assert result['comparison_review']['counts']['substitute'] == 1
    assert result['comparison_review']['items'][0]['status'] == 'needs_review'
    assert response.get_json()['calculated_metrics'] == {}
    assert response.get_json()['discovery_review']['launch_authorized'] is False


def chain(client):
    problem, customer, market, proposed_market = market_chain(client)
    assert compose_market(client, proposed_market).status_code == 200
    own_source, evidence = source(client)
    option = choices(client)[0]
    assert option['status'] == 'current'
    return problem, customer, market, own_source, item(evidence_links=evidence,
        market_links=[{'id': option['id'], 'basis': option['basis']}])


def evaluated(proposed):
    return evaluate_discovery({'competition_register': {'items': [proposed]}}, 'competition')


def test_complete_current_account_records_only_private_executed_checks_without_promotion(client):
    *_, proposed = chain(client)
    previous_confidence = saved().confidence_level
    response = compose(client, proposed)
    assert response.status_code == 200
    result = row(client)
    assert result['issues'] == [] and result['market_status'] == result['evidence_status'] == 'current'
    assert result['status'] == 'needs_review' and result['comparison_review']['status'] == 'needs_review'
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {
        'competitor', 'threat_of_substitutes', 'porters_five_forces', 'switching_costs'}
    assert saved().maturity_level == 'defined' and saved().confidence_level == previous_confidence == 'low'
    serialized = str(response.get_json())
    assert 'applied_concepts' not in serialized and 'applied_knowledge' not in serialized and 'porters_five_forces' not in serialized
    assert any('Account-level evidence' in text for text in response.get_json()['analysis_notes'])


@pytest.mark.parametrize('kind', ALTERNATIVE_KINDS)
def test_comparison_counts_are_only_record_counts_for_every_kind(kind):
    result = evaluated(item(alternative_comparisons=[comparison(kind=kind), comparison(id='second', kind=kind)]))
    review = result['discovery_review']['items'][0]['comparison_review']
    assert review['counts'] == {key: 2 if key == kind else 0 for key in ALTERNATIVE_KINDS}
    assert sum(review['counts'].values()) == 2 and result['calculated_metrics'] == {}
    assert review['status'] == ('needs_input' if kind == 'unknown' else 'needs_review')


@pytest.mark.parametrize('key', ['name', 'criterion', 'own_offer', 'alternative_offer', 'source', 'observed_on', 'limitations'])
def test_every_comparison_context_field_missing_is_a_saveable_but_blocked_draft(key):
    proposed = item(alternative_comparisons=[comparison(**{key: ''})])
    assert validate_register({'items': [proposed]}, 'competition')['items'][0]['alternative_comparisons'][0][key] == ''
    result = evaluated(proposed)
    row_result = result['discovery_review']['items'][0]
    assert row_result['comparison_review']['status'] == 'needs_input'
    assert 'comparison_' + key + '_missing' in row_result['comparison_review']['items'][0]['issues']
    assert 'alternative_comparisons' in row_result['field_errors'] and result['applied_concepts'] == []


@pytest.mark.parametrize('bad', [None, {}, 'legacy', 1, True, [None], [{'id': 'x'}, {'id': 'x'}],
    [comparison(extra='unknown')], [comparison(name=2)], [comparison(source=None)], [comparison(kind='')],
    [comparison(kind='competitor')], [comparison(comparison='superior')], [comparison(comparison='')],
    [comparison(id='space invalid')], [comparison(name='x' * 2001)],
    [comparison(observed_on='20260201')], [comparison(observed_on='2026-W01-1')],
    [comparison(observed_on='2026-02-30')], [comparison(observed_on='0000-01-01')],
    [comparison(observed_on='２０２６-01-01')], [comparison(id=str(index)) for index in range(51)]])
def test_malformed_comparison_shapes_are_never_sanitized(bad):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(alternative_comparisons=bad)]}, 'competition')


def test_comparison_limit_fifty_optional_absence_and_partial_rows():
    result = validate_register({'items': [item(alternative_comparisons=[{'id': str(i)} for i in range(50)])]}, 'competition')
    assert len(result['items'][0]['alternative_comparisons']) == 50
    assert result['items'][0]['alternative_comparisons'][0]['kind'] == 'unknown'
    proposed = item()
    proposed.pop('alternative_comparisons')
    absent = evaluated(proposed)['discovery_review']['items'][0]['comparison_review']
    assert absent == {'status': 'not_provided', 'items': [], 'counts': dict.fromkeys(ALTERNATIVE_KINDS, 0)}


def test_reported_different_never_becomes_superior_and_incompatible_comparisons_request_review():
    result = evaluated(item(alternative_comparisons=[comparison(comparison='not_comparable')]))
    review = result['discovery_review']['items'][0]
    assert review['comparison_review']['status'] == 'needs_review'
    assert review['comparison_review']['items'][0]['issues'] == ['comparison_not_comparable']
    assert result['calculated_metrics'] == {} and result['discovery_review']['launch_authorized'] is False


def test_future_comparison_is_a_blocked_draft_not_an_observed_claim(client):
    future = (datetime.now(timezone.utc) + timedelta(days=3)).date().isoformat()
    assert compose(client, item(alternative_comparisons=[comparison(observed_on=future)])).status_code == 200
    result = row(client)
    assert 'comparison_observation_future' in result['issues']
    assert result['status'] == result['comparison_review']['status'] == 'needs_input'
    assert Service.catalogue(91)['summary']['next_focus'] == 'competition_ecosystem'


@pytest.mark.parametrize('key', ['title', 'stakeholder_job', 'comparison_scope'])
def test_core_comparison_scope_remains_required(key):
    assert key in evaluated(item(**{key: ''}))['discovery_review']['items'][0]['field_errors']


@pytest.mark.parametrize('patch,issue', [({'observation_method': ''}, 'competition_observation_context_missing'),
    ({'observation_limits': ''}, 'competition_observation_context_missing'), ({'supplier_power': ''}, 'structural_context_incomplete'),
    ({'substitutes': ''}, 'structural_context_incomplete'), ({'stakeholder_job': ''}, 'substitute_context_missing'),
    ({'comparison_scope': ''}, 'switching_context_missing'), ({'competitor_positioning': ''}, 'group_context_missing'),
    ({'direct_competitors': '', 'indirect_competitors': '', 'substitutes': ''}, 'opportunity_comparison_context_missing')])
def test_bounded_narrative_checks_preserve_uncertainty(patch, issue):
    result = evaluated(item(**patch))
    assert issue in result['discovery_review']['items'][0]['issues']
    assert result['calculated_metrics'] == {} and not result['discovery_review']['launch_authorized']


def test_empty_alternatives_never_mean_no_competition_and_private_checks_are_conditional():
    proposed = {'id': 'minimal', 'title': 'Unknown alternatives', 'stakeholder_job': 'Access support', 'comparison_scope': 'Local'}
    result = evaluated(proposed)
    assert 'alternative_context_missing' in result['discovery_review']['items'][0]['issues']
    assert result['applied_concepts'] == ['competitor']
    assert result['discovery_review']['items'][0]['comparison_review']['status'] == 'not_provided'
    assert any('Empty answers do not establish' in note for note in result['analysis_notes'])


@pytest.mark.parametrize('finding,issue', [('mixed', 'mixed_findings'), ('contradicts', 'contradiction_reported')])
def test_reported_disagreement_stays_first_even_in_incomplete_draft(client, finding, issue):
    assert compose(client, {'id': 'dispute', 'finding': finding}).status_code == 200
    assert row(client)['issues'][0] == issue
    assert Service.catalogue(91)['summary']['next_focus'] == 'competition_ecosystem'


@pytest.mark.parametrize('bad', [None, [comparison(kind='invalid')], [comparison(comparison='superior')],
    [comparison(observed_on='2026-02-30')], [comparison(brain_context='private')]])
def test_invalid_comparisons_reject_both_write_paths_atomically(client, bad):
    assert compose(client, {'id': 'keep'}).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    body = {'inputs': {**COMMON, 'competition_register': {'items': [item(alternative_comparisons=bad)]}}}
    for response in (versioned_post(client, PATH + '/compose', json=body), versioned_put(client, PATH, json=body)):
        assert response.status_code == 400 and response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
        assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_omission_preserves_entire_register_and_submitted_item_is_full_replacement(client, write):
    assert compose(client).status_code == 200
    before = saved().get_section('inputs', {})['competition_register']
    call = lambda body: versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert call({'inputs': {'current_state': 'Edited common fact'}}).status_code == 200
    assert saved().get_section('inputs', {})['competition_register'] == before
    proposed = item()
    proposed.pop('alternative_comparisons')
    assert call({'inputs': {**COMMON, 'competition_register': {'items': [proposed]}}}).status_code == 200
    assert saved().get_section('inputs', {})['competition_register']['items'][0]['alternative_comparisons'] == []


@pytest.mark.parametrize('bad', [None, [], {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(alternative_comparisons=None)]}])
def test_malformed_saved_register_requires_recovery_not_silent_omission_repair(client, bad):
    assert compose(client, {'id': 'keep'}).status_code == 200
    record = saved()
    record.set_section('inputs', {**COMMON, 'competition_register': bad})
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    assert catalogue(client, 'competition_ecosystem')['last_result']['discovery_review']['malformed']
    for response in (versioned_post(client, PATH + '/compose', json={'inputs': {}}), versioned_put(client, PATH, json={'inputs': {}})):
        assert response.status_code == 400
        assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('raw', ['old invalid JSON', 'null', '[]', '"legacy text"'])
def test_malformed_raw_inputs_are_blocked_and_never_repaired(client, raw):
    assert compose(client, {'id': 'keep'}).status_code == 200
    record = saved()
    record.inputs_json = raw
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    report = catalogue(client, 'competition_ecosystem')['last_result']
    assert report['discovery_review']['malformed'] and report['action_card']['status'] == 'blocked'
    for response in (client.post(PATH + '/compose', json={'base_version': record.version, 'inputs': {}}),
                     client.put(PATH, json={'base_version': record.version, 'current_state': 'Other'})):
        assert response.status_code == 400
        assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_changed_market_facts_require_explicit_review_without_rebase(client, field):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    original = choices(client)[0]
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    values = catalogue(client, 'market_demand')['draft_inputs']
    values[field] = 'Changed market context'
    body = {'applicability': 'not_applicable', 'current_state': 'Excluded market'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/market_demand', json=body).status_code == 200
    option = choices(client)[0]
    assert option['basis'] != original['basis'] and row(client)['market_status'] == 'changed'
    for response in (compose(client, proposed), versioned_put(client, PATH, json={'inputs': {**COMMON, 'competition_register': {'items': [proposed]}}})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
        assert (saved().inputs_json, saved().version, saved().version_history_json) == before
    proposed['market_links'] = [{'id': option['id'], 'basis': option['basis']}]
    assert compose(client, proposed).status_code == 200
    assert row(client)['market_status'] == ('needs_review' if field == 'applicability' else 'current')


@pytest.mark.parametrize('layer', ['problem', 'customer', 'market'])
@pytest.mark.parametrize('change', ['content', 'expiry'])
def test_every_independent_upstream_source_is_evaluated_live_without_downstream_writes(client, layer, change):
    problem, customer, market, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    target = {'problem': problem, 'customer': customer, 'market': market}[layer]
    original = choices(client)[0]
    before = {record.id: (record.inputs_json, record.version, record.version_history_json) for record in VentureComponentRecord.query.all()}
    if change == 'content':
        target.description = 'Changed upstream source only'
    else:
        target.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    assert choices(client)[0]['basis'] == original['basis']
    assert row(client)['market_status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    for record in VentureComponentRecord.query.all():
        assert (record.inputs_json, record.version, record.version_history_json) == before[record.id]


@pytest.mark.parametrize('component', ['customer_system', 'problem_opportunity'])
@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_intermediate_common_facts_and_exclusion_propagate_without_rewriting_competition(client, component, field):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    values = catalogue(client, component)['draft_inputs']
    values[field] = 'Changed underlying context'
    body = {'applicability': 'not_applicable', 'current_state': 'Excluded context'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/' + component, json=body).status_code == 200
    assert row(client)['market_status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


def test_market_snapshot_is_complete_typed_scope_bound_and_excludes_unknown_private_notes(client, monkeypatch):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    target = VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='market_demand').one()
    values = target.get_section('inputs', {})
    target.set_section('inputs', {**values, 'brain_context': {'private': 'DO_NOT_EXPOSE'}})
    db.session.commit()
    original = choices(client)[0]
    assert set(original['preview']) == TEXT_FIELDS['market'] | {'evidence_links', 'customer_links', 'market_estimate', 'component_context', 'applicability', 'evidence_status', 'customer_status'}
    assert 'DO_NOT_EXPOSE' not in str(original)
    assert set(original['preview']['component_context']) == set(COMMON)
    first = saved()
    before = (first.inputs_json, first.version, first.version_history_json)
    second, foreign = Venture(user_id=91, venture_name='Another market'), Venture(user_id=92, venture_name='Foreign market')
    db.session.add_all([second, foreign])
    db.session.commit()
    Service.catalogue(91, second.id)
    copied = VentureComponentRecord.query.filter_by(user_id=91, venture_id=second.id, component_id='market_demand').one()
    copied.inputs_json = target.inputs_json
    db.session.commit()
    second_option = choices(client, second.id)[0]
    assert second_option['id'] == original['id'] and second_option['basis'] != original['basis']
    proposed['evidence_links'] = []
    response = versioned_post(client, PATH + '/compose', json={'venture_id': second.id, 'inputs': {**COMMON, 'competition_register': {'items': [proposed]}}})
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    normalized = validate_register(values['market_register'], 'market')['items'][0]
    proposed['market_links'][0]['basis'] = customer_basis(normalized, user_id=91, venture_id=None, component_context=COMMON, applicability=target.applicability)
    assert compose(client, proposed).status_code == 409
    assert client.post(PATH + '/compose', json={'venture_id': foreign.id, 'base_version': 1, 'inputs': {}}).status_code == 404
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    assert choices(client) == [] and compose(client, proposed).status_code == 400
    db.session.refresh(first)
    assert (first.inputs_json, first.version, first.version_history_json) == before


@pytest.mark.parametrize('bad', [None, {'items': []}, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [{'id': 'bad', 'market_estimate': None}]}])
def test_missing_or_malformed_market_source_cannot_be_selected_or_silently_repaired(client, bad):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    target = VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='market_demand').one()
    target.set_section('inputs', {**COMMON, 'market_register': bad})
    db.session.commit()
    before = (target.inputs_json, saved().inputs_json, saved().version_history_json)
    assert choices(client) == [] and row(client)['market_status'] == 'unavailable'
    assert compose(client, proposed).status_code == 400
    assert (target.inputs_json, saved().inputs_json, saved().version_history_json) == before


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_changed_own_evidence_and_component_versions_are_distinct_conflicts(client, write):
    *_, own_source, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    own_source.description = 'Changed account source'
    db.session.commit()
    body = {'inputs': {**COMMON, 'competition_register': {'items': [proposed]}}}
    response = versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    response = client.post(PATH + '/compose', json={**body, 'base_version': 1}) if write == 'compose' else client.put(PATH, json={**body, 'base_version': 1})
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('write', ['compose', 'record'])
@pytest.mark.parametrize('mode', ['omitted', 'echo', 'replacement'])
def test_legacy_outer_json_preserved_storage_only_across_real_ui_roundtrips(client, monkeypatch, write, mode):
    assert compose(client, {'id': 'keep'}).status_code == 200
    record = saved()
    extras = {'legacy_object': {'old': [0, False, None]}, 'legacy_list': [None, 'old'], 'legacy_null': None,
              'legacy_flag': False, 'legacy_zero': 0}
    original = {**record.get_section('inputs', {}), **extras}
    record.set_section('inputs', original)
    db.session.commit()
    submitted = {**catalogue(client, 'competition_ecosystem')['draft_inputs']} if mode != 'omitted' else {}
    submitted['current_state'] = 'Changed common detail'
    if mode == 'replacement':
        extras.update(legacy_object=['raw replacement'], legacy_null=False, legacy_flag=0, legacy_zero=None)
        submitted.update(extras)
    from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
    prior = VentureKnowledgeCatalog.context_for
    interpreted = []
    def capture(component_id, domain, inputs):
        interpreted.append(inputs)
        return prior(component_id, domain, inputs)
    monkeypatch.setattr(VentureKnowledgeCatalog, 'context_for', capture)
    response = versioned_post(client, PATH + '/compose', json={'inputs': submitted}) if write == 'compose' else versioned_put(client, PATH, json={'inputs': submitted})
    assert response.status_code == 200
    current = saved().get_section('inputs', {})
    for key, expected in extras.items():
        assert current[key] == expected and type(current[key]) is type(expected)
    assert current['competition_register'] == original['competition_register']
    assert all(not (set(extras) & set(inputs)) for inputs in interpreted)


def test_competition_live_attention_reaches_typed_connections_without_writes(client):
    _, _, market, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    path = '/api/v1/venture-builder/components/venture_identity/connections'
    snapshot = client.get(path).get_json()
    target = next(option for option in snapshot['targets'] if option['component_id'] == 'competition_ecosystem')
    relation = {'id': 'competition', 'type': 'depends_on', 'target_component_id': 'competition_ecosystem',
        'rationale': 'Depends on alternative context', 'review_on': '', 'reviewed_basis': target['basis']}
    assert client.put(path, json={'base_version': snapshot['base_version'], 'relations': [relation]}).status_code == 200
    assert client.get(path).get_json()['relations'][0]['issues'] == []
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    market.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    assert 'target_review_needed' in client.get(path).get_json()['relations'][0]['issues']
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


def test_success_errors_and_unauthenticated_routes_are_private(client, monkeypatch):
    for response in (compose(client), client.get('/api/v1/venture-builder/components'),
                     versioned_put(client, PATH, json={'inputs': {'competition_register': None}})):
        assert response.status_code in {200, 400}
        assert response.headers['Cache-Control'] == 'private, no-store' and response.headers['Referrer-Policy'] == 'no-referrer'
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Authentication required'}, 401))
    for response in (client.post(PATH + '/compose', json={}), client.put(PATH, json={})):
        assert response.status_code == 401 and response.headers['Cache-Control'] == 'private, no-store'
