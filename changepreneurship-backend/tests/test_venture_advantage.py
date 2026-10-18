"""Reported advantage claims, scoped canonical links, and no inferred verdict."""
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

PATH = '/api/v1/venture-builder/components/competitive_advantage'
ORIGINAL = ('differentiating_capabilities', 'proprietary_assets', 'intellectual_property', 'data_advantage',
    'cost_advantage', 'scale_advantage', 'brand_advantage', 'trust_advantage', 'distribution_advantage',
    'location_advantage', 'learning_curves', 'switching_costs', 'network_effects', 'community', 'ecosystem_position',
    'regulatory_advantage', 'capital_advantage', 'talent_advantage', 'speed_advantage', 'replication_difficulty',
    'advantage_durability', 'threats_to_the_advantage', 'moat_strengthening_actions')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def item(**changes):
    return {**{key: 'Reported ' + key for key in ORIGINAL}, 'id': 'advantage-one', 'title': 'A claimed beneficiary advantage',
        'intended_beneficiary': 'People seeking reliable support', 'claimed_benefit': 'A reported improvement, not proven superiority',
        'reference_alternative': 'Current internal solution', 'comparison_scope': 'One bounded use context',
        'rival_availability': 'Other ways to obtain a similar result remain possible',
        'organizational_ability': 'Reported people and process to use the resources',
        'replication_route': 'Other actors may develop similar capabilities', 'substitution_route': 'A different approach may serve the same need',
        'durability_horizon': 'Review over the next quarter', 'failure_condition': 'Beneficiaries do not experience the claimed difference',
        'observation_method': 'Compare dated reported experiences', 'observation_limits': 'Synthetic, not representative evidence',
        'observed_difference': 'A founder-reported difference requiring review', 'action_owner': 'Founder',
        'finding': 'supports', 'finding_reason': 'Reported interpretation only', 'observed_on': '2026-01-01',
        'review_on': (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat(),
        'evidence_links': [], 'dependency_relation_ids': [], **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'advantage_register': {'items': [item() if proposed is None else proposed]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='competitive_advantage').one()


def row(client):
    return catalogue(client, 'competitive_advantage')['last_result']['discovery_review']['items'][0]


def test_all_twenty_three_original_topics_are_separate_persisted_fields(client):
    assert len(ORIGINAL) == 23 and set(ORIGINAL) <= TEXT_FIELDS.get('advantage', set())
    assert compose(client).status_code == 200
    current = saved().get_section('inputs', {})['advantage_register']['items'][0]
    assert all(current[key] == item()[key] for key in ORIGINAL)


def test_reported_advantage_never_becomes_a_score_or_validated_verdict(client):
    response = compose(client)
    assert response.status_code == 200 and 'discovery_review' in response.get_json()
    result = response.get_json()
    assert result['calculated_metrics'] == {} and not result['discovery_review']['launch_authorized']
    assert row(client)['status'] == 'needs_review'


def evaluate(proposed):
    return evaluate_discovery({**COMMON, 'advantage_register': {'items': [proposed]}}, 'advantage')


def snapshot():
    return saved().inputs_json, saved().dependencies_json, saved().version, saved().version_history_json


def write(client, proposed, operation='compose'):
    body = {'inputs': {**COMMON, 'advantage_register': {'items': [proposed]}}}
    return versioned_post(client, PATH + '/compose', json=body) if operation == 'compose' else versioned_put(client, PATH, json=body)


def current_item(client):
    evidence, links = source(client)
    return evidence, item(evidence_links=links)


def connect(client, target='venture_identity', source_id='competitive_advantage', identifier='context-one', kind='informed_by', venture_id=None):
    from tests.test_component_relations import relation, put
    proposed = relation(client, target=target, source=source_id, identifier=identifier, kind=kind, venture_id=venture_id)
    response = put(client, [proposed], source_id, venture_id=venture_id)
    assert response.status_code == 200, response.get_json()
    return proposed


def graph_setup(client):
    evidence, proposed = current_item(client)
    identity_inputs = {**COMMON, 'venture_identity_register': {'items': [{
        'id': 'venture', 'title': 'Changepreneurship',
        'venture_description': 'A guided venture-building workspace.',
        'included_scope': 'Venture planning and evidence-connected decisions.',
        'excluded_scope': 'Legal, accounting, and regulatory advice.',
        'geographic_scope': 'The Netherlands',
        'evidence_links': proposed['evidence_links'], 'finding': 'supports',
        'finding_reason': 'The interview source contains relevant reported context.',
        'observed_on': evidence.collected_at.isoformat(),
        'review_on': (evidence.collected_at + timedelta(days=30)).isoformat(),
    }]}}
    assert versioned_post(client, '/api/v1/venture-builder/components/venture_identity/compose', json={'inputs': identity_inputs}).status_code == 200
    assert compose(client, proposed).status_code == 200
    connect(client)
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    return evidence, proposed


def test_progressive_schema_has_five_groups_all_topics_and_no_private_methods(client):
    schema = next(field for field in catalogue(client, 'competitive_advantage')['inputs'] if field['key'] == 'advantage_register')
    assert schema['register_type'] == 'advantage'
    assert [section['key'] for section in schema['sections']] == ['benefit_and_comparison', 'assets_and_ability',
        'advantage_mechanisms', 'durability_and_dependencies', 'actions_and_observations']
    fields = [field['key'] for section in schema['sections'] for field in section['fields']]
    assert len(fields) == len(set(fields))
    assert set(fields) == (TEXT_FIELDS['advantage'] - {'id'}) | {'dependency_relation_ids'}
    assert schema['dependency_options'] == [] and schema['dependency_malformed_count'] == 0
    assert not {'vrio_framework', 'resource_based_view', 'distinctive_capability'} & set(fields)


@pytest.mark.parametrize('key', ['title', 'intended_beneficiary', 'claimed_benefit', 'reference_alternative', 'comparison_scope'])
def test_core_comparison_gaps_are_persistable_and_not_a_verdict(client, key):
    assert compose(client, item(**{key: ''})).status_code == 200
    result = row(client)
    assert key in result['field_errors'] and 'advantage_comparison_incomplete' in result['issues']
    assert saved().get_section('brain_context', {})['applied_concepts'] == []


@pytest.mark.parametrize('mechanism', ORIGINAL[:19])
def test_each_declared_mechanism_needs_ability_and_rival_context(mechanism):
    proposed = item(**{**{key: '' for key in ORIGINAL}, mechanism: 'A reported mechanism'}, organizational_ability='', rival_availability='')
    result = evaluate(proposed)['discovery_review']['items'][0]
    assert {'advantage_ability_missing', 'advantage_rarity_context_missing'} <= set(result['issues'])


@pytest.mark.parametrize('key,issue', [
    ('organizational_ability', 'advantage_ability_missing'), ('rival_availability', 'advantage_rarity_context_missing'),
    ('replication_route', 'advantage_replication_context_missing'), ('substitution_route', 'advantage_substitution_context_missing'),
    ('durability_horizon', 'advantage_durability_context_missing'), ('failure_condition', 'advantage_durability_context_missing'),
    ('threats_to_the_advantage', 'advantage_durability_context_missing'),
    ('observation_method', 'advantage_observation_context_missing'), ('observation_limits', 'advantage_observation_context_missing'),
    ('observed_difference', 'advantage_observed_difference_missing'), ('action_owner', 'advantage_action_owner_missing')])
def test_each_underpinning_is_a_distinct_bounded_check(key, issue):
    result = evaluate(item(**{key: ''}))
    assert issue in result['discovery_review']['items'][0]['issues']
    assert result['calculated_metrics'] == {} and not result['discovery_review']['launch_authorized']


def test_planned_actions_do_not_become_observed_advantage_or_execute(client):
    _, proposed = current_item(client)
    proposed.update(observed_difference='', moat_strengthening_actions='Patent, scale and dominate automatically', action_owner='')
    assert compose(client, proposed).status_code == 200
    result = row(client)
    assert {'advantage_actions_not_evidence', 'advantage_observed_difference_missing', 'advantage_action_owner_missing'} <= set(result['issues'])
    assert 'no action has been executed' in result['next_action']
    assert saved().confidence_level == 'low'
    actions = saved().get_section('actions', [])
    assert all(action.get('source') == 'component_composition' for action in actions if isinstance(action, dict))


@pytest.mark.parametrize('prose', ['unique rare valuable impossible to copy', 'weak common easy to copy', 'yes', 'no'])
def test_wording_cannot_invent_scoring_superiority_or_fit(prose):
    result = evaluate(item(rival_availability=prose, replication_route=prose, organizational_ability=prose))
    assert result['calculated_metrics'] == {}
    assert result['discovery_review']['items'][0]['status'] == 'needs_review'
    assert not result['discovery_review']['launch_authorized']
    assert all(key not in result for key in ('advantage_score', 'winner', 'legal_validity', 'fit_score'))


@pytest.mark.parametrize('finding,issue', [('contradicts', 'contradiction_reported'), ('mixed', 'mixed_findings')])
def test_disagreement_has_priority_even_when_core_is_incomplete(finding, issue):
    result = evaluate(item(title='', finding=finding))
    assert result['discovery_review']['items'][0]['issues'][0] == issue
    assert result['applied_concepts'] == []


def test_complete_current_claim_remains_reviewable_and_bindings_are_private(client):
    _, proposed = current_item(client)
    response = compose(client, proposed)
    assert response.status_code == 200
    assert row(client)['issues'] == [] and row(client)['status'] == 'needs_review'
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {'resource_based_view', 'vrio_framework', 'distinctive_capability'}
    assert saved().confidence_level == 'low' and saved().maturity_level == 'defined'
    text = str(response.get_json())
    assert all(key not in text for key in ('applied_knowledge', 'applied_concepts', 'vrio_framework', 'resource_based_view', 'distinctive_capability'))
    assert any('legal validity' in note for note in response.get_json()['analysis_notes'])
    assert response.get_json()['calculated_metrics'] == {}


def test_bindings_only_name_executed_structural_checks():
    proposed = item(**{key: '' for key in ORIGINAL}, organizational_ability='', observed_difference='')
    result = evaluate(proposed)
    assert result['applied_concepts'] == ['vrio_framework']
    proposed['proprietary_assets'] = 'A reported asset'
    assert set(evaluate(proposed)['applied_concepts']) == {'vrio_framework', 'resource_based_view'}
    proposed['organizational_ability'] = 'A reported ability to use it'
    assert set(evaluate(proposed)['applied_concepts']) == {'vrio_framework', 'resource_based_view', 'distinctive_capability'}


@pytest.mark.parametrize('strength,expected', [('DIRECT', 'current'), ('BEHAVIORAL', 'current'), ('DESK_RESEARCH', 'weak'),
    ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_source_quality_is_not_inherited_from_environment(client, strength, expected):
    _, links = source(client, strength=strength)
    assert compose(client, item(evidence_links=links)).status_code == 200
    assert row(client)['evidence_status'] == expected
    assert ('advantage_claim_needs_evidence' in row(client)['issues']) is (expected != 'current')


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_changed_source_conflict_is_atomic_and_explicit_refresh_retains_source_fence(client, operation):
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    evidence.description = 'Changed claim source'
    db.session.commit()
    response = write(client, proposed, operation)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert snapshot() == before
    assert row(client)['evidence_status'] == 'changed' and snapshot() == before
    proposed['evidence_links'][0]['basis'] = FoundationEvidence.basis(evidence)
    assert write(client, proposed, operation).status_code == 200


def test_clock_only_expiry_needs_review_without_mutation_or_digest_change(client, monkeypatch):
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    basis = FoundationEvidence.basis(evidence)
    future = datetime.now(timezone.utc) + timedelta(days=31)
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return future.astimezone(tz) if tz else future.replace(tzinfo=None)
    monkeypatch.setattr('src.services.foundation_evidence.datetime', Clock)
    assert row(client)['evidence_status'] == 'stale'
    assert snapshot() == before and FoundationEvidence.basis(evidence) == basis
    assert compose(client, proposed).status_code == 200


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_foreign_unavailable_and_other_venture_sources_cannot_be_used(client, operation):
    from src.models.venture_record import VentureRecord
    assert compose(client).status_code == 200
    before = snapshot()
    other = VentureRecord(user_id=91, is_active=False)
    db.session.add(other)
    db.session.commit()
    for links in (source(client, user_id=92)[1], source(client, venture_id=other.id)[1], [{'id': 2147483647, 'basis': '0' * 64}]):
        assert write(client, item(evidence_links=links), operation).status_code == 400
        assert snapshot() == before


@pytest.mark.parametrize('patch', [
    {'id': True}, {'id': 'bad id'}, {'id': 'x' * 81}, {'title': 1}, {'title': 'x' * 2001}, {'extra_private': 'x'},
    {'finding': ''}, {'finding': 'verified'}, {'observed_on': '20260201'}, {'observed_on': '2026-W01-1'},
    {'review_on': '2026-02-30'}, {'evidence_links': None}, {'evidence_links': [{'id': True, 'basis': '0' * 64}]},
    {'evidence_links': [{'id': 2147483648, 'basis': '0' * 64}]}, {'dependency_relation_ids': None},
    {'dependency_relation_ids': [True]}, {'dependency_relation_ids': ['a', 'a']}, {'dependency_relation_ids': ['a b']},
    {'dependency_relation_ids': [str(i) for i in range(51)]}])
def test_strict_shapes_do_not_silently_coerce_or_drop_data(patch):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**patch)]}, 'advantage')


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('bad', [None, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(dependency_relation_ids=None)]}])
def test_invalid_write_preserves_exact_previous_data(client, operation, bad):
    assert compose(client).status_code == 200
    before = snapshot()
    body = {'inputs': {'advantage_register': bad}}
    response = versioned_post(client, PATH + '/compose', json=body) if operation == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 400 and snapshot() == before


@pytest.mark.parametrize('raw', ['invalid JSON', 'null', '[]', '"legacy"'])
def test_invalid_saved_container_remains_raw_and_publicly_blocked(client, raw):
    assert compose(client).status_code == 200
    saved().inputs_json = raw
    db.session.commit()
    before = snapshot()
    report = catalogue(client, 'competitive_advantage')['last_result']
    assert report['discovery_review']['malformed'] and report['action_card']['status'] == 'blocked'
    for response in (client.post(PATH + '/compose', json={'base_version': saved().version, 'inputs': {}}),
                     client.put(PATH, json={'base_version': saved().version, 'current_state': 'Changed'})):
        assert response.status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('mode', ['omitted', 'echo', 'replacement'])
def test_legacy_extras_are_preserved_raw_and_excluded_from_reasoning(client, monkeypatch, operation, mode):
    assert compose(client).status_code == 200
    extras = {'legacy_object': {'nested': [0, False, None]}, 'legacy_list': [None], 'legacy_null': None, 'legacy_flag': False, 'legacy_zero': 0}
    original = {**saved().get_section('inputs', {}), **extras}
    saved().set_section('inputs', original)
    db.session.commit()
    submitted = dict(catalogue(client, 'competitive_advantage')['draft_inputs']) if mode != 'omitted' else {}
    if mode == 'replacement':
        extras.update(legacy_object=[], legacy_null=False, legacy_flag=0, legacy_zero=None)
        submitted.update(extras)
    submitted['current_state'] = 'Changed common context'
    from src.data.venture_knowledge_catalog import VentureKnowledgeCatalog
    prior = VentureKnowledgeCatalog.context_for
    interpreted = []
    def capture(component_id, domain, inputs):
        interpreted.append(inputs)
        return prior(component_id, domain, inputs)
    monkeypatch.setattr(VentureKnowledgeCatalog, 'context_for', capture)
    body = {'inputs': submitted}
    response = versioned_post(client, PATH + '/compose', json=body) if operation == 'compose' else versioned_put(client, PATH, json=body)
    assert response.status_code == 200
    current = saved().get_section('inputs', {})
    assert current['advantage_register'] == original['advantage_register']
    for key, expected in extras.items():
        assert current[key] == expected and type(current[key]) is type(expected)
    assert all(not set(extras) & set(values) for values in interpreted)


def test_same_relation_id_is_source_scoped_between_strategy_and_advantage(client):
    from tests.test_venture_strategy import current_item as strategy_item, compose as compose_strategy
    _, strategic = strategy_item(client)
    assert compose_strategy(client, strategic).status_code == 200
    connect(client, source_id='strategic_choices', identifier='same')
    assert compose(client, item(dependency_relation_ids=['same'])).status_code == 400
    connect(client, target='purpose_mission_vision', identifier='same')
    assert compose(client, item(dependency_relation_ids=['same'])).status_code == 200
    strategy = Service._strategy_dependency_snapshot(91, None)
    advantage = Service._component_dependency_snapshot(91, None, 'competitive_advantage')
    assert strategy['dependency_options'][0]['id'] == advantage['dependency_options'][0]['id'] == 'same'
    assert strategy['dependency_options'][0]['target_component_id'] == 'venture_identity'
    assert advantage['dependency_options'][0]['target_component_id'] == 'purpose_mission_vision'
    connect(client, identifier='advantage-only')
    strategic['dependency_relation_ids'] = ['advantage-only']
    assert compose_strategy(client, strategic).status_code == 400
    with pytest.raises(ValueError):
        Service._component_dependency_snapshot(91, None, 'unknown')


def test_dependencies_enforce_venture_and_owner_without_metadata_leak(client, monkeypatch):
    from src.models.venture import Venture
    assert compose(client).status_code == 200
    before = snapshot()
    second = Venture(user_id=91, venture_name='Other owned venture')
    foreign = Venture(user_id=92, venture_name='Other owner private venture')
    db.session.add_all([second, foreign])
    db.session.commit()
    Service.catalogue(91, second.id)
    connect(client, venture_id=second.id, identifier='other-scope')
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400
    assert snapshot() == before
    assert client.get(PATH + '/connections', query_string={'venture_id': foreign.id}).status_code == 404
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    schema = next(field for field in catalogue(client, 'competitive_advantage')['inputs'] if field['key'] == 'advantage_register')
    assert schema['dependency_options'] == []
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400


@pytest.mark.parametrize('kind', ['informed_by', 'depends_on'])
def test_strategy_advantage_cycles_terminate_without_review_ack_pingpong(client, monkeypatch, kind):
    from tests.test_venture_strategy import current_item as strategy_item, compose as compose_strategy
    from tests.test_component_relations import get
    _, strategic = strategy_item(client)
    _, advantage = current_item(client)
    assert compose_strategy(client, strategic).status_code == compose(client, advantage).status_code == 200
    connect(client, 'strategic_choices', kind=kind)
    advantage['dependency_relation_ids'] = ['context-one']
    assert compose(client, advantage).status_code == 200
    connect(client, 'competitive_advantage', 'strategic_choices', identifier='back-link', kind=kind)
    strategic['dependency_relation_ids'] = ['back-link']
    assert compose_strategy(client, strategic).status_code == 200
    connect(client, 'strategic_choices', kind=kind)
    connect(client, 'competitive_advantage', 'strategic_choices', identifier='back-link', kind=kind)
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
    bases = {component: get(client, component).get_json()['relations'][0]['current_basis'] for component in ('strategic_choices', 'competitive_advantage')}
    for _ in range(2):
        result = row(client)['dependency_review']['items'][0]
        assert result['status'] == ('current' if kind == 'informed_by' else 'needs_review')
        assert ('dependency_cycle' in result['issues']) is (kind == 'depends_on')
        for component in bases:
            assert get(client, component).get_json()['relations'][0]['current_basis'] == bases[component]
    assert depth[1] == 1
    for record in VentureComponentRecord.query.all():
        assert (record.inputs_json, record.dependencies_json, record.version, record.version_history_json) == before[record.id]


def test_deleted_reference_stays_visible_and_seeds_downstream_attention(client):
    from tests.test_component_relations import get, put
    _, proposed = graph_setup(client)
    connect(client, 'competitive_advantage', 'purpose_mission_vision', identifier='uses-claim')
    assert put(client, [], 'competitive_advantage').status_code == 200
    before = snapshot()
    assert row(client)['dependency_review']['items'][0]['status'] == 'unavailable'
    assert 'target_review_needed' in get(client, 'purpose_mission_vision').get_json()['relations'][0]['issues']
    assert compose(client, proposed).status_code == 400 and snapshot() == before
    proposed['dependency_relation_ids'] = []
    assert compose(client, proposed).status_code == 200


def test_malformed_duplicate_relation_identity_is_not_repaired_or_selected(client):
    _, proposed = graph_setup(client)
    dependencies = saved().get_section('dependencies', [])
    typed = next(value for value in dependencies if isinstance(value, dict) and value.get('kind') == 'component_relation')
    saved().set_section('dependencies', [*dependencies, dict(typed)])
    db.session.commit()
    before = snapshot()
    component = catalogue(client, 'competitive_advantage')
    schema = next(field for field in component['inputs'] if field['key'] == 'advantage_register')
    assert schema['dependency_malformed_count'] >= 2 and schema['dependency_options'] == []
    assert component['last_result']['discovery_review']['items'][0]['dependency_review']['items'][0]['status'] == 'unavailable'
    assert compose(client, proposed).status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_changed_target_is_not_acknowledged_by_saving_advantage(client, operation):
    _, proposed = graph_setup(client)
    before = snapshot()
    assert versioned_put(client, '/api/v1/venture-builder/components/venture_identity', json={'current_state': 'Changed target fact'}).status_code == 200
    assert 'target_changed' in row(client)['dependency_review']['items'][0]['issues']
    assert snapshot() == before
    assert write(client, proposed, operation).status_code == 200
    assert 'target_changed' in row(client)['dependency_review']['items'][0]['issues']
    connect(client)
    review = row(client)['dependency_review']['items'][0]
    assert review['status'] == 'current'


def test_connection_change_fences_old_advantage_draft(client):
    assert compose(client).status_code == 200
    old = saved().version
    connect(client)
    before = snapshot()
    for response in (client.post(PATH + '/compose', json={'base_version': old, 'inputs': {}}),
                     client.put(PATH, json={'base_version': old, 'inputs': {}})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
        assert snapshot() == before


def test_base_only_pass_does_not_build_graph_or_hide_deleted_reference(client, monkeypatch):
    assert compose(client).status_code == 200
    def forbidden(*_args, **_kwargs):
        raise AssertionError('Recursive graph build')
    monkeypatch.setattr(Service, '_relations_graph', forbidden)
    result = Service._discovery_evaluation(91, None, 'competitive_advantage',
        {**COMMON, 'advantage_register': {'items': [item(dependency_relation_ids=['missing'])]}}, include_dependencies=False)
    assert 'dependency_unavailable' in result['discovery_review']['items'][0]['issues']


def market_dependency(client):
    from tests.test_venture_market import chain, compose as compose_market
    problem, customer, market, market_item = chain(client)
    assert compose_market(client, market_item).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='market_demand')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    return (problem, customer, market), proposed


@pytest.mark.parametrize('layer', [0, 1, 2])
@pytest.mark.parametrize('change', ['content', 'expiry'])
def test_deep_independent_market_customer_problem_sources_request_review_without_writes(client, layer, change):
    sources, _ = market_dependency(client)
    before = {record.id: (record.inputs_json, record.version, record.version_history_json) for record in VentureComponentRecord.query.all()}
    if change == 'content':
        sources[layer].description = 'Changed distinct upstream source'
    else:
        sources[layer].stale_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.session.commit()
    result = row(client)
    assert result['evidence_status'] == 'current'
    assert 'target_review_needed' in result['dependency_review']['items'][0]['issues']
    for record in VentureComponentRecord.query.all():
        assert (record.inputs_json, record.version, record.version_history_json) == before[record.id]


@pytest.mark.parametrize('component', ['problem_opportunity', 'customer_system', 'market_demand'])
@pytest.mark.parametrize('field', ['current_state', 'desired_state', 'accountable_owner', 'key_assumption', 'applicability'])
def test_upstream_context_changes_flow_to_advantage_without_rewriting_it(client, component, field):
    market_dependency(client)
    before = snapshot()
    values = catalogue(client, component)['draft_inputs']
    values[field] = 'Changed upstream fact'
    body = {'applicability': 'not_applicable', 'current_state': 'Excluded context'} if field == 'applicability' else {'inputs': values}
    assert versioned_put(client, '/api/v1/venture-builder/components/' + component, json=body).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'needs_review'
    assert row(client)['evidence_status'] == 'current' and snapshot() == before


def test_no_automatic_capabilities_reverse_connection_or_confidence_promotion(client):
    from tests.test_component_relations import get
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    assert get(client, 'competitive_advantage').get_json()['relations'] == []
    capabilities = next(spec[0] for spec in Service.SPECS if spec[0].startswith('capabilit'))
    assert get(client, capabilities).get_json()['relations'] == []
    assert saved().confidence_level == 'low'


@pytest.mark.parametrize('patch,field', [({'observed_on': '2099-01-01'}, 'observed_on'),
    ({'observed_on': '2026-02-01', 'review_on': '2026-01-01'}, 'review_on')])
def test_future_or_reversed_dates_remain_blocked_saved_drafts(client, patch, field):
    assert compose(client, item(**patch)).status_code == 200
    assert field in row(client)['field_errors']


def test_all_success_and_error_responses_remain_private(client, monkeypatch):
    responses = [compose(client), client.get('/api/v1/venture-builder/components'),
        write(client, item(dependency_relation_ids=['unavailable'])), client.put(PATH, json={'base_version': 1, 'inputs': {}})]
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    responses.append(client.get('/api/v1/venture-builder/components'))
    assert [response.status_code for response in responses] == [200, 200, 400, 409, 401]
    for response in responses:
        assert response.headers['Cache-Control'] == 'private, no-store'
        assert response.headers['Referrer-Policy'] == 'no-referrer'


@pytest.mark.parametrize('bad', [None, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(dependency_relation_ids=None)]}])
def test_malformed_saved_register_is_never_replaced_when_omitted(client, bad):
    assert compose(client).status_code == 200
    saved().set_section('inputs', {**COMMON, 'advantage_register': bad})
    db.session.commit()
    before = snapshot()
    assert catalogue(client, 'competitive_advantage')['last_result']['discovery_review']['malformed']
    for response in (versioned_post(client, PATH + '/compose', json={'inputs': {}}),
                     versioned_put(client, PATH, json={'inputs': {}})):
        assert response.status_code == 400 and snapshot() == before


def test_optional_blank_mechanisms_are_not_all_required_and_partial_rows_stay_separate():
    register = validate_register({'items': [{'id': str(i)} for i in range(50)]}, 'advantage')
    assert len(register['items']) == 50
    assert all(row['finding'] == 'unknown' and row['dependency_relation_ids'] == [] for row in register['items'])
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [{'id': str(i)} for i in range(51)]}, 'advantage')
    proposed = item(**{key: '' for key in ORIGINAL})
    result = evaluate(proposed)['discovery_review']['items'][0]
    assert result['field_errors'] == {}


def test_reported_connection_tension_remains_reported_not_inferred_semantic_conflict(client):
    _, proposed = graph_setup(client)
    connect(client, kind='conflicts_with')
    before = snapshot()
    result = row(client)
    assert 'reported_conflict' in result['dependency_review']['items'][0]['issues']
    assert 'contradiction_reported' not in result['issues']
    assert snapshot() == before


def test_claim_source_changes_propagate_to_incoming_connections(client):
    from tests.test_component_relations import get
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, 'competitive_advantage', 'venture_identity')
    before = snapshot()
    evidence.description = 'A newly different claim source'
    db.session.commit()
    assert 'target_review_needed' in get(client, 'venture_identity').get_json()['relations'][0]['issues']
    assert snapshot() == before


def test_compose_cycle_public_projection_reflects_committed_source_facts(client):
    _, proposed = graph_setup(client)
    connect(client, 'competitive_advantage', 'venture_identity', identifier='back')
    connect(client)
    proposed['claimed_benefit'] = 'A changed reported beneficiary benefit'
    response = compose(client, proposed)
    assert response.status_code == 200
    data = response.get_json()
    assert data['discovery_review'] == data['component']['last_result']['discovery_review']
    assert data['discovery_review'] == catalogue(client, 'competitive_advantage')['last_result']['discovery_review']
    assert data['discovery_review']['items'][0]['dependency_review']['items'][0]['status'] == 'needs_review'
