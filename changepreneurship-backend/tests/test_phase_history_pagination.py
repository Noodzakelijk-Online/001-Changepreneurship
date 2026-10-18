from datetime import datetime, timedelta

import pytest

from src.models.assessment import Assessment, User, UserSession, db
from src.models.business_development import VentureEnvironment
from src.models.business_pillars import BusinessPillarsBlueprint
from src.models.concept_testing import ConceptTestResult
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.founder_profile import FounderReadinessProfile
from src.models.market_research import CompetitorEntry, MarketContext, MarketValidityReport
from src.models.venture_record import VentureRecord


HISTORY_ENDPOINTS = [
    '/api/v1/phase1/history',
    '/api/v1/phase2/history',
    '/api/v1/phase3/history',
    '/api/v1/phase4/history',
    '/api/v1/phase5/history',
    '/api/v1/phase6/history',
]


def _seed_histories(app, record_count=105):
    with app.app_context():
        owner = User(
            username='phase-history-owner',
            email='phase-history-owner@example.com',
            password_hash='hashed',
        )
        other = User(
            username='phase-history-other',
            email='phase-history-other@example.com',
            password_hash='hashed',
        )
        db.session.add_all([owner, other])
        db.session.flush()
        db.session.add(UserSession(
            user_id=owner.id,
            session_token='phase-history-token',
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))

        profiles = [
            FounderReadinessProfile(
                user_id=owner.id,
                version=index,
                is_latest=index == record_count,
                confidence_score=index - 1,
            )
            for index in range(1, record_count + 1)
        ]
        profiles.append(FounderReadinessProfile(
            user_id=other.id,
            version=999,
            is_latest=True,
        ))
        db.session.add_all(profiles)

        ventures = [
            VentureRecord(
                user_id=owner.id,
                version=index,
                is_active=index == record_count,
                venture_type=f'TYPE-{index}',
            )
            for index in range(1, record_count + 1)
        ]
        other_venture = VentureRecord(
            user_id=other.id,
            version=999,
            is_active=True,
        )
        db.session.add_all([*ventures, other_venture])
        db.session.flush()
        active_venture = ventures[-1]
        inactive_venture = ventures[0]
        generated_at = datetime(2026, 1, 1)

        db.session.add_all([
            MarketValidityReport(
                user_id=owner.id,
                venture_id=active_venture.id,
                report_data={'scope': 'active'},
                generated_at=generated_at,
            ),
            MarketValidityReport(
                user_id=owner.id,
                venture_id=inactive_venture.id,
                report_data={'scope': 'inactive'},
                generated_at=generated_at,
            ),
            MarketValidityReport(
                user_id=other.id,
                venture_id=other_venture.id,
                report_data={'scope': 'other'},
                generated_at=generated_at,
            ),
        ])
        db.session.add_all([
            BusinessPillarsBlueprint(
                user_id=owner.id,
                venture_id=active_venture.id,
                blueprint_data={'index': index},
                coherence_score=index - 1,
                generated_at=generated_at,
            )
            for index in range(1, record_count + 1)
        ])
        db.session.add_all([
            ConceptTestResult(
                user_id=owner.id,
                venture_id=active_venture.id,
                result_data={'index': index},
                decision=f'DECISION-{index}',
                generated_at=generated_at,
            )
            for index in range(1, record_count + 1)
        ])
        db.session.add_all([
            VentureEnvironment(
                user_id=owner.id,
                venture_id=active_venture.id,
                environment_data={'index': index},
                readiness_score=index - 1,
                generated_at=generated_at,
            )
            for index in range(1, record_count + 1)
        ])
        db.session.add_all([
            BusinessPillarsBlueprint(
                user_id=owner.id,
                venture_id=inactive_venture.id,
                blueprint_data={'scope': 'inactive'},
                generated_at=generated_at,
            ),
            BusinessPillarsBlueprint(
                user_id=other.id,
                venture_id=other_venture.id,
                blueprint_data={'scope': 'other'},
                generated_at=generated_at,
            ),
            ConceptTestResult(
                user_id=owner.id,
                venture_id=inactive_venture.id,
                result_data={'scope': 'inactive'},
                generated_at=generated_at,
            ),
            ConceptTestResult(
                user_id=other.id,
                venture_id=other_venture.id,
                result_data={'scope': 'other'},
                generated_at=generated_at,
            ),
            VentureEnvironment(
                user_id=owner.id,
                venture_id=inactive_venture.id,
                environment_data={'scope': 'inactive'},
                generated_at=generated_at,
            ),
            VentureEnvironment(
                user_id=other.id,
                venture_id=other_venture.id,
                environment_data={'scope': 'other'},
                generated_at=generated_at,
            ),
        ])
        db.session.commit()

    return {'Authorization': 'Bearer phase-history-token'}


@pytest.mark.parametrize('endpoint', HISTORY_ENDPOINTS)
def test_phase_history_requires_authentication(client, endpoint):
    assert client.get(endpoint).status_code == 401


def test_phase_histories_are_bounded_deterministic_and_correctly_scoped(app, client):
    headers = _seed_histories(app)

    first_pages = {
        endpoint: client.get(endpoint, headers=headers).get_json()
        for endpoint in HISTORY_ENDPOINTS
    }

    for phase in (1, 2, 4, 5, 6):
        data = first_pages[f'/api/v1/phase{phase}/history']
        assert data['total'] == 105
        assert data['page'] == 1
        assert data['per_page'] == 100
        assert data['pages'] == 2
        assert data['has_next'] is True
        assert data['has_previous'] is False
        assert len(data['versions']) == 100

    assert first_pages['/api/v1/phase1/history']['versions'][0]['version'] == 105
    assert first_pages['/api/v1/phase2/history']['versions'][0]['version'] == 105
    with app.app_context():
        expected_latest_id = VentureRecord.query.filter_by(version=105).first().id
    assert first_pages['/api/v1/phase2/history']['versions'][0]['id'] == expected_latest_id
    assert first_pages['/api/v1/phase4/history']['versions'][0] == {
        'coherence_score': 104,
        'created_at': '2026-01-01T00:00:00',
        'is_latest': True,
        'ready_for_concept_testing': False,
        'version': 1,
    }
    assert first_pages['/api/v1/phase5/history']['versions'][0]['decision'] == 'DECISION-105'
    assert first_pages['/api/v1/phase6/history']['versions'][0]['readiness_score'] == 104

    phase3 = first_pages['/api/v1/phase3/history']
    assert phase3['total'] == 1
    assert phase3['page'] == phase3['pages'] == 1
    assert phase3['per_page'] == 100
    assert phase3['has_next'] is phase3['has_previous'] is False
    assert phase3['versions'][0]['is_latest'] is True

    for phase in (1, 2, 4, 5, 6):
        response = client.get(
            f'/api/v1/phase{phase}/history?page=99&per_page=100',
            headers=headers,
        )
        assert response.status_code == 200
        data = response.get_json()
        assert data['page'] == data['pages'] == 2
        assert data['has_next'] is False
        assert data['has_previous'] is True
        assert len(data['versions']) == 5

    for phase in (4, 5, 6):
        final_page = client.get(
            f'/api/v1/phase{phase}/history?page=2&per_page=100',
            headers=headers,
        ).get_json()
        assert final_page['versions'][0]['version'] == 101
        assert final_page['versions'][-1]['version'] == 105
        assert all(item['is_latest'] is False for item in final_page['versions'])


@pytest.mark.parametrize('endpoint', HISTORY_ENDPOINTS)
def test_phase_history_pagination_arguments_are_compatible_and_bounded(app, client, endpoint):
    headers = _seed_histories(app, record_count=3)

    legacy_limit = client.get(f'{endpoint}?limit=1', headers=headers)
    explicit_per_page = client.get(f'{endpoint}?limit=1&per_page=2', headers=headers)
    invalid = client.get(f'{endpoint}?page=invalid&per_page=invalid', headers=headers)
    bounded = client.get(f'{endpoint}?page=0&per_page=1000', headers=headers)

    assert legacy_limit.status_code == explicit_per_page.status_code == 200
    assert legacy_limit.json['per_page'] == 1
    assert len(legacy_limit.json['versions']) == 1
    assert explicit_per_page.json['per_page'] == 2
    assert len(explicit_per_page.json['versions']) == min(2, explicit_per_page.json['total'])
    assert invalid.json['page'] == 1
    assert invalid.json['per_page'] == 100
    assert bounded.json['page'] == 1
    assert bounded.json['per_page'] == 100


def test_phase3_report_generation_uses_only_the_active_ventures_inputs(
    app,
    client,
    monkeypatch,
):
    headers = _seed_histories(app, record_count=2)
    with app.app_context():
        owner = User.query.filter_by(username='phase-history-owner').one()
        other = User.query.filter_by(username='phase-history-other').one()
        active = VentureRecord.query.filter_by(user_id=owner.id, is_active=True).one()
        inactive = VentureRecord.query.filter_by(user_id=owner.id, is_active=False).one()
        other_venture = VentureRecord.query.filter_by(user_id=other.id, is_active=True).one()
        db.session.add_all([
            EvidenceLedgerEntry(
                user_id=owner.id,
                venture_id=active.id,
                phase=3,
                evidence_type='INTERVIEW',
                strength='DIRECT',
                description='active venture evidence',
            ),
            EvidenceLedgerEntry(
                user_id=owner.id,
                venture_id=inactive.id,
                phase=3,
                evidence_type='INTERVIEW',
                strength='DIRECT',
                description='archived venture evidence',
            ),
            EvidenceLedgerEntry(
                user_id=other.id,
                venture_id=other_venture.id,
                phase=3,
                evidence_type='INTERVIEW',
                strength='DIRECT',
                description='other owner evidence',
            ),
            CompetitorEntry(
                user_id=owner.id,
                venture_id=active.id,
                name='Active Venture Competitor',
            ),
            CompetitorEntry(
                user_id=owner.id,
                venture_id=inactive.id,
                name='Archived Venture Competitor',
            ),
            CompetitorEntry(
                user_id=other.id,
                venture_id=other_venture.id,
                name='Other Owner Competitor',
            ),
            MarketContext(
                user_id=owner.id,
                venture_id=active.id,
                target_segment='active venture market',
                pain_intensity='HIGH',
            ),
        ])
        db.session.commit()

    captured = {}
    generation_calls = []
    action_calls = []

    def generate_report(**kwargs):
        generation_calls.append(1)
        captured['evidence'] = [item.description for item in kwargs['evidence_items']]
        captured['competitors'] = [item['name'] for item in kwargs['competitors']]
        captured['market_data'] = kwargs['market_data']
        return {
            'ready_for_business_pillars': False,
            'validity_score': 20,
            'validation_gaps': [],
        }

    monkeypatch.setattr('src.routes.phase3.require_phase_unlocked', lambda *_args: None)
    monkeypatch.setattr(
        'src.routes.phase3._svc.generate_market_validity_report',
        generate_report,
    )

    def create_action(**_kwargs):
        action_calls.append(1)
        if len(action_calls) == 1:
            raise RuntimeError('simulated first action-loop failure')

    monkeypatch.setattr(
        'src.utils.action_loop.create_phase_action',
        create_action,
    )
    monkeypatch.setattr(
        'src.routes.venture_state.trigger_state_refresh',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        'src.routes.phase3._evaluate_phase_gates',
        lambda *_args, **_kwargs: {'required_gates': [], 'all_required_met': True},
    )

    response = client.post('/api/v1/phase3/submit', headers=headers)
    retry = client.post('/api/v1/phase3/submit', headers=headers)

    assert response.status_code == retry.status_code == 200
    assert retry.json['reused'] is True
    assert len(generation_calls) == 1
    assert len(action_calls) == 2
    assert '_generation_source' not in response.json['report']
    assert '_generation_source' not in retry.json['report']
    assert captured == {
        'evidence': ['active venture evidence'],
        'competitors': ['Active Venture Competitor'],
        'market_data': {
            'estimated_price_range': None,
            'market_size_note': None,
            'market_timing': None,
            'pain_intensity': 'HIGH',
            'target_segment': 'active venture market',
            'willingness_to_pay': False,
        },
    }


def test_phase3_report_get_is_read_only_with_or_without_an_active_venture(
    app,
    client,
    monkeypatch,
):
    headers = _seed_histories(app, record_count=2)
    with app.app_context():
        owner = User.query.filter_by(username='phase-history-owner').one()
        venture = VentureRecord.query.filter_by(
            user_id=owner.id,
            is_active=True,
        ).one()
        MarketValidityReport.query.filter_by(
            user_id=owner.id,
            venture_id=venture.id,
        ).delete()
        venture.is_active = False
        db.session.add(Assessment(
            user_id=owner.id,
            phase_id='market_research',
            phase_name='Market Research',
            is_completed=True,
            progress_percentage=100,
        ))
        db.session.commit()
        owner_id = owner.id
        venture_id = venture.id
        venture_count = VentureRecord.query.filter_by(user_id=owner.id).count()
        report_count = MarketValidityReport.query.filter_by(
            user_id=owner.id
        ).count()

    monkeypatch.setattr(
        'src.routes.phase3._svc.generate_market_validity_report',
        lambda **_kwargs: (_ for _ in ()).throw(
            AssertionError('GET attempted report generation')
        ),
    )

    without_active = client.get('/api/v1/phase3/report', headers=headers)
    with app.app_context():
        db.session.get(VentureRecord, venture_id).is_active = True
        db.session.commit()
    with_active = client.get('/api/v1/phase3/report', headers=headers)

    assert without_active.status_code == with_active.status_code == 200
    assert without_active.json == with_active.json == {'report': None}
    with app.app_context():
        assert (
            VentureRecord.query.filter_by(user_id=owner_id).count()
            == venture_count
        )
        assert (
            MarketValidityReport.query.filter_by(user_id=owner_id).count()
            == report_count
        )


def test_phase3_market_context_is_hidden_then_reset_when_the_active_venture_changes(
    app,
    client,
):
    headers = _seed_histories(app, record_count=2)
    with app.app_context():
        owner = User.query.filter_by(username='phase-history-owner').one()
        active = VentureRecord.query.filter_by(user_id=owner.id, is_active=True).one()
        inactive = VentureRecord.query.filter_by(user_id=owner.id, is_active=False).one()
        db.session.add(MarketContext(
            user_id=owner.id,
            venture_id=inactive.id,
            target_segment='archived venture customers',
            pain_intensity='CRITICAL',
            willingness_to_pay=True,
            estimated_price_range='$500',
            market_timing='last year',
            market_size_note='archived market estimate',
        ))
        db.session.commit()
        owner_id = owner.id
        active_id = active.id

    before_update = client.get('/api/v1/phase3/market-data', headers=headers)
    updated = client.patch(
        '/api/v1/phase3/market-data',
        headers=headers,
        json={
            'target_segment': 'new venture customers',
            'pain_intensity': 'HIGH',
        },
    )
    after_update = client.get('/api/v1/phase3/market-data', headers=headers)

    assert before_update.status_code == 200
    assert before_update.json['market_data'] is None
    assert updated.status_code == 200
    assert after_update.json == updated.json
    assert updated.json['market_data'] == {
        'estimated_price_range': '',
        'market_size_note': '',
        'market_timing': '',
        'pain_intensity': 'HIGH',
        'target_segment': 'new venture customers',
        'willingness_to_pay': False,
    }
    with app.app_context():
        context = MarketContext.query.filter_by(user_id=owner_id).one()
        assert context.venture_id == active_id
