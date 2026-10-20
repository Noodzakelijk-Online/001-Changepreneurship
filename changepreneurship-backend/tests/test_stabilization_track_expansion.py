from types import SimpleNamespace

from src.models.founder_profile import FounderReadinessProfile
from src.routes import phase1
from src.services.stabilization_track_service import StabilizationTrackService


NEW_TRACKS = {
    'IDEA_CLARIFICATION',
    'MARKET_VALIDATION',
    'MENTOR_ADVISOR',
    'FOUNDER_IDEA_FIT_REWORK',
    'ACCOUNTABILITY_RESET',
}


def test_each_missing_track_is_selected_from_an_explicit_scored_or_blocker_signal():
    service = StabilizationTrackService()
    dimensions = {
        'financial': {'score': 90},
        'time_capacity': {'score': 90},
        'personal_stability': {'score': 90},
        'idea_clarity': {'score': 40},
        'market_validity': {'score': 40},
        'network_mentorship': {'score': 40},
        'founder_idea_fit': {'score': 40},
    }

    plan = service.build_plan(
        blockers=[{'reason': 'Repeated missed commitments need an accountability reset.'}],
        result_dimensions=dimensions,
    )

    assert NEW_TRACKS <= set(plan['plan_types'])


def test_unassessed_dimensions_do_not_trigger_specialized_tracks():
    service = StabilizationTrackService()

    plan = service.build_plan(
        blockers=[],
        result_dimensions={
            'financial': {'score': 90},
            'time_capacity': {'score': 90},
            'personal_stability': {'score': 90},
            'idea_clarity': {'score': None},
            'market_validity': {'score': None},
            'network_mentorship': {'score': None},
            'founder_idea_fit': {'score': None},
        },
    )

    assert not (NEW_TRACKS & set(plan['plan_types']))


def test_new_tracks_return_concrete_tasks_with_the_shared_plan_contract():
    service = StabilizationTrackService()

    plan = service.build_plan(
        blockers=[
            {'dimension': 'idea_clarity'},
            {'dimension': 'market_validity'},
            {'dimension': 'network_mentorship'},
            {'dimension': 'founder_idea_fit'},
            {'type': 'ACCOUNTABILITY_RESET'},
        ],
        result_dimensions={},
    )

    tasks_by_id = {task['id']: task for task in plan['tasks']}
    assert {'ic_1', 'mv_1', 'ma_1', 'ff_1', 'ar_1'} <= tasks_by_id.keys()
    for task_id in ('ic_1', 'mv_1', 'ma_1', 'ff_1', 'ar_1'):
        task = tasks_by_id[task_id]
        assert task['title']
        assert task['why_it_matters']
        assert len(task['concrete_steps']) >= 3
        assert task['estimated_weeks'] > 0
        assert task['unlock_condition']


def test_stabilization_route_returns_the_new_tracks_from_saved_profile(
    client,
    monkeypatch,
):
    profile = SimpleNamespace(
        active_blockers=[
            {'dimension': 'idea_clarity'},
            {'dimension': 'market_validity'},
            {'dimension': 'network_mentorship'},
            {'dimension': 'founder_idea_fit'},
            {'type': 'ACCOUNTABILITY_RESET'},
        ],
        overall_readiness_level=5,
        recommended_route='STABILIZE',
        financial_readiness_score=80,
        time_capacity_score=80,
        personal_stability_score=80,
        idea_clarity_score=40,
        market_validity_score=40,
        network_mentorship_score=40,
        founder_idea_fit_score=40,
    )

    class _ProfileQuery:
        def filter_by(self, **_filters):
            return self

        def first(self):
            return profile

    monkeypatch.setattr(
        phase1,
        'verify_session_token',
        lambda: (SimpleNamespace(id=42), object(), None, 200),
    )
    monkeypatch.setattr(FounderReadinessProfile, 'query', _ProfileQuery(), raising=False)

    response = client.get('/api/v1/phase1/stabilization-plan')

    assert response.status_code == 200
    plan = response.json['stabilization_plan']
    assert NEW_TRACKS <= set(plan['plan_types'])
    task_ids = {task['id'] for task in plan['tasks']}
    assert {'ic_1', 'mv_1', 'ma_1', 'ff_1', 'ar_1'} <= task_ids
