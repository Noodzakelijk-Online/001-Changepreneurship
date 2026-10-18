from datetime import datetime, timedelta
from types import SimpleNamespace

from src.models.assessment import User, UserSession, db
from src.models.market_research import MarketValidityReport
from src.models.venture_record import VentureRecord
from src.routes.venture_profile import (
    _phase2_profile_summary,
    _phase3_profile_summary,
    _phase4_profile_summary,
)


def test_phase2_profile_exposes_saved_concept_assumptions_and_open_questions():
    generated_at = datetime(2026, 10, 16, 10, 0)
    venture = SimpleNamespace(
        problem_statement='Independent shops lose time reconciling stock.',
        target_user_hypothesis='Independent shop owners',
        value_proposition='Reduce stock reconciliation time.',
        venture_type='FORPROFIT',
        sector='food_hospitality_catering',
        assumptions=[{'id': 'a-1', 'claim': 'Owners will pay monthly.'}],
        open_questions=[{'id': 'q-1', 'question': 'What is the target price?'}],
        status='CLARIFIED',
        updated_at=generated_at,
    )

    assert _phase2_profile_summary(venture) == {
        'problem_statement': 'Independent shops lose time reconciling stock.',
        'target_user_hypothesis': 'Independent shop owners',
        'value_proposition': 'Reduce stock reconciliation time.',
        'venture_type': 'FORPROFIT',
        'sector': 'food_hospitality_catering',
        'sector_label': 'Food, hospitality and catering',
        'sector_support_tier': 2,
        'sector_support_guidance': 'Tier 2 with Tier 3 professional/regulatory gates.',
        'sector_professional_review_required': False,
        'assumptions': [{'id': 'a-1', 'claim': 'Owners will pay monthly.'}],
        'open_questions': [{'id': 'q-1', 'question': 'What is the target price?'}],
        'status': 'CLARIFIED',
        'updated_at': '2026-10-16T10:00:00',
    }


def test_phase2_profile_is_absent_without_an_active_venture():
    assert _phase2_profile_summary(None) is None


def test_phase2_sector_tier_escalates_for_potentially_regulated_venture_copy():
    venture = SimpleNamespace(
        problem_statement='Small firms need help understanding legal contracts.',
        target_user_hypothesis='Small business owners',
        value_proposition='Explain legal clauses in plain language.',
        venture_type='FORPROFIT',
        sector='local_services_trades',
        idea_raw=None,
        assumptions=[],
        open_questions=[],
        status='DRAFT',
        updated_at=None,
    )

    summary = _phase2_profile_summary(venture)

    assert summary['sector_support_tier'] == 3
    assert summary['sector_professional_review_required'] is True


def test_phase2_sector_tier_does_not_infer_review_or_stop_from_sector_alone():
    venture = SimpleNamespace(
        problem_statement='Local shops need help managing stock.',
        target_user_hypothesis='Independent shop owners',
        value_proposition='Reduce time spent reconciling inventory.',
        venture_type='FORPROFIT',
        sector='local_services_trades',
        idea_raw=None,
        assumptions=[],
        open_questions=[],
        status='DRAFT',
        updated_at=None,
    )

    summary = _phase2_profile_summary(venture)

    assert summary['sector_support_tier'] == 1
    assert summary['sector_professional_review_required'] is False


def test_phase3_profile_exposes_current_final_recommendation():
    generated_at = datetime(2026, 10, 15, 12, 30)
    report = SimpleNamespace(
        report_data={
            'validity_score': 72,
            'final_recommendation': 'PROCEED_TO_PHASE4',
            'market_data': {'target_segment': 'founder-led teams'},
        },
        generated_at=generated_at,
    )

    summary = _phase3_profile_summary(report)

    assert summary == {
        'validity_score': 72,
        'verdict': 'PROCEED_TO_PHASE4',
        'market_data': {'target_segment': 'founder-led teams'},
        'generated_at': generated_at.isoformat(),
    }


def test_phase3_profile_keeps_compatibility_with_legacy_verdict_key():
    report = SimpleNamespace(
        report_data={'verdict': 'MORE_VALIDATION_NEEDED'},
        generated_at=None,
    )

    assert _phase3_profile_summary(report)['verdict'] == 'MORE_VALIDATION_NEEDED'


def test_phase3_profile_is_absent_without_a_report():
    assert _phase3_profile_summary(None) is None


def test_authenticated_venture_profile_api_exposes_phase3_verdict_for_ui(app, client):
    with app.app_context():
        user = User(
            username='phase3-contract-user',
            email='phase3-contract@example.test',
            password_hash='test-only-hash',
        )
        db.session.add(user)
        db.session.flush()
        venture = VentureRecord(user_id=user.id, version=1, is_active=True)
        db.session.add(venture)
        db.session.flush()
        db.session.add(MarketValidityReport(
            user_id=user.id,
            venture_id=venture.id,
            report_data={
                'validity_score': 72,
                'final_recommendation': 'PROCEED_TO_PHASE4',
            },
        ))
        token = 'phase3-contract-session'
        db.session.add(UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()

    response = client.get(
        '/api/v1/ventures/profile',
        headers={'Authorization': f'Bearer {token}'},
    )

    assert response.status_code == 200
    assert response.json['deliverables']['phase3']['verdict'] == 'PROCEED_TO_PHASE4'
    assert response.json['deliverables']['phase3']['validity_score'] == 72


def test_phase4_profile_includes_saved_blueprint_content_for_rendering():
    generated_at = datetime(2026, 10, 16, 9, 0)
    blueprint_data = {
        'venture_model_summary': 'A local repair subscription',
        'major_risks': 'Customer acquisition cost may exceed margin',
    }
    blueprint = SimpleNamespace(
        blueprint_data=blueprint_data,
        coherence_score=75,
        ready_for_concept_testing=True,
        generated_at=generated_at,
    )

    assert _phase4_profile_summary(blueprint) == {
        'coherence_score': 75,
        'ready_for_concept_testing': True,
        'generated_at': generated_at.isoformat(),
        'blueprint_data': blueprint_data,
    }


def test_phase4_profile_handles_legacy_non_object_blueprint_content():
    blueprint = SimpleNamespace(
        blueprint_data=None,
        coherence_score=None,
        ready_for_concept_testing=False,
        generated_at=None,
    )

    assert _phase4_profile_summary(blueprint)['blueprint_data'] == {}
