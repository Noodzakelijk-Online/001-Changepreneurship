"""
P1-2: Gate fail-safe behavior test.

Verifies that an exception inside PhaseGateEvaluator is handled safely:
  - The affected phase status must become BLOCKED (not DRAFT_COMPLETE / VALIDATED_COMPLETE).
  - The evaluation_error flag must be exposed in the gate verdict.
  - completed_phases must NOT include a phase that errored.

Tests are pure unit tests: they do not require a running DB.
All DB queries are mocked at the boundary.
"""
import sys
import os
from unittest.mock import patch, MagicMock

# Ensure src/ is on path (works both locally and in container)
_SRC = os.path.join(os.path.dirname(__file__), '..', 'src')
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)


# ---------------------------------------------------------------------------
# P1-2 Test 1: PhaseGateEvaluator.evaluate_all() wraps exceptions safely
# ---------------------------------------------------------------------------

def test_evaluate_all_returns_error_verdict_on_gate_exception():
    """
    P1-2: If any _gate_phaseX raises, evaluate_all must return _error() for all phases.
    The error verdict has evaluation_error=True, blocked=True, validated=False.
    """
    from src.services.phase_gate_evaluator import PhaseGateEvaluator

    def raise_error(*args, **kwargs):
        raise RuntimeError('Simulated gate evaluation crash — P1-2 test')

    with patch.object(PhaseGateEvaluator, '_gate_phase1', side_effect=raise_error):
        evaluator = PhaseGateEvaluator()
        verdicts = evaluator.evaluate_all(user_id=1)

    # All 7 phases must receive _error() verdict because evaluate_all outer try/except fires
    for phase_num in range(1, 8):
        v = verdicts.get(phase_num, {})
        assert v.get('evaluation_error') is True, (
            f"P1-2: phase {phase_num} verdict must have evaluation_error=True, got {v}"
        )
        assert v.get('blocked') is True, (
            f"P1-2: phase {phase_num} verdict must have blocked=True, got {v}"
        )
        assert v.get('validated') is False, (
            f"P1-2: phase {phase_num} verdict must have validated=False, got {v}"
        )


# ---------------------------------------------------------------------------
# P1-2 Test 2: _compute_phase_gates translates evaluation_error -> BLOCKED status
# ---------------------------------------------------------------------------

def test_evaluation_error_verdict_produces_blocked_gate_status():
    """
    P1-2: _compute_phase_gates must set status=BLOCKED when verdict has evaluation_error=True.
    This confirms that the fail-safe wiring from gate evaluator into VentureStateService works.
    """
    from src.services.phase_gate_evaluator import _error
    from src.services.venture_state_service import VentureStateService

    # Build a mock error verdict for all phases (as evaluate_all would return)
    error_verdict = _error('Simulated gate crash')
    mock_verdicts = {i: error_verdict for i in range(1, 8)}

    # Mock all DB queries so the test never touches a real database
    mock_assessment_query = MagicMock()
    mock_assessment_query.filter_by.return_value.all.return_value = []

    mock_venture_query = MagicMock()
    mock_venture_query.filter_by.return_value.order_by.return_value.first.return_value = None

    with patch('src.services.venture_state_service.Assessment') as MockAssessment, \
         patch('src.services.venture_state_service.VentureRecord') as MockVenture, \
         patch('src.services.phase_gate_evaluator.PhaseGateEvaluator.evaluate_all',
               return_value=mock_verdicts):

        MockAssessment.query = mock_assessment_query
        MockVenture.query = mock_venture_query

        svc = VentureStateService()
        gates, _ = svc._compute_phase_gates(user_id=1)

    # Every phase gate must be BLOCKED when all gate verdicts are evaluation errors
    for phase in ['self_discovery', 'idea_discovery', 'market_research',
                  'business_pillars', 'product_concept_testing',
                  'business_development', 'business_prototype_testing']:
        gate = gates.get(phase, {})
        assert gate.get('status') == 'BLOCKED', (
            f"P1-2: phase '{phase}' with evaluation_error verdict must produce BLOCKED status, "
            f"got '{gate.get('status')}'"
        )
        # lock_reason must expose the error reason
        lock_reason = gate.get('lock_reason') or ''
        assert lock_reason, (
            f"P1-2: lock_reason must be set for phase '{phase}' with evaluation_error"
        )


# ---------------------------------------------------------------------------
# P1-2 Test 3: evaluation_error phase does not appear in completed_phases
# ---------------------------------------------------------------------------

def test_evaluation_error_phase_excluded_from_completed_phases():
    """
    P1-2: When all gate evaluations error, validated_complete_phases must be empty.
    completed_phases = validated_complete_phases (VALIDATED_COMPLETE only).
    """
    from src.services.phase_gate_evaluator import _error
    from src.services.venture_state_service import VentureStateService, PHASES

    error_verdict = _error('Gate evaluation system error')
    mock_verdicts = {i: error_verdict for i in range(1, 8)}

    mock_assessment_query = MagicMock()
    mock_assessment_query.filter_by.return_value.all.return_value = []
    mock_venture_query = MagicMock()
    mock_venture_query.filter_by.return_value.order_by.return_value.first.return_value = None

    with patch('src.services.venture_state_service.Assessment') as MockAssessment, \
         patch('src.services.venture_state_service.VentureRecord') as MockVenture, \
         patch('src.services.phase_gate_evaluator.PhaseGateEvaluator.evaluate_all',
               return_value=mock_verdicts):

        MockAssessment.query = mock_assessment_query
        MockVenture.query = mock_venture_query

        svc = VentureStateService()
        gates, _ = svc._compute_phase_gates(user_id=1)

    # Derive validated_complete_phases the same way _build_state does
    validated_complete = [
        p['order'] for p in PHASES
        if gates.get(p['id'], {}).get('status') == 'VALIDATED_COMPLETE'
    ]

    assert validated_complete == [], (
        f"P1-2: evaluation_error phases must not appear in validated_complete_phases, "
        f"got {validated_complete}"
    )

