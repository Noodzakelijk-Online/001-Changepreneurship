"""
Actions API — Sprint 4 (S4-03) + Sprint 1 Execution Spine
==================================
Endpoints:
  GET  /api/v1/actions/pending          — list pending actions requiring approval
  GET  /api/v1/actions/history          — user's action history
  POST /api/v1/actions/propose          — propose a new action
  POST /api/v1/actions/sync-from-state  — Sprint 1: sync ProposedAction from VentureState
  POST /api/v1/actions/<id>/approve     — user approves an action
  POST /api/v1/actions/<id>/execute     — Sprint 1: execute an approved action
  POST /api/v1/actions/<id>/reject      ΓÇö user rejects an action
  POST /api/v1/actions/<id>/cancel      ΓÇö user cancels an action
  POST /api/v1/actions/<id>/outcome     ΓÇö record outcome of executed action
  POST /api/v1/actions/mentors          ΓÇö search mentors (MicroMentor)
  POST /api/v1/actions/outreach/draft   ΓÇö draft outreach message
"""
import logging
import hashlib
import json

from flask import Blueprint, request, jsonify
from werkzeug.exceptions import RequestEntityTooLarge

from src.services.user_action_service import (
    ActionPayloadAcknowledgementError,
    UserFitActionBlocked,
    UserActionService,
)
from src.services.action_venture_binding import ActionVentureBinding, ActionVentureBindingError
from src.services.commitment_gate_service import (
    COMMITMENT_DISCLOSURE_VERSION,
    CommitmentConfirmationRequired,
)
from src.services.micromentor_integration import (
    MicroMentorIntegration,
    MicroMentorUnavailable,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.operator_safety_stop import (
    EXTERNAL_ACTIONS,
    OperatorSafetyStopActive,
    guidance_for,
)
from src.utils.public_error import public_error_message

logger = logging.getLogger(__name__)

actions_bp = Blueprint('actions', __name__)

_action_service = UserActionService()


def _venture_binding_conflict():
    from src.models.assessment import db
    db.session.rollback()
    return jsonify({
        'error': 'The venture linked to this action needs review. Create and approve a new action.',
        'error_code': 'ACTION_VENTURE_BINDING_INVALID',
    }), 409


_mentor_integration = MicroMentorIntegration()
_AMBIGUOUS_DELIVERY_ERRORS = frozenset({
    "resolution must be DELIVERED or NOT_DELIVERED",
    "note must be a string",
    "Ambiguous delivery was already resolved with a different result",
    "Action does not have an unresolved ambiguous delivery",
})
_MAX_EXPERTISE_TAGS = 10
_MAX_EXPERTISE_TAG_LENGTH = 100
_MAX_MENTOR_QUERY_LENGTH = 1_000
_MAX_MENTOR_LOCATION_LENGTH = 100
_MAX_MENTOR_ID_LENGTH = 200
_MAX_MENTOR_NAME_LENGTH = 200
_MAX_MENTOR_BIO_LENGTH = 5_000
_MAX_MENTOR_AVAILABILITY_LENGTH = 200
_MAX_FOUNDER_NAME_LENGTH = 200
_MAX_FOUNDER_ASK_LENGTH = 2_000
_MAX_VENTURE_SUMMARY_LENGTH = 5_000
_MAX_REFERRAL_CONTEXT_LENGTH = 2_000
_MAX_MANUAL_CONFIRMATION_REQUEST_BYTES = 16_384
_MAX_MANUAL_RESULT_SUMMARY_LENGTH = 2_000
_MAX_MANUAL_SENT_AT_LENGTH = 64
_MAX_MANUAL_NOTES_LENGTH = 5_000
_MAX_OUTCOME_SUMMARY_LENGTH = 5_000
_MAX_OUTCOME_FOLLOW_UP_LENGTH = 64
_USER_TYPE_MENTOR_TAGS = {
    'SIDE_HUSTLER': ('small-business', 'customer-acquisition', 'growth'),
    'CAREER_SWITCHER': (
        'career-transition',
        'financial-planning',
        'entrepreneurship',
    ),
    'IMPACT_FOUNDER': ('social-impact', 'nonprofit', 'sustainability'),
    'FAILED_FOUNDER': ('venture-recovery', 'strategy', 'validation'),
    'LOCAL_SERVICE': ('local-business', 'operations', 'customer-acquisition'),
    'DEEP_TECH': ('deep-tech', 'commercialization', 'intellectual-property'),
    'STANDARD': ('entrepreneurship', 'business-strategy'),
}
_BLOCKER_MENTOR_TAGS = (
    (('financial', 'runway', 'cash', 'debt'), 'finance'),
    (('legal', 'regulatory', 'compliance', 'licen'), 'legal'),
    (('market', 'customer', 'demand', 'evidence'), 'market-research'),
    (('technology', 'technical', 'product', 'intellectual property'), 'technology'),
    (('operations', 'feasibility', 'delivery'), 'operations'),
    (('mentor', 'support'), 'mentoring'),
)


def _normalize_expertise_tags(value):
    if value is None:
        return [], None
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return None, 'expertise tags must be an array of strings'
    if len(value) > _MAX_EXPERTISE_TAGS:
        return None, f'expertise tags must contain at most {_MAX_EXPERTISE_TAGS} items'

    normalized = []
    seen = set()
    for tag in value:
        if not isinstance(tag, str):
            return None, 'expertise tags must be an array of strings'
        tag = ' '.join(tag.split())
        if not tag:
            return None, 'expertise tags must not contain empty strings'
        if len(tag) > _MAX_EXPERTISE_TAG_LENGTH:
            return (
                None,
                (
                    'expertise tags must be at most '
                    f'{_MAX_EXPERTISE_TAG_LENGTH} characters'
                ),
            )
        key = tag.casefold()
        if key not in seen:
            seen.add(key)
            normalized.append(tag)
    return normalized, None


def _normalize_bounded_text(
    value,
    *,
    field_name,
    max_length,
    default='',
    required=False,
    single_line=False,
):
    if value is None:
        value = default
    if not isinstance(value, str):
        return None, f'{field_name} must be a string'
    value = ' '.join(value.split()) if single_line else value.strip()
    if required and not value:
        return None, f'{field_name} is required'
    if len(value) > max_length:
        return None, f'{field_name} must be at most {max_length} characters'
    return value, None


def _manual_confirmation_json_object():
    request.max_content_length = _MAX_MANUAL_CONFIRMATION_REQUEST_BYTES
    if (
        request.content_length is not None
        and request.content_length > _MAX_MANUAL_CONFIRMATION_REQUEST_BYTES
    ):
        return None, (jsonify({
            'error': 'Manual confirmation request is too large',
            'error_code': 'MANUAL_CONFIRMATION_REQUEST_TOO_LARGE',
        }), 413)
    try:
        if not request.content_length:
            request.max_content_length = _MAX_MANUAL_CONFIRMATION_REQUEST_BYTES + 1
            body = request.get_data(cache=True)
            if len(body) > _MAX_MANUAL_CONFIRMATION_REQUEST_BYTES:
                return None, (jsonify({
                    'error': 'Manual confirmation request is too large',
                    'error_code': 'MANUAL_CONFIRMATION_REQUEST_TOO_LARGE',
                }), 413)
            request.max_content_length = _MAX_MANUAL_CONFIRMATION_REQUEST_BYTES
        data = request.get_json(silent=True)
    except RequestEntityTooLarge:
        return None, (jsonify({
            'error': 'Manual confirmation request is too large',
            'error_code': 'MANUAL_CONFIRMATION_REQUEST_TOO_LARGE',
        }), 413)
    except RecursionError:
        return None, (jsonify({'error': 'Request body is too deeply nested'}), 400)
    if not isinstance(data, dict):
        return None, (jsonify({'error': 'Request body must be a JSON object'}), 400)
    return data, None


def _normalized_mentor_draft_payload(data):
    mentor_data = data.get('mentor')
    if not isinstance(mentor_data, dict):
        return None, None, 'mentor must be an object'
    founder_context = data.get('founder_context', {})
    if not isinstance(founder_context, dict):
        return None, None, 'founder_context must be an object'

    mentor_fields = {}
    for field_name, max_length, default, required, single_line in (
        ('id', _MAX_MENTOR_ID_LENGTH, '', True, True),
        ('name', _MAX_MENTOR_NAME_LENGTH, '', True, True),
        ('location', _MAX_MENTOR_LOCATION_LENGTH, '', False, True),
        ('bio', _MAX_MENTOR_BIO_LENGTH, '', False, False),
        (
            'availability',
            _MAX_MENTOR_AVAILABILITY_LENGTH,
            '',
            False,
            True,
        ),
    ):
        normalized, error = _normalize_bounded_text(
            mentor_data.get(field_name),
            field_name=f'mentor.{field_name}',
            max_length=max_length,
            default=default,
            required=required,
            single_line=single_line,
        )
        if error:
            return None, None, error
        mentor_fields[field_name] = normalized

    expertise, error = _normalize_expertise_tags(
        mentor_data.get('expertise', [])
    )
    if error:
        return None, None, f'mentor.{error}'
    mentor_fields['expertise'] = expertise

    match_score = mentor_data.get('match_score', 0.0)
    if (
        isinstance(match_score, bool)
        or not isinstance(match_score, (int, float))
        or not 0 <= float(match_score) <= 1
    ):
        return None, None, 'mentor.match_score must be a number from 0 to 1'
    mentor_fields['match_score'] = float(match_score)

    context_fields = {}
    for field_name, max_length, default, single_line in (
        ('founder_name', _MAX_FOUNDER_NAME_LENGTH, 'Founder', True),
        (
            'specific_ask',
            _MAX_FOUNDER_ASK_LENGTH,
            'discuss my venture idea',
            False,
        ),
        (
            'venture_summary',
            _MAX_VENTURE_SUMMARY_LENGTH,
            'an early-stage venture',
            False,
        ),
    ):
        normalized, error = _normalize_bounded_text(
            founder_context.get(field_name),
            field_name=f'founder_context.{field_name}',
            max_length=max_length,
            default=default,
            single_line=single_line,
        )
        if error:
            return None, None, error
        context_fields[field_name] = normalized

    return mentor_fields, context_fields, None


def _derived_mentor_tags(user, state):
    state = state if isinstance(state, dict) else {}
    user_type = state.get('user_type') or getattr(user, 'user_type', None)
    if not isinstance(user_type, str):
        user_type = 'STANDARD'
    tags = list(
        _USER_TYPE_MENTOR_TAGS.get(
            user_type.strip().upper(),
            _USER_TYPE_MENTOR_TAGS['STANDARD'],
        )
    )

    blockers = state.get('blockers')
    if not isinstance(blockers, list):
        blockers = []
    for blocker in blockers[:10]:
        if isinstance(blocker, dict):
            text = ' '.join(
                str(blocker.get(field) or '')
                for field in (
                    'type',
                    'dimension',
                    'what_is_blocked',
                    'unlock_condition',
                )
            ).casefold()
        elif isinstance(blocker, str):
            text = blocker.casefold()
        else:
            continue
        for terms, tag in _BLOCKER_MENTOR_TAGS:
            if any(term in text for term in terms):
                tags.append(tag)

    normalized, _error = _normalize_expertise_tags(tags[:_MAX_EXPERTISE_TAGS])
    return normalized or ['entrepreneurship']


def _action_payload(action, status_code: int = 200, **extra):
    """Return canonical action wrapper plus read-only legacy aliases."""
    action_dict = action.to_dict() if action else None
    payload = {'action': action_dict, **extra}
    if (action is not None and action.workspace_id is not None
        and UserActionService.pending_proposal_needs_refresh(action)):
        payload['renewal_blocked'] = 'WORKSPACE_REVIEW_REQUIRED'
    if action_dict:
        payload.update({
            'id': action_dict.get('id'),
            'approval_status': action_dict.get('approval_status'),
            'status': action_dict.get('approval_status'),
            'action_type': action_dict.get('action_type'),
        })
    return jsonify(payload), status_code


# ---------------------------------------------------------------------------
# GET /api/v1/actions/pending
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/pending', methods=['GET'])
@limiter.limit('600 per hour')
def get_pending_actions():
    """List actions awaiting user approval, plus count of EXECUTED actions awaiting outcome."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.models.user_action import UserAction
    pending = _action_service.get_pending_actions(user.id)
    executed_count = UserAction.query.filter_by(
        user_id=user.id, approval_status='EXECUTED'
    ).count()
    return jsonify({'pending': pending, 'count': len(pending), 'executed_count': executed_count}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/actions/history
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/history', methods=['GET'])
@limiter.limit('30 per hour')
def get_action_history():
    """Return a bounded, searchable page of the caller's action history."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        page = max(int(request.args.get('page', 1)), 1)
    except (TypeError, ValueError):
        page = 1
    per_page_arg = request.args.get('per_page')
    if per_page_arg is None:
        per_page_arg = request.args.get('limit', 20)
    try:
        per_page = min(max(int(per_page_arg), 1), 100)
    except (TypeError, ValueError):
        per_page = 20

    status = (request.args.get('status') or '').upper() or None
    search = (request.args.get('search') or '').strip() or None
    include_pending = request.args.get('include_pending', 'true').lower() not in ('0', 'false')
    history = _action_service.get_action_history(
        user.id,
        page=page,
        per_page=per_page,
        status=status,
        search=search,
        include_pending=include_pending,
        sort=request.args.get('sort', 'newest'),
    )
    return jsonify(history), 200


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
        created = True
    except ActionVentureBindingError:
        return _venture_binding_conflict()
    except UserFitActionBlocked:
        return jsonify({
            'error': 'This action is paused by your current venture guidance.',
            'error_code': 'USER_FIT_ACTION_BLOCKED',
        }), 409
    except ValueError as exc:
        # Idempotent duplicate: return the existing proposed action instead of
        # breaking repeated UI clicks or retrying E2E flows.
        action = _action_service.find_retry_action(user.id, action_type, action_data)
        if not action:
            logger.warning(
                'Action proposal conflict user_id=%s error_type=%s',
                user.id,
                type(exc).__name__,
            )
            return jsonify({
                'error': 'Action could not be proposed',
                'error_code': 'ACTION_PROPOSAL_CONFLICT',
            }), 409
        created = False

    # P1-2: Record TaskRecord PROPOSED (non-blocking)
    try:
        from src.services.vos_record_service import VentureOperatingRecordService
        _vos = VentureOperatingRecordService()
        _v_id = ActionVentureBinding.for_action(action, user.id).venture_id
        _vos.record_action_proposed(user.id, _v_id, action)
    except Exception:
        logger.warning('[Actions] VOS propose wiring failed user_id=%d', user.id)

    return _action_payload(action, 201 if created else 200, duplicate=not created)


# ---------------------------------------------------------------------------
# POST /api/v1/actions/<id>/approve
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/<int:action_id>/approve', methods=['POST'])
@limiter.limit('120 per hour')
def approve_action(action_id):
    """User approves a pending action."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    try:
        action = _action_service.approve_action(
            action_id=action_id,
            user_id=user.id,
            actor=f'user:{user.id}',
            acknowledged_content_hash=data.get('acknowledged_content_hash'),
        )
    except ActionVentureBindingError:
        return _venture_binding_conflict()
    except ActionPayloadAcknowledgementError:
        return jsonify({
            'error': (
                'Review the current email recipient, subject, and message '
                'before approving'
            ),
            'error_code': 'ACTION_PAYLOAD_ACKNOWLEDGEMENT_REQUIRED',
        }), 409
    except CommitmentConfirmationRequired as exc:
        return jsonify({
            'error': 'Confirm this high-consequence decision before approval.',
            'error_code': 'COMMITMENT_CONFIRMATION_REQUIRED',
            'commitment_type': exc.commitment_type,
            'disclosure_version': COMMITMENT_DISCLOSURE_VERSION,
        }), 409
    except UserFitActionBlocked:
        return jsonify({
            'error': 'This action is paused by your current venture guidance.',
            'error_code': 'USER_FIT_ACTION_BLOCKED',
        }), 409
    except ValueError as exc:
        logger.warning(
            'Action approval rejected user_id=%s action_id=%s error_type=%s',
            user.id,
            action_id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Action cannot be approved in its current state',
            'error_code': 'ACTION_APPROVAL_REJECTED',
        }), 400

    # P1-2: Record TaskRecord APPROVED + ApprovalRecord + S5-2 operating plan records (non-blocking)
    _plan_records = None
    try:
        from src.services.vos_record_service import VentureOperatingRecordService
        _vos = VentureOperatingRecordService()
        _v_id = ActionVentureBinding.for_action(action, user.id).venture_id
        _vos.record_action_approved(user.id, _v_id, action)

        # S5-2: For operating plan approvals, create the full set of VOS records.
        if action.action_type in ('APPROVE_OPERATING_MODE', 'CREATE_90_DAY_OPERATING_PLAN'):
            _roadmap_items = (action.action_data or {}).get('roadmap_items') or []
            _mode_id = (action.action_data or {}).get('mode_id') or 'operations'
            _plan_records = _vos.record_operating_plan_approved(
                user.id, _v_id, action, _roadmap_items, _mode_id
            )
    except Exception:
        logger.warning('[Actions] VOS approve wiring failed user_id=%d', user.id)

    # S3-1: Compute visible post-approval state so UI can show exactly what happened.
    _DRAFT_ARTIFACT_TYPES = {
        'DRAFT_DOCUMENT', 'GENERATE_MISSING_DELIVERABLE', 'DRAFT_OUTREACH',
        'DRAFT_FOLLOWUP', 'GENERATE_EXPORT_PACKAGE',
    }
    _PLAN_APPROVAL_TYPES = {
        'CREATE_90_DAY_OPERATING_PLAN', 'APPROVE_OPERATING_MODE',
        'REVIEW_FUNDING_READINESS', 'DOCUMENT_OPERATING_PROCEDURES',
    }
    atype = action.action_type
    if atype in _DRAFT_ARTIFACT_TYPES:
        post_state = {
            'status': 'DRAFT_ARTIFACT_READY',
            'label': 'Draft artifact ready',
            'description': (
                'Your approval triggered content generation. '
                'Review the artifact and approve or revise before using externally.'
            ),
            'next_step': 'Review and approve the generated draft',
            'outcome_url': '/deliverables',
        }
    elif atype in _PLAN_APPROVAL_TYPES:
        post_state = {
            'status': 'PLAN_ACTIVATION_REQUIRED',
            'label': 'Plan activation required',
            'description': (
                'The operating plan action is approved. '
                'Open Post-Journey to activate your 30/60/90-day plan and create operating records.'
            ),
            'next_step': 'Activate operating plan in Post-Journey',
            'outcome_url': '/post-journey',
        }
    elif action.approval_status == 'EXECUTED':
        post_state = {
            'status': 'OUTCOME_RECORDING_REQUIRED',
            'label': 'Outcome recording required',
            'description': 'This action was executed automatically. Record what happened so the platform can update your venture state.',
            'next_step': 'Record the outcome',
            'outcome_url': f'/action-center?action_id={action.id}&tab=outcome',
        }
    else:
        post_state = {
            'status': 'APPROVED_READY_TO_EXECUTE',
            'label': 'Approved — ready to execute',
            'description': 'This action is approved and ready. Click Execute when you are ready to proceed.',
            'next_step': 'Execute the action',
            'outcome_url': f'/action-center?action_id={action.id}',
        }

    extra_kwargs = {'post_approval_state': post_state}
    if _plan_records:
        extra_kwargs['plan_activated'] = _plan_records

    return _action_payload(action, 200, **extra_kwargs)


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
        logger.warning(
            'Action rejection rejected user_id=%s action_id=%s error_type=%s',
            user.id,
            action_id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Action cannot be rejected in its current state',
            'error_code': 'ACTION_REJECTION_REJECTED',
        }), 400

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
        logger.warning(
            'Action cancellation rejected user_id=%s action_id=%s error_type=%s',
            user.id,
            action_id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Action cannot be cancelled in its current state',
            'error_code': 'ACTION_CANCELLATION_REJECTED',
        }), 400

    return jsonify({'action': action.to_dict()}), 200


# ---------------------------------------------------------------------------
# POST /api/v1/actions/<id>/outcome
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/<int:action_id>/outcome', methods=['POST'])
@limiter.limit('120 per hour')
def record_outcome(action_id):
    """
    Record what actually happened after execution.

    S2-4: Automatically creates EvidenceLedgerEntry for semantic outcomes.
    Evidence is linked back to the action via source_action_id.
    VentureState is recomputed after outcome recording.

    Canonical outcome_type → evidence mapping:
      VALIDATED_ASSUMPTION → BEHAVIORAL (customer confirmed an assumption)
      MEETING_BOOKED       → BEHAVIORAL (strong adoption signal)
      REPLIED_POSITIVE     → BEHAVIORAL (positive external signal)
      INSIGHT_COLLECTED    → BELIEF    (useful insight, but not direct validation)
      INVALIDATED_ASSUMPTION → BELIEF  (negative finding — logged as low-confidence evidence)
      SENT / NO_RESPONSE   → no evidence created (not a validation signal)
      REPLIED_NEGATIVE     → no evidence created (but flags possible contradiction)
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    outcome = data.get('outcome')
    if isinstance(outcome, str):
        outcome = outcome.strip()
    if not isinstance(outcome, (dict, str)) or not outcome:
        return jsonify({'error': 'outcome is required'}), 400

    outcome_data = data.get('outcome_data')
    if outcome_data is None:
        outcome_data = {}
    elif not isinstance(outcome_data, dict):
        return jsonify({'error': 'outcome_data must be an object'}), 400
    outcome_data = dict(outcome_data)

    notes, validation_error = _normalize_bounded_text(
        data.get('notes'),
        field_name='notes',
        max_length=_MAX_MANUAL_NOTES_LENGTH,
    )
    if validation_error:
        return jsonify({'error': validation_error}), 400
    if notes and 'notes' not in outcome_data:
        outcome_data = {**outcome_data, 'notes': notes}

    # S2-4 + P3-1: canonical outcome_type vocabulary (all types from CEO doc + legacy compat)
    CANONICAL_OUTCOME_TYPES = {
        # Original S2-4 types
        'SENT', 'REPLIED_POSITIVE', 'REPLIED_NEGATIVE', 'NO_RESPONSE',
        'MEETING_BOOKED', 'INSIGHT_COLLECTED', 'VALIDATED_ASSUMPTION',
        'INVALIDATED_ASSUMPTION',
        'SUCCESS', 'PARTIAL', 'FAILED',   # legacy types also accepted
        # P3-1: additional outcome types from CEO doc
        'REPLIED',                    # generic reply (positive/neutral)
        'BOOKED_MEETING',             # alias for MEETING_BOOKED
        'VALIDATION_SIGNAL_POSITIVE', # customer confirmed signal
        'VALIDATION_SIGNAL_NEGATIVE', # customer rejected/contradicted
        'MENTOR_FOUND',               # mentor relationship established
        'CUSTOMER_INTEREST',          # customer showed interest
        'BLOCKED',                    # action could not proceed
        'USER_ABANDONED',             # user stopped the action
        'UNSAFE_ACTION_AVOIDED',      # safety: AI suggested unsafe action, user stopped it
    }
    raw_outcome_type = data.get('outcome_type')
    if raw_outcome_type is not None and not isinstance(raw_outcome_type, str):
        return jsonify({'error': 'outcome_type must be a string'}), 400
    outcome_type = (raw_outcome_type or '').upper().strip() or None
    if outcome_type and outcome_type not in CANONICAL_OUTCOME_TYPES:
        return jsonify({'error': f'Invalid outcome_type: {outcome_type}'}), 400

    # S2-4 + P3-1: map outcome type → (evidence_strength, auto_evidence_type, creates_evidence)
    # SENT / NO_RESPONSE / BLOCKED / USER_ABANDONED / UNSAFE_ACTION_AVOIDED do NOT create evidence
    # UNSAFE_ACTION_AVOIDED NEVER creates evidence (safety signal — AI must not auto-validate safety)
    _OUTCOME_EVIDENCE_MAP = {
        'VALIDATED_ASSUMPTION':     ('BEHAVIORAL', 'validated_assumption',    True),
        'MEETING_BOOKED':           ('BEHAVIORAL', 'customer_meeting',        True),
        'BOOKED_MEETING':           ('BEHAVIORAL', 'customer_meeting',        True),
        'REPLIED_POSITIVE':         ('BEHAVIORAL', 'customer_reply',          True),
        'REPLIED':                  ('BEHAVIORAL', 'customer_reply',          True),
        'INSIGHT_COLLECTED':        ('BELIEF',     'customer_insight',        True),
        'INVALIDATED_ASSUMPTION':   ('BELIEF',     'invalidated_assumption',  True),
        'VALIDATION_SIGNAL_POSITIVE': ('BEHAVIORAL', 'validation_signal',     True),
        'VALIDATION_SIGNAL_NEGATIVE': ('BELIEF',   'validation_signal_neg',   True),
        'MENTOR_FOUND':             ('BEHAVIORAL', 'mentor_relationship',     True),
        'CUSTOMER_INTEREST':        ('BEHAVIORAL', 'customer_interest',       True),
        # Legacy
        'SUCCESS':                  ('BEHAVIORAL', 'action_outcome',          True),
        'PARTIAL':                  ('BELIEF',     'action_outcome',          True),
    }
    outcome_evidence_cfg = _OUTCOME_EVIDENCE_MAP.get(outcome_type, (None, None, False))
    auto_strength, auto_evidence_type, should_create_evidence = outcome_evidence_cfg

    caller_evidence_type, validation_error = _normalize_bounded_text(
        data.get('evidence_type'),
        field_name='evidence_type',
        max_length=50,
    )
    if validation_error:
        return jsonify({'error': validation_error}), 400

    raw_strength = data.get('evidence_strength')
    if raw_strength is not None and not isinstance(raw_strength, str):
        return jsonify({'error': 'evidence_strength must be a string'}), 400
    caller_strength = (raw_strength or '').upper().strip()
    valid_strengths = {
        'BELIEF', 'OPINION', 'DESK_RESEARCH', 'AI_RESEARCH',
        'INDIRECT', 'DIRECT', 'BEHAVIORAL',
    }
    if caller_strength and caller_strength not in valid_strengths:
        return jsonify({'error': 'Invalid evidence_strength'}), 400

    outcome_summary, validation_error = _normalize_bounded_text(
        data.get('outcome_summary'),
        field_name='outcome_summary',
        max_length=_MAX_OUTCOME_SUMMARY_LENGTH,
    )
    if validation_error:
        return jsonify({'error': validation_error}), 400

    nested_next_follow_up_at = outcome_data.pop('next_follow_up_at', None)
    raw_next_follow_up_at = (
        data['next_follow_up_at']
        if 'next_follow_up_at' in data
        else nested_next_follow_up_at
    )
    next_follow_up_at, validation_error = _normalize_bounded_text(
        raw_next_follow_up_at,
        field_name='next_follow_up_at',
        max_length=_MAX_OUTCOME_FOLLOW_UP_LENGTH,
    )
    if validation_error:
        return jsonify({'error': validation_error}), 400
    next_follow_up_at = next_follow_up_at or None
    if next_follow_up_at:
        outcome_data['next_follow_up_at'] = next_follow_up_at

    # Lock the stable owner row before any dependent action row. Account
    # erasure takes the same owner-first order; keeping the order here avoids
    # a PostgreSQL deadlock between outcome recording and privacy deletion.
    from src.models.assessment import db, lock_user_rows_for_update
    lock_user_rows_for_update({user.id})

    # Verify ownership and serialize competing outcome requests.
    from src.models.user_action import UserAction
    action = (
        UserAction.query
        .filter_by(id=action_id, user_id=user.id)
        .with_for_update()
        .first()
    )
    if not action:
        return jsonify({'error': 'Action not found'}), 404

    if action.approval_status != 'EXECUTED':
        current_status = action.approval_status
        db.session.rollback()
        logger.warning(
            'Action outcome rejected user_id=%s action_id=%s status=%s',
            user.id,
            action_id,
            current_status,
        )
        return jsonify({
            'error': 'Action outcome cannot be recorded in its current state',
            'error_code': 'ACTION_OUTCOME_REJECTED',
        }), 400

    evidence_created = None
    final_evidence_type = caller_evidence_type or auto_evidence_type
    final_strength = caller_strength or auto_strength

    try:
        from datetime import date

        from src.models.ecosystem import EvidenceLedgerEntry
        from src.services.evidence_analysis_service import EvidenceAnalysisService
        from src.services.vos_record_service import VentureOperatingRecordService

        _venture_id = ActionVentureBinding.for_action(
            action, user.id, require_legacy_evidence=True,
        ).venture_id
        action = _action_service.record_outcome(
            action_id=action_id,
            outcome=outcome,
            outcome_data=outcome_data,
            commit=False,
        )
        action.outcome_type = outcome_type
        if outcome_summary:
            action.outcome_summary = outcome_summary

        _vos = VentureOperatingRecordService()
        _ev_id = None
        _src_ver = None  # source_version not critical here

        if should_create_evidence and final_evidence_type:
            description = (
                outcome_summary
                or f'{outcome_type}: {action.action_type} — {action.rationale or "outcome recorded"}'
            )[:500]
            decision_impact_note = None
            changes_decision = None
            if outcome_type in (
                'INVALIDATED_ASSUMPTION',
                'VALIDATION_SIGNAL_NEGATIVE',
            ):
                decision_impact_note = (
                    'Assumption was invalidated by real-world testing — '
                    'consider revising venture hypothesis.'
                )
                changes_decision = True

            entry = EvidenceLedgerEntry(
                user_id=user.id,
                venture_id=_venture_id,
                evidence_type=final_evidence_type,
                strength=final_strength,
                description=description,
                collected_at=date.today(),
                stale_at=EvidenceAnalysisService.compute_stale_at(
                    final_evidence_type,
                    date.today(),
                ),
                source_action_id=action.id,
                decision_impact_note=decision_impact_note,
                changes_decision=changes_decision,
            )
            db.session.add(entry)
            db.session.flush()
            _ev_id = entry.id
            evidence_created = entry.to_dict()

        if outcome_type in ('VALIDATED_ASSUMPTION', 'INVALIDATED_ASSUMPTION',
                            'VALIDATION_SIGNAL_POSITIVE', 'VALIDATION_SIGNAL_NEGATIVE'):
            finalized_assumption = _vos.record_assumption_from_outcome(
                user.id,
                _venture_id,
                action,
                outcome_type,
                _ev_id,
                _src_ver,
                commit=False,
            )
            _vos.record_decision_from_outcome(
                user.id,
                _venture_id,
                action,
                outcome_type,
                _ev_id,
                _src_ver,
                finalized_assumption=finalized_assumption,
                commit=False,
            )
        if outcome_type in ('SENT', 'REPLIED_POSITIVE', 'REPLIED', 'REPLIED_NEGATIVE',
                            'NO_RESPONSE', 'MEETING_BOOKED', 'BOOKED_MEETING'):
            _vos.record_outreach_from_outcome(
                user.id,
                _venture_id,
                action,
                outcome_type,
                _ev_id,
                _src_ver,
                commit=False,
            )
        if should_create_evidence:
            _vos.record_metric_event(
                user.id, _venture_id,
                metric_type='OUTCOME_WITH_EVIDENCE',
                metric_value=1.0,
                event_source=outcome_type,
                source_action_id=action.id,
                source_evidence_id=_ev_id,
                phase=getattr(action, 'phase_id', None),
                commit=False,
            )
        if outcome_type == 'UNSAFE_ACTION_AVOIDED':
            _vos.record_metric_event(
                user.id, _venture_id,
                metric_type='UNSAFE_ACTION_AVOIDED',
                metric_value=1.0,
                event_source=outcome_type,
                source_action_id=action.id,
                phase=getattr(action, 'phase_id', None),
                commit=False,
            )
        if outcome_type in ('BLOCKED', 'USER_ABANDONED'):
            _vos.record_metric_event(
                user.id, _venture_id,
                metric_type=outcome_type,
                metric_value=1.0,
                event_source=outcome_type,
                source_action_id=action.id,
                phase=getattr(action, 'phase_id', None),
                commit=False,
            )

        db.session.commit()
    except ActionVentureBindingError:
        return _venture_binding_conflict()
    except Exception as exc:
        db.session.rollback()
        logger.error(
            'Action outcome transaction failed user_id=%s action_id=%s error_type=%s',
            user.id,
            action_id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Action outcome could not be saved',
            'error_code': 'ACTION_OUTCOME_PERSISTENCE_FAILED',
        }), 500

    _action_service._emit_lifecycle_notification(
        action,
        'OUTCOME_RECORDED',
        'Action outcome recorded',
        'The outcome for {action} has been recorded.',
    )

    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception as exc:
        logger.warning(
            'Action outcome state refresh could not start user_id=%s error_type=%s',
            user.id,
            type(exc).__name__,
        )

    return jsonify({
        'action': action.to_dict(),
        'evidence_created': evidence_created,
        'venture_state_refreshed': True,
        # S2-4: explicit reporting of what happened
        'outcome_type': outcome_type,
        'evidence_auto_created': evidence_created is not None and not caller_evidence_type,
        # P3-1: additional fields
        'action_id': action.id,
        'outcome_notes': outcome_summary or None,
        'next_follow_up_at': next_follow_up_at,
        'recorded_at': action.outcome_recorded_at.isoformat() if action.outcome_recorded_at else None,
        'metric_impact': 'EVIDENCE_CREATED' if should_create_evidence and evidence_created else (
            outcome_type if outcome_type in ('UNSAFE_ACTION_AVOIDED', 'BLOCKED', 'USER_ABANDONED') else None
        ),
    }), 200


# ---------------------------------------------------------------------------
# POST /api/v1/actions/sync-from-state  — Sprint 1
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/sync-from-state', methods=['POST'])
@limiter.limit('120 per hour')
def sync_from_venture_state():
    """
    Create (or reuse) a ProposedAction from the current VentureState.next_required_action.

    If an open action exists for the same (user, phase_id, action_type) with the
    same source_version → return it (idempotent, no duplicate).
    If source_version changed → mark old action STALE, create fresh one.
    If none exists → create new.

    Returns: { action: {...}, created: bool, stale_replaced: bool }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.models.assessment import db, lock_user_rows_for_update
        from src.services.venture_state_service import VentureStateService
        from src.models.user_action import UserAction

        vs_svc = VentureStateService()
        state = vs_svc.get_or_compute(user.id)
        if not state:
            return jsonify({'error': 'Venture state not available yet'}), 422

        # Post-journey actions must use the live PostJourneyDecisionService
        # contract, not a potentially cached VentureState snapshot. Otherwise
        # the Action Center can keep serving an old 90-day plan after the
        # roadmap/action schema changes.
        phase_gates_for_sync = state.get('phase_gates') or {}
        validated_count_for_sync = sum(
            1 for gate in phase_gates_for_sync.values()
            if (gate or {}).get('status') == 'VALIDATED_COMPLETE'
        )
        if (
            state.get('journey_stage') == 'POST_JOURNEY'
            or state.get('validated_count') == 7
            or validated_count_for_sync >= 7
        ):
            try:
                from src.services.post_journey_decision_service import PostJourneyDecisionService
                decision = PostJourneyDecisionService().compute(user.id, state=state)
                if decision.get('journey_stage') == 'POST_JOURNEY':
                    state = {**state, **decision}
            except Exception:
                logger.warning('[Actions] post-journey decision refresh failed during sync user_id=%d', user.id)

        nra = state.get('next_required_action')
        if state.get('journey_stage') == 'POST_JOURNEY':
            nra = state.get('next_responsible_action') or nra
        if not nra:
            return jsonify({'error': 'No next required action found in venture state'}), 404

        action_type = nra.get('type', 'VALIDATE_PHASE')
        phase_id = nra.get('phase_id') or nra.get('phase')
        scope_data = {'venture_id': state['venture_id']} if state.get('venture_id') is not None else {}
        binding = ActionVentureBinding.from_data(user.id, scope_data)
        base_source_version = (state.get('source_version') or {}).get('inputs_hash')
        action_contract_version = 'post_journey_action_contract_v3' if state.get('journey_stage') == 'POST_JOURNEY' else 'action_contract_v2'
        source_version = hashlib.sha256(json.dumps({
            'inputs_hash': base_source_version,
            'contract': action_contract_version,
            'venture_id': binding.venture_id,
        }, sort_keys=True).encode('utf-8')).hexdigest()
        rationale = nra.get('message', 'Action required by your venture state.')

        # S2-2: Map VentureState action types → canonical CEO-doc UserAction types.
        # Each type must match the *actual* problem, not collapse everything into outreach.
        _TYPE_MAP = {
            # User must talk to real customers → requires approval (could send messages)
            'VALIDATE_PHASE':        'VALIDATION_OUTREACH',
            'ADD_EVIDENCE':          'ADD_REQUIRED_EVIDENCE',
            'ADD_DIRECT_EVIDENCE':   'ADD_REQUIRED_EVIDENCE',
            # User must resolve a hard blocker internally
            'RESOLVE_BLOCKER':       'RESOLVE_BLOCKER',
            # User is continuing or starting an in-progress phase (internal, no send)
            'CONTINUE_PHASE':        'CONTINUE_PHASE',
            'START_PHASE':           'CONTINUE_PHASE',
            # P0: post-journey action types pass through as-is
            'CREATE_90_DAY_OPERATING_PLAN':  'CREATE_90_DAY_OPERATING_PLAN',
            'APPROVE_OPERATING_MODE':        'APPROVE_OPERATING_MODE',
            'DOCUMENT_OPERATING_PROCEDURES': 'DOCUMENT_OPERATING_PROCEDURES',
            'REVIEW_FUNDING_READINESS':      'REVIEW_FUNDING_READINESS',
            'DEFINE_PIVOT_HYPOTHESIS':       'DEFINE_PIVOT_HYPOTHESIS',
            'REVIEW_CLOSURE_OR_PIVOT':       'REVIEW_CLOSURE_OR_PIVOT',
            'SCHEDULE_ACCOUNTABILITY_CHECKIN': 'SCHEDULE_ACCOUNTABILITY_CHECKIN',
            'GENERATE_EXPORT_PACKAGE':       'GENERATE_EXPORT_PACKAGE',
            'PREPARE_MENTOR_OUTREACH':       'PREPARE_MENTOR_OUTREACH',
            'REGENERATE_PHASE7_REPORT':      'REGENERATE_PHASE7_REPORT',
            # Legacy / fallback
            'SUBMIT':                'VALIDATION_OUTREACH',
        }
        canonical_type = _TYPE_MAP.get(action_type, action_type if action_type else 'VALIDATION_OUTREACH')

        # Build a human-readable title that reflects the canonical type
        _TITLE_MAP = {
            'VALIDATION_OUTREACH':    f"Validate Phase {nra.get('phase', '')}: talk to customers",
            'ADD_REQUIRED_EVIDENCE':  f"Add required evidence for Phase {nra.get('phase', '')}",
            'RESOLVE_BLOCKER':        f"Resolve blocker blocking Phase {nra.get('phase', '')}",
            'CONTINUE_PHASE':         f"Continue Phase {nra.get('phase', '')}: {nra.get('message', '')}",
            # P0 post-journey
            'CREATE_90_DAY_OPERATING_PLAN':    nra.get('title') or 'Approve your 90-day operating plan',
            'APPROVE_OPERATING_MODE':          nra.get('title') or 'Choose and approve your operating mode',
            'DOCUMENT_OPERATING_PROCEDURES':   nra.get('title') or 'Document your operating procedures',
            'REVIEW_FUNDING_READINESS':        nra.get('title') or 'Review your funding readiness',
            'DEFINE_PIVOT_HYPOTHESIS':         nra.get('title') or 'Define your pivot hypothesis',
            'REVIEW_CLOSURE_OR_PIVOT':         nra.get('title') or 'Review closure or pivot options',
            'SCHEDULE_ACCOUNTABILITY_CHECKIN': nra.get('title') or 'Schedule accountability check-in',
            'GENERATE_EXPORT_PACKAGE':         nra.get('title') or 'Generate venture export package',
            'PREPARE_MENTOR_OUTREACH':         nra.get('title') or 'Prepare mentor outreach',
            'REGENERATE_PHASE7_REPORT':        nra.get('title') or 'Regenerate Phase 7 report',
        }
        title = _TITLE_MAP.get(canonical_type) or rationale[:100]

        # Build once so ambiguity checks use the ordinary proposal-retry identity.
        action_data = {
            **scope_data,
            'phase_id': phase_id,
            'derived_from_venture_state': True,
            'vs_action_type': action_type,
            'journey_stage': state.get('journey_stage'),
            'nra': nra,
            'title': title,
            'description': nra.get('description') or nra.get('message') or rationale,
            'why_now': nra.get('why_now') or nra.get('reason') or rationale,
            'expected_effect': nra.get('expected_effect') or nra.get('expected_outcome'),
            'url': nra.get('url'),
            'priority': nra.get('priority'),
            'recommended_mode': state.get('recommended_mode') or nra.get('recommended_mode'),
            'mode_label': state.get('mode_label'),
            'graduation_status': state.get('graduation_status'),
            'phase7_decision': state.get('phase7_decision'),
            'next_30_60_90': state.get('next_30_60_90'),
            'evidence_basis': state.get('evidence_basis') or [],
            'risk_basis': state.get('risk_basis') or [],
        }

        # Serialize against ordinary proposals/approval/erasure on the owner,
        # then refresh the dependent action after its row lock is acquired.
        if not lock_user_rows_for_update([user.id]):
            db.session.rollback()
            return jsonify({'error': 'Action owner is no longer available'}), 409

        # A newer personal duplicate cannot hide an older peer-review hold.
        # Resolve scope explicitly: malformed/unknown binding is a conflict,
        # not proof that the workspace work belongs to another venture.
        workspace_pending = UserAction.query.filter(
            UserAction.user_id == user.id, UserAction.phase_id == phase_id,
            UserAction.action_type == canonical_type,
            UserAction.approval_status.in_(('PROPOSED', 'REVIEWED')),
            UserAction.workspace_id.is_not(None),
        ).order_by(UserAction.proposed_at.desc(), UserAction.id.desc()).populate_existing().with_for_update()
        for candidate in workspace_pending.yield_per(100):
            if ActionVentureBinding.from_data(user.id, candidate.action_data).venture_id == binding.venture_id:
                return _action_payload(candidate, created=False, stale_replaced=False,
                    renewal_blocked='WORKSPACE_REVIEW_REQUIRED')

        execution_hold = _action_service.find_sync_execution_hold(
            user.id, phase_id, canonical_type, binding.venture_id,
        )
        if execution_hold is not None:
            return _action_payload(execution_hold, created=False, stale_replaced=False,
                renewal_blocked='ACTION_RESOLUTION_REQUIRED',
                source_refresh_required=bool(execution_hold.is_stale
                    or execution_hold.source_version != source_version))

        ambiguous_retry = _action_service.find_unresolved_delivery_retry(user.id, canonical_type, action_data)
        if ambiguous_retry is not None:
            if ActionVentureBinding.from_data(user.id, ambiguous_retry.action_data).venture_id != binding.venture_id:
                raise ActionVentureBindingError()
            return _action_payload(ambiguous_retry, created=False, stale_replaced=False,
                renewal_blocked='AMBIGUOUS_DELIVERY_REQUIRES_RESOLUTION',
                source_refresh_required=bool(ambiguous_retry.is_stale
                    or ambiguous_retry.source_version != source_version))

        # Check for existing open action with same phase_id + canonical_type
        # REVIEWED is read-only legacy compatibility, never a newly created state.
        open_statuses = ('PROPOSED', 'REVIEWED', 'APPROVED', 'EXECUTING', 'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'STALE')
        existing_candidates = UserAction.query.filter(
            UserAction.user_id == user.id,
            UserAction.phase_id == phase_id,
            UserAction.action_type == canonical_type,
            UserAction.approval_status.in_(open_statuses),
            # Matching workspace pending rows returned above. Proven different
            # venture work must remain untouched rather than being retired.
            (UserAction.workspace_id.is_(None)
                | UserAction.approval_status.not_in(('PROPOSED', 'REVIEWED'))),
        ).order_by(UserAction.proposed_at.desc(), UserAction.id.desc()).populate_existing().with_for_update()
        existing = None
        for candidate in existing_candidates.yield_per(100):
            if ActionVentureBinding.from_data(user.id, candidate.action_data).venture_id == binding.venture_id:
                existing = candidate
                break

        stale_replaced = False
        created = True

        if existing:
            existing_data = existing.action_data or {}
            existing_plan = existing_data.get('next_30_60_90') or {}
            post_journey_plan_missing = (
                state.get('journey_stage') == 'POST_JOURNEY'
                and not (existing_plan.get('total_items') or existing_plan.get('days_0_30'))
            )
            proposal_needs_refresh = UserActionService.pending_proposal_needs_refresh(existing)
            if (existing.source_version == source_version and not existing.is_stale
                and existing.approval_status != 'STALE' and not proposal_needs_refresh
                and not post_journey_plan_missing):
                # Idempotent: same venture state version, return as-is
                return jsonify({'action': existing.to_dict(), 'created': False, 'stale_replaced': False}), 200
            else:
                # Source version changed — mark old one stale via transition() to maintain audit trail
                if existing.approval_status not in ('STALE',) and existing.can_transition_to('STALE'):
                    inputs_changed = existing.source_version != source_version or post_journey_plan_missing
                    existing.is_stale = bool(existing.is_stale or inputs_changed)
                    existing.transition('STALE', actor='system', data={
                        'reason': 'proposal_review_expired' if proposal_needs_refresh and not existing.is_stale
                            else 'venture_state_version_changed',
                        'old_source_version': existing.source_version,
                        'new_source_version': source_version,
                    })
                    # Retire and replace atomically; insertion failure must not
                    # commit retirement without a replacement proposal.
                stale_replaced = True
                created = True

        # Create the new canonical action from the checked snapshot.
        new_action = UserAction(
            user_id=user.id,
            action_type=canonical_type,
            title=title,
            rationale=rationale,
            action_data=action_data,
            content_hash=UserAction.compute_content_hash(canonical_type, action_data),
            phase_id=phase_id,
            source=nra.get('source') or 'venture_state',
            source_version=source_version,
            is_stale=False,
            approval_status='PROPOSED',
            expires_at=UserActionService.pending_review_deadline(),
            audit_trail=[{
                'event': 'PROPOSED',
                'source': nra.get('source') or 'venture_state',
                'source_version': source_version,
                'phase_id': phase_id,
            }],
        )
        db.session.add(new_action)
        db.session.commit()

        return jsonify({
            'action': new_action.to_dict(),
            'created': created,
            'stale_replaced': stale_replaced,
        }), 201 if created else 200

    except ActionVentureBindingError:
        return _venture_binding_conflict()
    except Exception as exc:
        db.session.rollback()
        logger.error(
            '[Actions] sync_from_venture_state failed user_id=%s error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Could not sync action from venture state',
            'error_code': 'ACTION_SYNC_FAILED',
        }), 500


# ---------------------------------------------------------------------------
# POST /api/v1/actions/<id>/execute  — P0-1 (thin controller)
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/<int:action_id>/execute', methods=['POST'])
@limiter.limit('120 per hour')
def execute_action(action_id):
    """
    P0-1: Thin controller — delegates all lifecycle mutation to UserActionService.

    P0-2: SEND_VALIDATION_OUTREACH / VALIDATE_PHASE have no real executor →
    service transitions to MANUAL_SEND_REQUIRED (NOT EXECUTED).
    EXECUTED is only possible via confirm-manual-execution or a real live integration.

    Returns 202 for queued live execution, otherwise 200:
    { action: {...}, artifact: {...} }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.models.assessment import db
    from src.models.user_action import UserAction

    # Pre-check existence for a clean 404 before service call
    action = UserAction.query.filter_by(id=action_id, user_id=user.id).first()
    if not action:
        return jsonify({'error': 'Action not found'}), 404

    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    try:
        result = _action_service.prepare_execution(
            action_id=action_id,
            user_id=user.id,
            acknowledged_content_hash=data.get('acknowledged_content_hash'),
        )

        # P1-2: Record TaskRecord IN_PROGRESS when execution transitions to MANUAL_SEND_REQUIRED
        action_after = UserAction.query.filter_by(id=action_id, user_id=user.id).first()
        if action_after and getattr(action_after, 'approval_status', '') == 'MANUAL_SEND_REQUIRED':
            try:
                from src.services.vos_record_service import VentureOperatingRecordService
                _vos = VentureOperatingRecordService()
                _v_id = ActionVentureBinding.for_action(action_after, user.id).venture_id
                _vos.record_manual_execution_started(user.id, _v_id, action_after)
            except Exception:
                logger.warning('[Actions] VOS execute wiring failed user_id=%d', user.id)

        status_code = 202 if result.get('artifact', {}).get('execution_pending') else 200
        return jsonify(result), status_code
    except ActionVentureBindingError:
        return _venture_binding_conflict()
    except ActionPayloadAcknowledgementError:
        return jsonify({
            'error': (
                'The email payload changed or was not acknowledged. '
                'Review it again before execution.'
            ),
            'error_code': 'ACTION_PAYLOAD_ACKNOWLEDGEMENT_REQUIRED',
        }), 409
    except CommitmentConfirmationRequired as exc:
        return jsonify({
            'error': 'Confirm this high-consequence decision before execution.',
            'error_code': 'COMMITMENT_CONFIRMATION_REQUIRED',
            'commitment_type': exc.commitment_type,
            'disclosure_version': COMMITMENT_DISCLOSURE_VERSION,
        }), 409
    except UserFitActionBlocked:
        return jsonify({
            'error': 'This action is paused by your current venture guidance.',
            'error_code': 'USER_FIT_ACTION_BLOCKED',
        }), 409
    except ValueError as exc:
        logger.warning(
            '[Actions] execute_action rejected user_id=%s action_id=%s '
            'error_type=%s',
            user.id,
            action_id,
            type(exc).__name__,
        )
        if action.is_stale:
            return jsonify({
                'error': (
                    'Cannot execute a stale action because venture state has changed'
                ),
                'error_code': 'ACTION_STALE',
            }), 409
        return jsonify({
            'error': 'Action must be approved before execution',
            'error_code': 'ACTION_NOT_EXECUTABLE',
        }), 422
    except Exception as exc:
        # prepare_execution owns lifecycle mutation and may already have
        # committed the durable EXECUTION_REQUESTED marker. A response,
        # serialization, or observability failure must not terminally fail
        # that authorized work or race a worker claim.
        db.session.rollback()
        logger.error(
            '[Actions] execute_action failed user_id=%s action_id=%s '
            'error_type=%s',
            user.id,
            action_id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Execution failed',
            'error_code': 'ACTION_EXECUTION_FAILED',
        }), 500


# ---------------------------------------------------------------------------
# POST /api/v1/actions/<id>/confirm-manual-execution  — P0-1 (thin controller)
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/<int:action_id>/confirm-manual-execution', methods=['POST'])
@limiter.limit('120 per hour')
def confirm_manual_execution(action_id):
    """
    P0-1/P0-2: User confirms they manually executed an action.

    Delegates all lifecycle mutation to UserActionService.confirm_manual_execution.
    Requires { confirmation: true } in request body.
    Only valid from MANUAL_SEND_REQUIRED state.

    Returns: { action: {...}, artifact: {...} }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data, payload_error = _manual_confirmation_json_object()
    if payload_error:
        return payload_error

    confirmation = data.get('confirmation')
    result_summary = data.get('result_summary', '')
    if not isinstance(result_summary, str):
        return jsonify({'error': 'result_summary must be a string'}), 400
    if len(result_summary) > _MAX_MANUAL_RESULT_SUMMARY_LENGTH:
        return jsonify({
            'error': (
                'result_summary must be at most '
                f'{_MAX_MANUAL_RESULT_SUMMARY_LENGTH} characters'
            ),
        }), 400
    result_summary = result_summary.strip() or 'Manually executed by user.'
    sent_at = data.get('sent_at')
    notes = data.get('notes', '')
    if 'sent_at' in data and not isinstance(sent_at, str):
        return jsonify({'error': 'sent_at must be a string'}), 400
    if sent_at is not None and len(sent_at) > _MAX_MANUAL_SENT_AT_LENGTH:
        return jsonify({
            'error': f'sent_at must be at most {_MAX_MANUAL_SENT_AT_LENGTH} characters',
        }), 400
    if not isinstance(notes, str):
        return jsonify({'error': 'notes must be a string'}), 400
    if len(notes) > _MAX_MANUAL_NOTES_LENGTH:
        return jsonify({
            'error': f'notes must be at most {_MAX_MANUAL_NOTES_LENGTH} characters',
        }), 400

    # P0-2: Accept only the literal JSON boolean true.
    if confirmation is not True:
        return jsonify({'error': 'confirmation must be true to confirm manual execution'}), 400

    from src.models.user_action import UserAction
    action_before = UserAction.query.filter_by(id=action_id, user_id=user.id).first()
    if not action_before:
        return jsonify({'error': 'Action not found'}), 404

    try:
        result = _action_service.confirm_manual_execution(
            action_id=action_id,
            user_id=user.id,
            confirmation=confirmation,
            result_summary=result_summary,
            sent_at=sent_at,
            notes=notes,
        )

        return jsonify(result), 200
    except ActionVentureBindingError:
        return _venture_binding_conflict()
    except ValueError as exc:
        logger.warning(
            '[Actions] confirm_manual_execution rejected user_id=%s '
            'action_id=%s error_type=%s',
            user.id,
            action_id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Action must be awaiting manual confirmation',
            'error_code': 'ACTION_NOT_AWAITING_MANUAL_CONFIRMATION',
        }), 422
    except Exception as exc:
        logger.error(
            '[Actions] confirm_manual_execution failed user_id=%s '
            'action_id=%s error_type=%s',
            user.id,
            action_id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Could not confirm manual execution',
            'error_code': 'ACTION_CONFIRMATION_FAILED',
        }), 500


# ---------------------------------------------------------------------------
# POST /api/v1/actions/<id>/resolve-ambiguous-delivery
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/<int:action_id>/resolve-ambiguous-delivery', methods=['POST'])
@limiter.limit('30 per hour')
def resolve_ambiguous_delivery(action_id):
    """Let the owner record what they verified after an uncertain SMTP attempt."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.models.user_action import UserAction
    if not UserAction.query.filter_by(id=action_id, user_id=user.id).first():
        return jsonify({'error': 'Action not found'}), 404

    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return jsonify({
            'error': 'Request body must be a JSON object',
            'error_code': 'INVALID_DELIVERY_RESOLUTION',
        }), 400
    try:
        action, resolved = _action_service.resolve_ambiguous_delivery(
            action_id,
            user.id,
            data.get('resolution', ''),
            data.get('note', ''),
        )
    except ValueError as exc:
        message = public_error_message(
            exc,
            _AMBIGUOUS_DELIVERY_ERRORS,
            'Ambiguous delivery cannot be resolved in its current state',
        )
        logger.warning(
            '[Actions] ambiguous delivery resolution rejected user_id=%s '
            'action_id=%s error_type=%s',
            user.id,
            action_id,
            type(exc).__name__,
        )
        if message in {
            'resolution must be DELIVERED or NOT_DELIVERED',
            'note must be a string',
        }:
            return jsonify({
                'error': message,
                'error_code': 'INVALID_DELIVERY_RESOLUTION',
            }), 400
        return jsonify({
            'error': message,
            'error_code': 'DELIVERY_RESOLUTION_CONFLICT',
        }), 409
    except Exception as exc:
        logger.error(
            '[Actions] ambiguous delivery resolution failed user_id=%s '
            'action_id=%s error_type=%s',
            user.id,
            action_id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Could not resolve ambiguous delivery',
            'error_code': 'DELIVERY_RESOLUTION_FAILED',
        }), 500

    return _action_payload(
        action,
        manual_resolution=action.result_data.get('manual_resolution'),
        duplicate=not resolved,
    )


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
    except Exception as exc:
        logger.error(
            '[Actions] get_recommended failed user_id=%s error_type=%s',
            user.id,
            type(exc).__name__,
        )
        recommendations = []

    return jsonify({'recommendations': recommendations, 'count': len(recommendations)}), 200


# ---------------------------------------------------------------------------
# POST /api/v1/actions/mentors
# ---------------------------------------------------------------------------
@actions_bp.route('/actions/mentors', methods=['GET', 'POST'])
@limiter.limit('20 per hour')
def search_mentors():
    """Search MicroMentor and record the auto-approved search action."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    if request.method == 'GET':
        response = jsonify({'error': 'Use POST to search for mentors'})
        response.headers['Allow'] = 'POST'
        return response, 405

    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    expertise, validation_error = _normalize_expertise_tags(
        data.get('expertise')
    )
    if validation_error:
        return jsonify({'error': validation_error}), 400
    if not expertise:
        q = data.get('q', '')
        if not isinstance(q, str):
            return jsonify({'error': 'q must be a string'}), 400
        q = q.strip()
        if len(q) > _MAX_MENTOR_QUERY_LENGTH:
            return jsonify({
                'error': (
                    f'q must be at most {_MAX_MENTOR_QUERY_LENGTH} characters'
                )
            }), 400
        if q:
            # Split comma/semicolon-separated free-text into tags
            import re
            expertise, validation_error = _normalize_expertise_tags(
                [tag for tag in re.split(r'[,;]+', q) if tag.strip()]
            )
            if validation_error:
                return jsonify({'error': validation_error}), 400
    expertise = expertise or ['entrepreneurship']
    location = data.get('location')
    if location is not None and not isinstance(location, str):
        return jsonify({'error': 'location must be a string'}), 400
    location = ' '.join(location.split()) if location else None
    if location and len(location) > _MAX_MENTOR_LOCATION_LENGTH:
        return jsonify({
            'error': (
                'location must be at most '
                f'{_MAX_MENTOR_LOCATION_LENGTH} characters'
            )
        }), 400

    # Propose as AUTO_APPROVE action
    action_data = {'expertise': expertise, 'location': location}
    action_created = False
    try:
        action = _action_service.propose_action(
            user_id=user.id,
            action_type='SEARCH_MENTORS',
            action_data=action_data,
        )
        action_created = True
    except ValueError as exc:
        action = _action_service.find_retry_action(user.id, 'SEARCH_MENTORS', action_data)
        if not action:
            logger.warning(
                "Mentor search action conflict user_id=%s error_type=%s",
                user.id,
                type(exc).__name__,
            )
            return jsonify({'error': 'A conflicting mentor search action exists'}), 409

    try:
        mentors = _mentor_integration.search_mentors(expertise, location=location)
    except OperatorSafetyStopActive:
        return jsonify({
            'mentors': [],
            'action': action.to_dict(),
            'action_id': action.id,
            'action_created': action_created,
            'duplicate': not action_created,
            'expertise_searched': expertise,
            'integration_available': False,
            'error': guidance_for(EXTERNAL_ACTIONS),
            'error_code': OperatorSafetyStopActive.code,
            'retryable': True,
        }), 503
    except MicroMentorUnavailable as exc:
        logger.warning(
            "Mentor search unavailable user_id=%s failure_type=%s "
            "http_status=%s",
            user.id,
            exc.failure_type,
            exc.http_status,
        )
        return jsonify({
            'mentors': [],
            'action': action.to_dict(),
            'action_id': action.id,
            'action_created': action_created,
            'duplicate': not action_created,
            'expertise_searched': expertise,
            'integration_available': False,
            'error': 'Mentor search is temporarily unavailable.',
            'error_code': 'MENTOR_SEARCH_UNAVAILABLE',
            'retryable': exc.retryable,
        }), 503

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
        'action': action.to_dict(),
        'action_id': action.id,
        'action_created': action_created,
        'duplicate': not action_created,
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

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400
    mentor_data, founder_context, validation_error = (
        _normalized_mentor_draft_payload(data)
    )
    if validation_error:
        return jsonify({'error': validation_error}), 400

    from src.services.micromentor_integration import MentorProfile
    mentor = MentorProfile(
        id=mentor_data['id'],
        name=mentor_data['name'],
        expertise=mentor_data['expertise'],
        location=mentor_data['location'],
        bio=mentor_data['bio'],
        availability=mentor_data['availability'],
        match_score=mentor_data['match_score'],
    )
    draft = _mentor_integration.draft_outreach(mentor, founder_context)

    # Propose as draft action
    action_data = {
        'mentor_id': mentor.id,
        'subject': draft.subject,
        'body': draft.body,
    }
    created = False
    try:
        action = _action_service.propose_action(
            user_id=user.id,
            action_type='DRAFT_OUTREACH',
            action_data=action_data,
            external_platform='micromentor',
        )
        created = True
    except ValueError as exc:
        action = _action_service.find_retry_action(user.id, 'DRAFT_OUTREACH', action_data)
        if not action:
            logger.warning(
                "Draft outreach proposal conflict user_id=%s error_type=%s",
                user.id,
                type(exc).__name__,
            )
            return jsonify({
                'error': 'Draft outreach action could not be proposed',
                'error_code': 'ACTION_PROPOSAL_CONFLICT',
            }), 409

    return jsonify({
        'draft': {
            'subject': draft.subject,
            'body': draft.body,
            'mentor_id': draft.mentor_id,
            'platform': draft.platform,
        },
        'action': action.to_dict(),
        'action_id': action.id,
        'duplicate': not created,
        'requires_approval_to_send': True,
    }), 200


# ── TASK-11: POST /api/v1/actions/mentors/request-match ──────────────────────
@actions_bp.route('/actions/mentors/request-match', methods=['POST'])
@limiter.limit('10 per hour')
def request_mentor_match():
    """
    TASK-11: Create a SEARCH_MENTORS action auto-populated with expertise tags
    derived from the user's type and current phase blockers.
    CEO §12.1: "The system PROPOSES. The user APPROVES."
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    body = request.get_json(silent=True)
    if body is None:
        body = {}
    if not isinstance(body, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    # Derive expertise tags from user type + venture state context
    expertise_tags, validation_error = _normalize_expertise_tags(
        body.get('expertise_tags')
    )
    if validation_error:
        return jsonify({'error': validation_error}), 400
    auto_derived = not expertise_tags
    if not expertise_tags:
        try:
            from src.services.venture_state_service import VentureStateService
            state = VentureStateService().get_or_compute(user.id)
            expertise_tags = _derived_mentor_tags(user, state)
        except Exception as exc:
            logger.warning(
                'Mentor tag derivation failed user_id=%s error_type=%s',
                user.id,
                type(exc).__name__,
            )
            expertise_tags = ['entrepreneurship']

    action_data = {
        'expertise': expertise_tags,
        'auto_derived': auto_derived,
        'source': 'mentor_match_request',
    }
    created = False
    try:
        action = _action_service.propose_action(
            user_id=user.id,
            action_type='SEARCH_MENTORS',
            action_data=action_data,
        )
        created = True
    except ValueError as exc:
        action = _action_service.find_retry_action(user.id, 'SEARCH_MENTORS', action_data)
        if not action:
            logger.warning(
                "Mentor match proposal conflict user_id=%s error_type=%s",
                user.id,
                type(exc).__name__,
            )
            return jsonify({
                'error': 'Mentor match action could not be proposed',
                'error_code': 'ACTION_PROPOSAL_CONFLICT',
            }), 409

    return jsonify({
        'action':         action.to_dict(),
        'action_id':      action.id,
        'status':         action.approval_status,
        'duplicate':      not created,
        'expertise_tags': expertise_tags,
        'message':        'Mentor match request is ready.',
    }), 201 if created else 200


# ── TASK-21: POST /api/v1/actions/request-referral ───────────────────────────
@actions_bp.route('/actions/request-referral', methods=['POST'])
@limiter.limit('20 per hour')
def request_referral():
    """
    TASK-21: Create a PROFESSIONAL_REFERRAL action with structured search instructions.
    CEO §1.5: "Where licensed professional judgment is required, the platform must refer, not pretend."
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400
    referral_type, validation_error = _normalize_bounded_text(
        body.get('referral_type'),
        field_name='referral_type',
        max_length=32,
        required=True,
        single_line=True,
    )
    if validation_error:
        return jsonify({'error': validation_error}), 400
    referral_type = referral_type.upper()
    context, validation_error = _normalize_bounded_text(
        body.get('context'),
        field_name='context',
        max_length=_MAX_REFERRAL_CONTEXT_LENGTH,
        single_line=True,
    )
    if validation_error:
        return jsonify({'error': validation_error}), 400

    VALID = {'LEGAL', 'FINANCIAL', 'REGULATORY', 'PSYCHOLOGICAL', 'TAX', 'HEALTHCARE'}
    if referral_type not in VALID:
        return jsonify({'error': 'Invalid referral_type', 'valid': list(VALID)}), 400

    search_instructions = _referral_search_instructions(referral_type, context)
    questions = _referral_questions(referral_type, context)

    action_data = {
        'referral_type': referral_type,
        'context': context,
        'search_instructions': search_instructions,
        'questions_to_ask': questions,
    }
    created = False
    try:
        action = _action_service.propose_action(
            user_id=user.id,
            action_type='PROFESSIONAL_REFERRAL',
            action_data=action_data,
        )
        created = True
    except ValueError as exc:
        action = _action_service.find_retry_action(user.id, 'PROFESSIONAL_REFERRAL', action_data)
        if not action:
            logger.warning(
                "Professional referral proposal conflict user_id=%s "
                "error_type=%s",
                user.id,
                type(exc).__name__,
            )
            return jsonify({
                'error': 'Professional referral action could not be proposed',
                'error_code': 'ACTION_PROPOSAL_CONFLICT',
            }), 409

    return jsonify({
        'action':              action.to_dict(),
        'action_id':           action.id,
        'duplicate':           not created,
        'referral_type':       referral_type,
        'search_instructions': search_instructions,
        'questions_to_ask':    questions,
        'message':             f'Professional referral action is ready for {referral_type} type.',
    }), 201 if created else 200


def _referral_search_instructions(referral_type: str, context: str = '') -> str:
    _INSTRUCTIONS = {
        'LEGAL': 'Search for a commercial lawyer or startup legal specialist. Ask about company formation, IP protection, contracts, and liability.',
        'FINANCIAL': 'Search for a certified financial advisor or startup CFO consultant. Ask about runway, financial modelling, and funding strategy.',
        'REGULATORY': f'Search for a regulatory compliance consultant in your sector{" (" + context[:60] + ")" if context else ""}. Ask about licensing, operating permits, and data protection.',
        'PSYCHOLOGICAL': 'Search for a therapist, counsellor, or mental health specialist. Founder burnout and anxiety are clinical concerns, not productivity issues.',
        'TAX': 'Search for an accountant or tax advisor with startup/SME experience. Ask about VAT registration, tax relief schemes, and correct business structure.',
        'HEALTHCARE': 'Search for a healthcare regulatory specialist (MDR, HIPAA, GDPR for health data). Ask about device classification, clinical evidence requirements, and market authorisation.',
    }
    return _INSTRUCTIONS.get(referral_type, 'Search for a licensed professional with experience in your sector.')


def _referral_questions(referral_type: str, context: str = '') -> list:
    _QUESTIONS = {
        'LEGAL': [
            'What legal structure is best for my venture?',
            'How do I protect my intellectual property?',
            'What contracts do I need with co-founders, employees, and clients?',
        ],
        'FINANCIAL': [
            'How much runway do I need before seeking investment?',
            'What financial records should I be maintaining now?',
            'What are the risks to my current financial model?',
        ],
        'REGULATORY': [
            'Do I need a licence or registration to operate in this sector?',
            'What data protection laws apply to my business model?',
            'Are there sector-specific certification or compliance requirements?',
        ],
        'PSYCHOLOGICAL': [
            "Is what I'm experiencing a normal founder experience or something I should address clinically?",
            'What coping strategies work for high-stress entrepreneurial work?',
            'When should I consider stepping back from the venture for mental health reasons?',
        ],
        'TAX': [
            'What is the correct business structure for my tax situation?',
            'Am I eligible for any startup or R&D tax relief?',
            'When do I need to register for VAT?',
        ],
        'HEALTHCARE': [
            'Does my product require regulatory approval before I can sell it?',
            'What clinical evidence do I need to collect before launch?',
            'How do GDPR/HIPAA requirements apply to my health data handling?',
        ],
    }
    return _QUESTIONS.get(referral_type, ['What professional qualifications should I look for?', 'What are the most important questions I should ask?'])
