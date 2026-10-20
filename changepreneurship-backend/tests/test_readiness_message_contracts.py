from types import SimpleNamespace

from src.services.low_score_communication_service import LowScoreCommunicationService
from src.services.readiness_status import readiness_status_label
from src.services.venture_safety_guidance_service import VentureSafetyGuidanceService


def test_readiness_status_labels_are_the_single_ceo_vocabulary():
    assert [readiness_status_label(level) for level in range(6)] == [
        'Strong', 'Adequate', 'Watch', 'Soft Block', 'Hard Block', 'Hard Stop',
    ]
    assert readiness_status_label(None) == 'Unknown'
    assert readiness_status_label(6) == 'Unknown'
    assert readiness_status_label('4') == 'Unknown'


def test_low_score_message_uses_canonical_level_and_explains_blocked_action():
    message = LowScoreCommunicationService().format(
        'financial_readiness',
        10,
        freshness_record={'freshness_state': 'CURRENT'},
        level=4,
        blocked_action=['paid_development', 'hiring'],
    )

    assert message['status_label'] == 'Hard Block'
    assert message['level'] == 4
    assert message['blocked_action'] == ['paid_development', 'hiring']
    assert 'other phase, consent, and safety gates still apply' in message['blocked_action_note']
    assert message['show_score_prominently'] is False
    assert {
        'status_label', 'dimension_name', 'reason', 'consequence',
        'allowed_path', 'blocked_action', 'blocked_action_note', 'unlock_action',
    } <= message.keys()


def test_low_score_message_explains_when_no_specific_restriction_is_recorded():
    message = LowScoreCommunicationService().format(
        'market_validity', 42, level=2, blocked_action=[]
    )

    assert message['blocked_action'] == []
    assert message['blocked_action_note'] == (
        'No specific action restriction is recorded for this signal; '
        'this does not mean other actions are approved.'
    )


def test_hard_blocker_explains_missing_action_scope_without_implying_permission():
    message = LowScoreCommunicationService().format_blocker(
        'financial_readiness',
        'Financial readiness requires review.',
        'Update the financial snapshot.',
        blocked_actions=[],
    )

    assert message['blocked_action'] == []
    assert 'this does not mean other actions are approved' in message['blocked_action_note']


def test_low_score_state_uses_saved_dimension_levels_and_blocker_actions(monkeypatch):
    profile = SimpleNamespace(
        financial_readiness_score=10,
        financial_readiness_level=4,
        legal_employment_score=40,
        legal_employment_level=3,
        active_blockers=[{
            'dimension': 'financial_readiness',
            'what_is_blocked': ['paid_development'],
        }],
    )

    class Query:
        def filter_by(self, **_filters):
            return self

        def first(self):
            return profile

    class FounderReadinessProfile:
        query = Query()

    monkeypatch.setattr(
        'src.models.founder_profile.FounderReadinessProfile',
        FounderReadinessProfile,
    )

    state = LowScoreCommunicationService._get_phase1_state(42)

    assert state['scores']['financial_readiness'] == 10
    assert state['levels']['financial_readiness'] == 4
    assert state['levels']['legal_regulatory'] == 3
    assert state['blocked_actions']['financial_readiness'] == ['paid_development']


def test_hard_blocker_message_uses_the_canonical_status_label():
    message = LowScoreCommunicationService().format_blocker(
        'financial_readiness',
        'Runway is below the configured hard-block threshold.',
        'Review the financial readiness plan.',
        allowed_actions=['idea_clarification'],
        blocked_actions=['paid_development'],
        level=5,
    )

    assert message['status_label'] == 'Hard Stop'
    assert message['blocked_action'] == ['paid_development']
    assert message['allowed_path'] == 'The following actions are still available: idea_clarification'


def test_safety_warning_includes_remaining_allowed_actions_without_mutating_state(monkeypatch):
    warning = {
        'code': 'DO_NOT_BUILD_PRODUCT_YET',
        'activity': 'product_build',
        'severity': 'HIGH',
        'reason': 'Market evidence is not validated.',
        'depends_on': ['phase_3'],
        'cleared_by': 'Add direct customer evidence.',
    }
    monkeypatch.setattr(
        'src.services.venture_state_service.VentureStateService.get_or_compute',
        lambda _service, _user_id: {'not_ready_for': [warning]},
    )

    result = VentureSafetyGuidanceService().get_warnings(42)
    returned_warning = result['warnings'][0]

    assert result['count'] == 1
    assert returned_warning['allowed_actions'] == [
        'Conduct customer discovery and low-cost manual validation.',
    ]
    assert {
        'code', 'severity', 'reason', 'blocks', 'allowed_actions', 'unlock_condition',
    } <= returned_warning.keys()
    assert returned_warning['blocks'] == ['product_build']
    assert returned_warning['unlock_condition'] == 'Add direct customer evidence.'
    assert 'do not bypass' in returned_warning['allowed_actions_note']
    assert 'allowed_actions' not in warning


def test_unknown_safety_warning_fails_closed_about_what_remains_allowed(monkeypatch):
    monkeypatch.setattr(
        'src.services.venture_state_service.VentureStateService.get_or_compute',
        lambda _service, _user_id: {'not_ready_for': [{'code': 'FUTURE_WARNING'}]},
    )

    warning = VentureSafetyGuidanceService().get_warnings(42)['warnings'][0]

    assert warning['allowed_actions'] == [
        'No additional action is pre-approved by this warning; continue only with steps whose own phase, consent, and safety gates are satisfied.',
    ]
    assert warning['blocks'] == []
    assert warning['unlock_condition'] is None
