"""Scoped reputation records are reviewable declarations, never publishing grants."""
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

PATH = '/api/v1/venture-builder/components/brand_narrative'
ORIGINAL = ('brand_identity', 'brand_architecture', 'name_and_visual_identity', 'narrative', 'tone_of_voice', 'reputation',
    'trust_signals', 'credibility', 'thought_leadership', 'social_proof', 'testimonials', 'case_studies', 'brand_assets',
    'brand_guidelines', 'employer_brand', 'crisis_communications', 'brand_risk_monitoring')


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def item(**changes):
    return {**{key: 'Declared ' + key for key in ORIGINAL}, 'id': 'brand-one', 'title': 'One bounded material or claim',
        'record_kind': 'testimonial', 'accountable_party': 'Founder', 'audience_context': 'One reported audience and channel',
        'intended_perception': 'Desired identity', 'public_claim': 'One reported public claim',
        'observed_perception': 'A reported audience observation', 'origin_reference': 'Original source reference',
        'attribution': 'A reported attribution', 'material_connection': 'Reported relationship or explicitly none',
        'permission_status': 'reported_granted', 'permission_scope': 'Reported material, channel, audience and allowed use',
        'permission_until': (datetime.now(timezone.utc) + timedelta(days=45)).date().isoformat(),
        'watch_condition': 'Reported condition to revisit', 'watch_state': 'unknown', 'watch_observed_on': '',
        'response_plan': 'Human review before any response', 'response_owner': 'Founder',
        'observation_method': 'Record dated audience observations', 'observation_limits': 'Synthetic and bounded context',
        'finding': 'supports', 'finding_reason': 'Founder-reported interpretation', 'observed_on': '2026-01-01',
        'review_on': (datetime.now(timezone.utc) + timedelta(days=30)).date().isoformat(),
        'evidence_links': [], 'dependency_relation_ids': [], **changes}


def compose(client, proposed=None):
    return versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON,
        'brand_register': {'items': [item() if proposed is None else proposed]}}})


def saved():
    return VentureComponentRecord.query.filter_by(user_id=91, venture_id=None, component_id='brand_narrative').one()


def test_all_original_topics_are_individually_available_and_persisted(client):
    assert len(ORIGINAL) == 17 and set(ORIGINAL) <= TEXT_FIELDS.get('brand', set())
    assert compose(client).status_code == 200
    record = saved().get_section('inputs', {})['brand_register']['items'][0]
    assert all(record[key] == item()[key] for key in ORIGINAL)


def test_permission_never_becomes_publication_approval(client):
    response = compose(client)
    assert response.status_code == 200
    result = response.get_json()
    assert result['discovery_review']['kind'] == 'brand'
    assert result['discovery_review']['launch_authorized'] is False
    assert result['calculated_metrics'] == {} and result['record']['confidence_level'] == 'low'


def test_partial_brand_draft_remains_saveable_without_inferred_observation(client):
    response = compose(client, {'id': 'draft'})
    assert response.status_code == 200
    result = response.get_json()
    assert result['discovery_review']['items'][0]['status'] == 'needs_input'
    assert saved().get_section('inputs', {})['brand_register']['items'][0]['watch_state'] == 'unknown'


def evaluate(proposed, **kwargs):
    return evaluate_discovery({**COMMON, 'brand_register': {'items': [proposed]}}, 'brand', **kwargs)


def row(client):
    return catalogue(client, 'brand_narrative')['last_result']['discovery_review']['items'][0]


def snapshot():
    record = saved()
    return record.inputs_json, record.dependencies_json, record.outputs_json, record.version, record.version_history_json


def write(client, proposed, operation):
    values = {**COMMON, 'brand_register': {'items': [proposed]}}
    return versioned_post(client, PATH + '/compose', json={'inputs': values}) if operation == 'compose' else versioned_put(client, PATH, json={'inputs': values})


def current_item(client, **changes):
    evidence, links = source(client)
    return evidence, item(evidence_links=links, **changes)


@pytest.mark.parametrize('kind', ['identity', 'public_claim', 'testimonial', 'case_study', 'asset', 'crisis_plan', 'watch_report', 'employer_brand'])
def test_each_record_kind_roundtrips_without_authorization_or_automatic_activity(client, kind):
    assert compose(client, item(record_kind=kind)).status_code == 200
    review = row(client)['brand_review']
    assert review['record_kind'] == kind and review['publication_authorized'] is False and review['monitoring_active'] is False
    assert saved().get_section('inputs', {})['brand_register']['items'][0]['record_kind'] == kind
    assert saved().confidence_level == 'low'


@pytest.mark.parametrize('status', ['unknown', 'requested', 'reported_granted', 'restricted', 'withdrawn'])
def test_every_reported_permission_state_is_preserved_never_converted_to_approval(client, status):
    assert compose(client, item(permission_status=status)).status_code == 200
    result = row(client)
    assert result['brand_review']['permission_status'] == status and result['brand_review']['publication_authorized'] is False
    if status in {'unknown', 'requested'}:
        assert 'brand_permission_unconfirmed' in result['issues']
    elif status in {'restricted', 'withdrawn'}:
        assert 'brand_permission_' + status in result['issues']
        assert 'publication' in result['next_action']


@pytest.mark.parametrize('field,issue', [
    ('intended_perception', 'brand_intended_perception_missing'), ('public_claim', 'brand_claim_missing'),
    ('attribution', 'brand_attribution_missing'), ('material_connection', 'brand_material_connection_missing'),
    ('origin_reference', 'brand_origin_missing'), ('permission_scope', 'brand_permission_scope_missing'),
    ('observation_method', 'brand_observation_context_missing'), ('observation_limits', 'brand_observation_context_missing'),
    ('observed_perception', 'brand_observed_perception_missing'), ('response_plan', 'brand_response_context_missing'),
    ('response_owner', 'brand_response_context_missing')])
def test_conditional_checks_detect_missing_context_without_inventing_truth(field, issue):
    result = evaluate(item(**{field: ''}))
    assert issue in result['discovery_review']['items'][0]['issues']
    assert result['calculated_metrics'] == {} and not result['discovery_review']['launch_authorized']


def test_identity_intent_and_observed_image_bindings_are_distinct_and_conditional():
    identity = {'id': 'identity', 'title': 'Identity', 'accountable_party': 'Founder', 'audience_context': 'Audience',
                'intended_perception': 'A desired experience'}
    assert evaluate(identity)['applied_concepts'] == ['brand_identity']
    image = {**identity, 'record_kind': 'asset', 'intended_perception': '', 'observed_perception': 'Reported perception'}
    assert evaluate(image)['applied_concepts'] == ['brand_image']
    unrelated = {**image, 'observed_perception': ''}
    assert evaluate(unrelated)['applied_concepts'] == []


def test_complete_sources_and_permissions_remain_unverified_and_private(client):
    _, proposed = current_item(client)
    result = compose(client, proposed).get_json()
    current = row(client)
    assert current['issues'] == [] and current['status'] == 'needs_review'
    assert set(saved().get_section('brain_context', {})['applied_concepts']) == {'brand_identity', 'brand_image'}
    assert not any(key in str(result) for key in ('applied_concepts', 'applied_knowledge', 'source_references', 'sagepub.com'))
    assert current['brand_review']['publication_authorized'] is False
    assert any('every assertion' in note for note in result['analysis_notes'])


@pytest.mark.parametrize('offset,expired', [(-1, True), (0, True), (1, False)])
def test_permission_expiry_has_an_inclusive_calendar_boundary(offset, expired):
    today = datetime(2026, 9, 20).date()
    result = evaluate(item(permission_until=(today + timedelta(days=offset)).isoformat()), today=today)
    current = result['discovery_review']['items'][0]
    assert current['brand_review']['permission_expired'] is expired
    assert ('brand_permission_expired' in current['issues']) is expired
    assert current['brand_review']['permission_status'] == 'reported_granted'


def test_missing_expiry_is_not_invented_or_treated_as_approval():
    current = evaluate(item(permission_until=''))['discovery_review']['items'][0]
    assert current['brand_review']['permission_expired'] is False
    assert current['brand_review']['permission_until'] == '' and current['brand_review']['publication_authorized'] is False


@pytest.mark.parametrize('state', ['unknown', 'not_observed', 'observed', 'mixed'])
def test_watch_dates_never_change_reported_state_or_execute_a_response(state):
    today = datetime(2026, 9, 20).date()
    proposed = item(record_kind='watch_report', watch_state=state, watch_observed_on='2026-09-19', review_on='2026-09-20')
    current = evaluate(proposed, today=today)['discovery_review']['items'][0]
    assert current['brand_review']['watch_state'] == state and current['brand_review']['watch_review_due'] is True
    assert 'brand_watch_review_due' in current['issues'] and current['brand_review']['monitoring_active'] is False
    assert ('brand_watch_observed_reported' in current['issues']) is (state == 'observed')
    assert ('brand_watch_mixed_reported' in current['issues']) is (state == 'mixed')


@pytest.mark.parametrize('state', ['not_observed', 'observed', 'mixed'])
def test_known_watch_state_requires_its_own_dated_observation_and_source(state):
    proposed = item(record_kind='watch_report', watch_state=state, watch_observed_on='', observed_perception='', origin_reference='')
    current = evaluate(proposed)['discovery_review']['items'][0]
    assert {'brand_watch_observation_missing', 'brand_watch_needs_evidence'} <= set(current['issues'])


def test_unknown_watch_plan_can_remain_without_fabricated_observations():
    proposed = {'id': 'watch', 'record_kind': 'watch_report', 'title': 'Manual watch plan', 'accountable_party': 'Founder',
        'audience_context': 'One group', 'watch_condition': 'A stated condition', 'response_plan': 'Review before responding',
        'response_owner': 'Founder', 'review_on': '2027-01-01', 'observation_limits': 'A planned manual check'}
    current = evaluate(proposed)['discovery_review']['items'][0]
    assert not {'brand_watch_observation_missing', 'brand_watch_observed_reported', 'brand_watch_needs_evidence'} & set(current['issues'])
    assert current['brand_review']['watch_state'] == 'unknown' and current['field_errors'] == {}


@pytest.mark.parametrize('patch,field,issue', [
    ({'watch_observed_on': '2099-01-01'}, 'watch_observed_on', 'brand_watch_observation_future'),
    ({'watch_observed_on': '2026-02-01', 'review_on': '2026-01-01'}, 'review_on', 'brand_watch_review_before_observation')])
def test_future_or_reversed_watch_dates_are_saved_blocked_drafts(client, patch, field, issue):
    assert compose(client, item(**patch)).status_code == 200
    current = row(client)
    assert field in current['field_errors'] and issue in current['issues'] and current['status'] == 'needs_input'


def test_standalone_future_watch_date_cannot_bypass_validation():
    proposed = {'id': 'identity', 'title': 'Identity', 'accountable_party': 'Founder', 'audience_context': 'Audience',
                'watch_observed_on': '2099-01-01'}
    current = evaluate(proposed)['discovery_review']['items'][0]
    assert 'brand_watch_observation_future' in current['issues'] and 'watch_observed_on' in current['field_errors']


def test_withdrawn_permission_prioritizes_review_over_an_unrelated_partial_draft():
    values = {**COMMON, 'brand_register': {'items': [{'id': 'a-first'}, item(id='z-withdrawn', title='', permission_status='withdrawn')]}}
    result = evaluate_discovery(values, 'brand')
    assert result['discovery_review']['next_item_id'] == 'z-withdrawn'
    assert 'withdrawal' in result['decision'] and result['action_card']['status'] == 'blocked'


def test_evidence_and_permission_never_inherit_from_another_record(client):
    _, linked = current_item(client)
    unlinked = item(id='separate', permission_status='unknown', permission_scope='', evidence_links=[])
    response = versioned_post(client, PATH + '/compose', json={'inputs': {**COMMON, 'brand_register': {'items': [linked, unlinked]}}})
    assert response.status_code == 200
    first, second = response.get_json()['discovery_review']['items']
    assert first['evidence_status'] == 'current' and first['issues'] == []
    assert second['evidence_status'] != 'current'
    assert {'brand_permission_unconfirmed', 'brand_permission_scope_missing', 'brand_claim_needs_evidence'} <= set(second['issues'])


@pytest.mark.parametrize('strength,status', [('DIRECT', 'current'), ('BEHAVIORAL', 'current'), ('DESK_RESEARCH', 'weak'),
    ('AI_RESEARCH', 'weak'), ('INDIRECT', 'weak')])
def test_brand_does_not_inherit_environment_desk_evidence_policy(client, strength, status):
    _, links = source(client, strength=strength)
    assert compose(client, item(evidence_links=links)).status_code == 200
    assert row(client)['evidence_status'] == status
    assert ('brand_claim_needs_evidence' in row(client)['issues']) is (status != 'current')


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_changed_source_409_preserves_all_previous_data_and_requires_explicit_refresh(client, operation):
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    before = snapshot()
    evidence.description = 'Updated permission or observation source'
    db.session.commit()
    response = write(client, proposed, operation)
    assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'linked_evidence'
    assert snapshot() == before and row(client)['evidence_status'] == 'changed'
    proposed['evidence_links'][0]['basis'] = FoundationEvidence.basis(evidence)
    assert write(client, proposed, operation).status_code == 200


@pytest.mark.parametrize('operation', ['compose', 'record'])
def test_foreign_owner_venture_and_missing_sources_are_unavailable(client, operation):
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
    {'finding': ''}, {'finding': 'verified'}, {'observed_on': '20260201'}, {'permission_until': '2026-W01-1'},
    {'permission_until': '2026-02-30'}, {'watch_observed_on': '0000-01-01'}, {'evidence_links': None},
    {'evidence_links': [{'id': True, 'basis': '0' * 64}]}, {'evidence_links': [{'id': 2147483648, 'basis': '0' * 64}]},
    {'dependency_relation_ids': None}, {'dependency_relation_ids': [True]}, {'dependency_relation_ids': ['a', 'a']},
    {'dependency_relation_ids': ['a b']}, {'dependency_relation_ids': [str(i) for i in range(51)]},
    {'record_kind': ''}, {'record_kind': 'unknown'}, {'record_kind': None}, {'permission_status': 'approved'},
    {'permission_status': ''}, {'permission_status': True}, {'watch_state': 'detected'}, {'watch_state': ''}])
def test_strict_schema_rejects_unknown_states_and_malformed_data(patch):
    with pytest.raises(DiscoveryRegisterError):
        validate_register({'items': [item(**patch)]}, 'brand')


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('raw', ['invalid JSON', 'null', '[]', '"legacy"'])
def test_corrupted_outer_inputs_fail_closed_without_mutation(client, operation, raw):
    assert compose(client).status_code == 200
    saved().inputs_json = raw
    db.session.commit()
    before = snapshot()
    assert catalogue(client, 'brand_narrative')['last_result']['discovery_review']['malformed']
    assert write(client, item(), operation).status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('bad', [None, {'items': [{'id': 'same'}, {'id': 'same'}]}, {'items': [item(permission_status='approved')]}])
def test_omitted_malformed_saved_register_is_not_repaired(client, operation, bad):
    assert compose(client).status_code == 200
    saved().set_section('inputs', {**COMMON, 'brand_register': bad})
    db.session.commit()
    before = snapshot()
    response = versioned_post(client, PATH + '/compose', json={'inputs': COMMON}) if operation == 'compose' else versioned_put(client, PATH, json={'inputs': COMMON})
    assert response.status_code == 400 and snapshot() == before


@pytest.mark.parametrize('operation', ['compose', 'record'])
@pytest.mark.parametrize('mode', ['omitted', 'echo', 'replacement'])
def test_raw_legacy_extras_survive_omission_and_complete_ui_echo(client, monkeypatch, operation, mode):
    assert compose(client).status_code == 200
    extras = {'legacy_object': {'a': [False, None, 0]}, 'legacy_list': [], 'legacy_null': None, 'legacy_false': False, 'legacy_zero': 0}
    saved().set_section('inputs', {**saved().get_section('inputs', {}), **extras})
    db.session.commit()
    prior_register = saved().get_section('inputs', {})['brand_register']
    values = dict(catalogue(client, 'brand_narrative')['draft_inputs']) if mode != 'omitted' else dict(COMMON)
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
    assert current['brand_register'] == prior_register
    for key, value in extras.items():
        assert current[key] == value and type(current[key]) is type(value)
    assert all(not set(extras) & set(inputs) for inputs in captured)


def test_submitted_record_replacement_allows_explicit_permission_clearing_but_not_cross_record_reuse(client):
    assert compose(client).status_code == 200
    assert compose(client, item(permission_scope='', permission_status='withdrawn')).status_code == 200
    current = saved().get_section('inputs', {})['brand_register']['items'][0]
    assert current['permission_scope'] == '' and current['permission_status'] == 'withdrawn'
    assert row(client)['brand_review']['publication_authorized'] is False


@pytest.mark.parametrize('kind', ['identity', 'asset', 'employer_brand'])
@pytest.mark.parametrize('field', ['testimonials', 'case_studies'])
def test_original_testimonial_and_case_fields_cannot_bypass_scoped_claim_checks(kind, field):
    proposed = {'id': 'specific', 'title': 'Material', 'record_kind': kind, 'accountable_party': 'Founder',
        'audience_context': 'One audience', field: 'A specific reported account'}
    current = evaluate(proposed)['discovery_review']['items'][0]
    assert {'brand_claim_missing', 'brand_attribution_missing', 'brand_material_connection_missing',
            'brand_origin_missing', 'brand_permission_scope_missing', 'brand_permission_unconfirmed',
            'brand_claim_needs_evidence'} <= set(current['issues'])


def connect(client, target='venture_identity', source_id='brand_narrative', identifier='context-one', kind='informed_by', venture_id=None):
    from tests.test_component_relations import relation, put
    proposed = relation(client, target=target, source=source_id, identifier=identifier, kind=kind, venture_id=venture_id)
    response = put(client, [proposed], source_id, venture_id=venture_id)
    assert response.status_code == 200, response.get_json()
    return proposed


@pytest.mark.parametrize('kind', ['informed_by', 'depends_on'])
def test_brand_strategy_cycles_terminate_and_acknowledgments_do_not_pingpong(client, monkeypatch, kind):
    from tests.test_venture_strategy import current_item as strategy_item, compose as strategy_compose
    from tests.test_component_relations import get
    _, strategic = strategy_item(client)
    _, proposed = current_item(client)
    assert strategy_compose(client, strategic).status_code == compose(client, proposed).status_code == 200
    connect(client, 'strategic_choices', kind=kind)
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    connect(client, 'brand_narrative', 'strategic_choices', identifier='back-link', kind=kind)
    strategic['dependency_relation_ids'] = ['back-link']
    assert strategy_compose(client, strategic).status_code == 200
    connect(client, 'strategic_choices', kind=kind)
    connect(client, 'brand_narrative', 'strategic_choices', identifier='back-link', kind=kind)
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
    bases = {key: get(client, key).get_json()['relations'][0]['current_basis'] for key in ('strategic_choices', 'brand_narrative')}
    for _ in range(2):
        current = row(client)['dependency_review']['items'][0]
        assert current['status'] == ('current' if kind == 'informed_by' else 'needs_review')
        assert ('dependency_cycle' in current['issues']) is (kind == 'depends_on')
        for key, value in bases.items():
            assert get(client, key).get_json()['relations'][0]['current_basis'] == value
    assert depth[1] == 1
    assert {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


def test_canonical_reference_ids_do_not_resolve_on_other_components(client):
    assert compose(client).status_code == 200
    connect(client, source_id='economic_model', identifier='same')
    proposed = item(dependency_relation_ids=['same'])
    assert compose(client, proposed).status_code == 400
    connect(client, target='purpose_mission_vision', identifier='same')
    assert compose(client, proposed).status_code == 200
    brand = Service._component_dependency_snapshot(91, None, 'brand_narrative')['dependency_options'][0]
    economic = Service._component_dependency_snapshot(91, None, 'economic_model')['dependency_options'][0]
    assert brand['target_component_id'] == 'purpose_mission_vision' and economic['target_component_id'] == 'venture_identity'


def test_dependency_scopes_enforce_owner_and_venture_without_metadata_leaks(client, monkeypatch):
    from src.models.venture import Venture
    assert compose(client).status_code == 200
    other = Venture(user_id=91, venture_name='Another owned venture')
    foreign = Venture(user_id=92, venture_name='Private other owner')
    db.session.add_all([other, foreign])
    db.session.commit()
    Service.catalogue(91, other.id)
    connect(client, venture_id=other.id, identifier='other-scope')
    before = snapshot()
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400 and snapshot() == before
    assert client.get(PATH + '/connections', query_string={'venture_id': foreign.id}).status_code == 404
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    schema = next(field for field in catalogue(client, 'brand_narrative')['inputs'] if field['key'] == 'brand_register')
    assert schema['dependency_options'] == []
    assert compose(client, item(dependency_relation_ids=['other-scope'])).status_code == 400


def test_deleted_canonical_reference_is_visible_until_explicitly_cleared(client):
    from tests.test_component_relations import put
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client)
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert put(client, [], 'brand_narrative').status_code == 200
    before = snapshot()
    assert row(client)['dependency_review']['items'][0]['status'] == 'unavailable'
    for operation in ('compose', 'record'):
        assert write(client, proposed, operation).status_code == 400 and snapshot() == before
    proposed['dependency_relation_ids'] = []
    assert compose(client, proposed).status_code == 200


def test_base_only_brand_evaluation_never_recurses_into_graph(client, monkeypatch):
    assert compose(client).status_code == 200
    def forbidden(*_args, **_kwargs):
        raise AssertionError('Recursive graph construction')
    monkeypatch.setattr(Service, '_relations_graph', forbidden)
    result = Service._discovery_evaluation(91, None, 'brand_narrative', {**COMMON,
        'brand_register': {'items': [item(dependency_relation_ids=['missing'])]}}, include_dependencies=False)
    assert 'dependency_unavailable' in result['discovery_review']['items'][0]['issues']


@pytest.mark.parametrize('change', ['permission_clock', 'source_clock'])
def test_clock_review_propagates_to_acknowledged_dependent_without_rewriting_any_record(client, monkeypatch, change):
    from tests.test_component_relations import get
    evidence, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    assert versioned_post(client, '/api/v1/venture-builder/components/venture_identity/compose', json={'inputs': COMMON}).status_code == 200
    connect(client, target='brand_narrative', source_id='venture_identity')
    assert get(client, 'venture_identity').get_json()['relations'][0]['status'] == 'current'
    before = {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    basis = get(client, 'venture_identity').get_json()['relations'][0]['current_basis']
    if change == 'permission_clock':
        future_date = datetime.now(timezone.utc).date() + timedelta(days=46)
        monkeypatch.setattr('src.services.venture_discovery.utc_today', lambda: future_date)
    else:
        future = datetime.now(timezone.utc) + timedelta(days=31)
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return future.astimezone(tz) if tz else future.replace(tzinfo=None)
        monkeypatch.setattr('src.services.foundation_evidence.datetime', Clock)
    current = row(client)
    assert current['brand_review']['permission_status'] == 'reported_granted'
    assert ('brand_permission_expired' in current['issues']) if change == 'permission_clock' else current['evidence_status'] == 'stale'
    connection = get(client, 'venture_identity').get_json()['relations'][0]
    assert connection['current_basis'] == basis and 'target_review_needed' in connection['issues']
    assert {record.id: (record.inputs_json, record.dependencies_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


@pytest.mark.parametrize('layer', [0, 1, 2])
def test_deep_market_customer_problem_sources_request_brand_review_without_downstream_writes(client, layer):
    from tests.test_venture_market import chain, compose as compose_market
    problem, customer, market, proposed_market = chain(client)
    assert compose_market(client, proposed_market).status_code == 200
    _, proposed = current_item(client)
    assert compose(client, proposed).status_code == 200
    connect(client, target='market_demand')
    proposed['dependency_relation_ids'] = ['context-one']
    assert compose(client, proposed).status_code == 200
    assert row(client)['dependency_review']['items'][0]['status'] == 'current'
    before = {record.id: (record.inputs_json, record.version, record.version_history_json)
              for record in VentureComponentRecord.query.all()}
    (problem, customer, market)[layer].description = 'Changed independent upstream source'
    db.session.commit()
    current = row(client)
    assert current['evidence_status'] == 'current'
    assert 'target_review_needed' in current['dependency_review']['items'][0]['issues']
    assert {record.id: (record.inputs_json, record.version, record.version_history_json)
            for record in VentureComponentRecord.query.all()} == before


def test_connection_update_fences_old_brand_draft(client):
    assert compose(client).status_code == 200
    old = saved().version
    connect(client)
    before = snapshot()
    for response in (client.post(PATH + '/compose', json={'base_version': old, 'inputs': COMMON}),
                     client.put(PATH, json={'base_version': old, 'inputs': COMMON})):
        assert response.status_code == 409 and response.get_json()['conflict_kind'] == 'component'
        assert snapshot() == before


def test_no_network_messages_payments_or_provider_activity_from_reported_permission(client, monkeypatch):
    from sqlalchemy import text
    from src.models.credits import CreditAccount, CreditLedgerEntry
    account = CreditAccount(user_id=91, balance=37, monthly_cap=90, monthly_spend=13)
    db.session.add(account)
    db.session.flush()
    db.session.add(CreditLedgerEntry(user_id=91, account_id=account.id, action_type='synthetic_prior_action',
        category='RESEARCH', billed_credits=13, balance_after=37, actual_cost_eur=0.52, status='CHARGED'))
    db.session.commit()
    tables = [table for table in db.metadata.sorted_tables if any(term in table.name for term in ('credit', 'payment', 'billing', 'message', 'outreach'))]
    before = {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables}
    import requests
    def forbidden(*_args, **_kwargs):
        raise AssertionError('Brand review must not contact an external provider')
    monkeypatch.setattr(requests.sessions.Session, 'request', forbidden)
    assert compose(client, item(watch_state='observed', watch_observed_on='2026-01-01')).status_code == 200
    assert {table.name: list(db.session.execute(text('SELECT * FROM "' + table.name + '"'))) for table in tables} == before
    assert row(client)['brand_review']['publication_authorized'] is False and row(client)['brand_review']['monitoring_active'] is False


def test_bounded_schema_has_five_groups_and_exact_seventeen_original_fields(client):
    schema = next(field for field in catalogue(client, 'brand_narrative')['inputs'] if field['key'] == 'brand_register')
    assert schema['register_type'] == 'brand' and len(schema['sections']) == 5
    keys = [field['key'] for section in schema['sections'] for field in section['fields']]
    assert len(keys) == len(set(keys)) and set(ORIGINAL) <= set(keys)
    assert schema['dependency_options'] == [] and schema['dependency_connections_writable'] is True


def test_private_http_headers_apply_to_success_auth_validation_and_conflict(client, monkeypatch):
    responses = [compose(client), client.get('/api/v1/venture-builder/components'),
        compose(client, item(permission_status='approved')), client.put(PATH, json={'base_version': 1, 'inputs': {}})]
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (None, None, {'error': 'Unauthorized'}, 401))
    responses.append(client.get('/api/v1/venture-builder/components'))
    assert [response.status_code for response in responses] == [200, 200, 400, 409, 401]
    for response in responses:
        assert response.headers['Cache-Control'] == 'private, no-store' and response.headers['Referrer-Policy'] == 'no-referrer'
