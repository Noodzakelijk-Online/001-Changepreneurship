"""
Actions API ΓÇö Sprint 4 (S4-03)
==================================
Endpoints:
  GET  /api/v1/actions/pending          ΓÇö list pending actions requiring approval
  GET  /api/v1/actions/history          ΓÇö user's action history
  POST /api/v1/actions/propose          ΓÇö propose a new action
  POST /api/v1/actions/<id>/approve     ΓÇö user approves an action
  POST /api/v1/actions/<id>/reject      ΓÇö user rejects an action
  POST /api/v1/actions/<id>/cancel      ΓÇö user cancels an action
  POST /api/v1/actions/<id>/outcome     ΓÇö record outcome of executed action
  GET  /api/v1/actions/mentors          ΓÇö search mentors (MicroMentor)
  POST /api/v1/actions/outreach/draft   ΓÇö draft outreach message
"""
import logging

from flask import Blueprint, request, jsonify

from src.services.user_action_service import UserActionService
from src.services.micromentor_integration import MicroMentorIntegration
from src.services.action_queue_worker import ActionQueueWorker
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

actions_bp = Blueprint('actions', __name__)

_action_service = UserActionService()
_mentor_integration = MicroMentorIntegration()
_queue_worker = ActionQueueWorker()


# ---------------------------------------------------------------------------
# GET /api/v1/actions/pending
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/pending', methods=['GET'])
@limiter.limit('600 per hour')
def get_pending_actions():
    """List actions awaiting user approval."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    pending = _action_service.get_pending_actions(user.id)
    return jsonify({'pending': pending, 'count': len(pending)}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/actions/history
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/history', methods=['GET'])
@limiter.limit('30 per hour')
def get_action_history():
    """Return recent action history."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    limit = min(int(request.args.get('limit', 20)), 100)
    history = _action_service.get_action_history(user.id, limit=limit)
    return jsonify({'history': history}), 200


# ---------------------------------------------------------------------------
# POST /api/v1/actions/propose
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/propose', methods=['POST'])
@limiter.limit('20 per hour')
def propose_action():
    """Propose a new action."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True) or {}
    action_type = data.get('action_type')
    action_data = data.get('action_data', {})
    rationale = data.get('rationale', '')
    external_platform = data.get('external_platform')

    if not action_type:
        return jsonify({'error': 'action_type is required'}), 400

    try:
        action = _action_service.propose_action(
            user_id=user.id,
            action_type=action_type,
            action_data=action_data,
            rationale=rationale,
            external_platform=external_platform,
        )
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 409

    # If auto-approved and has platform, enqueue
    if action.approval_status == 'APPROVED':
        _queue_worker.enqueue(action.id)

    return jsonify({'action': action.to_dict()}), 201


# ---------------------------------------------------------------------------
# POST /api/v1/actions/<id>/approve
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/<int:action_id>/approve', methods=['POST'])
@limiter.limit('30 per hour')
def approve_action(action_id):
    """User approves a pending action."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        action = _action_service.approve_action(
            action_id=action_id,
            user_id=user.id,
            actor=f'user:{user.id}',
        )
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

    # Enqueue for execution
    _queue_worker.enqueue(action.id)

    return jsonify({'action': action.to_dict(), 'queued': True}), 200


# ---------------------------------------------------------------------------
# POST /api/v1/actions/<id>/reject
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/<int:action_id>/reject', methods=['POST'])
@limiter.limit('30 per hour')
def reject_action(action_id):
    """User rejects a pending action."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True) or {}
    reason = data.get('reason', '')

    try:
        action = _action_service.reject_action(
            action_id=action_id,
            user_id=user.id,
            reason=reason,
            actor=f'user:{user.id}',
        )
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

    return jsonify({'action': action.to_dict()}), 200


# ---------------------------------------------------------------------------
# POST /api/v1/actions/<id>/cancel
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/<int:action_id>/cancel', methods=['POST'])
@limiter.limit('20 per hour')
def cancel_action(action_id):
    """User cancels a pending or approved action."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True) or {}
    reason = data.get('reason', '')

    try:
        action = _action_service.cancel_action(
            action_id=action_id,
            user_id=user.id,
            reason=reason,
        )
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

    return jsonify({'action': action.to_dict()}), 200


# ---------------------------------------------------------------------------
# POST /api/v1/actions/<id>/outcome
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/<int:action_id>/outcome', methods=['POST'])
@limiter.limit('30 per hour')
def record_outcome(action_id):
    """Record what actually happened after execution."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True) or {}
    outcome = data.get('outcome')
    if not outcome:
        return jsonify({'error': 'outcome is required'}), 400

    # Verify ownership
    from src.models.user_action import UserAction
    action = UserAction.query.filter_by(id=action_id, user_id=user.id).first()
    if not action:
        return jsonify({'error': 'Action not found'}), 404

    try:
        action = _action_service.record_outcome(
            action_id=action_id,
            outcome=outcome,
            outcome_data=data.get('outcome_data'),
        )
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

    # Sprint E6: If evidence_type provided and outcome is positive, persist evidence
    evidence_created = None
    outcome_result = outcome.get('result', '') if isinstance(outcome, dict) else str(outcome)
    evidence_type = data.get('evidence_type', '').strip()
    outcome_summary = data.get('outcome_summary', '').strip()

    if evidence_type and outcome_result in ('SUCCESS', 'PARTIAL'):
        try:
            from src.models.ecosystem import EvidenceLedgerEntry
            from src.models.assessment import db
            from datetime import date
            description = outcome_summary or f'Outcome recorded from action: {action.action_type}'
            entry = EvidenceLedgerEntry(
                user_id=user.id,
                evidence_type=evidence_type,
                strength='DIRECT',
                description=description,
                collected_at=date.today(),
            )
            db.session.add(entry)
            db.session.commit()
            evidence_created = entry.to_dict()
        except Exception:
            logger.warning('[Actions] could not create evidence from outcome for user_id=%d', user.id)

    # Sprint E6: trigger venture state refresh (non-blocking)
    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    return jsonify({
        'action': action.to_dict(),
        'evidence_created': evidence_created,
        'venture_state_refreshed': True,
    }), 200


# ---------------------------------------------------------------------------
# GET /api/v1/actions/recommended  — Sprint E6
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/recommended', methods=['GET'])
@limiter.limit('60 per hour')
def get_recommended_actions():
    """Return prioritised action recommendations based on current venture state."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.services.action_recommendation_service import ActionRecommendationService
        recommendations = ActionRecommendationService().get_recommendations(user.id)
    except Exception:
        logger.exception('[Actions] get_recommended failed user_id=%d', user.id)
        recommendations = []

    return jsonify({'recommendations': recommendations, 'count': len(recommendations)}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/actions/mentors
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/mentors', methods=['GET'])
@limiter.limit('20 per hour')
def search_mentors():
    """Search MicroMentor for matching mentors (AUTO_APPROVE, read-only)."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    # Parse expertise from either ?expertise= list or ?q= free-text query
    expertise = request.args.getlist('expertise')
    if not expertise:
        q = request.args.get('q', '').strip()
        if q:
            # Split comma/semicolon-separated free-text into tags
            import re
            expertise = [t.strip() for t in re.split(r'[,;]+', q) if t.strip()]
    expertise = expertise or ['entrepreneurship']
    location = request.args.get('location')

    # Propose as AUTO_APPROVE action
    action_created = False
    try:
        _action_service.propose_action(
            user_id=user.id,
            action_type='SEARCH_MENTORS',
            action_data={'expertise': expertise, 'location': location},
        )
        action_created = True
    except ValueError:
        pass  # Duplicate is fine ΓÇö search again anyway

    try:
        mentors = _mentor_integration.search_mentors(expertise, location=location)
    except RuntimeError as exc:
        return jsonify({
            'mentors': [],
            'action_created': action_created,
            'expertise_searched': expertise,
            'integration_available': False,
            'message': 'Mentor search is not available. MicroMentor integration is not configured.',
            'error': str(exc),
        }), 200  # 200 so frontend handles it gracefully (Sprint P3)

    return jsonify({
        'mentors': [
            {
                'id': m.id,
                'name': m.name,
                'expertise': m.expertise,
                'location': m.location,
                'bio': m.bio,
                'availability': m.availability,
                'match_score': m.match_score,
            }
            for m in mentors
        ],
        'action_created': action_created,
        'expertise_searched': expertise,
        'integration_available': True,
    }), 200


# ---------------------------------------------------------------------------
# POST /api/v1/actions/outreach/draft
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/outreach/draft', methods=['POST'])
@limiter.limit('10 per hour')
def draft_outreach():
    """Draft a mentor outreach message (AUTO_APPROVE ΓÇö draft, not sent)."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True) or {}
    mentor_data = data.get('mentor', {})
    founder_context = data.get('founder_context', {})

    if not mentor_data:
        return jsonify({'error': 'mentor object required'}), 400

    from src.services.micromentor_integration import MentorProfile
    mentor = MentorProfile(
        id=mentor_data.get('id', 'unknown'),
        name=mentor_data.get('name', 'Mentor'),
        expertise=mentor_data.get('expertise', []),
        location=mentor_data.get('location', 'Remote'),
        bio=mentor_data.get('bio', ''),
        availability=mentor_data.get('availability', 'Available'),
        match_score=mentor_data.get('match_score', 0.8),
    )
    draft = _mentor_integration.draft_outreach(mentor, founder_context)

    # Propose as draft action
    try:
        action = _action_service.propose_action(
            user_id=user.id,
            action_type='DRAFT_OUTREACH',
            action_data={
                'mentor_id': mentor.id,
                'subject': draft.subject,
                'body_preview': draft.body[:100],
            },
            external_platform='micromentor',
        )
    except ValueError as exc:
        logger.warning("Draft outreach propose failed: %s", exc)
        action = None

    return jsonify({
        'draft': {
            'subject': draft.subject,
            'body': draft.body,
            'mentor_id': draft.mentor_id,
            'platform': draft.platform,
        },
        'action_id': action.id if action else None,
        'requires_approval_to_send': True,
    }), 200
