"""Sparse UI matrix autosaves are drafts, never completed answers."""
import pytest

from src.models.assessment import Assessment, AssessmentResponse, db
from src.models.venture_record import VentureRecord
from src.services.assessment_response_contract import (
    completion_contract_gaps,
    current_response_domain_error,
)
from tests.assessment_test_data import (
    authoritative_phase1_payload,
    complete_phase_responses,
    phase1_headers,
)
from tests.test_assessment import create_phase_assessment_with_session


@pytest.fixture
def matrix_owner(app, client):
    token = 'matrix-draft-real-phase1-owner'
    _phase1_id, owner_id = create_phase_assessment_with_session(
        app, token, phase_id='self_discovery',
    )
    confirmed = client.post(
        '/api/v1/phase1/submit',
        headers=phase1_headers(token),
        json=authoritative_phase1_payload(),
    )
    assert confirmed.status_code == 200
    headers = {'Authorization': f'Bearer {token}'}
    started = client.post('/api/assessment/start/idea_discovery', headers=headers)
    assert started.status_code == 200
    return started.json['assessment']['id'], owner_id, headers


def save_matrix(client, owner, value, question_id='passion-work-matrix'):
    assessment_id, _owner_id, headers = owner
    return client.post(
        f'/api/assessment/{assessment_id}/response',
        headers=headers,
        json={
            'question_id': question_id,
            'question_text': f'Question {question_id}',
            'section_id': 'core-alignment',
            'response_type': 'structured-object',
            'response_value': value,
        },
    )


@pytest.mark.parametrize(('question_id', 'value'), [
    ('passion-work-matrix', {'creative-work': {'potential': 5}}),
    ('passion-work-matrix', {
        'creative-work': {'passion': 1, 'potential': 5},
        'analytical-work': {'skill': 3},
    }),
    ('current-skills', {'leadership': {'current': 2}}),
])
def test_sparse_matrix_draft_survives_reload_without_completing_or_unlocking(
    app, client, matrix_owner, question_id, value,
):
    assessment_id, owner_id, headers = matrix_owner
    result = save_matrix(client, matrix_owner, value, question_id)
    assert result.status_code == 200
    assert result.json['assessment']['is_completed'] is False
    assert result.json['assessment']['progress_percentage'] < 100
    reloaded = client.get(f'/api/assessment/{assessment_id}/responses', headers=headers)
    assert reloaded.status_code == 200
    assert next(row for row in reloaded.json['responses'] if row['question_id'] == question_id)['response_value'] == value
    assert current_response_domain_error('idea_discovery', question_id, value)
    complete_answers = complete_phase_responses('idea_discovery')
    complete_answers[question_id] = value
    assert completion_contract_gaps('idea_discovery', complete_answers) == ((), (question_id,))
    marked_complete = client.put(
        f'/api/assessment/{assessment_id}/progress', headers=headers,
        json={'progress_percentage': 100, 'is_completed': True},
    )
    assert marked_complete.status_code == 400
    assert question_id in marked_complete.json['invalid_question_ids']
    submitted = client.post(
        '/api/assessment/idea_discovery/submit', headers=headers,
        json={'responses': complete_answers},
    )
    assert submitted.status_code == 400
    assert submitted.json['error_code'] == 'ASSESSMENT_RESPONSES_INCOMPLETE'
    assert submitted.json['invalid_question_ids'] == [question_id]
    assert client.post('/api/assessment/start/market_research', headers=headers).status_code in (403, 409)
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is False
        assert assessment.completed_at is None
        assert VentureRecord.query.filter_by(user_id=owner_id).count() == 0


@pytest.mark.parametrize('invalid', [
    {'unknown-row': {'potential': 3}},
    {'unknown-row': {}},
    {'creative-work': {'unknown-column': 3}},
    {'creative-work': {'unknown-column': None}},
    {'creative-work': None},
    {'creative-work': []},
    {'creative-work': {'potential': True}},
    {'creative-work': {'potential': False}},
    {'creative-work': {'potential': 0}},
    {'creative-work': {'potential': 6}},
    {'creative-work': {'potential': 2.5}},
    {'creative-work': {'potential': '3'}},
    {'creative-work': {'potential': None}},
    'not-a-matrix',
    [],
])
def test_invalid_sparse_matrix_draft_cannot_replace_saved_cells(
    app, client, matrix_owner, invalid,
):
    assessment_id, _owner_id, _headers = matrix_owner
    valid = {'creative-work': {'potential': 5}}
    assert save_matrix(client, matrix_owner, valid).status_code == 200
    rejected = save_matrix(client, matrix_owner, invalid)
    assert rejected.status_code == 400
    assert rejected.json['error_code'] == 'ASSESSMENT_RESPONSE_INVALID'
    with app.app_context():
        saved = AssessmentResponse.query.filter_by(
            assessment_id=assessment_id, question_id='passion-work-matrix',
        ).one()
        assert saved.get_response_value() == valid


def test_partial_matrix_edits_revoke_a_previous_complete_answer_without_data_loss(
    app, client, matrix_owner,
):
    assessment_id, _owner_id, headers = matrix_owner
    answers = complete_phase_responses('idea_discovery')
    completed = client.post(
        '/api/assessment/idea_discovery/submit', headers=headers,
        json={'responses': answers},
    )
    assert completed.status_code == 201
    partial = {'creative-work': {'potential': 5}}
    changed = save_matrix(client, matrix_owner, partial)
    assert changed.status_code == 200
    assert changed.json['assessment']['is_completed'] is False
    assert changed.json['assessment']['completed_at'] is None
    assert client.post('/api/assessment/start/market_research', headers=headers).status_code in (403, 409)
    with app.app_context():
        saved = AssessmentResponse.query.filter_by(
            assessment_id=assessment_id, question_id='passion-work-matrix',
        ).one()
        assert saved.get_response_value() == partial


@pytest.mark.parametrize('empty', [None, {}, {'creative-work': {}}])
def test_empty_matrix_draft_is_saved_without_filling_missing_cells(
    app, client, matrix_owner, empty,
):
    assessment_id, _owner_id, _headers = matrix_owner
    assert save_matrix(client, matrix_owner, empty).status_code == 200
    with app.app_context():
        saved = AssessmentResponse.query.filter_by(
            assessment_id=assessment_id, question_id='passion-work-matrix',
        ).one()
        assert saved.get_response_value() == empty
        assert db.session.get(Assessment, assessment_id).is_completed is False
