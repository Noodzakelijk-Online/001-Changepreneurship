"""Regression tests for the Phase 4–7 business-plan exit artifacts."""
from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, db
from src.models.business_development import VentureEnvironment
from src.models.business_pillars import BusinessPillarsBlueprint
from src.models.concept_testing import ConceptTestResult
from src.models.prototype_testing import PrototypeTestResult
from src.models.venture_record import VentureRecord
from src.services.phase_gate_evaluator import PhaseGateEvaluator
from src.services.venture_state_service import VentureStateService


@pytest.fixture
def current_venture(app):
    user = User(username='phase-gate-user', email='phase-gate@example.test', password_hash='test-only')
    db.session.add(user)
    db.session.flush()
    venture = VentureRecord(user_id=user.id, is_active=True, version=1)
    db.session.add(venture)
    db.session.commit()
    return user, venture


def test_phase5_requires_current_venture_test_result_and_explicit_signal(current_venture):
    user, venture = current_venture
    evaluator = PhaseGateEvaluator()

    assert evaluator._gate_phase5_concept_test(user.id, venture.id)['validated'] is False

    other_venture = VentureRecord(user_id=user.id, is_active=False, version=2)
    db.session.add(other_venture)
    db.session.flush()
    db.session.add(ConceptTestResult(
        user_id=user.id, venture_id=other_venture.id, result_data={},
        adoption_signal='STRONG', deliverable_status='APPROVED',
    ))
    db.session.commit()
    assert evaluator._gate_phase5_concept_test(user.id, venture.id)['validated'] is False

    db.session.add(ConceptTestResult(
        user_id=user.id, venture_id=venture.id, result_data={},
        adoption_signal='STRONG', deliverable_status='DRAFT',
    ))
    db.session.commit()
    assert evaluator._gate_phase5_concept_test(user.id, venture.id)['validated'] is True

    approved_old = ConceptTestResult(
        user_id=user.id, venture_id=venture.id, result_data={}, adoption_signal='STRONG',
        deliverable_status='APPROVED', generated_at=datetime.utcnow(),
    )
    invalidated_latest = ConceptTestResult(
        user_id=user.id, venture_id=venture.id, result_data={}, adoption_signal='STRONG',
        deliverable_status='APPROVED', generated_at=datetime.utcnow() + timedelta(seconds=1),
        invalidated_at=datetime.utcnow(),
    )
    db.session.add_all([approved_old, invalidated_latest])
    db.session.commit()
    assert evaluator._gate_phase5_concept_test(user.id, venture.id)['validated'] is False


def test_phase4_requires_a_non_invalidated_approved_blueprint(current_venture, monkeypatch):
    user, venture = current_venture
    monkeypatch.setattr(
        'src.services.evidence_analysis_service.EvidenceAnalysisService.strength_distribution',
        lambda self, user_id: {'has_direct': True},
    )
    db.session.add(BusinessPillarsBlueprint(
        user_id=user.id, venture_id=venture.id, blueprint_data={},
        deliverable_status='APPROVED', invalidated_at=datetime.utcnow(),
    ))
    db.session.commit()

    verdict = PhaseGateEvaluator()._gate_phase4_evidence(user.id, venture.id)
    assert verdict['validated'] is False


@pytest.mark.parametrize('signal, phase5_valid, phase6_blocked', [
    ('NONE', True, True),
    ('WEAK', True, False),
    ('MODERATE', True, False),
    ('STRONG', True, False),
])
def test_phase5_test_outcome_and_phase6_adoption_are_separate(
    current_venture, signal, phase5_valid, phase6_blocked
):
    user, venture = current_venture
    db.session.add(ConceptTestResult(
        user_id=user.id, venture_id=venture.id, result_data={},
        adoption_signal=signal, deliverable_status='DRAFT',
    ))
    db.session.add(VentureEnvironment(
        user_id=user.id, venture_id=venture.id, environment_data={}, decision='PROCEED',
        deliverable_status='APPROVED',
    ))
    db.session.commit()

    evaluator = PhaseGateEvaluator()
    assert evaluator._gate_phase5_concept_test(user.id, venture.id)['validated'] is phase5_valid
    assert evaluator._gate_phase6_environment(user.id, venture.id)['blocked'] is phase6_blocked


def test_phase6_requires_reviewed_current_venture_environment(current_venture):
    user, venture = current_venture
    db.session.add(ConceptTestResult(
        user_id=user.id, venture_id=venture.id, result_data={},
        adoption_signal='STRONG', deliverable_status='APPROVED',
    ))
    db.session.commit()
    evaluator = PhaseGateEvaluator()
    assert evaluator._gate_phase6_environment(user.id, venture.id)['validated'] is False

    env = VentureEnvironment(
        user_id=user.id, venture_id=venture.id, environment_data={}, decision='PROCEED',
        deliverable_status='APPROVED',
    )
    db.session.add(env)
    db.session.commit()
    assert evaluator._gate_phase6_environment(user.id, venture.id)['validated'] is True

    env.invalidated_at = datetime.utcnow()
    db.session.commit()
    assert evaluator._gate_phase6_environment(user.id, venture.id)['validated'] is False


def test_phase7_requires_approved_current_venture_report_and_environment(current_venture):
    user, venture = current_venture
    evaluator = PhaseGateEvaluator()
    db.session.add(VentureEnvironment(
        user_id=user.id, venture_id=venture.id, environment_data={}, decision='PROCEED',
        deliverable_status='APPROVED',
    ))
    db.session.commit()
    assert evaluator._gate_phase7_prototype_test(user.id, venture.id)['validated'] is False

    db.session.add(PrototypeTestResult(
        user_id=user.id, venture_id=venture.id, result_data={},
        scale_readiness='MODERATE', decision='STOP', deliverable_status='DRAFT',
    ))
    db.session.commit()
    assert evaluator._gate_phase7_prototype_test(user.id, venture.id)['validated'] is True


@pytest.mark.parametrize('decision, expected', [
    ('SCALE_CAREFULLY', 'SCALE'), ('PIVOT', 'PIVOT'), ('PAUSE', 'PAUSE'),
    ('STOP', 'STOP'), ('FIX_OPERATIONS', 'CONTINUE'), ('UNRECOGNIZED', 'CONTINUE'),
])
def test_completed_phase7_uses_its_decision_instead_of_assuming_scale(
    current_venture, decision, expected
):
    user, venture = current_venture
    db.session.add(PrototypeTestResult(
        user_id=user.id, venture_id=venture.id, result_data={},
        scale_readiness='MODERATE', decision=decision, deliverable_status='APPROVED',
    ))
    db.session.commit()

    mode = VentureStateService()._determine_venture_mode(
        {'business_prototype_testing': {'status': 'VALIDATED_COMPLETE'}},
        [], user.id, venture.id,
    )
    assert mode == expected


def test_phase7_mode_does_not_use_invalidated_or_other_venture_report(current_venture):
    user, venture = current_venture
    other_venture = VentureRecord(user_id=user.id, is_active=False, version=2)
    db.session.add(other_venture)
    db.session.flush()
    db.session.add_all([
        PrototypeTestResult(user_id=user.id, venture_id=other_venture.id, result_data={},
                            scale_readiness='STRONG', decision='SCALE_CAREFULLY',
                            deliverable_status='APPROVED'),
        PrototypeTestResult(user_id=user.id, venture_id=venture.id, result_data={},
                            scale_readiness='STRONG', decision='SCALE_CAREFULLY',
                            deliverable_status='APPROVED', generated_at=datetime.utcnow() + timedelta(seconds=1),
                            invalidated_at=datetime.utcnow()),
        PrototypeTestResult(user_id=user.id, venture_id=venture.id, result_data={},
                            scale_readiness='STRONG', decision='SCALE_CAREFULLY',
                            deliverable_status='APPROVED', generated_at=datetime.utcnow()),
    ])
    db.session.commit()
    mode = VentureStateService()._determine_venture_mode(
        {'business_prototype_testing': {'status': 'VALIDATED_COMPLETE'}},
        [], user.id, venture.id,
    )
    assert mode == 'CONTINUE'
