import json
import logging
from datetime import datetime

import pytest

from src.models.assessment import User, db
from src.models.onboarding import OnboardingSnapshot
from src.models.vos_records import RiskRecord
from src.routes import onboarding_v1 as onboarding_routes
from src.services.venture_state_service import VentureStateService


def _register(client, username):
    response = client.post(
        '/api/auth/register',
        json={
            'username': username,
            'email': f'{username}@example.test',
            'password': 'Password12345!',
            'password_confirmation': 'Password12345!',
        },
    )
    assert response.status_code == 201
    return response.json


def _headers(registration):
    return {'Authorization': f"Bearer {registration['session_token']}"}


def _computed(risks, *, phase=2):
    return {
        'stage': 'Concept Validation Stage',
        'biggest_risk': risks[0] if risks else 'No active onboarding risk',
        'next_step': 'Interview five prospective customers.',
        'do_not_do_yet': ['Do not build before validation.'],
        'all_risks': list(risks),
        'founder_readiness': 'HIGH',
        'idea_clarity': 'CLEAR',
        'evidence_signal': 'WEAK',
        'initial_phase_route': phase,
        'confidence': 'HIGH',
        'confidence_reason': 'Deterministic test snapshot.',
        'is_regulated': False,
        'regulatory_caution': None,
    }


def _post_intake(client, registration):
    return client.post(
        '/api/v1/onboarding/intake',
        headers=_headers(registration),
        json={
            'starting_point': 'clear_idea',
            'answers': {
                'q_problem': 'Founders need a safer planning workflow.',
                'q_who': 'Independent founders',
                'q_evidence': 'Customer conversations',
                'q_runway': 'Six months',
                'q_time': 'Ten hours',
            },
        },
    )


def _persist_completed_snapshot(app, registration):
    with app.app_context():
        db.session.add(OnboardingSnapshot(
            user_id=registration['user']['id'],
            starting_point='clear_idea',
            problem_statement='Founders need a safer planning workflow.',
            target_user='Independent founders',
            existing_evidence='Customer conversations',
            runway_months='Six months',
            time_per_week='Ten hours',
            venture_stage='Concept Validation Stage',
            biggest_risk='Insufficient direct evidence',
            recommended_starting_phase=2,
            first_next_action='Interview five prospective customers.',
            do_not_do_yet=['Do not build before validation.'],
            all_risks=['Insufficient direct evidence'],
            completed=True,
            completed_at=datetime.utcnow(),
        ))
        db.session.commit()


def test_reonboarding_reconciles_only_system_owned_risks_idempotently(
    app,
    client,
    monkeypatch,
):
    registration = _register(client, 'onboarding-risk-owner')
    current = {'risks': ['Risk A', 'Risk B'], 'phase': 2}
    monkeypatch.setattr(
        onboarding_routes,
        '_compute_snapshot',
        lambda *_args: _computed(current['risks'], phase=current['phase']),
    )
    monkeypatch.setattr(
        VentureStateService,
        'compute',
        lambda _self, _user_id: {},
    )

    assert _post_intake(client, registration).status_code == 201
    assert _post_intake(client, registration).status_code == 201

    user_id = registration['user']['id']
    with app.app_context():
        first_records = (
            RiskRecord.query
            .filter_by(user_id=user_id, risk_type='ONBOARDING')
            .order_by(RiskRecord.id.asc())
            .all()
        )
        assert [(risk.risk_text, risk.status, risk.severity) for risk in first_records] == [
            ('Risk A', 'OPEN', 5),
            ('Risk B', 'OPEN', 4),
        ]
        risk_a_id = first_records[0].id
        unrelated = RiskRecord(
            user_id=user_id,
            risk_text='Risk A',
            risk_type='MARKET',
            severity=2,
            status='OPEN',
        )
        db.session.add(unrelated)
        db.session.commit()
        unrelated_id = unrelated.id

    current.update({'risks': ['Risk B', 'Risk C'], 'phase': 3})
    assert _post_intake(client, registration).status_code == 201
    with app.app_context():
        onboarding = {
            risk.risk_text: risk
            for risk in RiskRecord.query.filter_by(
                user_id=user_id,
                risk_type='ONBOARDING',
            ).all()
        }
        assert onboarding['Risk A'].status == 'RESOLVED'
        assert (onboarding['Risk B'].status, onboarding['Risk B'].severity) == (
            'OPEN',
            5,
        )
        assert onboarding['Risk B'].phase == 3
        assert (onboarding['Risk C'].status, onboarding['Risk C'].severity) == (
            'OPEN',
            4,
        )
        unrelated = db.session.get(RiskRecord, unrelated_id)
        assert (unrelated.risk_type, unrelated.status, unrelated.severity) == (
            'MARKET',
            'OPEN',
            2,
        )

    current.update({'risks': ['Risk A'], 'phase': 1})
    assert _post_intake(client, registration).status_code == 201
    with app.app_context():
        onboarding = (
            RiskRecord.query
            .filter_by(user_id=user_id, risk_type='ONBOARDING')
            .order_by(RiskRecord.id.asc())
            .all()
        )
        assert len(onboarding) == 3
        reopened = next(risk for risk in onboarding if risk.risk_text == 'Risk A')
        assert reopened.id == risk_a_id
        assert (reopened.status, reopened.severity, reopened.phase) == (
            'OPEN',
            5,
            1,
        )
        assert {
            risk.risk_text
            for risk in onboarding
            if risk.status == 'RESOLVED'
        } == {'Risk B', 'Risk C'}
        assert OnboardingSnapshot.query.filter_by(user_id=user_id).count() == 1


def test_risk_reconciliation_failure_rolls_back_snapshot_and_hides_details(
    app,
    client,
    monkeypatch,
    caplog,
):
    registration = _register(client, 'onboarding-risk-failure')
    private_detail = 'private-onboarding-risk-detail'
    monkeypatch.setattr(
        onboarding_routes,
        '_compute_snapshot',
        lambda *_args: _computed(['Risk A']),
    )

    def fail_reconciliation(**_kwargs):
        raise RuntimeError(private_detail)

    monkeypatch.setattr(
        onboarding_routes,
        '_reconcile_onboarding_risks',
        fail_reconciliation,
    )
    with caplog.at_level(logging.ERROR, logger='src.routes.onboarding_v1'):
        response = _post_intake(client, registration)

    assert response.status_code == 500
    assert response.json == {
        'error': 'Could not save onboarding snapshot',
        'error_code': 'ONBOARDING_PERSISTENCE_FAILED',
        'success': False,
    }
    assert 'RuntimeError' in caplog.text
    assert private_detail not in caplog.text
    assert private_detail not in response.get_data(as_text=True)
    with app.app_context():
        assert OnboardingSnapshot.query.count() == 0
        assert RiskRecord.query.count() == 0


def test_commit_failure_rolls_back_snapshot_risks_and_user_type(
    app,
    client,
    monkeypatch,
    caplog,
):
    registration = _register(client, 'onboarding-commit-failure')
    private_detail = 'private-onboarding-commit-detail'
    monkeypatch.setattr(
        onboarding_routes,
        '_compute_snapshot',
        lambda *_args: _computed(['Risk A']),
    )

    def fail_commit():
        raise RuntimeError(private_detail)

    monkeypatch.setattr(db.session, 'commit', fail_commit)
    with caplog.at_level(logging.ERROR, logger='src.routes.onboarding_v1'):
        response = _post_intake(client, registration)

    assert response.status_code == 500
    assert response.json == {
        'error': 'Could not save onboarding snapshot',
        'error_code': 'ONBOARDING_PERSISTENCE_FAILED',
        'success': False,
    }
    assert 'RuntimeError' in caplog.text
    assert private_detail not in caplog.text
    assert private_detail not in response.get_data(as_text=True)
    with app.app_context():
        assert OnboardingSnapshot.query.count() == 0
        assert RiskRecord.query.count() == 0
        user = db.session.get(User, registration['user']['id'])
        assert user.user_type is None


def test_refresh_failure_is_reported_truthfully_without_losing_snapshot(
    app,
    client,
    monkeypatch,
    caplog,
):
    registration = _register(client, 'onboarding-refresh-failure')
    private_detail = 'private-venture-state-detail'
    monkeypatch.setattr(
        onboarding_routes,
        '_compute_snapshot',
        lambda *_args: _computed([]),
    )

    def fail_refresh(_self, _user_id):
        raise RuntimeError(private_detail)

    monkeypatch.setattr(VentureStateService, 'compute', fail_refresh)
    with caplog.at_level(logging.ERROR, logger='src.routes.onboarding_v1'):
        response = _post_intake(client, registration)

    assert response.status_code == 201
    assert response.json['venture_state_refreshed'] is False
    assert 'RuntimeError' in caplog.text
    assert private_detail not in caplog.text
    assert private_detail not in response.get_data(as_text=True)
    with app.app_context():
        assert OnboardingSnapshot.query.filter_by(
            user_id=registration['user']['id'],
            completed=True,
        ).count() == 1


def test_html_export_escapes_all_dynamic_founder_content(
    app,
    client,
    monkeypatch,
):
    registration = _register(client, 'onboarding-export-owner')
    attack = (
        '<img src=x onerror="alert(1)"> & "quoted" '
        '<script>alert(2)</script>'
    )
    with app.app_context():
        user = db.session.get(User, registration['user']['id'])
        user.username = f'founder">{attack}'
        db.session.add(OnboardingSnapshot(
            user_id=user.id,
            starting_point=attack,
            problem_statement=attack,
            target_user=attack,
            existing_evidence=attack,
            runway_months=attack,
            time_per_week=attack,
            venture_stage=attack,
            biggest_risk=attack,
            recommended_starting_phase=1,
            first_next_action=attack,
            do_not_do_yet=[attack],
            all_risks=[attack],
            completed=True,
            completed_at=datetime.utcnow(),
        ))
        db.session.add(RiskRecord(
            user_id=user.id,
            risk_text=attack,
            risk_type='<script>risk</script>&"',
            severity=5,
            status='OPEN',
        ))
        db.session.commit()

    monkeypatch.setattr(
        VentureStateService,
        'get_or_compute',
        lambda _self, _user_id: {
            'phase_gates': {
                'self_discovery': {
                    'status': 'BLOCKED',
                    'phase_id': attack,
                    'blockers': [attack],
                },
            },
            'evidence_summary': {
                'total': 0,
                'validated': 0,
                'direct_behavioral': 0,
            },
        },
    )
    response = client.get(
        '/api/v1/onboarding/export',
        headers=_headers(registration),
    )

    assert response.status_code == 200
    assert response.content_type == 'text/html; charset=utf-8'
    html = response.get_data(as_text=True)
    assert attack not in html
    assert '<img' not in html
    assert '<script>' not in html
    assert '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;' in html
    assert '&lt;script&gt;alert(2)&lt;/script&gt;' in html
    assert '&amp;' in html
    assert '&quot;quoted&quot;' in html
    assert 'Content-Security-Policy' in html
    assert 'overflow-wrap: anywhere' in html
    assert 'table-layout: fixed' in html

    disposition = response.headers['Content-Disposition']
    assert disposition.startswith(
        'attachment; filename="venture_orientation_snapshot_',
    )
    assert disposition.endswith('.html"')
    assert '<' not in disposition
    assert '>' not in disposition
    assert '\r' not in disposition
    assert '\n' not in disposition


def test_json_export_derives_bounded_blockers_from_canonical_and_legacy_fields(
    app,
    client,
    monkeypatch,
):
    registration = _register(client, 'onboarding-export-canonical-blockers')
    _persist_completed_snapshot(app, registration)
    long_validation_gap = 'Add validation evidence. ' * 40

    monkeypatch.setattr(
        VentureStateService,
        'get_or_compute',
        lambda _self, _user_id: {
            'phase_gates': {
                'self_discovery': {'status': 'DRAFT_COMPLETE', 'order': 1},
                'idea_discovery': {
                    'status': 'BLOCKED',
                    'order': 2,
                    'blockers': ['Legacy compatibility blocker.'],
                    'lock_reason': 'Phase 1 needs validated founder evidence.',
                    'unlock_conditions': ['Complete one direct interview.'],
                    'validation_missing': [long_validation_gap],
                },
            },
            'evidence_summary': {
                'total': 1,
                'validated': 1,
                'direct_behavioral': 1,
            },
        },
    )

    response = client.get(
        '/api/v1/onboarding/export?format=json',
        headers=_headers(registration),
    )

    assert response.status_code == 200
    assert response.json['external_ready'] is False
    assert response.json['status'] == 'DRAFT'
    blockers = response.json['blockers']
    assert 'Phase 2 — Legacy compatibility blocker.' in blockers
    assert 'Phase 2 — Phase 1 needs validated founder evidence.' in blockers
    assert 'Phase 2 — Unlock requirement: Complete one direct interview.' in blockers
    assert any(
        blocker.startswith('Phase 2 — Validation still needed: Add validation evidence.')
        for blocker in blockers
    )
    assert all(
        0 < len(blocker) <= onboarding_routes.MAX_EXPORT_BLOCKER_LENGTH
        for blocker in blockers
    )


@pytest.mark.parametrize(
    'gate_details',
    [
        {},
        {
            'phase_id': {'unexpected': 'private-onboarding-phase'},
            'blockers': {'unexpected': 'private-onboarding-blocker'},
            'lock_reason': {'unexpected': 'private-onboarding-reason'},
            'unlock_conditions': [None, 42, {'unexpected': 'private-unlock'}],
            'validation_missing': False,
        },
    ],
    ids=['missing-details', 'malformed-details'],
)
def test_json_export_fails_closed_when_blocked_gate_details_are_unusable(
    app,
    client,
    monkeypatch,
    gate_details,
):
    username = (
        'onboarding-export-missing-details'
        if not gate_details
        else 'onboarding-export-malformed-details'
    )
    registration = _register(client, username)
    _persist_completed_snapshot(app, registration)
    blocked_gate = {'status': 'BLOCKED', 'order': 2, **gate_details}

    monkeypatch.setattr(
        VentureStateService,
        'get_or_compute',
        lambda _self, _user_id: {
            'phase_gates': {
                'self_discovery': {'status': 'DRAFT_COMPLETE', 'order': 1},
                'idea_discovery': blocked_gate,
            },
            'evidence_summary': {
                'total': 1,
                'validated': 1,
                'direct_behavioral': 1,
            },
        },
    )

    response = client.get(
        '/api/v1/onboarding/export?format=json',
        headers=_headers(registration),
    )

    assert response.status_code == 200
    assert response.json['external_ready'] is False
    assert response.json['blockers'] == [
        'Phase 2 — This phase is blocked. Review its requirements before '
        'sharing externally.'
    ]
    assert 'private-onboarding' not in response.get_data(as_text=True)


@pytest.mark.parametrize(
    ('case_name', 'gate_key', 'gate_entry'),
    [
        (
            'idea-container',
            'idea_discovery',
            [{'private-onboarding-detail': 'must not be serialized'}],
        ),
        (
            'self-container',
            'self_discovery',
            [{'private-onboarding-detail': 'must not be serialized'}],
        ),
        (
            'unknown-status',
            'idea_discovery',
            {
                'status': 'CORRUPT',
                'order': 2,
                'private-onboarding-detail': 'must not be serialized',
            },
        ),
    ],
)
def test_json_export_fails_closed_for_unverifiable_phase_gate_entry(
    app,
    client,
    monkeypatch,
    case_name,
    gate_key,
    gate_entry,
):
    registration = _register(client, f'onboarding-export-{case_name}')
    _persist_completed_snapshot(app, registration)
    phase_gates = {
        'self_discovery': {'status': 'DRAFT_COMPLETE', 'order': 1},
        'idea_discovery': {'status': 'NOT_STARTED', 'order': 2},
    }
    phase_gates[gate_key] = gate_entry

    monkeypatch.setattr(
        VentureStateService,
        'get_or_compute',
        lambda _self, _user_id: {
            'phase_gates': phase_gates,
            'evidence_summary': {
                'total': 1,
                'validated': 1,
                'direct_behavioral': 1,
            },
        },
    )

    response = client.get(
        '/api/v1/onboarding/export?format=json',
        headers=_headers(registration),
    )

    assert response.status_code == 200
    assert response.json['external_ready'] is False
    assert response.json['status'] == 'DRAFT'
    assert len(response.json['blockers']) == 1
    assert 'Phase status could not be verified.' in response.json['blockers'][0]
    assert all(
        0 < len(blocker) <= onboarding_routes.MAX_EXPORT_BLOCKER_LENGTH
        for blocker in response.json['blockers']
    )
    assert 'private-onboarding-detail' not in response.get_data(as_text=True)


def test_onboarding_persists_only_normalized_bounded_intake(app, client):
    registration = _register(client, 'onboarding-normalized-intake')
    response = client.post(
        '/api/v1/onboarding/intake',
        headers=_headers(registration),
        json={
            'starting_point': ' clear_idea ',
            'answers': {
                ' q_problem ': '  A bounded founder problem.  ',
                'q_who': '  Independent founders  ',
            },
            'unexpected_private_blob': {'nested': 'must not be persisted'},
        },
    )

    assert response.status_code == 201
    with app.app_context():
        snapshot = OnboardingSnapshot.query.filter_by(
            user_id=registration['user']['id'],
        ).one()
        assert snapshot.starting_point == 'clear_idea'
        assert snapshot.problem_statement == 'A bounded founder problem.'
        assert snapshot.target_user == 'Independent founders'
        assert snapshot.raw_intake['starting_point'] == 'clear_idea'
        assert snapshot.raw_intake['answers'] == {
            'q_problem': 'A bounded founder problem.',
            'q_who': 'Independent founders',
        }
        assert 'unexpected_private_blob' not in snapshot.raw_intake


def test_onboarding_rejects_unbounded_answer_count_key_and_value(app, client):
    registration = _register(client, 'onboarding-answer-bounds')
    cases = [
        {
            f'q_{index}': 'answer'
            for index in range(onboarding_routes.MAX_ONBOARDING_ANSWERS + 1)
        },
        {
            'k' * (onboarding_routes.MAX_ONBOARDING_ANSWER_KEY_LENGTH + 1):
                'answer'
        },
        {
            'q_problem':
                'x' * (onboarding_routes.MAX_ONBOARDING_ANSWER_LENGTH + 1)
        },
    ]

    for answers in cases:
        response = client.post(
            '/api/v1/onboarding/intake',
            headers=_headers(registration),
            json={
                'starting_point': 'clear_idea',
                'answers': answers,
            },
        )
        assert response.status_code == 400

    with app.app_context():
        assert OnboardingSnapshot.query.filter_by(
            user_id=registration['user']['id'],
        ).count() == 0


@pytest.mark.parametrize(
    "answers",
    [
        [],
        "not-an-object",
        1,
        False,
        {"q_problem": ["not", "a", "string"]},
        {"q_problem": {"nested": "value"}},
        {"q_problem": 1},
        {"q_problem": False},
        {"q_problem": None},
        {"   ": "empty normalized key"},
        {"q_problem": "one", " q_problem ": "duplicate normalized key"},
    ],
)
def test_onboarding_rejects_malformed_answer_shapes_without_persisting(
    app,
    client,
    answers,
):
    registration = _register(
        client,
        f"onboarding-answer-shape-{type(answers).__name__}",
    )

    response = client.post(
        "/api/v1/onboarding/intake",
        headers=_headers(registration),
        json={
            "starting_point": "clear_idea",
            "answers": answers,
        },
    )

    assert response.status_code == 400
    with app.app_context():
        assert OnboardingSnapshot.query.filter_by(
            user_id=registration["user"]["id"],
        ).count() == 0


def test_lengthless_onboarding_body_is_still_bounded(app, client):
    registration = _register(client, 'onboarding-lengthless-body')
    oversized = json.dumps({
        'starting_point': 'clear_idea',
        'answers': {
            'q_problem':
                'x' * onboarding_routes.MAX_ONBOARDING_REQUEST_BYTES
        },
    })
    result = client.open(
        '/api/v1/onboarding/intake',
        method='POST',
        headers={
            **_headers(registration),
            'Content-Type': 'application/json',
        },
        data=oversized,
        environ_overrides={
            'CONTENT_LENGTH': '',
            'wsgi.input_terminated': True,
        },
    )
    small = client.open(
        '/api/v1/onboarding/intake',
        method='POST',
        headers={
            **_headers(registration),
            'Content-Type': 'application/json',
        },
        data=json.dumps({
            'starting_point': 'clear_idea',
            'answers': {'q_problem': 'bounded'},
        }),
        environ_overrides={
            'CONTENT_LENGTH': '',
            'wsgi.input_terminated': True,
        },
    )

    assert result.status_code == 413
    assert small.status_code == 201
