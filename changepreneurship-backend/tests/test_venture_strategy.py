"""Reported strategic choices, explicit alternatives and existing graph links."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from copy import deepcopy

import pytest

from src.data.discovery_fields import TEXT_FIELDS
from src.models.assessment import db
from src.models.mvp_logic import VentureComponentRecord
from src.services.venture_architecture_service import VentureArchitectureService as Service
from src.services.venture_discovery import validate_register, evaluate_discovery, evidence_identifiers, DiscoveryRegisterError
from src.services.foundation_evidence import FoundationEvidence, EvidenceLinkConflict
from src.services.venture_discovery import strategy_evidence_links
from tests.venture_builder_client import versioned_post, versioned_put
from tests.test_venture_discovery import COMMON, source
from tests.test_venture_value import catalogue

PATH = '/api/v1/venture-builder/components/strategic_choices'
ORIGINAL = ('strategic_intent', 'target_market', 'beachhead_segment', 'geographic_scope', 'product_scope', 'customer_scope',
    'position_in_value_chain', 'competitive_strategy', 'growth_strategy', 'market_entry_strategy',
    'build_buy_or_partner_choices', 'make_or_buy_choices', 'vertical_integration_choices', 'resource_allocation',
    'strategic_priorities', 'sequencing', 'strategic_trade_offs', 'strategic_options', 'contingencies', 'pivot_triggers',
    'abandonment_conditions', 'strategic_roadmap')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def option(**changes):
    return {'id': 'option-one', 'title': 'A reported option', 'approach': 'A bounded proposed approach',
        'expected_outcome': 'An intended outcome, not a prediction', 'trade_off': 'Forego another possible approach',
        'resources_required': 'Proposed founder time', 'dependencies': 'Review current prerequisites',
        'risks': 'Reported uncertainty', 'reversibility': 'Reconsider before any external commitment',
        'selection_criteria': 'Founder-stated decision criteria', 'evidence_links': [], **changes}


def condition(**changes):
    return {'id': 'condition-one', 'title': 'A proposed review condition', 'condition': 'A reported change in context',
        'intended_decision': 'reconsider', 'reported_state': 'unknown', 'observation': '', 'observed_on': '',
        'source': '', 'limitations': 'Not a complete monitoring system', 'responsible_person': 'Founder',
        'review_on': (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat(), 'evidence_links': [], **changes}


def item(**changes):
    return {**{key: 'Declared ' + key for key in ORIGINAL}, 'id': 'choice', 'title': 'A bounded strategic choice',
        'decision_owner': 'Founder', 'decision_question': 'Which approach should be considered?',
        'will_not_do': 'No expansion before review', 'selection_reason': 'Founder judgment against the stated criteria',
        'selected_option_id': 'option-one', 'alternatives_not_compared_reason': 'Only one draft has been described so far',
        'observation_method': 'Review declared options and observations', 'observation_limits': 'Synthetic incomplete evidence',
        'finding': 'supports', 'finding_reason': 'Reported interpretation only', 'observed_on': '2026-01-01',
        'review_on': (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat(), 'evidence_links': [],
        'decision_options': [option()], 'decision_conditions': [condition()], 'dependency_relation_ids': [], **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'strategy_register': {'items': [item() if proposed is None else proposed]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='strategic_choices').one()


def row(client):
    return catalogue(client, 'strategic_choices')['last_result']['discovery_review']['items'][0]


def test_original_twenty_two_topics_are_separate_persisted_fields(client):
    assert len(ORIGINAL) == 22 and set(ORIGINAL) <= TEXT_FIELDS.get('strategy', set())
    assert compose(client).status_code == 200
    current = saved().get_section('inputs', {})['strategy_register']['items'][0]
    assert all(current[key] == item()[key] for key in ORIGINAL)


def test_selection_is_explicit_not_an_automatic_winner(client):
    response = compose(client)
    assert response.status_code == 200 and 'discovery_review' in response.get_json()
    assert row(client)['option_review']['selected_option_id'] == 'option-one'
    assert response.get_json()['calculated_metrics'] == {} and response.get_json()['discovery_review']['launch_authorized'] is False


def write(client, account, operation='compose'):
    body = {'inputs': {**COMMON, 'strategy_register': {'items': [account]}}}
    return versioned_post(client, PATH + '/compose', json=body) if operation == 'compose' else versioned_put(client, PATH, json=body)


def snapshot():
    return saved().inputs_json, saved().version, saved().version_history_json


def current_item(client):
    account_source, account_links = source(client)
    option_source, option_links = source(client)
    condition_source, condition_links = source(client)
    return (account_source, option_source, condition_source), item(evidence_links=account_links,
        decision_options=[option(evidence_links=option_links)], decision_conditions=[condition(evidence_links=condition_links)])


def evaluate(account):
    return evaluate_discovery({**COMMON, 'strategy_register': {'items': [account]}}, 'strategy')


@pytest.mark.parametrize('key', ['title', 'decision_owner', 'decision_question', 'strategic_intent', 'will_not_do'])
def test_core_questions_remain_persistable_input_gaps(client, key):
    assert compose(client, item(**{key: ''})).status_code == 200
    assert key in row(client)['field_errors']


@pytest.mark.parametrize('key', ['title', 'approach', 'expected_outcome', 'trade_off', 'resources_required',
                               'dependencies', 'risks', 'reversibility', 'selection_criteria'])
def test_each_option_detail_is_independently_reviewed(key):
    review = evaluate(item(decision_options=[option(**{key: ''})]))['discovery_review']['items'][0]['option_review']
    assert review['status'] == 'needs_input'
    assert 'option_' + key + '_missing' in review['items'][0]['issues']


@pytest.mark.parametrize('key', ['title', 'condition', 'limitations', 'responsible_person', 'review_on'])
def test_each_condition_watch_plan_detail_is_independently_reviewed(key):
    review = evaluate(item(decision_conditions=[condition(**{key: ''})]))['discovery_review']['items'][0]['condition_review']
    assert review['status'] == 'needs_input'
    assert 'condition_' + key + '_missing' in review['items'][0]['issues']


@pytest.mark.parametrize('intended', ['unknown', 'continue', 'reconsider', 'pivot', 'abandon'])
@pytest.mark.parametrize('state', ['unknown', 'not_observed', 'observed', 'mixed'])
def test_reported_condition_never_executes_a_decision(intended, state):
    proposed = item(decision_conditions=[condition(intended_decision=intended, reported_state=state)])
    result = evaluate(proposed)
    review = result['discovery_review']['items'][0]['condition_review']['items'][0]
    assert review['intended_decision'] == intended and review['reported_state'] == state
    assert result['discovery_review']['launch_authorized'] is False
    assert result['calculated_metrics'] == {}
    if state != 'unknown':
        assert {'observation', 'observed_on', 'source', 'evidence_links'} <= set(review['field_errors'])
    else:
        assert not {'observation', 'observed_on', 'source', 'evidence_links'} & set(review['field_errors'])
    if state in {'observed', 'mixed'} and intended in {'pivot', 'abandon'}:
        assert ('pivot_condition_reported' if intended == 'pivot' else 'abandonment_condition_reported') in review['issues']


@pytest.mark.parametrize('field,bad', [
    ('decision_options', None), ('decision_options', {}), ('decision_options', [option(id=True)]),
    ('decision_options', [option(), option()]), ('decision_options', [option(extra='unknown')]),
    ('decision_options', [option(title=1)]), ('decision_options', [option(approach='x' * 2001)]),
    ('decision_options', [option(id=str(i)) for i in range(51)]),
    ('decision_conditions', None), ('decision_conditions', [condition(intended_decision='')]),
    ('decision_conditions', [condition(reported_state='verified')]), ('decision_conditions', [condition(observed_on='20260201')]),
    ('decision_conditions', [condition(observed_on='2026-W01-1')]), ('decision_conditions', [condition(review_on='2026-02-30')]),
    ('decision_conditions', [condition(review_on='0000-01-01')]), ('decision_conditions', [condition(evidence_links=None)]),
    ('decision_conditions', [condition(id=str(i)) for i in range(51)]),
    ('selected_option_id', True), ('selected_option_id', 'missing'), ('selected_option_id', 'bad id'),
    ('dependency_relation_ids', None), ('dependency_relation_ids', [True]), ('dependency_relation_ids', ['a', 'a']),
    ('dependency_relation_ids', [{'id': 'a'}]), ('dependency_relation_ids', [str(i) for i in range(51)]),
])
def test_invalid_structures_reject_without_normalization(field, bad):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**{field: bad})]}, 'strategy')


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_selected_option_must_be_explicitly_cleared_before_removal(client, operation):
    assert compose(client).status_code == 200
    before = snapshot()
    assert write(client, item(decision_options=[]), operation).status_code == 400
    assert snapshot() == before
    assert write(client, item(decision_options=[], selected_option_id=''), operation).status_code == 200
    assert saved().get_section('inputs', {})['strategy_register']['items'][0]['selected_option_id'] == ''


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('field', ['decision_options', 'decision_conditions'])
def test_nested_changes_conflict_and_refresh_without_source_version_rebase(client, operation, field):
    records, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    evidence = records[1 if field == 'decision_options' else 2]
    evidence.description = 'Changed nested evidence'
    db.session.commit()
    response = write(client, proposed, operation)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert snapshot() == before
    proposed[field][0]['evidence_links'] = [{'id': evidence.id, 'basis': FoundationEvidence.basis(evidence)}]
    assert write(client, proposed, operation).status_code == 200


@pytest.mark.parametrize('field', ['decision_options', 'decision_conditions'])
@pytest.mark.parametrize('change', ['content', 'expiry'])
def test_nested_sources_have_live_nonmutating_review(client, field, change):
    records, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    evidence = records[1 if field == 'decision_options' else 2]
    if change == 'content':
        evidence.description = 'Only nested evidence changed'
    else:
        evidence.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    result = row(client)
    nested = result['option_review' if field == 'decision_options' else 'condition_review']['items'][0]
    assert result['evidence_status'] == 'current'
    assert nested['evidence_status'] == ('changed' if change == 'content' else 'stale')
    assert snapshot() == before
    if change == 'expiry':
        # Editing the expiry metadata itself changes the reviewed version;
        # refresh it explicitly. Mere passage of time is tested separately.
        assert write(client, proposed).status_code == 409
        proposed[field][0]['evidence_links'][0]['basis'] = FoundationEvidence.basis(evidence)
        assert write(client, proposed).status_code == 200


@pytest.mark.parametrize('strength,expected', [('DIRECT', 'current'), ('BEHAVIORAL', 'current'),
    ('DESK_RESEARCH', 'weak'), ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_strategy_does_not_inherit_environment_desk_source_exception(client, strength, expected):
    _, links = source(client, strength=strength)
    assert compose(client, item(evidence_links=links, decision_options=[option(evidence_links=links)],
        decision_conditions=[condition(evidence_links=links)])).status_code == 200
    result = row(client)
    assert result['evidence_status'] == result['option_review']['items'][0]['evidence_status'] == expected
    assert result['condition_review']['items'][0]['evidence_status'] == expected


def nested_register(links):
    return {'items': [item(evidence_links=[], decision_conditions=[],
        decision_options=[option(id=str(i), evidence_links=links) for i in range(50)], selected_option_id='0')]}


def test_aggregate_occurrence_boundary_counts_repeated_ids():
    links = [{'id': i + 1, 'basis': '0' * 64} for i in range(20)]
    register = nested_register(links)
    assert len(strategy_evidence_links(validate_register(register, 'strategy'))) == 1000
    assert evidence_identifiers(register, 'strategy') == list(range(1, 21))
    register['items'][0]['decision_conditions'] = [condition(evidence_links=[links[0]])]
    with pytest.raises(DiscoveryRegisterError):
        validate_register(register, 'strategy')
    assert evidence_identifiers(register, 'strategy') == []


def test_aggregate_single_fetch_checks_every_occurrence_basis(client, monkeypatch):
    links = [source(client)[1][0] for _ in range(20)]
    original = FoundationEvidence.load
    calls = []
    def capture(user_id, venture_id, identifiers):
        calls.append(list(identifiers))
        return original(user_id, venture_id, identifiers)
    monkeypatch.setattr(FoundationEvidence, 'load', capture)
    register = nested_register(links)
    Service._validate_discovery_submission(91, None, 'strategic_choices', {'strategy_register': register})
    assert calls == [sorted(link['id'] for link in links)]
    for position in (0, 499, 999):
        stale = deepcopy(register)
        i, j = divmod(position, 20)
        stale['items'][0]['decision_options'][i]['evidence_links'][j]['basis'] = '0' * 64
        with pytest.raises(EvidenceLinkConflict):
            Service._validate_discovery_submission(91, None, 'strategic_choices', {'strategy_register': stale})
    calls.clear()
    register['items'][0]['evidence_links'] = [links[0]]
    with pytest.raises(DiscoveryRegisterError):
        Service._validate_discovery_submission(91, None, 'strategic_choices', {'strategy_register': register})
    assert calls == []


@pytest.mark.parametrize('raw', ['broken JSON', 'null', '[]', '"legacy"'])
def test_raw_container_is_not_repaired_or_replaced_by_success(client, raw):
    assert compose(client).status_code == 200
    saved().inputs_json = raw
    db.session.commit()
    before = snapshot()
    assert catalogue(client, 'strategic_choices')['last_result']['discovery_review']['malformed']
    for response in (client.post(PATH + '/compose', json={'base_version': saved().version, 'inputs': {}}),
                     client.put(PATH, json={'base_version': saved().version, 'current_state': 'Different'})):
        assert response.status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('mode', ['omitted', 'echo', 'replacement'])
def test_raw_legacy_extras_are_storage_only(client, monkeypatch, operation, mode):
    assert compose(client).status_code == 200
    extras = {'legacy_object': {'old': [False, None, 0]}, 'legacy_list': [None], 'legacy_null': None, 'legacy_flag': False, 'legacy_zero': 0}
    stored = {**saved().get_section('inputs', {}), **extras}
    saved().set_section('inputs', stored)
    db.session.commit()
    submitted = dict(catalogue(client, 'strategic_choices')['draft_inputs']) if mode != 'omitted' else {}
    if mode == 'replacement':
        extras.update(legacy_object=[], legacy_null=False, legacy_flag=0, legacy_zero=None)
        submitted.update(extras)
    submitted['current_state'] = 'Changed only common context'
    from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
    original = VentureKnowledgeCatalog.context_for
    interpreted = []
    def capture(component_id, domain, inputs):
        interpreted.append(inputs)
        return original(component_id, domain, inputs)
    monkeypatch.setattr(VentureKnowledgeCatalog, 'context_for', capture)
    response = versioned_post(client, PATH + '/compose', json={'inputs': submitted}) if operation == 'compose' else versioned_put(client, PATH, json={'inputs': submitted})
    assert response.status_code == 200
    current = saved().get_section('inputs', {})
    assert current['strategy_register'] == stored['strategy_register']
    for key, expected in extras.items():
        assert current[key] == expected and type(current[key]) is type(expected)
    assert all(not set(extras) & set(inputs) for inputs in interpreted)


def connect(client, source_id='strategic_choices', target='venture_identity', identifier='dependency-one', kind='informed_by', venture_id=None):
    from tests.test_component_relations import relation, put
    proposed = relation(client, target=target, source=source_id, kind=kind, identifier=identifier, venture_id=venture_id)
    response = put(client, [proposed], source_id, venture_id=venture_id)
    assert response.status_code == 200, response.get_json()
    return proposed


def graph_setup(client):
    records, proposed = current_item(client)
    identity_inputs = {**COMMON, 'venture_identity_register': {'items': [{
        'id': 'venture', 'title': 'Changepreneurship',
        'venture_description': 'A guided venture-building workspace.',
        'included_scope': 'Venture planning and evidence-connected decisions.',
        'excluded_scope': 'Legal, accounting, and regulatory advice.',
        'geographic_scope': 'The Netherlands',
        'evidence_links': proposed['evidence_links'], 'finding': 'supports',
        'finding_reason': 'The interview source contains relevant reported context.',
        'observed_on': records[0].collected_at.isoformat(),
        'review_on': (records[0].collected_at + timedelta(days=30)).isoformat(),
    }]}}
    assert versioned_post(client, '/api/v1/venture-builder/components/venture_identity/compose', json={'inputs': identity_inputs}).status_code == 200
    assert compose(client, proposed).status_code == 200
    connect(client)
    proposed['dependency_relation_ids'] = ['dependency-one']
    assert compose(client, proposed).status_code == 200
    return records, proposed


def test_information_cycle_terminates_without_acknowledgment_pingpong_or_read_writes(client, monkeypatch):
    from tests.test_component_relations import get
    _, proposed = graph_setup(client)
    connect(client, 'venture_identity', 'strategic_choices', 'back-reference')
    connect(client)  # Explicitly acknowledge target's new relation definition.
    assert get(client, 'strategic_choices').get_json()['relations'][0]['issues'] == []
    assert get(client, 'venture_identity').get_json()['relations'][0]['issues'] == []
    graph = Service._relations_graph
    depth = [0, 0]
    def capture(user_id, venture_id, *args, **kwargs):
        depth[0] += 1
        depth[1] = max(depth[1], depth[0])
        try:
            return graph(user_id, venture_id, *args, **kwargs)
        finally:
            depth[0] -= 1
    monkeypatch.setattr(Service, '_relations_graph', capture)
    before = {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    for _ in range(3):
        assert row(client)['dependency_review']['items'][0]['status'] == 'current'
        assert get(client, 'strategic_choices').get_json()['launch_authorized'] is False
    assert depth[1] == 1
    for record in VentureComponentRecord.query.all():
        assert (record.inputs_json, record.dependencies_json, record.version, record.version_history_json) == before[record.id]
    assert saved().get_section('inputs', {})['strategy_register']['items'][0] == validate_register({'items': [proposed]}, 'strategy')['items'][0]


def test_dependency_cycle_is_review_only_and_never_executes_or_clears_references(client):
    from tests.test_component_relations import get
    _, proposed = graph_setup(client)
    connect(client, kind='depends_on')
    connect(client, 'venture_identity', 'strategic_choices', 'back-reference', kind='depends_on')
    connect(client, kind='depends_on')
    before = snapshot()
    result = row(client)
    assert 'dependency_cycle' in result['dependency_review']['items'][0]['issues']
    assert result['dependency_review']['items'][0]['status'] == 'needs_review'
    assert not get(client, 'strategic_choices').get_json()['launch_authorized']
    assert snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_target_change_needs_canonical_review_not_strategy_resave_acknowledgment(client, operation):
    from tests.test_component_relations import get
    _, proposed = graph_setup(client)
    target = VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='venture_identity').one()
    before = snapshot()
    target.current_state = 'Changed complete target context'
    db.session.commit()
    assert 'target_changed' in row(client)['dependency_review']['items'][0]['issues']
    assert snapshot() == before
    assert write(client, proposed, operation).status_code == 200
    assert 'target_changed' in get(client, 'strategic_choices').get_json()['relations'][0]['issues']
    connect(client)
    review = row(client)['dependency_review']['items'][0]
    assert review['status'] == 'current'


def test_missing_canonical_reference_is_visible_and_propagates_from_base_only_pass(client):
    from tests.test_component_relations import get, put
    _, proposed = graph_setup(client)
    assert versioned_post(client, '/api/v1/venture-builder/components/purpose_mission_vision/compose', json={'inputs': COMMON}).status_code == 200
    connect(client, 'purpose_mission_vision', 'strategic_choices', 'downstream')
    assert put(client, [], 'strategic_choices').status_code == 200
    before = snapshot()
    review = row(client)['dependency_review']['items'][0]
    assert review['status'] == 'unavailable' and review['issues'] == ['dependency_unavailable']
    downstream = get(client, 'purpose_mission_vision').get_json()['relations'][0]
    assert 'target_review_needed' in downstream['issues']
    assert write(client, proposed).status_code == 400 and snapshot() == before
    proposed['dependency_relation_ids'] = []
    assert write(client, proposed).status_code == 200


def test_duplicate_malformed_relation_identity_cannot_be_selected_or_repaired_by_strategy(client):
    _, proposed = graph_setup(client)
    record = saved()
    dependencies = record.get_section('dependencies', [])
    typed = next(entry for entry in dependencies if isinstance(entry, dict) and entry.get('kind') == 'component_relation')
    record.set_section('dependencies', [*dependencies, dict(typed)])
    db.session.commit()
    raw = record.dependencies_json
    before = snapshot()
    component = catalogue(client, 'strategic_choices')
    schema = next(field for field in component['inputs'] if field['key'] == 'strategy_register')
    assert schema['dependency_malformed_count'] >= 2
    assert schema['dependency_options'] == []
    assert component['last_result']['discovery_review']['items'][0]['dependency_review']['items'][0]['status'] == 'unavailable'
    assert compose(client, proposed).status_code == 400
    assert record.dependencies_json == raw and snapshot() == before


def test_dependency_ids_do_not_resolve_another_source_component_or_venture(client, monkeypatch):
    from src.models.venture import Venture
    assert compose(client).status_code == 200
    connect(client, 'venture_identity', 'purpose_mission_vision', 'foreign-reference')
    before = snapshot()
    assert compose(client, item(dependency_relation_ids=['foreign-reference'])).status_code == 400
    second = Venture(user_id=91, venture_name='Other strategic scope')
    foreign = Venture(user_id=92, venture_name='Private scope')
    db.session.add_all([second, foreign])
    db.session.commit()
    Service.catalogue(91, second.id)
    connect(client, identifier='other-venture-reference', venture_id=second.id)
    assert compose(client, item(dependency_relation_ids=['other-venture-reference'])).status_code == 400
    assert client.get(PATH + '/connections', query_string={'venture_id': foreign.id}).status_code == 404
    assert snapshot() == before
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    public = catalogue(client, 'strategic_choices')
    assert next(field for field in public['inputs'] if field['key'] == 'strategy_register')['dependency_options'] == []
    assert compose(client, item(dependency_relation_ids=['other-venture-reference'])).status_code == 400


def test_canonical_connection_edit_fences_older_strategy_draft(client):
    assert compose(client).status_code == 200
    old = saved().version
    connect(client)
    before = snapshot()
    for response in (client.post(PATH + '/compose', json={'base_version': old, 'inputs': {'strategy_register': {'items': [item()]}}}),
                     client.put(PATH, json={'base_version': old, 'inputs': {}})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
        assert snapshot() == before


@pytest.mark.parametrize('field', ['decision_options', 'decision_conditions'])
@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_nested_sources_enforce_owner_venture_and_availability(client, field, operation):
    from src.models.venture_record import VentureRecord
    assert compose(client).status_code == 200
    before = snapshot()
    other = VentureRecord(user_id=91, is_active=False)
    db.session.add(other)
    db.session.commit()
    candidates = [source(client, user_id=92)[1], source(client, venture_id=other.id)[1],
                  [{'id': 2147483647, 'basis': '0' * 64}]]
    for links in candidates:
        proposed = item(**{field: [(option if field == 'decision_options' else condition)(evidence_links=links)]})
        response = write(client, proposed, operation)
        assert response.status_code == 400 and response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
        assert snapshot() == before


@pytest.mark.parametrize('bad', [item(selected_option_id='gone'), item(decision_options=None), item(decision_conditions=None)])
def test_corrupt_persisted_selection_or_rows_remain_blocked_and_untouched(client, bad):
    assert compose(client).status_code == 200
    saved().set_section('inputs', {**COMMON, 'strategy_register': {'items': [bad]}})
    db.session.commit()
    before = snapshot()
    assert catalogue(client, 'strategic_choices')['last_result']['discovery_review']['malformed']
    for response in (versioned_post(client, PATH + '/compose', json={'inputs': {}}), versioned_put(client, PATH, json={'inputs': {}})):
        assert response.status_code == 400 and snapshot() == before


@pytest.mark.parametrize('patch,issue', [({'observed_on': '2099-01-01'}, 'condition_observation_future'),
    ({'observed_on': '2026-02-01', 'review_on': '2026-01-01'}, 'condition_review_before_observation'),
    ({'review_on': '2020-01-01'}, 'condition_review_due')])
def test_condition_timing_is_review_not_automatic_state_change(client, patch, issue):
    assert compose(client, item(decision_conditions=[condition(**patch)])).status_code == 200
    nested = row(client)['condition_review']['items'][0]
    assert issue in nested['issues'] and nested['reported_state'] == 'unknown'


def test_private_bindings_public_safety_and_all_route_headers(client, monkeypatch):
    _, proposed = current_item(client)
    response = compose(client, proposed)
    assert response.status_code == 200
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {
        'strategic_choice', 'strategic_trade_offs', 'opportunity_cost', 'make_or_buy_decision'}
    public = response.get_data(as_text=True)
    assert 'applied_knowledge' not in public and 'applied_concepts' not in public
    requests = [response, client.get('/api/v1/venture-builder/components'), write(client, item(selected_option_id='gone')),
                client.put(PATH, json={'base_version': 1, 'inputs': {}})]
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    requests.append(client.get('/api/v1/venture-builder/components'))
    assert [entry.status_code for entry in requests] == [200, 200, 400, 409, 401]
    for entry in requests:
        assert entry.headers['Cache-Control'] == 'private, no-store'
        assert entry.headers['Referrer-Policy'] == 'no-referrer'


def market_dependency(client):
    from tests.test_venture_market import chain, compose as compose_market
    problem, customer, market, proposed_market = chain(client)
    assert compose_market(client, proposed_market).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='market_demand')
    proposed['dependency_relation_ids'] = ['dependency-one']
    assert compose(client, proposed).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    return (problem, customer, market), proposed


@pytest.mark.parametrize('layer', [0, 1, 2])
@pytest.mark.parametrize('change', ['content', 'expiry'])
def test_market_customer_problem_sources_flow_to_strategy_without_rewriting_it(client, layer, change):
    sources, _ = market_dependency(client)
    before = {record.id: (record.inputs_json, record.version, record.version_history_json) for record in VentureComponentRecord.query.all()}
    evidence = sources[layer]
    if change == 'content':
        evidence.description = 'Changed one distinct upstream source'
    else:
        evidence.stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    result = row(client)
    assert result['evidence_status'] == 'current'
    assert result['option_review']['items'][0]['evidence_status'] == 'current'
    assert result['condition_review']['items'][0]['evidence_status'] == 'current'
    assert 'target_review_needed' in result['dependency_review']['items'][0]['issues']
    for record in VentureComponentRecord.query.all():
        assert (record.inputs_json, record.version, record.version_history_json) == before[record.id]


@pytest.mark.parametrize('component', ['problem_opportunity', 'customer_system', 'market_demand'])
@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_all_upstream_common_context_and_exclusions_flow_through_existing_graph(client, component, field):
    market_dependency(client)
    before = snapshot()
    # Common answers are persisted inputs; mutate through the real writer so
    # record mirrors and the source preview both describe the same facts.
    values = catalogue(client, component)['draft_inputs']
    values[field] = 'Changed complete upstream fact'
    body = {'applicability': 'not_applicable', 'current_state': 'Excluded upstream context'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/' + component, json=body).status_code == 200
    result = row(client)
    assert result['evidence_status'] == 'current'
    assert result['dependency_review']['items'][0]['status'] == 'needs_review'
    assert snapshot() == before


@pytest.mark.parametrize('field', ['decision_options', 'decision_conditions'])
def test_nested_source_expiry_propagates_to_incoming_component_connections(client, field):
    from tests.test_component_relations import get
    sources, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, 'venture_identity', 'strategic_choices', 'uses-strategy')
    before = snapshot()
    sources[1 if field == 'decision_options' else 2].stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    issues = get(client, 'venture_identity').get_json()['relations'][0]['issues']
    assert 'target_review_needed' in issues and snapshot() == before


@pytest.mark.parametrize('finding,issue', [('contradicts', 'contradiction_reported'), ('mixed', 'mixed_findings')])
def test_reported_disagreement_remains_first_even_with_missing_selection_details(finding, issue):
    result = evaluate(item(finding=finding, title='', decision_options=[], selected_option_id='', decision_conditions=[condition(intended_decision='abandon', reported_state='observed')]))
    assert result['discovery_review']['items'][0]['issues'][0] == issue
    assert result['applied_concepts'] == [] and result['discovery_review']['launch_authorized'] is False


def test_empty_optional_rows_do_not_select_or_execute_anything():
    normalized = validate_register({'items': [{'id': 'partial'}]}, 'strategy')['items'][0]
    assert normalized['decision_options'] == normalized['decision_conditions'] == normalized['dependency_relation_ids'] == []
    assert normalized['selected_option_id'] == ''
    result = evaluate({'id': 'partial'})['discovery_review']['items'][0]
    assert result['option_review']['status'] == result['condition_review']['status'] == result['dependency_review']['status'] == 'not_provided'


@pytest.mark.parametrize('field', ['decision_options', 'decision_conditions'])
def test_natural_expiry_does_not_change_reviewed_basis_or_reject_draft_save(client, monkeypatch, field):
    records, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    evidence = records[1 if field == 'decision_options' else 2]
    before = snapshot()
    basis = FoundationEvidence.basis(evidence)
    future = datetime.now(timezone.utc) + timedelta(days=31)
    class FutureClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return future.astimezone(tz) if tz else future.replace(tzinfo=None)
    monkeypatch.setattr('src.services.foundation_evidence.datetime', FutureClock)
    review = row(client)['option_review' if field == 'decision_options' else 'condition_review']['items'][0]
    assert review['evidence_status'] == 'stale'
    assert FoundationEvidence.basis(evidence) == basis and snapshot() == before
    assert write(client, proposed).status_code == 200


@pytest.mark.parametrize('field', ['decision_options', 'decision_conditions'])
@pytest.mark.parametrize('identifier', [True, 0, -1, 2147483648, '1'])
def test_nested_evidence_identifier_types_are_not_coerced(field, identifier):
    nested = (option if field == 'decision_options' else condition)(evidence_links=[{'id': identifier, 'basis': '0' * 64}])
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**{field: [nested]})]}, 'strategy')


def test_base_only_strategy_pass_never_constructs_graph_but_keeps_unavailable_reference(client, monkeypatch):
    assert compose(client).status_code == 200
    values = {**COMMON, 'strategy_register': {'items': [item(dependency_relation_ids=['missing'])]}}
    def forbidden(*_args, **_kwargs):
        raise AssertionError('Recursive graph evaluation')
    monkeypatch.setattr(Service, '_relations_graph', forbidden)
    review = Service._discovery_evaluation(91, None, 'strategic_choices', values, include_dependencies=False)
    assert 'dependency_unavailable' in review['discovery_review']['items'][0]['issues']


def test_compose_public_result_matches_postcommit_cycle_projection(client):
    _, proposed = graph_setup(client)
    connect(client, 'venture_identity', 'strategic_choices', 'back-reference')
    connect(client)
    proposed['selection_reason'] = 'A meaningfully different reported strategic reason'
    response = compose(client, proposed)
    assert response.status_code == 200
    data = response.get_json()
    assert data['discovery_review'] == data['component']['last_result']['discovery_review']
    assert data['discovery_review'] == catalogue(client, 'strategic_choices')['last_result']['discovery_review']
    assert data['discovery_review']['items'][0]['dependency_review']['items'][0]['status'] == 'needs_review'
