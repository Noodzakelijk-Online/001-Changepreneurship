"""External context and source-scoped early-warning plans, never forecasts."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import TEXT_FIELDS, ENVIRONMENT_TOPICS
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import validate_register, evaluate_discovery, evidence_identifiers, DiscoveryRegisterError, environment_evidence_links, customer_basis
from src.services.foundation_evidence import FoundationEvidence, EvidenceLinkConflict
from tests.venture_builder_client import versioned_post, versioned_put
from tests.test_venture_discovery import COMMON, source
from tests.test_venture_value import catalogue
from tests.test_venture_market import chain as market_chain, compose as compose_market

PATH = '/api/v1/venture-builder/components/external_environment'
ORIGINAL = ('political_environment', 'economic_environment', 'social_and_demographic_change', 'technology_developments',
    'environmental_conditions', 'legal_and_regulatory_developments', 'cultural_factors', 'macroeconomic_conditions',
    'interest_rates_and_inflation', 'labour_market_conditions', 'geopolitical_risk', 'infrastructure', 'climate_risk',
    'public_policy', 'industry_standards', 'social_attitudes', 'scenario_drivers', 'early_warning_indicators')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def signal(**changes):
    return {'id': 'watch-one', 'title': 'Watch a reported condition', 'driver': 'Possible context change',
        'indicator': 'Reported document update', 'watch_condition': 'A changed published condition',
        'latest_observation': '', 'observed_on': '', 'source': '', 'limitations': 'Declared incomplete source coverage',
        'reported_state': 'unknown', 'possible_consequence': 'Reconsider this assumption',
        'planned_response': 'Ask the accountable owner to review', 'responsible_person': 'Founder',
        'review_on': (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat(), 'evidence_links': [], **changes}


def item(**changes):
    return {**{key: 'Declared ' + key for key in ORIGINAL}, 'id': 'context', 'title': 'Local external context',
        'geographic_scope': 'Declared local region', 'jurisdiction': 'Relevant authority remains human-reviewed',
        'time_horizon': 'Next twelve months', 'observation_method': 'Review reported publications',
        'observation_limits': 'Not a complete environmental scan', 'finding': 'supports',
        'finding_reason': 'Reported source interpretation only', 'observed_on': '2026-01-01',
        'review_on': (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat(),
        'evidence_links': [], 'market_links': [], 'early_warning_signals': [signal()], **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'environment_register': {'items': [item() if proposed is None else proposed]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='external_environment').one()


def row(client):
    return catalogue(client, 'external_environment')['last_result']['discovery_review']['items'][0]


def choices(client, venture_id=None):
    return next(field for field in catalogue(client, 'external_environment', venture_id)['inputs']
                if field['key'] == 'environment_register')['market_options']


def test_original_eighteen_topics_are_separate_persisted_fields(client):
    assert len(ORIGINAL) == 18 and set(ORIGINAL) <= TEXT_FIELDS.get('environment', set())
    assert tuple(key for _label, keys in ENVIRONMENT_TOPICS for key in keys) == ORIGINAL
    assert compose(client).status_code == 200
    current = saved().get_section('inputs', {})['environment_register']['items'][0]
    assert all(current[key] == item()[key] for key in ORIGINAL)


def test_unknown_signal_plan_does_not_require_an_invented_observation(client):
    response = compose(client)
    assert response.status_code == 200 and 'discovery_review' in response.get_json()
    review = row(client)['signal_review']
    assert review['status'] == 'needs_review' and review['items'][0]['field_errors'] == {}
    assert review['items'][0]['evidence_status'] == 'unlinked'
    assert response.get_json()['calculated_metrics'] == {} and response.get_json()['discovery_review']['launch_authorized'] is False


def chain(client, *, state='unknown'):
    problem, customer, market, proposed_market = market_chain(client)
    assert compose_market(client, proposed_market).status_code == 200
    account_source, account_links = source(client)
    signal_source, signal_links = source(client)
    option = choices(client)[0]
    assert option['status'] == 'current'
    planned = signal(reported_state=state, evidence_links=signal_links,
        latest_observation='Reported current publication' if state != 'unknown' else '',
        observed_on='2026-01-01' if state != 'unknown' else '', source='Declared source' if state != 'unknown' else '')
    return problem, customer, market, account_source, signal_source, item(evidence_links=account_links,
        market_links=[{'id': option['id'], 'basis': option['basis']}], early_warning_signals=[planned])


def evaluate(proposed, evidence=None):
    return evaluate_discovery({'environment_register': {'items': [proposed]}}, 'environment', evidence_by_id=evidence)


def test_complete_current_plan_is_reviewable_and_private_not_a_prediction(client):
    *_, proposed = chain(client)
    previous = saved().confidence_level
    response = compose(client, proposed)
    assert response.status_code == 200
    assert row(client)['issues'] == []
    assert row(client)['status'] == row(client)['signal_review']['status'] == 'needs_review'
    assert row(client)['signal_review']['items'][0]['reported_state'] == 'unknown'
    assert saved().confidence_level == previous == 'low' and saved().maturity_level == 'defined'
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {'pestel_analysis', 'scenario_planning', 'key_risk_indicator'}
    assert 'applied_concepts' not in str(response.get_json()) and 'applied_knowledge' not in str(response.get_json())
    assert 'pestel_analysis' not in str(response.get_json())
    schema = next(field for field in catalogue(client, 'external_environment')['inputs'] if field['key'] == 'environment_register')
    assert len(schema['sections']) == 5 and schema['register_type'] == 'environment'


@pytest.mark.parametrize('key', ['title', 'geographic_scope', 'time_horizon'])
def test_core_environment_scope_is_required(key):
    assert key in evaluate(item(**{key: ''}))['discovery_review']['items'][0]['field_errors']


@pytest.mark.parametrize('key', ['title', 'driver', 'indicator', 'watch_condition', 'possible_consequence', 'planned_response',
    'responsible_person', 'review_on', 'limitations'])
def test_every_missing_watch_plan_field_is_a_persistable_input_gap(client, key):
    proposed = item(early_warning_signals=[signal(**{key: ''})])
    assert compose(client, proposed).status_code == 200
    result = row(client)['signal_review']
    assert result['status'] == 'needs_input' and key in result['items'][0]['field_errors']
    assert 'signal_' + key + '_missing' in result['items'][0]['issues']


@pytest.mark.parametrize('state', ['not_observed', 'observed', 'mixed'])
def test_reported_state_cannot_borrow_account_evidence_or_invent_observations(client, state):
    *_, proposed = chain(client)
    proposed['early_warning_signals'] = [signal(reported_state=state)]
    assert compose(client, proposed).status_code == 200
    result = row(client)
    assert result['evidence_status'] == 'current'
    signal_result = result['signal_review']['items'][0]
    assert signal_result['status'] == 'needs_input' and signal_result['evidence_status'] == 'unlinked'
    assert set(signal_result['field_errors']) == {'latest_observation', 'observed_on', 'source', 'evidence_links'}
    assert signal_result['reported_state'] == state


@pytest.mark.parametrize('state', ['not_observed', 'observed', 'mixed'])
def test_reported_observations_are_not_verified_events_or_executed_actions(client, state):
    *_, proposed = chain(client, state=state)
    response = compose(client, proposed)
    assert response.status_code == 200
    result = row(client)['signal_review']['items'][0]
    assert result['status'] == 'needs_review' and result['field_errors'] == {} and result['evidence_status'] == 'current'
    if state != 'not_observed':
        assert 'signal_' + state + '_reported' in result['issues']
        assert Service.catalogue(91)['summary']['next_focus'] == 'external_environment'
    assert response.get_json()['calculated_metrics'] == {} and not response.get_json()['discovery_review']['launch_authorized']
    assert all(action.get('source') == 'component_composition' for action in saved().get_section('actions', []))
    assert any('never execute actions' in note for note in response.get_json()['analysis_notes'])


@pytest.mark.parametrize('bad', [None, {}, 'legacy', True, [None], [{'id': 'same'}, {'id': 'same'}],
    [signal(id='bad id')], [signal(title=2)], [signal(driver=None)], [signal(title='x' * 2001)],
    [signal(reported_state='')], [signal(reported_state='likely')], [signal(brain_context='private')],
    [signal(observed_on='20260101')], [signal(review_on='2026-W01-1')], [signal(observed_on='2026-02-30')],
    [signal(observed_on='0000-01-01')], [signal(observed_on='２０２６-01-01')],
    [signal(evidence_links=None)], [signal(evidence_links=[{'id': True, 'basis': '0' * 64}])],
    [signal(evidence_links=[{'id': 2147483648, 'basis': '0' * 64}])],
    [signal(evidence_links=[{'id': 1, 'basis': 'BAD'}])],
    [signal(evidence_links=[{'id': 1, 'basis': '0' * 64}] * 2)],
    [signal(evidence_links=[{'id': i + 1, 'basis': '0' * 64} for i in range(21)])],
    [signal(id=str(i)) for i in range(51)]])
def test_malformed_signals_are_never_silently_normalized(bad):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(early_warning_signals=bad)]}, 'environment')


def test_optional_empty_signals_and_fifty_partial_plans_remain_distinct():
    proposed = item()
    proposed.pop('early_warning_signals')
    assert evaluate(proposed)['discovery_review']['items'][0]['signal_review'] == {'status': 'not_provided', 'items': []}
    normalized = validate_register({'items': [item(early_warning_signals=[{'id': str(i)} for i in range(50)])]}, 'environment')
    assert len(normalized['items'][0]['early_warning_signals']) == 50
    assert normalized['items'][0]['early_warning_signals'][0]['reported_state'] == 'unknown'


@pytest.mark.parametrize('patch,issue,error', [
    ({'observed_on': (datetime.now(timezone.utc) + timedelta(days=3)).date().isoformat()}, 'signal_observation_future', 'observed_on'),
    ({'observed_on': '2026-02-01', 'review_on': '2026-01-01'}, 'signal_review_before_observation', 'review_on'),
    ({'review_on': datetime.now(timezone.utc).date().isoformat()}, 'signal_review_due', None)])
def test_signal_timing_is_dated_review_not_an_event_or_scheduled_command(client, patch, issue, error):
    assert compose(client, item(early_warning_signals=[signal(**patch)])).status_code == 200
    current = row(client)['signal_review']['items'][0]
    assert issue in current['issues']
    if error:
        assert error in current['field_errors'] and current['status'] == 'needs_input'
    else:
        assert current['review_due'] is True and current['status'] == 'needs_review'
    assert Service.catalogue(91)['summary']['next_focus'] == 'external_environment'


@pytest.mark.parametrize('strength,expected', [('DESK_RESEARCH', 'current'), ('DIRECT', 'current'), ('BEHAVIORAL', 'current'),
    ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_published_environment_research_has_scoped_source_eligibility_without_verification(client, strength, expected):
    evidence, _ = source(client)
    evidence.strength = strength
    db.session.commit()
    links = [{'id': evidence.id, 'basis': FoundationEvidence.basis(evidence)}]
    proposed = item(evidence_links=links, early_warning_signals=[signal(reported_state='not_observed',
        latest_observation='Reported no change as of date', observed_on='2026-01-01', source='Reported publication', evidence_links=links)])
    current = evaluate(proposed, {evidence.id: evidence})['discovery_review']['items'][0]
    assert current['evidence_status'] == current['signal_review']['items'][0]['evidence_status'] == expected
    # The existing discovery kinds still require direct/behavioural evidence.
    other = evaluate_discovery({'competition_register': {'items': [{'id': 'x', 'evidence_links': links}]}}, 'competition', evidence_by_id={evidence.id: evidence})
    assert other['discovery_review']['items'][0]['evidence_status'] == ('current' if strength in {'DIRECT', 'BEHAVIORAL'} else 'weak')
    assert not current['signal_review']['items'][0].get('verified', False)


@pytest.mark.parametrize('topic', ['legal_and_regulatory_developments', 'public_policy', 'industry_standards'])
def test_reported_rules_require_jurisdiction_context_not_legal_interpretation(topic):
    proposed = {'id': 'context', 'title': 'A reported rule', 'geographic_scope': 'Local', 'time_horizon': 'Next year', topic: 'Reported requirement'}
    result = evaluate(proposed)
    assert 'environment_jurisdiction_missing' in result['discovery_review']['items'][0]['issues']
    assert result['calculated_metrics'] == {} and not result['discovery_review']['launch_authorized']


def test_observation_method_and_driver_context_gaps_are_disclosed():
    result = evaluate(item(observation_method='', scenario_drivers=''))['discovery_review']['items'][0]
    assert {'environment_observation_context_missing', 'environment_driver_context_missing'} <= set(result['issues'])


def nested_register(links, *, account_links=None):
    return {'items': [item(evidence_links=account_links or [], early_warning_signals=[signal(id=str(i), evidence_links=links) for i in range(50)])]}


def test_occurrence_limit_counts_reused_sources_not_only_distinct_identifiers():
    links = [{'id': i + 1, 'basis': '0' * 64} for i in range(20)]
    valid = nested_register(links)
    assert len(environment_evidence_links(validate_register(valid, 'environment'))) == 1000
    assert evidence_identifiers(valid, 'environment') == list(range(1, 21))
    oversized = nested_register(links, account_links=[links[0]])
    with pytest.raises(DiscoveryRegisterError):
        validate_register(oversized, 'environment')
    assert evidence_identifiers(oversized, 'environment') == []
    assert evaluate_discovery({'environment_register': oversized}, 'environment')['discovery_review']['malformed']


def test_aggregate_checks_fetch_unique_sources_once_and_validate_every_occurrence(client, monkeypatch):
    links = []
    for _ in range(20):
        _entry, entry_links = source(client)
        links.extend(entry_links)
    register = nested_register(links)
    original_load = FoundationEvidence.load
    fetches = []
    def capture_load(user_id, venture_id, identifiers):
        fetches.append(list(identifiers))
        return original_load(user_id, venture_id, identifiers)
    monkeypatch.setattr(FoundationEvidence, 'load', capture_load)
    monkeypatch.setattr(Service, '_market_options', lambda user_id, venture_id: [])
    validated = Service._validate_discovery_submission(91, None, 'external_environment', {'environment_register': register})
    assert len(environment_evidence_links(validated['environment_register'])) == 1000
    assert fetches == [sorted(link['id'] for link in links)]
    for position in (0, 499, 999):
        account = nested_register(links)
        signal_index, source_index = divmod(position, 20)
        # Replace the occurrence rather than its shared source dictionary.
        account['items'][0]['early_warning_signals'][signal_index]['evidence_links'] = [dict(link) for link in links]
        account['items'][0]['early_warning_signals'][signal_index]['evidence_links'][source_index]['basis'] = '0' * 64
        with pytest.raises(EvidenceLinkConflict):
            Service._validate_discovery_submission(91, None, 'external_environment', {'environment_register': account})
    fetches.clear()
    with pytest.raises(DiscoveryRegisterError):
        Service._validate_discovery_submission(91, None, 'external_environment',
            {'environment_register': nested_register(links, account_links=[links[0]])})
    assert fetches == []


@pytest.mark.parametrize('position', [0, 49])
@pytest.mark.parametrize('write', ['compose', 'record'])
def test_reused_id_with_one_stale_reviewed_basis_cannot_be_hidden_by_other_occurrences(client, position, write):
    evidence, links = source(client)
    assert compose(client, {'id': 'keep'}).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    stale = dict(links[0])
    evidence.description = 'Changed content requires source review'
    db.session.commit()
    fresh = {'id': evidence.id, 'basis': FoundationEvidence.basis(evidence)}
    register = nested_register([fresh], account_links=[fresh])
    register['items'][0]['early_warning_signals'][position]['evidence_links'] = [stale]
    body = {'inputs': {**COMMON, 'environment_register': register}}
    response = versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before
    register['items'][0]['early_warning_signals'][position]['evidence_links'] = [fresh]
    response = versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 200


@pytest.mark.parametrize('change', ['content', 'expiry'])
@pytest.mark.parametrize('state', ['unknown', 'not_observed', 'observed', 'mixed'])
def test_signal_local_evidence_change_is_live_and_does_not_rewrite_any_records(client, change, state):
    _, _, _, _, signal_source, proposed = chain(client, state=state)
    assert compose(client, proposed).status_code == 200
    before = {record.id: (record.inputs_json, record.version, record.version_history_json) for record in VentureComponentRecord.query.all()}
    if change == 'content':
        signal_source.description = 'Changed warning source only'
    else:
        signal_source.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    result = row(client)
    assert result['evidence_status'] == result['market_status'] == 'current'
    assert result['signal_review']['items'][0]['evidence_status'] == ('changed' if change == 'content' else 'stale')
    assert 'signal_needs_evidence' in result['signal_review']['items'][0]['issues']
    for record in VentureComponentRecord.query.all():
        assert (record.inputs_json, record.version, record.version_history_json) == before[record.id]


@pytest.mark.parametrize('bad', [None, [signal(evidence_links=None)], [signal(reported_state='invalid')], [signal(review_on='2026-02-30')]])
def test_invalid_nested_signal_rejects_both_write_paths_without_data_loss(client, bad):
    assert compose(client, {'id': 'keep'}).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    body = {'inputs': {**COMMON, 'environment_register': {'items': [item(early_warning_signals=bad)]}}}
    for response in (versioned_post(client, PATH + '/compose', json=body), versioned_put(client, PATH, json=body)):
        assert response.status_code == 400 and response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
        assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_omitted_register_preserves_signals_but_submitted_account_is_full_replacement(client, write):
    assert compose(client).status_code == 200
    before = saved().get_section('inputs', {})['environment_register']
    send = lambda body: versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
    assert send({'inputs': {'current_state': 'Changed common context'}}).status_code == 200
    assert saved().get_section('inputs', {})['environment_register'] == before
    proposed = item()
    proposed.pop('early_warning_signals')
    assert send({'inputs': {**COMMON, 'environment_register': {'items': [proposed]}}}).status_code == 200
    assert saved().get_section('inputs', {})['environment_register']['items'][0]['early_warning_signals'] == []


@pytest.mark.parametrize('bad', [None, [], {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(early_warning_signals=None)]},
    nested_register([{'id': i + 1, 'basis': '0' * 64} for i in range(20)], account_links=[{'id': 1, 'basis': '0' * 64}])])
def test_malformed_or_oversized_saved_register_is_preserved_and_read_as_blocked(client, bad):
    assert compose(client, {'id': 'keep'}).status_code == 200
    record = saved()
    record.set_section('inputs', {**COMMON, 'environment_register': bad})
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    report = catalogue(client, 'external_environment')['last_result']
    assert report['discovery_review']['malformed'] and report['action_card']['status'] == 'blocked'
    for response in (versioned_post(client, PATH + '/compose', json={'inputs': {}}), versioned_put(client, PATH, json={'inputs': {}})):
        assert response.status_code == 400
        assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('raw', ['old invalid JSON', 'null', '[]', '"legacy"'])
def test_raw_malformed_inputs_reject_writes_without_repair(client, raw):
    assert compose(client, {'id': 'keep'}).status_code == 200
    record = saved()
    record.inputs_json = raw
    db.session.commit()
    before = (record.inputs_json, record.version, record.version_history_json)
    assert catalogue(client, 'external_environment')['last_result']['discovery_review']['malformed']
    for response in (client.post(PATH + '/compose', json={'base_version': record.version, 'inputs': {}}),
                     client.put(PATH, json={'base_version': record.version, 'current_state': 'Changed'})):
        assert response.status_code == 400
        assert (record.inputs_json, record.version, record.version_history_json) == before


@pytest.mark.parametrize('write', ['compose', 'record'])
@pytest.mark.parametrize('mode', ['omitted', 'echo', 'replacement'])
def test_legacy_outer_values_are_storage_only_and_keep_exact_json_types(client, monkeypatch, write, mode):
    assert compose(client, {'id': 'keep'}).status_code == 200
    record = saved()
    extras = {'legacy_object': {'old': [0, False, None]}, 'legacy_list': [None, 'old'], 'legacy_null': None,
              'legacy_flag': False, 'legacy_zero': 0}
    original = {**record.get_section('inputs', {}), **extras}
    record.set_section('inputs', original)
    db.session.commit()
    submitted = dict(catalogue(client, 'external_environment')['draft_inputs']) if mode != 'omitted' else {}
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
    assert current['environment_register'] == original['environment_register']
    assert all(not (set(extras) & set(inputs)) for inputs in interpreted)


@pytest.mark.parametrize('layer', ['problem', 'customer', 'market'])
@pytest.mark.parametrize('change', ['content', 'expiry'])
def test_deep_market_source_chain_requests_review_without_touching_environment(client, layer, change):
    problem, customer, market, _, _, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    target = {'problem': problem, 'customer': customer, 'market': market}[layer]
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    original = choices(client)[0]
    if change == 'content':
        target.description = 'Changed upstream source'
    else:
        target.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    assert choices(client)[0]['basis'] == original['basis']
    assert row(client)['market_status'] == 'needs_review' and row(client)['evidence_status'] == 'current'
    assert row(client)['signal_review']['items'][0]['evidence_status'] == 'current'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('component', ['market_demand', 'customer_system', 'problem_opportunity'])
@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_context_changes_and_exclusion_flow_from_all_linked_layers(client, component, field):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    values = catalogue(client, component)['draft_inputs']
    values[field] = 'Changed upstream fact'
    body = {'applicability': 'not_applicable', 'current_state': 'Excluded context'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/' + component, json=body).status_code == 200
    assert row(client)['market_status'] == ('changed' if component == 'market_demand' else 'needs_review')
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before
    if component == 'market_demand':
        assert compose(client, proposed).status_code == 409
        option = choices(client)[0]
        proposed['market_links'] = [{'id': option['id'], 'basis': option['basis']}]
        assert compose(client, proposed).status_code == 200


def test_source_record_version_conflict_remains_distinct(client):
    assert compose(client, {'id': 'keep'}).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    for response in (client.post(PATH + '/compose', json={'base_version': 1, 'inputs': {}}), client.put(PATH, json={'base_version': 1, 'inputs': {}})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('write', ['compose', 'record'])
def test_foreign_or_other_venture_signal_sources_are_rejected_atomically(client, write):
    from src.models.venture_record import VentureRecord
    assert compose(client, {'id': 'keep'}).status_code == 200
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    foreign, foreign_links = source(client, user_id=92)
    other_record = VentureRecord(user_id=91, is_active=False)
    db.session.add(other_record)
    db.session.commit()
    other, other_links = source(client, venture_id=other_record.id)
    for links in (foreign_links, other_links, [{'id': 2147483647, 'basis': '0' * 64}]):
        body = {'inputs': {**COMMON, 'environment_register': {'items': [item(early_warning_signals=[signal(evidence_links=links)])]}}}
        response = versioned_post(client, PATH + '/compose', json=body) if write == 'compose' else versioned_put(client, PATH, json=body)
        assert response.status_code == 400 and response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
        assert (saved().inputs_json, saved().version, saved().version_history_json) == before
        assert foreign.description not in str(response.get_json()) and other.description not in str(response.get_json())


def test_market_links_are_owner_venture_and_type_bound_with_no_private_preview(client, monkeypatch):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    original = saved()
    before = (original.inputs_json, original.version, original.version_history_json)
    market = VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='market_demand').one()
    market_inputs = market.get_section('inputs', {})
    market.set_section('inputs', {**market_inputs, 'brain_context': {'private': 'DO_NOT_EXPOSE'}})
    db.session.commit()
    first_option = choices(client)[0]
    assert 'DO_NOT_EXPOSE' not in str(first_option)
    second, foreign = Venture(user_id=91, venture_name='Other market'), Venture(user_id=92, venture_name='Foreign market')
    db.session.add_all([second, foreign])
    db.session.commit()
    Service.catalogue(91, second.id)
    copied = VentureComponentRecord.query.filter_by(user_id=91, venture_id=second.id, component_id='market_demand').one()
    copied.inputs_json = market.inputs_json
    db.session.commit()
    other = choices(client, second.id)[0]
    assert first_option['id'] == other['id'] and first_option['basis'] != other['basis']
    proposed['evidence_links'] = []
    proposed['early_warning_signals'][0]['evidence_links'] = []
    response = versioned_post(client, PATH + '/compose', json={'venture_id': second.id, 'inputs': {**COMMON, 'environment_register': {'items': [proposed]}}})
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    normalized = validate_register(market_inputs['market_register'], 'market')['items'][0]
    proposed['market_links'][0]['basis'] = customer_basis(normalized, user_id=91, venture_id=None, component_context=COMMON, applicability=market.applicability)
    assert compose(client, proposed).status_code == 409
    assert client.post(PATH + '/compose', json={'venture_id': foreign.id, 'base_version': 1, 'inputs': {}}).status_code == 404
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    assert choices(client) == [] and compose(client, proposed).status_code == 400
    db.session.refresh(original)
    assert (original.inputs_json, original.version, original.version_history_json) == before


@pytest.mark.parametrize('bad', [None, {'items': []}, {'items': [{'id': 'same'}, {'id': 'same'}]},
    {'items': [{'id': 'bad', 'market_estimate': None}]}])
def test_unavailable_market_sources_are_not_repaired_or_arbitrarily_selected(client, bad):
    *_, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    market = VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='market_demand').one()
    market.set_section('inputs', {**COMMON, 'market_register': bad})
    db.session.commit()
    before = (market.inputs_json, saved().inputs_json, saved().version_history_json)
    assert choices(client) == [] and row(client)['market_status'] == 'unavailable'
    assert compose(client, proposed).status_code == 400
    assert (market.inputs_json, saved().inputs_json, saved().version_history_json) == before


def test_signal_source_conditions_propagate_to_typed_connections_without_execution(client):
    _, _, _, _, signal_source, proposed = chain(client)
    assert compose(client, proposed).status_code == 200
    path = '/api/v1/venture-builder/components/venture_identity/connections'
    snapshot = client.get(path).get_json()
    target = next(option for option in snapshot['targets'] if option['component_id'] == 'external_environment')
    relation = {'id': 'external', 'type': 'depends_on', 'target_component_id': 'external_environment',
        'rationale': 'Depends on external context', 'review_on': '', 'reviewed_basis': target['basis']}
    assert client.put(path, json={'base_version': snapshot['base_version'], 'relations': [relation]}).status_code == 200
    assert client.get(path).get_json()['relations'][0]['issues'] == []
    before = (saved().inputs_json, saved().version, saved().version_history_json)
    signal_source.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    assert 'target_review_needed' in client.get(path).get_json()['relations'][0]['issues']
    assert (saved().inputs_json, saved().version, saved().version_history_json) == before


@pytest.mark.parametrize('finding,issue', [('mixed', 'mixed_findings'), ('contradicts', 'contradiction_reported')])
def test_reported_account_disagreement_outranks_signal_gaps(client, finding, issue):
    assert compose(client, {'id': 'dispute', 'finding': finding, 'early_warning_signals': [{'id': 'unfinished'}]}).status_code == 200
    assert row(client)['issues'][0] == issue
    assert Service.catalogue(91)['summary']['next_focus'] == 'external_environment'


def test_environment_success_errors_and_unauthenticated_requests_stay_private(client, monkeypatch):
    for response in (compose(client), client.get('/api/v1/venture-builder/components'),
                     versioned_put(client, PATH, json={'inputs': {'environment_register': None}})):
        assert response.status_code in {200, 400}
        assert response.headers['Cache-Control'] == 'private, no-store' and response.headers['Referrer-Policy'] == 'no-referrer'
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Authentication required'}, 401))
    for response in (client.post(PATH + '/compose', json={}), client.put(PATH, json={})):
        assert response.status_code == 401 and response.headers['Cache-Control'] == 'private, no-store'
