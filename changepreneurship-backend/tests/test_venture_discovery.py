"""Real versioned API tests for discovery drafts, evidence and scoped relations."""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.data.discovery_fields import (PROBLEM_TOPICS, CUSTOMER_TOPICS, TEXT_FIELDS,
                                       SECTIONS, REGISTER_KEYS, COMPONENT_KINDS)
from src.models.assessment import db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.services.foundation_evidence import FoundationEvidence
from src.services.venture_discovery import evaluate_discovery, validate_register
from tests.venture_builder_client import versioned_post, versioned_put

COMMON = {'current_state': 'Exploring repair needs', 'desired_state': 'Accessible repair service',
          'accountable_owner': 'Founder', 'key_assumption': 'The affected people want a different approach'}
PROBLEM = {'id': 'repairs', 'title': 'Unreliable repair access', 'problem_statement': 'Repair delays keep equipment out of use',
           'affected_population': 'Independent workshops', 'problem_owners': 'Workshop owners',
           'current_alternatives': 'Wait or replace equipment'}
CUSTOMER = {'id': 'workshops', 'title': 'Independent workshops', 'customer_segments': 'Local repair workshops',
            'users': 'Technicians', 'decision_makers': 'Owner', 'payers': 'Workshop company',
            'budget_holders': 'Finance lead', 'funding_model': 'commercial', 'funding_logic': 'Maintenance budget',
            'willingness_to_pay': 'Not established; interviews planned', 'ability_to_pay': 'Not established; budget review planned',
            'purchase_process': 'Owner approval', 'decision_criteria': 'Availability and repair quality',
            'jobs_to_be_done': 'Keep customer equipment working', 'accessibility_requirements': 'Ask operators about access needs'}


@pytest.fixture(autouse=True)
def authenticate(monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=91), None, None, 200))


def path(kind):
    component = next(key for key, value in COMPONENT_KINDS.items() if value == kind)
    return '/api/v1/venture-builder/components/' + component


def compose(client, kind='problem', *, item=None, items=None, common=None, venture_id=None):
    item = item if item is not None else deepcopy(PROBLEM if kind == 'problem' else CUSTOMER)
    body = {'inputs': {**(COMMON if common is None else common), REGISTER_KEYS[kind]: {'items': items if items is not None else [item]}}}
    if venture_id is not None:
        body['venture_id'] = venture_id
    return versioned_post(client, path(kind) + '/compose', json=body)


def saved(client, kind='problem', venture_id=None):
    data = client.get('/api/v1/venture-builder/components', query_string={} if venture_id is None else {'venture_id': venture_id}).get_json()
    return next(component for component in data['components'] if COMPONENT_KINDS.get(component['id']) == kind)


def source(client, **changes):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    row = EvidenceLedgerEntry(**{'user_id': 91, 'venture_id': None, 'evidence_type': 'document_upload',
        'strength': 'DIRECT', 'description': 'Synthetic discovery interview', 'collected_at': now.date(),
        'stale_at': now + timedelta(days=30), **changes})
    db.session.add(row)
    db.session.commit()
    return row, [{'id': row.id, 'basis': FoundationEvidence.basis(row)}]


def options(client, venture_id=None):
    return next(field for field in saved(client, 'customer', venture_id)['inputs'] if field['key'] == 'customer_register')['problem_options']


def problem_link(client):
    option = options(client)[0]
    return [{'id': option['id'], 'basis': option['basis']}]


@pytest.mark.parametrize('kind', ['problem', 'customer'])
def test_partial_register_roundtrips_without_promoting_unknown_finding(client, kind):
    response = compose(client, kind, item={'id': 'first', 'title': 'Draft'})
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'needs_input'
    assert data['record']['applicability'] == 'unknown'
    assert data['record']['maturity_level'] == 'unknown'
    assert data['record']['confidence_level'] == 'low'
    assert data['discovery_review']['launch_authorized'] is False
    row = saved(client, kind)['draft_inputs'][REGISTER_KEYS[kind]]['items'][0]
    assert row['finding'] == 'unknown'
    assert row['title'] == 'Draft'
    assert row['evidence_links'] == []


@pytest.mark.parametrize('kind', ['problem', 'customer'])
def test_each_original_subtopic_has_persisted_field_and_public_question(client, kind):
    topics = PROBLEM_TOPICS if kind == 'problem' else CUSTOMER_TOPICS
    assert len(topics) == (21 if kind == 'problem' else 28)
    keys = [key for _, fields in topics for key in fields]
    assert len(keys) == len(set(keys))
    item = {**{key: 'Distinct answer for ' + key for key in keys}, 'id': 'all', 'title': 'Coverage'}
    if kind == 'customer':
        item.update(funding_model='noncommercial', funding_logic='Public funding agency pays')
    response = compose(client, kind, item=item)
    assert response.status_code == 200
    view = saved(client, kind)
    metadata = next(field for field in view['inputs'] if field['key'] == REGISTER_KEYS[kind])
    assert metadata['kind'] == 'discovery_register'
    assert metadata['register_type'] == kind
    assert len(metadata['sections']) == 5
    metadata_keys = {field['key'] for section in metadata['sections'] for field in section['fields']}
    assert metadata_keys == TEXT_FIELDS[kind] - {'id'}
    persisted = view['draft_inputs'][REGISTER_KEYS[kind]]['items'][0]
    assert all(persisted[key] == item[key] for key in keys)


@pytest.mark.parametrize('kind', ['problem', 'customer'])
@pytest.mark.parametrize('register', [None, 'text', {}, {'items': None}, {'items': {}}, {'items': [], 'other': 1},
    {'items': [None]}, {'items': [{'id': True}]}, {'items': [{'id': 'a b'}]}, {'items': [{'id': ' a '}]}, {'items': [{'id': 'a' * 81}]},
    {'items': [{'id': 'a'}, {'id': 'a'}]}, {'items': [{'id': 'a', 'title': 3}]},
    {'items': [{'id': 'a', 'title': 'x' * 2001}]}, {'items': [{'id': 'a', 'unknown': 'value'}]},
    {'items': [{'id': 'a', 'finding': 'validated'}]}, {'items': [{'id': 'a', 'finding': ''}]},
    {'items': [{'id': 'a', 'observed_on': '2026-02-30'}]}, {'items': [{'id': 'a', 'review_on': '1/2/2026'}]},
    {'items': [{'id': 'a', 'evidence_links': [{'id': True, 'basis': 'a' * 64}]}]},
    {'items': [{'id': 'a', 'evidence_links': [{'id': 1, 'basis': 'wrong'}]}]},
    {'items': [{'id': str(i)} for i in range(51)]}])
def test_malformed_submission_atomic_on_compose_and_generic_update(client, kind, register):
    assert compose(client, kind).status_code == 200
    before = saved(client, kind)
    for method, route in ((versioned_post, path(kind) + '/compose'), (versioned_put, path(kind))):
        response = method(client, route, json={'inputs': {**COMMON, REGISTER_KEYS[kind]: register},
                                             'current_state': 'Do not persist rejected changes'})
        assert response.status_code == 400
        assert response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
        assert saved(client, kind) == before


@pytest.mark.parametrize('kind', ['problem', 'customer'])
def test_changed_evidence_conflicts_and_foreign_evidence_rejected_atomically(client, kind):
    row, links = source(client)
    item = {**(PROBLEM if kind == 'problem' else CUSTOMER), 'evidence_links': links}
    assert compose(client, kind, item=item).status_code == 200
    before = saved(client, kind)
    row.description = 'Corrected source'
    db.session.commit()
    for method, route in ((versioned_post, path(kind) + '/compose'), (versioned_put, path(kind))):
        response = method(client, route, json={'inputs': {**COMMON, REGISTER_KEYS[kind]: {'items': [item]}}})
        assert response.status_code == 409
        assert response.get_json()['conflict_kind'] == 'linked_evidence'
    assert saved(client, kind)['state']['version'] == before['state']['version']
    row.user_id = 92
    db.session.commit()
    item['evidence_links'] = [{'id': row.id, 'basis': FoundationEvidence.basis(row)}]
    assert compose(client, kind, item=item).status_code == 400
    view = saved(client, kind)
    review = view['last_result']['discovery_review']['items'][0]
    assert review['evidence_status'] == 'unavailable'
    assert review['linked_evidence'] == []
    assert view['draft_inputs'] == before['draft_inputs']


@pytest.mark.parametrize('changes,status', [({'description': 'Changed'}, 'changed'),
    ({'stale_at': datetime(2020, 1, 1)}, 'stale'), ({'strength': 'BELIEF'}, 'weak'),
    ({'strength': 'DESK_RESEARCH'}, 'changed'), ({'collected_at': None}, 'undated')])
def test_read_time_source_review_preserves_saved_history(client, changes, status):
    row, links = source(client)
    compose(client, item={**PROBLEM, 'evidence_links': links, 'finding': 'supports',
                          'finding_reason': 'Interview reports delays', 'observed_on': '2020-01-01', 'review_on': '2099-01-01'})
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='problem_opportunity').one()
    original = deepcopy(record.to_dict())
    for key, value in changes.items():
        setattr(row, key, value)
    db.session.commit()
    view = saved(client)
    assert view['last_result']['discovery_review']['items'][0]['evidence_status'] == status
    assert 'needs_evidence' in view['last_result']['discovery_review']['items'][0]['issues']
    db.session.refresh(record)
    assert record.to_dict() == original


@pytest.mark.parametrize('finding,issue', [('mixed', 'mixed_findings'), ('contradicts', 'contradiction_reported')])
def test_reported_conflict_prioritized_even_with_incomplete_fields(client, finding, issue):
    response = compose(client, items=[PROBLEM, {'id': 'urgent', 'title': 'Disconfirming observation', 'finding': finding}]).get_json()
    assert response['discovery_review']['next_item_id'] == 'urgent'
    assert issue in response['discovery_review']['items'][1]['issues']
    assert response['status'] == 'needs_input'
    assert response['action_card']['status'] == 'blocked'
    assert response['calculated_metrics'] == {}


def test_customer_funding_roles_and_willingness_are_not_interchangeable(client):
    commercial = compose(client, 'customer', item={**CUSTOMER, 'ability_to_pay': ''}).get_json()
    assert 'ability_to_pay' in commercial['discovery_review']['items'][0]['field_errors']
    nonprofit = compose(client, 'customer', item={**CUSTOMER, 'funding_model': 'noncommercial',
        'payers': 'Local authority', 'budget_holders': 'Grant manager', 'funding_logic': 'Annual public grant',
        'willingness_to_pay': '', 'ability_to_pay': ''}).get_json()
    assert nonprofit['status'] == 'needs_review'
    assert 'funding_route_needs_review' in nonprofit['discovery_review']['items'][0]['issues']
    assert nonprofit['calculated_metrics'] == {}
    assert nonprofit['record']['confidence_level'] == 'low'


def test_customer_links_saved_problem_and_detects_changes_deletion_and_stale_evidence(client):
    row, links = source(client)
    problem = {**PROBLEM, 'finding': 'supports', 'finding_reason': 'Direct observations',
               'observed_on': '2020-01-01', 'review_on': '2099-01-01', 'evidence_links': links}
    compose(client, item=problem)
    assert options(client)[0]['status'] == 'current'
    customer = {**CUSTOMER, 'problem_links': problem_link(client)}
    assert compose(client, 'customer', item=customer).get_json()['discovery_review']['items'][0]['problem_status'] == 'current'
    before = saved(client, 'customer')
    row.stale_at = datetime(2020, 1, 1)
    db.session.commit()
    assert saved(client, 'customer')['last_result']['discovery_review']['items'][0]['problem_status'] == 'needs_review'
    row.stale_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=30)
    db.session.commit()
    problem['evidence_links'] = [{'id': row.id, 'basis': FoundationEvidence.basis(row)}]
    problem['problem_statement'] = 'Updated problem'
    compose(client, item=problem)
    assert saved(client, 'customer')['last_result']['discovery_review']['items'][0]['problem_status'] == 'changed'
    rejected = compose(client, 'customer', item=customer)
    assert rejected.status_code == 409
    assert rejected.get_json()['conflict_kind'] == 'linked_evidence'
    compose(client, items=[])
    assert saved(client, 'customer')['last_result']['discovery_review']['items'][0]['problem_status'] == 'unavailable'
    assert compose(client, 'customer', item=customer).status_code == 400
    assert saved(client, 'customer')['draft_inputs'] == before['draft_inputs']


def test_problem_links_are_scoped_even_when_item_ids_match(client):
    compose(client)
    foreign = problem_link(client)
    venture = Venture(user_id=91, venture_name='Separate venture')
    db.session.add(venture)
    db.session.commit()
    assert options(client, venture.id) == []
    assert compose(client, 'customer', item={**CUSTOMER, 'problem_links': foreign}, venture_id=venture.id).status_code == 400
    compose(client, venture_id=venture.id)
    assert options(client, venture.id)[0]['basis'] != foreign[0]['basis']
    assert compose(client, 'customer', item={**CUSTOMER, 'problem_links': foreign}, venture_id=venture.id).status_code == 409


@pytest.mark.parametrize('register', ['legacy malformed text', {'items': [{'id': 'bad', 'unknown': 'preserve'}]}])
def test_malformed_legacy_register_explicitly_disclosed_without_mutating_or_silent_reset(client, register):
    compose(client)
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='problem_opportunity').one()
    record.set_section('inputs', {**COMMON, 'problem_register': register})
    db.session.commit()
    before = deepcopy(record.to_dict())
    view = saved(client)
    assert view['last_result']['discovery_review']['malformed'] is True
    assert view['draft_inputs']['problem_register'] == register
    assert record.to_dict() == before
    for method, route in ((versioned_post, path('problem') + '/compose'), (versioned_put, path('problem'))):
        assert method(client, route, json={'inputs': COMMON}).status_code == 400
    assert record.to_dict() == before


def test_missing_common_context_keeps_blocked_and_no_private_bindings(client):
    response = compose(client, common={}).get_json()
    assert response['status'] == 'needs_input'
    assert response['component']['last_result']['action_card']['status'] == 'blocked'
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='problem_opportunity').one()
    assert record.get_section('brain_context', {})['applied_concepts'] == []


def test_private_bindings_match_only_actual_evaluator_branches(client):
    response = compose(client).get_json()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='problem_opportunity').one()
    assert record.get_section('brain_context', {})['applied_concepts'] == ['problem_statement']
    compose(client, item={**PROBLEM, 'root_causes': 'Supply shortage'})
    assert set(record.get_section('brain_context', {})['applied_concepts']) == {'problem_statement', 'root_cause_analysis'}
    response = compose(client, 'customer', item={**CUSTOMER, 'pains': 'Delay', 'needs': 'Availability', 'gains': 'Less downtime'}).get_json()
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='customer_system').one()
    assert set(record.get_section('brain_context', {})['applied_concepts']) == {
        'customer_discovery', 'buying_centre', 'jobs_to_be_done', 'customer_pain_point', 'customer_gain'}
    assert all(item['source_references'] for item in record.get_section('brain_context', {})['applied_knowledge'])
    assert 'applied_knowledge' not in str(response)
    assert 'buying_centre' not in str(response)


def test_dates_reassessed_without_claiming_opportunity_is_available(client, monkeypatch):
    problem = {**PROBLEM, 'opportunity_opens_on': '2026-09-01', 'opportunity_closes_on': '2026-09-21'}
    compose(client, item=problem)
    before = saved(client)
    monkeypatch.setattr('src.services.venture_discovery.utc_today', lambda: date(2026, 9, 22))
    after = saved(client)
    assert 'opportunity_window_elapsed' in after['last_result']['discovery_review']['items'][0]['issues']
    assert after['state']['version'] == before['state']['version']


@pytest.mark.parametrize('kind', ['problem', 'customer'])
def test_omitted_register_is_preserved_and_generic_update_recomputes_review(client, kind):
    compose(client, kind)
    before = saved(client, kind)['draft_inputs'][REGISTER_KEYS[kind]]
    response = versioned_put(client, path(kind), json={'inputs': {**COMMON, 'current_state': 'Updated context'}})
    assert response.status_code == 200
    view = response.get_json()['component']
    assert view['draft_inputs'][REGISTER_KEYS[kind]] == before
    assert view['last_result']['discovery_review']['items'][0]['id'] == before['items'][0]['id']
    response = versioned_post(client, path(kind) + '/compose', json={'inputs': {**COMMON, 'desired_state': 'Updated next stage'}})
    assert response.status_code == 200
    assert saved(client, kind)['draft_inputs'][REGISTER_KEYS[kind]] == before


def test_contradiction_becomes_next_focus_without_overriding_applicability(client):
    result = compose(client, item={**PROBLEM, 'finding': 'contradicts', 'finding_reason': 'New observations reject our claim',
                                  'observed_on': '2020-01-01', 'review_on': '2099-01-01'}).get_json()
    assert result['next_focus'] == 'problem_opportunity'
    assert result['record']['applicability'] == 'unknown'


def test_current_desk_source_is_context_not_direct_problem_confirmation(client):
    _, links = source(client, strength='DESK_RESEARCH')
    result = compose(client, item={**PROBLEM, 'evidence_links': links, 'finding': 'supports',
        'finding_reason': 'Background report', 'observed_on': '2020-01-01', 'review_on': '2099-01-01'}).get_json()
    row = result['discovery_review']['items'][0]
    assert row['evidence_status'] == 'weak'
    assert 'needs_evidence' in row['issues']
    assert result['status'] == 'needs_review'


def test_metadata_covers_original_named_topics_not_only_an_arbitrary_field_count():
    # Transcribed from the restored source, sections 8 and 9. This fixture is
    # independent of the production field map so dropping/renaming a topic
    # cannot make coverage appear complete by changing the same source twice.
    expected_problem = {
        'Problem statement', 'Opportunity statement', 'Affected population', 'Problem owners',
        'Root causes', 'Symptoms', 'Problem frequency', 'Problem severity', 'Economic consequences',
        'Social consequences', 'Existing coping mechanisms', 'Current alternatives', 'Unmet needs',
        'Trigger events', 'Urgency', 'Willingness to change', 'Barriers to resolution',
        'Opportunity window', 'Evidence of the problem', 'Problem assumptions', 'Problem-solution fit'}
    expected_customer = {
        'Customer segments', 'Ideal customer profiles', 'Users', 'Buyers', 'Decision-makers',
        'Economic buyers', 'Budget holders', 'Payers', 'Beneficiaries', 'Influencers', 'Gatekeepers',
        'Blockers', 'Referrers', 'Personas', 'Jobs to be done', 'Needs, pains and gains',
        'Behaviour patterns', 'Customer context', 'Decision criteria', 'Purchase process',
        'Willingness and ability to pay', 'Adoption barriers', 'Switching costs', 'Customer journey',
        'Accessibility requirements', 'Customer rights', 'Segment attractiveness', 'Segment priority'}
    assert {title for title, _ in PROBLEM_TOPICS} == expected_problem
    assert {title for title, _ in CUSTOMER_TOPICS} == expected_customer
    assert dict(CUSTOMER_TOPICS)['Needs, pains and gains'] == ('needs', 'pains', 'gains')
    assert dict(CUSTOMER_TOPICS)['Willingness and ability to pay'] == ('willingness_to_pay', 'ability_to_pay')


def test_other_user_cannot_discover_or_link_problem_title(client, monkeypatch):
    compose(client, item={**PROBLEM, 'title': 'Private owner-only title'})
    links = problem_link(client)
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token', lambda: (SimpleNamespace(id=92), None, None, 200))
    assert options(client) == []
    response = compose(client, 'customer', item={**CUSTOMER, 'problem_links': links})
    assert response.status_code == 400
    assert 'Private owner-only title' not in response.get_data(as_text=True)
    assert 'Private owner-only title' not in str(saved(client, 'customer'))


def test_stale_component_version_still_rejected_for_both_register_writes(client):
    compose(client)
    for method, route in ((client.post, path('problem') + '/compose'), (client.put, path('problem'))):
        response = method(route, json={'base_version': 1, 'inputs': {**COMMON, 'problem_register': {'items': [PROBLEM]}}})
        assert response.status_code == 409
        assert response.get_json()['error_code'] == 'VENTURE_COMPONENT_CONFLICT'
        assert response.get_json()['conflict_kind'] == 'component'


def test_current_problem_with_missing_common_context_does_not_clear_customer_review(client):
    _, links = source(client)
    compose(client, common={}, item={**PROBLEM, 'evidence_links': links, 'finding': 'supports',
        'finding_reason': 'Interview observations', 'observed_on': '2020-01-01', 'review_on': '2099-01-01'})
    assert options(client)[0]['status'] == 'needs_review'
    result = compose(client, 'customer', item={**CUSTOMER, 'problem_links': problem_link(client)}).get_json()
    assert result['discovery_review']['items'][0]['problem_status'] == 'needs_review'


@pytest.mark.parametrize('operation', ['compose', 'update'])
def test_reviewed_new_evidence_can_retry_same_record_version_but_never_rebase(client, operation):
    row, links = source(client)
    item = {**PROBLEM, 'evidence_links': links}
    compose(client, item=item)
    version = saved(client)['state']['version']
    row.description = 'Corrected observation requiring explicit review'
    db.session.commit()
    method = client.post if operation == 'compose' else client.put
    route = path('problem') + ('/compose' if operation == 'compose' else '')
    body = {'base_version': version, 'inputs': {**COMMON, 'problem_register': {'items': [item]}}}
    response = method(route, json=body)
    assert response.status_code == 409
    assert response.get_json()['conflict_kind'] == 'linked_evidence'
    assert saved(client)['state']['version'] == version
    item['evidence_links'] = [{'id': row.id, 'basis': FoundationEvidence.basis(row)}]
    response = method(route, json=body)
    assert response.status_code == 200
    assert response.get_json()['component']['state']['version'] == version + 1
    response = method(route, json=body)
    assert response.status_code == 409
    assert response.get_json()['conflict_kind'] == 'component'


@pytest.mark.parametrize('links', [None, ['a'], [{'id': True, 'basis': 'a' * 64}],
    [{'id': 'a', 'basis': 'a' * 64, 'extra': 1}], [{'id': 'a', 'basis': 'x'}],
    [{'id': 'a', 'basis': 'a' * 64}] * 2])
def test_invalid_problem_link_shape_rejected(client, links):
    response = compose(client, 'customer', item={**CUSTOMER, 'problem_links': links})
    assert response.status_code == 400
    assert response.get_json()['error_code'] == 'INVALID_DISCOVERY_REGISTER'
