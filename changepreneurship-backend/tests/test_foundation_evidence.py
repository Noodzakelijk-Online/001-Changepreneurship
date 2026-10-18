"""Exercise actual persistence and read-time source checks through founder routes."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.models.assessment import db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture import Venture
from src.models.venture_record import VentureRecord

API = '/api/v1/venture-builder/foundations'


@pytest.fixture
def owner(client, monkeypatch):
    monkeypatch.setattr('src.routes.venture_builder.verify_session_token',
                        lambda: (SimpleNamespace(id=91), None, None, 200))
    return client


def entry(**changes):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    values = dict(user_id=91, venture_id=None, evidence_type='document_upload',
                  strength='DIRECT', description='Written boundary: exclude gas appliance repairs.',
                  collected_at=now.date(), stale_at=now + timedelta(days=30))
    values.update(changes)
    row = EvidenceLedgerEntry(**values)
    db.session.add(row)
    db.session.commit()
    return row


def get(owner, query=''):
    response = owner.get(API + query)
    assert response.status_code == 200
    return response.get_json()


def item(result, criterion='boundary'):
    return next(row for row in result['criteria'] if row['id'] == criterion)


def payload(result, links=None, criterion='boundary'):
    current = item(result, criterion)
    today = datetime.now(timezone.utc).date()
    return dict(base_version=current['base_version'], basis=current['basis'], claim=dict(
        statement='We repair domestic appliances, excluding gas appliances.',
        evidence_summary='The written scope records this exclusion.',
        source_reference='Scope decision', observed_on=today.isoformat(),
        review_on=(today + timedelta(days=20)).isoformat(), assessment='supporting',
        evidence_links=links if links is not None else [
            {'id': option['id'], 'basis': option['basis']} for option in result['evidence_options']
        ],
    ))


def save(owner, result=None, **kwargs):
    return owner.put(API + '/boundary', json=payload(result or get(owner), **kwargs))


def test_current_ledger_reference_persists_without_self_certification(owner):
    evidence_id = entry().id
    response = save(owner)
    assert response.status_code == 200
    db.session.remove()
    result = get(owner)
    report = item(result)
    assert report['evidence_status'] == 'current'
    assert report['linked_evidence'][0]['id'] == evidence_id
    assert result['evidence_linked_count'] == 1
    assert result['launch_authorized'] is False
    record = VentureComponentRecord.query.filter_by(user_id=91, component_id='venture_identity').one()
    history = record.get_section('version_history', [])
    assert history[-1]['snapshot']['outputs']['kernel_claims']['boundary']['evidence_links'][0]['id'] == evidence_id


def test_text_only_reports_are_preserved_but_do_not_complete_evidence_review(owner):
    response = save(owner, links=[])
    assert response.status_code == 200
    report = item(get(owner))
    assert report['status'] == 'documented'
    assert report['evidence_status'] == 'unlinked'
    assert get(owner)['evidence_linked_count'] == 0


@pytest.mark.parametrize('changes, expected', [
    ({'description': 'Changed exclusion'}, 'changed'),
    ({'source_url': 'https://example.test/revised'}, 'changed'),
    ({'strength': 'BELIEF'}, 'weak'),
    ({'collected_at': None}, 'undated'),
    ({'collected_at': datetime.now(timezone.utc).date() + timedelta(days=1)}, 'undated'),
    ({'stale_at': datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)}, 'stale'),
    ({'stale_at': None}, 'undated'),
    ({'user_id': 92}, 'unavailable'),
])
def test_source_changes_recompute_the_next_action_without_changing_saved_report(owner, changes, expected):
    row = entry()
    assert save(owner).status_code == 200
    before = item(get(owner))['claim']
    for key, value in changes.items():
        setattr(row, key, value)
    db.session.commit()
    result = get(owner)
    assert item(result)['evidence_status'] == expected
    assert item(result)['status'] == 'needs_review'
    assert 'evidence_' + expected in item(result)['reasons']
    assert item(result)['claim'] == before
    assert result['evidence_linked_count'] == 0
    assert result['next_action']['criterion_id'] == 'boundary'
    if expected == 'unavailable':
        assert item(result)['linked_evidence'] == []


def test_missing_source_is_not_retained_as_a_current_snapshot(owner):
    row = entry(description='Owner-only source text')
    assert save(owner).status_code == 200
    db.session.delete(row)
    db.session.commit()
    result = get(owner)
    assert item(result)['evidence_status'] == 'unavailable'
    assert 'Owner-only source text' not in str(result)


def test_source_changed_while_editor_was_open_rejects_save_without_partial_write(owner):
    row = entry()
    editor = get(owner)
    row.description = 'The source now includes gas appliance work.'
    db.session.commit()
    response = save(owner, editor)
    assert response.status_code == 409
    assert item(get(owner))['claim'] is None
    assert save(owner).status_code == 200
    assert item(get(owner))['evidence_status'] == 'current'


def test_foreign_and_absent_evidence_links_are_equally_opaque(owner):
    foreign = entry(user_id=92, description='Private founder text')
    editor = get(owner)
    assert editor['evidence_options'] == []
    responses = [save(owner, editor, links=[{'id': value, 'basis': 'a' * 64}])
                 for value in [foreign.id, foreign.id + 1000]]
    assert [response.status_code for response in responses] == [400, 400]
    assert responses[0].get_json() == responses[1].get_json()
    assert 'Private founder text' not in responses[0].get_data(as_text=True)
    assert item(get(owner))['claim'] is None


@pytest.mark.parametrize('links', [None, {}, [True], [{'id': True, 'basis': 'a' * 64}],
    [{'id': 1, 'basis': 'not-a-hash'}], [{'id': 1, 'basis': 'a' * 64, 'verified': True}],
    [{'id': 1, 'basis': 'a' * 64}] * 21,
    [{'id': 1, 'basis': 'a' * 64}] * 2])
def test_malformed_links_fail_without_saving(owner, links):
    body = payload(get(owner), links=[])
    body['claim']['evidence_links'] = links
    assert owner.put(API + '/boundary', json=body).status_code == 400
    assert item(get(owner))['claim'] is None


def test_venture_scope_uses_explicit_record_relationship_not_coincidental_ids(owner):
    db.session.add_all([VentureRecord(id=301, user_id=91), VentureRecord(id=302, user_id=91, is_active=False),
                        Venture(id=302, user_id=91, venture_record_id=301)])
    db.session.commit()
    right = entry(venture_id=301)
    entry(venture_id=302, description='Unrelated idea with a colliding identifier')
    result = get(owner, '?venture_id=302')
    assert [option['id'] for option in result['evidence_options']] == [right.id]
    body = payload(result)
    body['venture_id'] = 302
    assert owner.put(API + '/boundary', json=body).status_code == 200
    assert item(get(owner, '?venture_id=302'))['evidence_status'] == 'current'


def test_default_scope_follows_active_record_and_switch_invalidates_old_link(owner):
    first = VentureRecord(id=301, user_id=91)
    db.session.add_all([first, VentureRecord(id=302, user_id=91, is_active=False)])
    db.session.commit()
    entry(venture_id=301)
    assert save(owner).status_code == 200
    first.is_active = False
    db.session.flush()
    db.session.get(VentureRecord, 302).is_active = True
    db.session.commit()
    assert item(get(owner))['evidence_status'] == 'unavailable'


def test_paginated_choices_are_complete_and_stable_when_new_evidence_arrives(owner):
    for number in range(53):
        entry(description=f'Scope record {number}')
    first = get(owner)
    assert len(first['evidence_options']) == 50
    entry(description='Arrived between page reads')
    second = get(owner, f"?evidence_after={first['next_evidence_cursor']}")
    ids = [row['id'] for row in first['evidence_options'] + second['evidence_options']]
    assert len(ids) == len(set(ids)) == 53
    assert second['next_evidence_cursor'] is None


@pytest.mark.parametrize('cursor', ['-1', '0', 'true', '1.5', '01', '999999999999999'])
def test_invalid_evidence_cursor_is_rejected(owner, cursor):
    assert owner.get(API + '?evidence_after=' + cursor).status_code == 400


def test_all_current_sources_allow_human_review_but_expiry_removes_that_state(owner):
    row = entry()
    initial = get(owner)
    assert len(initial['criteria']) == 13
    for criterion in [record['id'] for record in initial['criteria']]:
        response = owner.put(API + '/' + criterion, json=payload(get(owner), criterion=criterion))
        assert response.status_code == 200
    current = get(owner)
    assert current['status'] == 'ready_for_review'
    assert current['evidence_linked_count'] == current['documented_count'] == 13
    assert current['launch_authorized'] is False
    row.stale_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)
    db.session.commit()
    expired = get(owner)
    assert expired['status'] == 'incomplete'
    assert expired['evidence_linked_count'] == 0
    assert expired['documented_count'] == 0


def test_unmapped_or_corrupt_venture_mapping_cannot_borrow_other_evidence(owner):
    db.session.add_all([VentureRecord(id=301, user_id=92),
                       Venture(id=302, user_id=91),
                       Venture(id=303, user_id=91, venture_record_id=301)])
    db.session.commit()
    entry()
    entry(venture_id=301)
    assert get(owner, '?venture_id=302')['evidence_options'] == []
    assert get(owner, '?venture_id=303')['evidence_options'] == []


def test_one_expired_source_prevents_mixed_sources_being_counted_as_current(owner):
    entry()
    entry(stale_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1))
    assert save(owner).status_code == 200
    current = get(owner)
    assert item(current)['evidence_status'] == 'stale'
    assert len(item(current)['linked_evidence']) == 2
    assert current['evidence_linked_count'] == 0
