"""Real persistence/HTTP regressions for recovered product-development work."""
from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.founder_profile import FounderReadinessProfile
from src.models.user_action import UserAction
from src.routes.graduation import _check_criterion
from src.routes import graduation
from src.services.post_journey_decision_service import PostJourneyDecisionService
from src.services.venture_state_service import VentureStateService


@pytest.fixture
def founder(app):
    user = User(username='journey-regression', email='journey@example.test', password_hash='test-only')
    db.session.add(user)
    db.session.flush()
    db.session.add(UserSession(user_id=user.id, session_token='journey-regression-token',
                               expires_at=datetime.utcnow() + timedelta(hours=1)))
    db.session.commit()
    return user


HEADERS = {'Authorization': 'Bearer journey-regression-token'}


def test_action_criterion_reads_real_owner_scoped_outcomes(founder):
    other = User(username='other-journey', email='other-journey@example.test', password_hash='test-only')
    db.session.add(other)
    db.session.flush()
    db.session.add(UserAction(user_id=other.id, action_type='RECORD_OUTCOME',
                              approval_status='OUTCOME_RECORDED'))
    action = UserAction(user_id=founder.id, action_type='RECORD_OUTCOME', approval_status='APPROVED')
    db.session.add(action)
    db.session.commit()
    assert _check_criterion('action_loop_used', founder) == (False, '0 actions with recorded outcomes')
    action.approval_status = 'OUTCOME_RECORDED'
    db.session.commit()
    assert _check_criterion('action_loop_used', founder) == (True, '1 actions with recorded outcomes')


def test_runway_save_reload_and_graduation_use_same_record(client, founder):
    db.session.add(FounderReadinessProfile(user_id=founder.id, raw_ai_analysis={'keep': 'original'}))
    db.session.commit()
    assert _check_criterion('financial_runway_set', founder) == (False, 'Runway not configured')
    response = client.patch('/api/v1/user/runway', headers=HEADERS,
                            json={'current_savings': 6000, 'monthly_expenses': 1000, 'has_income': False})
    assert response.status_code == 200
    db.session.expire_all()
    saved = client.get('/api/v1/user/runway', headers=HEADERS)
    assert saved.json['runway_months'] == 6
    assert _check_criterion('financial_runway_set', founder) == (True, 'Runway data set')
    assert FounderReadinessProfile.query.filter_by(user_id=founder.id).one().raw_ai_analysis['keep'] == 'original'
    response = client.patch('/api/v1/user/runway', headers=HEADERS,
                            json={'current_savings': 0, 'monthly_expenses': 1000, 'has_income': False})
    assert response.status_code == 200
    db.session.expire_all()
    assert client.get('/api/v1/user/runway', headers=HEADERS).json['runway_months'] == 0
    assert _check_criterion('financial_runway_set', founder)[0] is True


@pytest.mark.parametrize('snapshot', [None, {}, {'monthly_expenses': 0},
                                     {'monthly_expenses': 1000},
                                     {'monthly_expenses': -1}, {'monthly_expenses': 'bad'},
                                     {'monthly_expenses': True}, {'monthly_expenses': float('inf')}])
def test_missing_or_invalid_runway_is_not_configured(founder, snapshot):
    db.session.add(FounderReadinessProfile(user_id=founder.id, raw_ai_analysis={'runway_snapshot': snapshot}))
    db.session.commit()
    assert _check_criterion('financial_runway_set', founder) == (False, 'Runway not configured')


def test_historical_and_other_founder_runway_do_not_count(founder):
    other = User(username='other-runway', email='other-runway@example.test', password_hash='test-only')
    db.session.add(other)
    db.session.flush()
    raw = {'runway_snapshot': {'current_savings': 3000, 'monthly_expenses': 1000, 'runway_months': 3}}
    db.session.add_all([
        FounderReadinessProfile(user_id=other.id, raw_ai_analysis=raw),
        FounderReadinessProfile(user_id=founder.id, raw_ai_analysis=raw, is_latest=False),
        FounderReadinessProfile(user_id=founder.id, version=2, raw_ai_analysis={}),
    ])
    db.session.commit()
    assert _check_criterion('financial_runway_set', founder) == (False, 'Runway not configured')


@pytest.mark.parametrize('changes', [
    {'current_savings': -1}, {'current_savings': 'NaN'}, {'monthly_expenses': 'Infinity'},
    {'current_savings': True}, {'monthly_expenses': True}, {'has_income': 'false'},
    {'current_savings': None}, {'monthly_expenses': None},
    {'current_savings': 1e308, 'monthly_expenses': 1e-308},
])
def test_invalid_runway_writes_are_rejected(client, founder, changes):
    db.session.add(FounderReadinessProfile(user_id=founder.id, raw_ai_analysis={'keep': 'original'}))
    db.session.commit()
    response = client.patch('/api/v1/user/runway', headers=HEADERS, json={
        'current_savings': 1000, 'monthly_expenses': 500, 'has_income': False, **changes,
    })
    assert response.status_code == 422
    db.session.expire_all()
    assert FounderReadinessProfile.query.filter_by(user_id=founder.id).one().raw_ai_analysis == {'keep': 'original'}


@pytest.mark.parametrize('completed', [False, True])
@pytest.mark.parametrize('phase7_decision', ['STOP', 'SCALE_CAREFULLY', 'UNRECOGNIZED', None])
def test_workspace_roadmap_matches_canonical_decision(client, founder, monkeypatch, completed, phase7_decision):
    phases = ['self_discovery', 'idea_discovery', 'market_research', 'business_pillars',
              'product_concept_testing', 'business_development', 'business_prototype_testing']
    state = {'phase_gates': {p: {'status': 'VALIDATED_COMPLETE' if completed else 'DRAFT'} for p in phases},
             'blockers': [], 'founder_matrix': {}, 'deliverables': {}, 'evidence_summary': {}}
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda self, uid: state)
    monkeypatch.setattr(PostJourneyDecisionService, 'get_phase7_report', lambda self, uid: {'decision': phase7_decision})
    decision = PostJourneyDecisionService().compute(founder.id, state=state)
    if completed and phase7_decision in ('UNRECOGNIZED', None):
        assert decision['graduation_status'] == 'POST_JOURNEY_REVIEW_REQUIRED'
    response = client.get('/api/v1/venture-environment/workspace', headers=HEADERS)
    assert response.status_code == 200
    module = next(item for item in response.json['components'] if item['id'] == 'roadmap_preview')
    if completed:
        roadmap = decision['next_30_60_90']
        expected = sum(len(roadmap.get(period, [])) for period in ('days_0_30', 'days_31_60', 'days_61_90'))
        assert expected > 0
        assert module['preview']['items'] == expected
        assert module['exists'] is True
    else:
        assert module['exists'] is False
        assert module['preview'] is None


@pytest.mark.parametrize('status, expected', [('VALIDATED_COMPLETE', True), ('COMPLETED', False), ('DRAFT_COMPLETE', False)])
def test_graduation_requires_canonical_phase_validation(founder, monkeypatch, status, expected):
    from src.services.venture_state_service import PHASE_IDS
    state = {'phase_gates': {p: {'status': status} for p in PHASE_IDS}}
    monkeypatch.setattr(VentureStateService, 'compute', lambda self, uid: state)
    passed, detail = _check_criterion('phases_complete', founder)
    assert passed is expected
    assert detail != 'Could not evaluate'


@pytest.mark.parametrize('blocker', [{'type': 'FINANCIAL', 'level': 4},
                                    {'type': 'CAPACITY', 'severity': 'HARD_STOP'}])
def test_domain_hard_blocker_prevents_graduation(founder, monkeypatch, blocker):
    monkeypatch.setattr(VentureStateService, 'compute', lambda self, uid: {'blockers': [blocker]})
    assert _check_criterion('blockers_resolved', founder) == (False, '1 active HARD_BLOCK items')


@pytest.mark.parametrize('failed', ['phases_complete', 'phase7_decision', 'blockers_resolved', 'deliverables_approved'])
@pytest.mark.parametrize('method, path', [('get', '/api/v1/venture/graduation-status'),
                                       ('post', '/api/v1/venture/graduate')])
def test_optional_points_cannot_override_mandatory_gate(client, founder, monkeypatch, failed, method, path):
    monkeypatch.setattr(graduation, '_check_criterion', lambda key, user: (key != failed, 'test condition'))
    response = getattr(client, method)(path, headers=HEADERS)
    assert response.status_code == 200
    assert response.json['passed'] == 9
    assert response.json['graduated'] is False


@pytest.mark.parametrize('decision, expected', [('STOP', False), ('PIVOT', False), ('PAUSE', False),
                                               ('UNRECOGNIZED', False), ('SCALE_CAREFULLY', True)])
def test_persisted_phase7_decision_controls_graduation(founder, decision, expected):
    from src.models.prototype_testing import PrototypeTestResult
    db.session.add(PrototypeTestResult(user_id=founder.id, result_data={}, decision=decision))
    db.session.commit()
    assert _check_criterion('phase7_decision', founder)[0] is expected


def test_mandatory_gates_and_seven_points_can_graduate():
    optional_failures = {'action_loop_used', 'evidence_not_stale', 'financial_runway_set'}
    criteria = [{'id': item['id'], 'passed': item['id'] not in optional_failures, 'detail': 'evaluated'}
                for item in graduation._GRAD_CRITERIA]
    assert graduation._graduation_result(criteria) == (True, [])
    next(item for item in criteria if item['id'] == 'financial_runway_set')['detail'] = 'Could not evaluate'
    assert sum(item['passed'] for item in criteria) == 7
    assert graduation._graduation_result(criteria)[0] is False


@pytest.mark.parametrize('approved, expected', [(2, False), (3, True)])
def test_all_three_core_deliverables_need_approval(founder, monkeypatch, approved, expected):
    from unittest.mock import MagicMock
    from src.models.market_research import MarketValidityReport
    from src.models.business_pillars import BusinessPillarsBlueprint
    from src.models.concept_testing import ConceptTestResult
    for index, model in enumerate((MarketValidityReport, BusinessPillarsBlueprint, ConceptTestResult)):
        query = MagicMock()
        query.filter_by.return_value.order_by.return_value.first.return_value.deliverable_status = (
            'APPROVED' if index < approved else 'DRAFT'
        )
        monkeypatch.setattr(model, 'query', query)
    assert _check_criterion('deliverables_approved', founder) == (expected, f'{approved}/3 core deliverables APPROVED')


@pytest.mark.parametrize('raw', ['legacy text', ['legacy list']])
def test_malformed_legacy_analysis_is_not_overwritten(client, founder, raw):
    db.session.add(FounderReadinessProfile(user_id=founder.id, raw_ai_analysis=raw))
    db.session.commit()
    response = client.get('/api/v1/user/runway', headers=HEADERS)
    assert response.status_code == 200
    assert response.json['runway_months'] is None
    response = client.patch('/api/v1/user/runway', headers=HEADERS, json={
        'current_savings': 1000, 'monthly_expenses': 500, 'has_income': False,
    })
    assert response.status_code == 422
    db.session.expire_all()
    assert FounderReadinessProfile.query.filter_by(user_id=founder.id).one().raw_ai_analysis == raw


@pytest.mark.parametrize('method, path', [
    ('patch', '/api/v1/user/runway'), ('post', '/api/v1/venture/graduate'),
    ('get', '/api/v1/venture/graduation-status'), ('get', '/api/v1/venture-environment/workspace'),
])
def test_journey_endpoints_require_authentication(client, method, path):
    assert getattr(client, method)(path).status_code == 401
