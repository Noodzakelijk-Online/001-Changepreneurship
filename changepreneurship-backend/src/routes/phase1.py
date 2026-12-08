"""
Phase 1 API Route ΓÇö /api/v1/phase1/submit
==========================================
Orchestrates the 4-layer Phase 1 evaluation:
  Layer 1: Phase1RuleEngine (fixed rules) ΓÇö always runs first
  Layer 2: FounderReadinessProfile (DB persistence)
  Layer 3: Phase1NarrativeService (AI reasoning) ΓÇö after Layer 1
  Layer 4: PhaseGate management (unlock / lock gates)
"""
import hashlib
import json
import logging
import math
import re
import secrets
from datetime import datetime, timedelta, timezone
from flask import Blueprint, request, jsonify
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from src.models.assessment import Assessment, db, lock_user_rows_for_update
from src.models.founder_profile import FounderReadinessProfile, PhaseGate, initialize_phase_gates
from src.models.user_action import UserAction
from src.services.phase1_rule_engine import Phase1RuleEngine, LEVEL_HARD_STOP, LEVEL_HARD_BLOCK
from src.services.phase1_narrative_service import Phase1NarrativeService
from src.services.owner_audit_service import record_owner_event
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

MAX_PHASE1_REQUEST_BYTES = 128 * 1024
MAX_PHASE1_TEXT_CHARS = 4_000
MAX_PHASE1_IDEMPOTENCY_KEY_CHARS = 128
_PHASE1_IDEMPOTENCY_KEY = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$')
_PHASE1_RECEIPT_IN_PROGRESS = 'IN_PROGRESS'
_PHASE1_RECEIPT_FINAL = 'FINAL'
_PHASE1_RECEIPT_LEASE_MINUTES = 30

_PHASE1_REQUIRED_TEXT_FIELDS = (
    'idea_description',
    'motivation_raw',
    'target_user_description',
    'primary_fear',
)
_PHASE1_REQUIRED_BOOLEAN_FIELDS = (
    'income_stable',
    'has_non_compete',
    'employer_ip_risk',
    'immigration_restriction',
    'illegal_venture',
    'target_user_specific',
    'problem_defined',
    'paying_customers_exist',
)
_PHASE1_SKILL_FIELDS = frozenset({
    'domain_skill_level',
    'relevant_experience_years',
    'execution_history',
    'has_relevant_mentor',
    'has_technical_cofounder',
    'using_nocode_tools',
})
_PHASE1_BURNOUT_SIGNALS = frozenset({
    'persistent-exhaustion',
    'sleep-disruption',
    'cynicism-or-detachment',
    'concentration-difficulty',
    'physical-stress-symptoms',
    'reduced-performance',
    'social-withdrawal',
})
_PHASE1_LIFE_CHAOS_SIGNALS = frozenset({
    'housing-instability',
    'caregiving-crisis',
    'relationship-crisis',
    'legal-or-safety-crisis',
})
_PHASE1_VALID_USER_CONVERSATION_STATES = frozenset({
    'yes_multiple',
    'yes_briefly',
    'no_but_know_them',
    'no',
})
_PHASE1_VALID_MOTIVATION_TYPES = frozenset({
    'ESCAPIST',
    'FINANCIAL_ONLY',
    'MISSION',
    'PASSION',
    'IMPACT',
    'MIXED',
})
_PHASE1_REQUIRED_FIELDS = frozenset({
    *_PHASE1_REQUIRED_TEXT_FIELDS,
    *_PHASE1_REQUIRED_BOOLEAN_FIELDS,
    'weekly_available_hours',
    'financial_runway_months',
    'stress_level',
    'energy_level',
    'has_spoken_to_users',
    'motivation_type',
    'burnout_signals',
    'life_chaos_signals',
})
_PHASE1_OPTIONAL_FINANCIAL_FLOAT_BOUNDS = {
    'liquid_savings': (0.0, 100_000_000.0),
    'monthly_essential_burn': (0.0, 100_000_000.0),
    'monthly_outside_income': (0.0, 100_000_000.0),
    'venture_experiment_budget': (0.0, 100_000_000.0),
    'encumbered_runway_share': (0.0, 0.95),
    'reemployment_months': (0.0, 60.0),
}
_PHASE1_OPTIONAL_FINANCIAL_BOOL_FIELDS = frozenset({
    'has_dependants',
    'high_debt',
    'benefit_cliff_risk',
    'healthcare_continuity_risk',
})
_PHASE1_OPTIONAL_FINANCIAL_FIELDS = (
    frozenset(_PHASE1_OPTIONAL_FINANCIAL_FLOAT_BOUNDS)
    | _PHASE1_OPTIONAL_FINANCIAL_BOOL_FIELDS
    | frozenset({'debt_pressure_level', 'venture_capital_intensity'})
)
_PHASE1_OPTIONAL_IDEA_TEXT_FIELDS = frozenset({
    'value_proposition',
    'first_use_case',
    'falsification_criteria',
})
_PHASE1_OPTIONAL_IDEA_BOOL_FIELDS = frozenset({
    'user_customer_payer_same',
})
_PHASE1_ALLOWED_FIELDS = (
    _PHASE1_REQUIRED_FIELDS
    | _PHASE1_SKILL_FIELDS
    | _PHASE1_OPTIONAL_FINANCIAL_FIELDS
    | _PHASE1_OPTIONAL_IDEA_TEXT_FIELDS
    | _PHASE1_OPTIONAL_IDEA_BOOL_FIELDS
)


def _phase1_submission_validation_error(data):
    """Validate the current Phase1Form contract before creating trusted state."""
    unexpected = sorted(set(data) - _PHASE1_ALLOWED_FIELDS)
    if unexpected:
        return f"Unsupported Phase 1 fields: {', '.join(unexpected)}"
    missing = sorted(_PHASE1_REQUIRED_FIELDS - set(data))
    if missing:
        return f"Missing required Phase 1 fields: {', '.join(missing)}"

    for field_name in _PHASE1_REQUIRED_TEXT_FIELDS:
        value = data.get(field_name)
        if (
            not isinstance(value, str)
            or len(value.strip()) < 5
            or len(value) > MAX_PHASE1_TEXT_CHARS
        ):
            return (
                f'{field_name} must contain between 5 and '
                f'{MAX_PHASE1_TEXT_CHARS} characters'
            )

    for field_name, minimum, maximum in (
        ('weekly_available_hours', 0, 80),
        ('financial_runway_months', 0, 36),
        ('stress_level', 0, 5),
        ('energy_level', 0, 5),
    ):
        value = data.get(field_name)
        if (
            type(value) is not int
            or not minimum <= value <= maximum
        ):
            return (
                f'{field_name} must be an integer from '
                f'{minimum} to {maximum}'
            )

    for field_name in _PHASE1_REQUIRED_BOOLEAN_FIELDS:
        if type(data.get(field_name)) is not bool:
            return f'{field_name} must be a boolean'

    supplied_skill_fields = _PHASE1_SKILL_FIELDS.intersection(data)
    if supplied_skill_fields and supplied_skill_fields != _PHASE1_SKILL_FIELDS:
        return 'Experience and support fields must be provided together'
    if supplied_skill_fields:
        for field_name, minimum, maximum in (
            ('domain_skill_level', 0, 5),
            ('relevant_experience_years', 0, 30),
        ):
            value = data.get(field_name)
            if type(value) is not int or not minimum <= value <= maximum:
                return f'{field_name} must be an integer from {minimum} to {maximum}'
        for field_name in _PHASE1_SKILL_FIELDS - {
            'domain_skill_level', 'relevant_experience_years'
        }:
            if type(data.get(field_name)) is not bool:
                return f'{field_name} must be a boolean'

    if data.get('has_spoken_to_users') not in (
        _PHASE1_VALID_USER_CONVERSATION_STATES
    ):
        return 'has_spoken_to_users is invalid'
    if data.get('motivation_type') not in _PHASE1_VALID_MOTIVATION_TYPES:
        return 'motivation_type is invalid'
    for field_name, allowed_values in (
        ('burnout_signals', _PHASE1_BURNOUT_SIGNALS),
        ('life_chaos_signals', _PHASE1_LIFE_CHAOS_SIGNALS),
    ):
        values = data.get(field_name)
        if (
            not isinstance(values, list)
            or len(values) > len(allowed_values)
            or any(not isinstance(value, str) for value in values)
            or len(values) != len(set(values))
            or any(value not in allowed_values for value in values)
        ):
            return f'{field_name} contains unsupported or duplicate values'

    for field_name, (minimum, maximum) in _PHASE1_OPTIONAL_FINANCIAL_FLOAT_BOUNDS.items():
        if field_name in data and data[field_name] is not None:
            value = data[field_name]
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(float(value))
                or float(value) < minimum
                or float(value) > maximum
            ):
                return f'{field_name} must be a number between {minimum} and {maximum}'

    if 'debt_pressure_level' in data and data['debt_pressure_level'] is not None:
        dp = data['debt_pressure_level']
        if type(dp) is not int or not 0 <= dp <= 5:
            return 'debt_pressure_level must be an integer from 0 to 5'

    for field_name in _PHASE1_OPTIONAL_FINANCIAL_BOOL_FIELDS:
        if field_name in data and data[field_name] is not None and type(data[field_name]) is not bool:
            return f'{field_name} must be a boolean'

    if 'venture_capital_intensity' in data and data['venture_capital_intensity'] is not None:
        cap = data['venture_capital_intensity']
        if not isinstance(cap, str) or cap.strip().upper() not in {
            'LOW', 'MEDIUM', 'HIGH', 'HARDWARE', 'REGULATED', 'INVENTORY',
        }:
            return 'venture_capital_intensity is invalid'

    for field_name in _PHASE1_OPTIONAL_IDEA_TEXT_FIELDS:
        if field_name in data and data[field_name] is not None:
            value = data[field_name]
            if not isinstance(value, str) or len(value) > MAX_PHASE1_TEXT_CHARS:
                return f'{field_name} must be a string of {MAX_PHASE1_TEXT_CHARS} characters or fewer'

    for field_name in _PHASE1_OPTIONAL_IDEA_BOOL_FIELDS:
        if field_name in data and data[field_name] is not None and type(data[field_name]) is not bool:
            return f'{field_name} must be a boolean'

    return None


def _phase1_json_object():
    request.max_content_length = MAX_PHASE1_REQUEST_BYTES
    if (
        request.content_length is not None
        and request.content_length > MAX_PHASE1_REQUEST_BYTES
    ):
        return None, ({'error': 'Phase 1 payload is too large'}, 413)
    try:
        if not request.content_length:
            request.max_content_length = MAX_PHASE1_REQUEST_BYTES + 1
            body = request.get_data(cache=True)
            if len(body) > MAX_PHASE1_REQUEST_BYTES:
                return None, ({'error': 'Phase 1 payload is too large'}, 413)
            request.max_content_length = MAX_PHASE1_REQUEST_BYTES
        data = request.get_json(silent=False)
    except RequestEntityTooLarge:
        return None, ({'error': 'Phase 1 payload is too large'}, 413)
    except (BadRequest, RecursionError):
        return None, ({'error': 'Request body must be a JSON object'}, 400)
    if not isinstance(data, dict):
        return None, ({'error': 'Request body must be a JSON object'}, 400)
    return data, None


def _phase1_idempotency_identity(data):
    key = request.headers.get('Idempotency-Key')
    if (
        not isinstance(key, str)
        or len(key) > MAX_PHASE1_IDEMPOTENCY_KEY_CHARS
        or not _PHASE1_IDEMPOTENCY_KEY.fullmatch(key)
    ):
        return None, None, (
            'Idempotency-Key must contain 8-128 letters, numbers, dots, '
            'underscores, colons, or hyphens'
        )
    payload = json.dumps(
        data,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=False,
        allow_nan=False,
    ).encode('utf-8')
    return (
        hashlib.sha256(key.encode('utf-8')).hexdigest(),
        hashlib.sha256(payload).hexdigest(),
        None,
    )


def _phase1_submission_metadata(profile):
    raw = profile.raw_ai_analysis
    if not isinstance(raw, dict):
        return None
    metadata = raw.get('_phase1_submission')
    return metadata if isinstance(metadata, dict) else None


def _phase1_receipt_lease_expiry():
    return datetime.now(timezone.utc) + timedelta(
        minutes=_PHASE1_RECEIPT_LEASE_MINUTES,
    )


def _phase1_receipt_lease(metadata):
    value = metadata.get('lease_expires_at')
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError('Invalid Phase 1 receipt lease')
    lease = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if lease.tzinfo is None:
        lease = lease.replace(tzinfo=timezone.utc)
    return lease.astimezone(timezone.utc)


def _find_phase1_replay(user_id, key_hash, payload_hash):
    profiles = (
        FounderReadinessProfile.query
        .filter_by(user_id=user_id)
        .order_by(FounderReadinessProfile.version.desc())
        .all()
    )
    for profile in profiles:
        metadata = _phase1_submission_metadata(profile)
        if not metadata or metadata.get('key_hash') != key_hash:
            continue
        if metadata.get('payload_hash') != payload_hash:
            return profile, None, 'mismatch'
        state = metadata.get('state')
        if state == _PHASE1_RECEIPT_IN_PROGRESS:
            pending_response = metadata.get('response')
            if isinstance(pending_response, dict):
                return profile, pending_response, 'in_progress'
            try:
                lease = _phase1_receipt_lease(metadata)
            except (TypeError, ValueError):
                return profile, None, 'invalid'
            if lease is not None and lease > datetime.now(timezone.utc):
                return profile, None, 'busy'
            return (
                profile,
                None,
                'stale_in_progress',
            )
        response = metadata.get('response')
        if state != _PHASE1_RECEIPT_FINAL or not isinstance(response, dict):
            return profile, None, 'invalid'
        return profile, response, 'replay'
    return None, None, None


def _set_phase1_submission_response(
    profile,
    *,
    key_hash,
    payload_hash,
    state,
    response=None,
    claim_id=None,
    lease_expires_at=None,
):
    if state not in {_PHASE1_RECEIPT_IN_PROGRESS, _PHASE1_RECEIPT_FINAL}:
        raise ValueError('Unsupported Phase 1 receipt state')
    if state == _PHASE1_RECEIPT_FINAL and not isinstance(response, dict):
        raise ValueError('A final Phase 1 receipt requires a response')
    if state == _PHASE1_RECEIPT_IN_PROGRESS:
        if not isinstance(claim_id, str) or len(claim_id) != 32:
            raise ValueError('An in-progress Phase 1 receipt requires a claim')
        if response is None and not isinstance(lease_expires_at, datetime):
            raise ValueError('An active Phase 1 receipt requires a lease')
    raw = dict(profile.raw_ai_analysis or {})
    receipt = {
        'key_hash': key_hash,
        'payload_hash': payload_hash,
        'state': state,
        'response': response,
    }
    if state == _PHASE1_RECEIPT_IN_PROGRESS:
        receipt['claim_id'] = claim_id
        if lease_expires_at is not None:
            receipt['lease_expires_at'] = lease_expires_at.astimezone(
                timezone.utc,
            ).isoformat()
    raw['_phase1_submission'] = receipt
    profile.raw_ai_analysis = raw


def _phase1_claim_is_current(profile, *, key_hash, payload_hash, claim_id):
    metadata = _phase1_submission_metadata(profile)
    return bool(
        metadata
        and metadata.get('key_hash') == key_hash
        and metadata.get('payload_hash') == payload_hash
        and metadata.get('state') == _PHASE1_RECEIPT_IN_PROGRESS
        and metadata.get('claim_id') == claim_id
    )


def _fallback_narrative():
    return {
        'founder_readiness_narrative': '',
        'primary_strength': '',
        'primary_risk': '',
        'next_step_explanation': '',
        'what_not_to_do': [],
        'confidence': 'LOW',
        'is_template': True,
    }

phase1_bp = Blueprint('phase1', __name__)
_rule_engine = Phase1RuleEngine()
_narrative_service = Phase1NarrativeService()


def _paginate_history(query, *order_by):
    try:
        page = max(int(request.args.get('page', 1)), 1)
    except (TypeError, ValueError):
        page = 1
    per_page_arg = request.args.get('per_page')
    if per_page_arg is None:
        per_page_arg = request.args.get('limit', 100)
    try:
        per_page = min(max(int(per_page_arg), 1), 100)
    except (TypeError, ValueError):
        per_page = 100

    total = query.count()
    pages = (total + per_page - 1) // per_page
    page = min(page, pages) if pages else 1
    rows = (
        query.order_by(*order_by)
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return rows, {
        'total': total,
        'page': page,
        'per_page': per_page,
        'pages': pages,
        'has_next': page < pages,
        'has_previous': page > 1,
    }


@phase1_bp.route('/phase1/report', methods=['GET'])
@limiter.limit('120 per hour')
def get_phase1_report():
    """
    Return the latest Founder Readiness Profile in the flat shape expected by
    dashboard contradiction checks, plus the full profile payload for richer UI.

    This endpoint is read-only and must not compute a competing source of truth.
    It mirrors the latest FounderReadinessProfile and includes Venture State
    source_version where available.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    profile = (
        FounderReadinessProfile.query
        .filter_by(user_id=user.id, is_latest=True)
        .order_by(FounderReadinessProfile.version.desc())
        .first()
    )
    if not profile:
        return jsonify({
            'report': None,
            'message': 'Complete Phase 1 to generate a Founder Readiness Profile.',
        }), 200

    payload = profile.to_dict()
    dimensions = payload.get('dimensions', {})

    def score(name):
        return (dimensions.get(name) or {}).get('score')

    def level(name):
        return (dimensions.get(name) or {}).get('level')

    flat = {
        'id': profile.id,
        'version': profile.version,
        'is_latest': profile.is_latest,
        'overall_readiness_level': profile.overall_readiness_level,
        'recommended_route': profile.recommended_route,
        'founder_type': profile.founder_type,
        'detected_scenario': profile.detected_scenario,
        'risk_level': profile.overall_readiness_level,
        'active_blockers': profile.active_blockers or [],
        'compensation_rules_applied': profile.compensation_rules_applied or [],
        'ai_narrative': profile.ai_narrative,
        'ai_confidence': profile.ai_confidence,
        'financial_readiness_score': score('financial_readiness'),
        'financial_readiness_level': level('financial_readiness'),
        'time_capacity_score': score('time_capacity'),
        'time_capacity_level': level('time_capacity'),
        'personal_stability_score': score('personal_stability'),
        'personal_stability_level': level('personal_stability'),
        'motivation_quality_score': score('motivation_quality'),
        'motivation_quality_level': level('motivation_quality'),
        'skills_experience_score': score('skills_experience'),
        'skills_experience_level': level('skills_experience'),
        'founder_idea_fit_score': score('founder_idea_fit'),
        'founder_idea_fit_level': level('founder_idea_fit'),
        'founder_market_fit_score': score('founder_market_fit'),
        'founder_market_fit_level': level('founder_market_fit'),
        'idea_clarity_score': score('idea_clarity'),
        'idea_clarity_level': level('idea_clarity'),
        'market_validity_score': score('market_validity'),
        'market_validity_level': level('market_validity'),
        'business_model_score': score('business_model'),
        'business_model_level': level('business_model'),
        'network_mentorship_score': score('network_mentorship'),
        'network_mentorship_level': level('network_mentorship'),
        'full_profile': payload,
        'source_version': None,
        'founder_matrix': None,
        'created_at': profile.created_at.isoformat() if profile.created_at else None,
        'updated_at': profile.updated_at.isoformat() if profile.updated_at else None,
    }

    try:
        from src.services.venture_state_service import VentureStateService
        state = VentureStateService().get_or_compute(user.id)
        flat['source_version'] = state.get('source_version')
        flat['founder_matrix'] = state.get('founder_matrix')
    except Exception as exc:
        logger.warning(
            "Could not attach Venture State metadata to phase1 report "
            "user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )

    return jsonify(flat), 200


@phase1_bp.route('/phase1/submit', methods=['POST'])
@limiter.limit('120 per hour')
def submit_phase1():
    """
    Evaluate Phase 1 (Self-Discovery) for the authenticated user.

    Request body: JSON dict of assessment responses (see Phase1RuleEngine.evaluate_all docstring)
    Returns: Full evaluation result including AI narrative and phase gate states.
    """
    # --- Auth ---
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    # --- Validate input and establish the client replay boundary ---
    data, json_error = _phase1_json_object()
    if json_error:
        payload, error_status = json_error
        return jsonify(payload), error_status
    validation_error = _phase1_submission_validation_error(data)
    if validation_error:
        return jsonify({'error': validation_error}), 400
    key_hash, payload_hash, key_error = _phase1_idempotency_identity(data)
    if key_error:
        return jsonify({
            'error': key_error,
            'error_code': 'PHASE1_IDEMPOTENCY_KEY_REQUIRED',
        }), 400

    user_id = user.id
    claim_id = secrets.token_hex(16)

    try:
        lock_user_rows_for_update({user_id})
        replay_profile, replay_response, replay_status = _find_phase1_replay(
            user_id,
            key_hash,
            payload_hash,
        )
        if replay_status == 'mismatch':
            db.session.rollback()
            return jsonify({
                'error': 'Idempotency-Key was already used with another payload',
                'error_code': 'PHASE1_IDEMPOTENCY_MISMATCH',
            }), 409
        if replay_status == 'replay':
            db.session.rollback()
            return jsonify({
                **replay_response,
                'idempotent_replay': True,
            }), 200
        if replay_status == 'invalid':
            db.session.rollback()
            return jsonify({
                'error': 'The prior Phase 1 submission receipt is invalid',
                'error_code': 'PHASE1_IDEMPOTENCY_RECEIPT_INVALID',
            }), 409
        if replay_status == 'in_progress' and isinstance(replay_response, dict):
            # Downstream work completed and its response is durable, but the
            # final receipt-state commit failed. Promote that exact response;
            # do not rerun narrative generation or create another action.
            _set_phase1_submission_response(
                replay_profile,
                key_hash=key_hash,
                payload_hash=payload_hash,
                state=_PHASE1_RECEIPT_FINAL,
                response=replay_response,
            )
            db.session.commit()
            return jsonify({
                **replay_response,
                'idempotent_replay': True,
            }), 200
        if replay_status == 'busy':
            db.session.rollback()
            response = jsonify({
                'error': 'The matching Phase 1 submission is still processing',
                'error_code': 'PHASE1_SUBMISSION_IN_PROGRESS',
            })
            response.headers['Retry-After'] = '2'
            return response, 409
        if replay_status == 'stale_in_progress':
            _set_phase1_submission_response(
                replay_profile,
                key_hash=key_hash,
                payload_hash=payload_hash,
                state=_PHASE1_RECEIPT_IN_PROGRESS,
                claim_id=claim_id,
                lease_expires_at=_phase1_receipt_lease_expiry(),
            )
            db.session.commit()
            replay_status = 'in_progress'
    except Exception as exc:
        db.session.rollback()
        logger.error(
            'Phase 1 replay lookup failed user_id=%s error_type=%s',
            user_id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to establish submission boundary'}), 500

    # --- Layer 1: Deterministic rules with owner-scoped component evidence ---
    try:
        from src.models.venture import STATUS_ACTIVE, Venture
        from src.services.macro_dimension_scoring import assess_owner_venture

        active_venture = Venture.query.filter_by(
            user_id=user_id,
            status=STATUS_ACTIVE,
            is_primary=True,
        ).order_by(Venture.id.desc()).first()
        macro_dimension_assessments = assess_owner_venture(
            user_id,
            active_venture.id if active_venture else None,
            active_venture.venture_record_id if active_venture else None,
        )
        result = _rule_engine.evaluate_all(
            data,
            macro_dimension_assessments=macro_dimension_assessments,
        )
    except Exception as exc:
        db.session.rollback()
        logger.error(
            "Phase1RuleEngine failed user_id=%s error_type=%s",
            user_id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Rule engine evaluation failed'}), 500

    # --- Persist the trusted profile, assessment, and owner events atomically ---
    _prev_financial_score = 50
    _had_prev_profile = False
    try:
        resuming = replay_status == 'in_progress'
        if not resuming:
            _prev = (
                FounderReadinessProfile.query
                .filter_by(user_id=user_id, is_latest=True)
                .first()
            )
            if _prev is not None:
                _prev_financial_score = _prev.financial_readiness_score or 50
                _had_prev_profile = True
        if resuming:
            profile = (
                FounderReadinessProfile.query
                .filter_by(id=replay_profile.id, user_id=user_id)
                .with_for_update()
                .one()
            )
        else:
            profile = _upsert_profile(user_id, result, data)
        assessment = Assessment.query.filter_by(
            user_id=user_id,
            phase_id='self_discovery',
        ).with_for_update().first()
        assessment_created = assessment is None
        if resuming and assessment_created:
            raise RuntimeError(
                'In-progress Phase 1 receipt is missing its assessment'
            )
        if assessment is None:
            assessment = Assessment(
                user_id=user_id,
                phase_id='self_discovery',
                phase_name='Self Discovery',
                started_at=profile.created_at,
            )
            db.session.add(assessment)
            db.session.flush()
        was_completed = bool(assessment.is_completed)
        assessment.is_completed = True
        assessment.progress_percentage = 100.0
        assessment.completed_at = (
            assessment.completed_at or profile.created_at
        )
        if assessment_created:
            record_owner_event(
                user_id=user_id,
                event_type='assessment.started',
                resource_type='assessment',
                resource_id=assessment.id,
                actor_kind='OWNER',
                metadata={
                    'phase_id': 'self_discovery',
                    'status': 'IN_PROGRESS',
                },
                session=db.session,
            )
        if not resuming:
            record_owner_event(
                user_id=user_id,
                event_type='assessment.response_saved',
                resource_type='assessment',
                resource_id=assessment.id,
                actor_kind='OWNER',
                metadata={
                    'phase_id': 'self_discovery',
                    'status': 'COMPLETE',
                },
                session=db.session,
            )
            if not was_completed:
                record_owner_event(
                    user_id=user_id,
                    event_type='assessment.completed',
                    resource_type='assessment',
                    resource_id=assessment.id,
                    actor_kind='OWNER',
                    metadata={
                        'phase_id': 'self_discovery',
                        'status': 'COMPLETE',
                    },
                    session=db.session,
                )
            _set_phase1_submission_response(
                profile,
                key_hash=key_hash,
                payload_hash=payload_hash,
                state=_PHASE1_RECEIPT_IN_PROGRESS,
                claim_id=claim_id,
                lease_expires_at=_phase1_receipt_lease_expiry(),
            )
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.error(
            "Failed to persist atomic Phase 1 submission "
            "user_id=%s error_type=%s",
            user_id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to save Phase 1 assessment'}), 500

    # TASK-04: fire change impact trigger when financial score changes materially (CEO §3.5)
    if _had_prev_profile:
        try:
            from src.services.change_impact_trigger import maybe_create_change_impact
            venture_id = getattr(profile, 'venture_id', None)
            maybe_create_change_impact(
                user_id=user_id,
                venture_id=venture_id,
                phase=1,
                old_score=_prev_financial_score,
                new_score=result.financial.score,
                change_description='Financial readiness score changed on Phase 1 re-submission.',
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            pass  # Non-fatal

    # --- Layer 4 (gate management) runs before AI to avoid spending tokens on hard-stops ---
    try:
        gates = _update_phase_gates(user_id, result)
    except Exception as exc:
        logger.warning(
            "Phase gate update failed user_id=%s error_type=%s",
            user_id,
            type(exc).__name__,
        )
        gates = {}  # Non-fatal — return what we have

    # --- Action Loop: auto-create first UserAction based on routing ---
    first_action = None
    try:
        if result.overall_level < LEVEL_HARD_STOP:
            first_action = _create_first_action(user_id, result, profile)
    except Exception as exc:
        # Phase 1's assessment, gate state, and replay claim were committed
        # before this optional recommendation is attempted. Restore the scoped
        # session after an action insert/trigger failure so the receipt can
        # still be finalized and the founder can continue the journey.
        db.session.rollback()
        logger.warning(
            "Action loop failed user_id=%s error_type=%s — skipping",
            user_id,
            type(exc).__name__,
        )

    # --- Layer 3: AI Narrative (after rule engine, may fail gracefully) ---
    try:
        narrative = _narrative_service.generate_narrative(result, data)
    except Exception as exc:
        logger.warning(
            "Narrative service failed user_id=%s error_type=%s — using fallback",
            user_id,
            type(exc).__name__,
        )
        narrative = _fallback_narrative()

    # --- TASK-09: build stabilization plan when hard-blocked ---
    stabilization_plan = None
    if result.overall_level >= LEVEL_HARD_BLOCK:
        try:
            from src.services.stabilization_track_service import StabilizationTrackService
            dims = {k: {'score': getattr(getattr(result, k, None), 'score', None)} for k in (
                'financial', 'time_capacity', 'personal_stability', 'idea_clarity',
                'founder_idea_fit', 'market_validity', 'network_mentorship',
            )}
            stabilization_plan = StabilizationTrackService().build_plan(
                blockers=result.active_blockers,
                result_dimensions=dims,
            )
        except Exception:
            logger.warning('[phase1] stabilization plan build failed for user %s', user_id)

    final_response = _build_response(
        profile,
        result,
        narrative,
        gates,
        first_action,
        stabilization_plan,
    )
    final_response['idempotent_replay'] = False
    try:
        lock_user_rows_for_update({user_id})
        profile = (
            FounderReadinessProfile.query
            .filter_by(id=profile.id, user_id=user_id)
            .with_for_update()
            .one()
        )
        if not _phase1_claim_is_current(
            profile,
            key_hash=key_hash,
            payload_hash=payload_hash,
            claim_id=claim_id,
        ):
            db.session.rollback()
            return jsonify({
                'error': 'The Phase 1 submission claim is no longer current',
                'error_code': 'PHASE1_SUBMISSION_CLAIM_LOST',
            }), 409
        if narrative.get('founder_readiness_narrative'):
            profile.ai_narrative = narrative['founder_readiness_narrative']
        _set_phase1_submission_response(
            profile,
            key_hash=key_hash,
            payload_hash=payload_hash,
            state=_PHASE1_RECEIPT_IN_PROGRESS,
            response=final_response,
            claim_id=claim_id,
            lease_expires_at=_phase1_receipt_lease_expiry(),
        )
        db.session.commit()
        lock_user_rows_for_update({user_id})
        profile = (
            FounderReadinessProfile.query
            .filter_by(id=profile.id, user_id=user_id)
            .with_for_update()
            .one()
        )
        if not _phase1_claim_is_current(
            profile,
            key_hash=key_hash,
            payload_hash=payload_hash,
            claim_id=claim_id,
        ):
            db.session.rollback()
            return jsonify({
                'error': 'The Phase 1 submission claim is no longer current',
                'error_code': 'PHASE1_SUBMISSION_CLAIM_LOST',
            }), 409
        _set_phase1_submission_response(
            profile,
            key_hash=key_hash,
            payload_hash=payload_hash,
            state=_PHASE1_RECEIPT_FINAL,
            response=final_response,
        )
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.error(
            'Failed to finalize Phase 1 replay receipt '
            'user_id=%s error_type=%s',
            user_id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to finalize Phase 1 assessment'}), 500

    # --- Sprint E2: refresh venture state snapshot (non-blocking) ---
    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user_id)
    except Exception:
        pass  # State refresh failure must never break phase submit

    # --- Sprint P4: detect and persist user type from Phase 1 responses ---
    try:
        from src.services.user_type_detection_service import UserTypeDetectionService
        combined_text = ' '.join(str(v) for v in data.values() if isinstance(v, (str, int, float)))
        flags = UserTypeDetectionService().get_adaptive_flags(combined_text)
        UserTypeDetectionService().update_user_type(user, flags['user_type'])
    except Exception:
        pass  # Non-fatal

    return jsonify(final_response), 200


def _upsert_profile(user_id: int, result, raw_responses: dict) -> FounderReadinessProfile:
    """
    Create a new versioned FounderReadinessProfile, marking any existing
    profiles for this user as is_latest=False.
    """
    def score(dimension):
        return dimension.score if dimension is not None else None

    def level(dimension):
        return dimension.level if dimension is not None else None

    from src.services.phase1_rule_engine import reconcile_financial_cashflow, reconcile_idea_clarity
    cashflow = reconcile_financial_cashflow(
        runway_months=raw_responses.get('financial_runway_months'),
        liquid_savings=raw_responses.get('liquid_savings'),
        monthly_essential_burn=raw_responses.get('monthly_essential_burn'),
        monthly_outside_income=raw_responses.get('monthly_outside_income'),
    )
    reconciled_idea = reconcile_idea_clarity(
        problem_defined=raw_responses.get('problem_defined'),
        target_user_specific=raw_responses.get('target_user_specific'),
        idea_description=raw_responses.get('idea_description'),
        target_user_description=raw_responses.get('target_user_description'),
        value_proposition=raw_responses.get('value_proposition'),
        user_customer_payer_same=raw_responses.get('user_customer_payer_same'),
        first_use_case=raw_responses.get('first_use_case'),
        falsification_criteria=raw_responses.get('falsification_criteria'),
        has_spoken_to_users=raw_responses.get('has_spoken_to_users'),
    )
    now_iso = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    initial_pulse = {
        'recorded_at': now_iso,
        'financial_runway_months': cashflow['resolved_runway_months'],
        'encumbered_runway_share': float(raw_responses.get('encumbered_runway_share') or 0.0),
        'income_stable': bool(raw_responses.get('income_stable', False)),
        'liquid_savings': raw_responses.get('liquid_savings'),
        'monthly_essential_burn': raw_responses.get('monthly_essential_burn'),
        'monthly_outside_income': raw_responses.get('monthly_outside_income'),
        'venture_experiment_budget': raw_responses.get('venture_experiment_budget'),
        'debt_pressure_level': raw_responses.get('debt_pressure_level'),
        'has_dependants': raw_responses.get('has_dependants'),
        'high_debt': raw_responses.get('high_debt'),
        'reemployment_months': raw_responses.get('reemployment_months'),
        'venture_capital_intensity': raw_responses.get('venture_capital_intensity'),
        'benefit_cliff_risk': bool(raw_responses.get('benefit_cliff_risk', False)),
        'healthcare_continuity_risk': bool(raw_responses.get('healthcare_continuity_risk', False)),
        'weekly_available_hours': float(raw_responses.get('weekly_available_hours') or 12.0),
        'stress_level': int(raw_responses.get('stress_level') or 0),
        'energy_level': int(raw_responses.get('energy_level') or 3),
        'concurrent_life_disruptions': len(raw_responses.get('life_chaos_signals') or []),
        'has_non_compete': bool(raw_responses.get('has_non_compete', False)),
        'employer_ip_risk': bool(raw_responses.get('employer_ip_risk', False)),
        'paying_customers_exist': bool(raw_responses.get('paying_customers_exist', False)),
        'has_spoken_to_users': raw_responses.get('has_spoken_to_users'),
        'user_customer_payer_same': reconciled_idea['user_customer_payer_same'],
        'value_prop_clear': reconciled_idea['value_prop_clear'],
        'first_use_case_defined': reconciled_idea['first_use_case_defined'],
        'falsification_criteria_defined': reconciled_idea['falsification_criteria_defined'],
        'idea_clarity_provenance': reconciled_idea['provenance'],
    }
    macro_with_pulse = dict(result.macro_dimension_assessments or {})
    macro_with_pulse['_enablement_pulse'] = initial_pulse
    initial_raw_analysis = {
        'runway_snapshot': {
            'runway_months': cashflow['resolved_runway_months'],
            'current_savings': raw_responses.get('liquid_savings'),
            'monthly_expenses': raw_responses.get('monthly_essential_burn'),
            'liquid_savings': raw_responses.get('liquid_savings'),
            'monthly_essential_burn': raw_responses.get('monthly_essential_burn'),
            'monthly_outside_income': raw_responses.get('monthly_outside_income'),
            'venture_experiment_budget': raw_responses.get('venture_experiment_budget'),
            'encumbered_runway_share': float(raw_responses.get('encumbered_runway_share') or 0.0),
            'debt_pressure_level': raw_responses.get('debt_pressure_level'),
            'has_dependants': raw_responses.get('has_dependants'),
            'high_debt': raw_responses.get('high_debt'),
            'reemployment_months': raw_responses.get('reemployment_months'),
            'venture_capital_intensity': raw_responses.get('venture_capital_intensity'),
            'has_income': bool(raw_responses.get('income_stable', False)),
            'income_stable': bool(raw_responses.get('income_stable', False)),
            'updated_at': now_iso,
        },
        '_phase1_inputs': {
            'idea_description': raw_responses.get('idea_description'),
            'motivation_raw': raw_responses.get('motivation_raw'),
            'target_user_description': raw_responses.get('target_user_description'),
            'primary_fear': raw_responses.get('primary_fear'),
            'value_proposition': raw_responses.get('value_proposition'),
            'first_use_case': raw_responses.get('first_use_case'),
            'falsification_criteria': raw_responses.get('falsification_criteria'),
            'user_customer_payer_same': raw_responses.get('user_customer_payer_same'),
            'weekly_available_hours': raw_responses.get('weekly_available_hours'),
            'domain_skill_level': raw_responses.get('domain_skill_level'),
            'relevant_experience_years': raw_responses.get('relevant_experience_years'),
            'execution_history': raw_responses.get('execution_history'),
            'has_relevant_mentor': raw_responses.get('has_relevant_mentor'),
            'has_technical_cofounder': raw_responses.get('has_technical_cofounder'),
            'using_nocode_tools': raw_responses.get('using_nocode_tools'),
            'has_spoken_to_users': raw_responses.get('has_spoken_to_users'),
            'legal_restrictions': raw_responses.get('legal_restrictions'),
            'has_non_compete': bool(raw_responses.get('has_non_compete', False)),
            'employer_ip_risk': bool(raw_responses.get('employer_ip_risk', False)),
            'immigration_restriction': bool(raw_responses.get('immigration_restriction', False)),
            'illegal_venture': bool(raw_responses.get('illegal_venture', False)),
        },
    }

    prev_frp = (
        FounderReadinessProfile.query
        .filter_by(user_id=user_id, is_latest=True)
        .order_by(FounderReadinessProfile.id.desc())
        .first()
    )
    if prev_frp is not None and isinstance(prev_frp.raw_ai_analysis, dict) and 'venture_tree_context' in prev_frp.raw_ai_analysis:
        initial_raw_analysis['venture_tree_context'] = prev_frp.raw_ai_analysis['venture_tree_context']

    profile, _created = FounderReadinessProfile.create_latest(
        user_id,
        # Dimension scores
        financial_readiness_score=result.financial.score,
        financial_readiness_level=result.financial.level,
        time_capacity_score=result.time_capacity.score,
        time_capacity_level=result.time_capacity.level,
        personal_stability_score=result.personal_stability.score,
        personal_stability_level=result.personal_stability.level,
        motivation_quality_score=result.motivation_quality.score,
        motivation_quality_level=result.motivation_quality.level,
        skills_experience_score=score(result.skills_experience),
        skills_experience_level=level(result.skills_experience),
        idea_clarity_score=result.idea_clarity.score,
        idea_clarity_level=result.idea_clarity.level,
        founder_idea_fit_score=score(result.founder_idea_fit),
        founder_idea_fit_level=level(result.founder_idea_fit),
        # legal_employment maps to strategic_position column (pre-migration name)
        strategic_position_score=result.legal_employment.score,
        strategic_position_level=result.legal_employment.level,
        health_energy_score=result.health_energy.score,
        health_energy_level=result.health_energy.level,
        founder_market_fit_score=score(result.founder_market_fit),
        founder_market_fit_level=level(result.founder_market_fit),
        market_validity_score=score(result.market_validity),
        market_validity_level=level(result.market_validity),
        business_model_score=score(result.business_model),
        business_model_level=level(result.business_model),
        network_mentorship_score=score(result.network_mentorship),
        network_mentorship_level=level(result.network_mentorship),

        # Composite
        overall_readiness_level=result.overall_level,
        recommended_route=result.recommended_route,
        founder_type=result.founder_type,
        active_blockers=result.active_blockers,
        compensation_rules_applied=result.compensation_rules,
        macro_dimension_assessments=macro_with_pulse,
        raw_ai_analysis=initial_raw_analysis,
        burnout_signal_detected=result.burnout_signal,
        overload_signal_detected=result.overload_signal,
        detected_scenario=result.detected_scenario,
    )
    return profile


def _update_phase_gates(user_id: int, result) -> dict:
    """
    Ensure Phase 1 gate is IN_PROGRESS (or COMPLETED if no blockers),
    and propagate locks to Phase 2-7. Initialises gates if this is the first run.
    """
    # Ensure phase gates exist
    existing_gates = PhaseGate.query.filter_by(user_id=user_id).count()
    if existing_gates == 0:
        initialize_phase_gates(user_id)

    gate1 = PhaseGate.query.filter_by(user_id=user_id, phase_number=1).first()
    if gate1:
        if result.overall_level >= LEVEL_HARD_STOP:
            gate1.status = 'BLOCKED'
            gate1.blocking_reason = (
                'Critical blocker detected. Review the details and resolve before continuing.'
            )
        elif result.overall_level >= LEVEL_HARD_BLOCK:
            gate1.status = 'IN_PROGRESS'
            gate1.blockers = result.active_blockers[:5]
        else:
            gate1.status = 'IN_PROGRESS'
            gate1.blockers = result.active_blockers[:5]

    db.session.commit()

    # Build summary dict for response
    gates = {}
    all_gates = PhaseGate.query.filter_by(user_id=user_id).all()
    for g in all_gates:
        gates[str(g.phase_number)] = g.status

    return gates


def _create_first_action(user_id: int, result, profile: FounderReadinessProfile):
    """
    Sprint 7 ΓÇö Phase 1 ΓåÆ Action Loop.

    After Phase 1 assessment, immediately create the first proposed action
    so the user is never left on an empty state. The action type depends on
    what the rule engine diagnosed:
      - HARD_BLOCK / STABILIZE route ΓåÆ SEARCH_MENTORS (free action, no capital)
      - ACCELERATE / DEEP_TECH       ΓåÆ DRAFT_DOCUMENT (business plan start)
      - Everything else              ΓåÆ SEARCH_MENTORS (default first step)

    We check for dedup ΓÇö if the same action was already proposed today,
    don't create another one.
    """
    from src.services.phase1_rule_engine import ROUTE_ACCELERATE, ROUTE_DEEP_TECH  # local import to avoid circular

    # Pick action type based on routing
    if result.recommended_route in (ROUTE_ACCELERATE, ROUTE_DEEP_TECH):
        action_type = 'DRAFT_DOCUMENT'
        rationale = (
            f"Phase 1 complete. Your profile suggests accelerated readiness "
            f"(route: {result.recommended_route}). Start drafting your business concept document."
        )
        action_data = {
            'document_type': 'business_concept',
            'phase': 1,
            'founder_type': result.founder_type,
            'route': result.recommended_route,
        }
    else:
        action_type = 'SEARCH_MENTORS'
        rationale = (
            f"Phase 1 complete. Next step: find a mentor who has navigated "
            f"your specific situation (route: {result.recommended_route}). "
            f"This costs nothing and can unlock Phase 2."
        )
        action_data = {
            'search_context': {
                'route': result.recommended_route,
                'founder_type': result.founder_type,
                'active_blockers': result.active_blockers[:3],
            }
        }

    # Dedup: skip if same action_type already PROPOSED or APPROVED for this user today
    existing = (
        UserAction.query
        .filter(
            UserAction.user_id == user_id,
            UserAction.action_type == action_type,
            UserAction.approval_status.in_(['PROPOSED', 'APPROVED', 'MANUAL_SEND_REQUIRED']),
        )
        .first()
    )
    if existing:
        logger.info("Action loop: dedup — %s already exists for user %s (id=%s)",
                    action_type, user_id, existing.id)
        return existing

    # P0-2: use UserActionService to go through the proper state machine with audit trail
    from src.services.user_action_service import UserActionService
    _svc = UserActionService()
    try:
        action = _svc.propose_action(
            user_id=user_id,
            action_type=action_type,
            action_data=action_data or {},
            rationale=rationale,
        )
    except ValueError:
        # Duplicate detected by service (content hash) — fetch existing
        content_hash = UserAction.compute_content_hash(action_type, action_data or {})
        action = UserAction.query.filter_by(
            user_id=user_id,
            content_hash=content_hash,
            approval_status='PROPOSED',
        ).first()
        if not action:
            # Fallback: fetch any open action of this type
            action = (
                UserAction.query
                .filter(
                    UserAction.user_id == user_id,
                    UserAction.action_type == action_type,
                    UserAction.approval_status.in_(['PROPOSED', 'APPROVED']),
                )
                .first()
            )
    logger.info("Action loop: created %s (status=%s) for user %s",
                action_type, action.approval_status if action else 'none', user_id)
    return action


def _build_response(profile: FounderReadinessProfile, result, narrative: dict,
                    gates: dict, first_action=None, stabilization_plan=None) -> dict:
    """Assemble the final API response."""
    def dimension_payload(dimension):
        if dimension is None:
            return {'score': None, 'level': None}
        return {'score': dimension.score, 'level': dimension.level}

    resp = {
        'profile_id': profile.id,
        'version': profile.version,
        'overall_readiness_level': result.overall_level,
        'recommended_route': result.recommended_route,
        'founder_type': result.founder_type,
        'detected_scenario': result.detected_scenario,
        'active_blockers': result.active_blockers,
        'allowed_actions': result.allowed_actions,
        'blocked_actions': result.blocked_actions,
        'compensation_rules': result.compensation_rules,
        'burnout_signal': result.burnout_signal,
        'overload_signal': result.overload_signal,
        'dimensions': {
            'financial': {'score': result.financial.score, 'level': result.financial.level},
            'time_capacity': {'score': result.time_capacity.score, 'level': result.time_capacity.level},
            'personal_stability': {'score': result.personal_stability.score, 'level': result.personal_stability.level},
            'motivation_quality': {'score': result.motivation_quality.score, 'level': result.motivation_quality.level},
            'skills_experience': dimension_payload(result.skills_experience),
            'idea_clarity': {'score': result.idea_clarity.score, 'level': result.idea_clarity.level},
            'founder_idea_fit': dimension_payload(result.founder_idea_fit),
            'legal_employment': {'score': result.legal_employment.score, 'level': result.legal_employment.level},
            'health_energy': {'score': result.health_energy.score, 'level': result.health_energy.level},
        },
        'ai_narrative': {
            'narrative': narrative.get('founder_readiness_narrative', ''),
            'primary_strength': narrative.get('primary_strength', ''),
            'primary_risk': narrative.get('primary_risk', ''),
            'next_step_explanation': narrative.get('next_step_explanation', ''),
            'what_not_to_do': narrative.get('what_not_to_do', []),
            'confidence': narrative.get('confidence', 'LOW'),
            'is_template': narrative.get('is_template', False),
        },
        'first_action': {
            'id':              first_action.id,
            'action_type':     first_action.action_type,
            'approval_status': first_action.approval_status,
            'rationale':       first_action.rationale,
            'action_data':     first_action.action_data,
        } if first_action else None,
    }
    if stabilization_plan is not None:
        resp['stabilization_plan'] = stabilization_plan
    return resp


@phase1_bp.route('/phase1/stabilization-plan', methods=['GET'])
@limiter.limit('120 per hour')
def get_stabilization_plan():
    """
    TASK-09 / S8-1: Return the current user's stabilization plan derived from their
    latest Phase 1 FounderReadinessProfile. Returns 404 if no profile exists.

    S8-1 additions: diagnosis, allowed_actions, blocked_actions,
    runway_months_estimated, low_cost_validation_steps, review_checklist.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    profile = (
        FounderReadinessProfile.query
        .filter_by(user_id=user.id, is_latest=True)
        .first()
    )
    if not profile:
        return jsonify({'error': 'No Phase 1 assessment found. Complete Phase 1 first.'}), 404

    from src.services.phase1_rule_engine import LEVEL_HARD_BLOCK
    blockers = profile.active_blockers or []
    overall_level = profile.overall_readiness_level or 0

    if overall_level < LEVEL_HARD_BLOCK and not blockers:
        return jsonify({'stabilization_needed': False, 'stabilization_plan': None}), 200

    from src.services.stabilization_track_service import StabilizationTrackService
    dims = {
        'financial': {'score': profile.financial_readiness_score},
        'time_capacity': {'score': profile.time_capacity_score},
        'personal_stability': {'score': profile.personal_stability_score},
        'idea_clarity': {'score': profile.idea_clarity_score},
        'founder_idea_fit': {'score': profile.founder_idea_fit_score},
        'market_validity': {'score': profile.market_validity_score},
        'network_mentorship': {'score': profile.network_mentorship_score},
    }
    raw_blockers = [{'message': b, 'code': b} if isinstance(b, str) else b for b in blockers]
    plan = StabilizationTrackService().build_plan(
        blockers=raw_blockers,
        result_dimensions=dims,
    )

    # S8-1: Estimate runway months from financial score (proxy until runway recorded explicitly)
    fin_score = profile.financial_readiness_score or 50
    if fin_score >= 80:
        runway_months = 12
    elif fin_score >= 60:
        runway_months = 6
    elif fin_score >= 40:
        runway_months = 3
    elif fin_score >= 20:
        runway_months = 1
    else:
        runway_months = 0

    # S8-1: diagnosis — human-readable route context
    route = profile.recommended_route or 'STABILIZE'
    diagnosis = {
        'route': route,
        'overall_level': overall_level,
        'runway_months_estimated': runway_months,
        'runway_status': (
            'CRITICAL' if runway_months < 1 else
            'LOW' if runway_months < 3 else
            'MODERATE' if runway_months < 6 else
            'ADEQUATE'
        ),
        'active_blocker_count': len(blockers),
        'summary': (
            f'You have approximately {runway_months} month{"s" if runway_months != 1 else ""} '
            f'of runway and {len(blockers)} active blocker{"s" if len(blockers) != 1 else ""}. '
            'Complete stabilization tasks before advancing to venture-building phases.'
        ),
    }

    # S8-1: Allowed safe activities (low-risk, no capital required)
    allowed_actions = [
        {'id': 'learn', 'label': 'Learning and research', 'description': 'Study your market, customer problems, and competitors'},
        {'id': 'network', 'label': 'Networking and mentorship', 'description': 'Connect with mentors and potential advisors — free and high-leverage'},
        {'id': 'journal', 'label': 'Journaling and reflection', 'description': 'Document your ideas, assumptions, and daily observations'},
        {'id': 'low_cost_validate', 'label': 'Low-cost customer conversations', 'description': 'Talk to potential customers at zero cost — no product needed'},
        {'id': 'skills', 'label': 'Skill development', 'description': 'Build skills directly relevant to your venture idea'},
    ]

    # S8-1: Blocked high-risk actions (cannot access until stabilization resolved)
    blocked_actions = [
        {'id': 'paid_ads', 'label': 'Paid advertising', 'reason': 'Requires capital you cannot safely deploy under <3 months runway'},
        {'id': 'hire', 'label': 'Hiring or contractor spend', 'reason': 'Creates fixed obligations when runway is below safe threshold'},
        {'id': 'product_build', 'label': 'Full product build', 'reason': 'Large time and capital commitment — de-risk with conversations first'},
        {'id': 'investment_pitch', 'label': 'Seeking investment', 'reason': 'Investors require stable personal finance signal before committing'},
        {'id': 'legal_entity', 'label': 'Legal entity formation', 'reason': 'Not required until you have validated demand and stable runway'},
    ] if runway_months < 3 else []

    # S8-1: Low-cost validation steps
    low_cost_steps = [
        {'order': 1, 'title': 'Write your riskiest assumption', 'what': 'Identify the one thing that, if wrong, kills your idea', 'cost': 'Free'},
        {'order': 2, 'title': 'Identify 5 potential customers', 'what': 'Find and name specific people who would pay for your solution', 'cost': 'Free'},
        {'order': 3, 'title': 'Have 3 problem-focused conversations', 'what': 'Ask about the pain — do not pitch your solution', 'cost': 'Free'},
        {'order': 4, 'title': 'Write a 1-page concept summary', 'what': 'One page: problem, solution, who it is for, why now', 'cost': 'Free'},
        {'order': 5, 'title': 'Get 3 reactions to your summary', 'what': 'Share with people who would use it — record their honest feedback', 'cost': 'Free'},
    ]

    # S8-1: Review checklist (before re-running Phase 1)
    review_checklist = [
        {'id': 'rc_1', 'item': 'Monthly income exceeds monthly expenses'},
        {'id': 'rc_2', 'item': 'At least 3 months of expenses covered by savings or income'},
        {'id': 'rc_3', 'item': 'No debt currently in arrears or default risk'},
        {'id': 'rc_4', 'item': 'At least 5 hours per week available for venture work'},
        {'id': 'rc_5', 'item': 'Not currently experiencing burnout or significant personal crisis'},
        {'id': 'rc_6', 'item': 'Completed at least one low-cost customer conversation'},
        {'id': 'rc_7', 'item': 'Clear on who specifically would pay for your idea'},
    ]

    return jsonify({
        'stabilization_needed': True,
        'stabilization_plan': plan,
        'diagnosis': diagnosis,
        'allowed_actions': allowed_actions,
        'blocked_actions': blocked_actions,
        'low_cost_validation_steps': low_cost_steps,
        'review_checklist': review_checklist,
        'source_version': 'stabilization_v2',
    }), 200


@phase1_bp.route('/phase1/runway-update', methods=['POST'])
@limiter.limit('60 per hour')
def update_runway():
    """
    S8-1: Allow user to record a new runway estimate (months of financial runway).
    When criteria met (runway >= 3), this refreshes venture state and may
    resolve the stabilization blocker.
    """
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    data = request.get_json(silent=True) or {}
    runway_months = data.get('runway_months')
    if runway_months is None or not isinstance(runway_months, (int, float)) or runway_months < 0:
        return jsonify({'error': 'runway_months must be a non-negative number'}), 400

    profile = (
        FounderReadinessProfile.query
        .filter_by(user_id=user.id, is_latest=True)
        .first()
    )
    if not profile:
        return jsonify({'error': 'No Phase 1 profile found'}), 404

    macro = profile.macro_dimension_assessments
    prev_pulse = (
        dict(macro.get('_enablement_pulse') or {})
        if isinstance(macro, dict) and isinstance(macro.get('_enablement_pulse'), dict)
        else {}
    )
    income_stable = bool(prev_pulse.get('income_stable', profile.financial_readiness_level == 0))
    encumbered_share = float(prev_pulse.get('encumbered_runway_share') or 0.0)
    debt_pressure = prev_pulse.get('debt_pressure_level')
    has_dependants = prev_pulse.get('has_dependants')
    high_debt = prev_pulse.get('high_debt')
    reemployment_months = prev_pulse.get('reemployment_months')

    dim = Phase1RuleEngine().evaluate_financial_readiness(
        runway_months=float(runway_months),
        income_stable=income_stable,
        encumbered_runway_share=encumbered_share,
        debt_pressure_level=debt_pressure,
        has_dependants=has_dependants,
        high_debt=high_debt,
        reemployment_months=reemployment_months,
    )
    new_fin_score = dim.score
    old_fin_score = profile.financial_readiness_score or 50
    profile.financial_readiness_score = new_fin_score
    profile.financial_readiness_level = dim.level

    now_iso = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    if profile.raw_ai_analysis is None or isinstance(profile.raw_ai_analysis, dict):
        next_raw = dict(profile.raw_ai_analysis or {})
        snap = dict(next_raw.get('runway_snapshot') or {}) if isinstance(next_raw.get('runway_snapshot'), dict) else {}
        snap.update({
            'runway_months': float(runway_months),
            'has_income': income_stable,
            'income_stable': income_stable,
            'updated_at': now_iso,
        })
        next_raw['runway_snapshot'] = snap
        profile.raw_ai_analysis = next_raw

    if macro is None or isinstance(macro, dict):
        next_macro = dict(macro or {})
        next_pulse = dict(prev_pulse)
        next_pulse.update({
            'recorded_at': now_iso,
            'financial_runway_months': float(runway_months),
            'income_stable': income_stable,
        })
        next_macro['_enablement_pulse'] = next_pulse
        profile.macro_dimension_assessments = next_macro

    # Check if runway update resolves the blocker (>= 3 months and no soft/hard financial blocker)
    blocker_resolved = runway_months >= 3 and dim.level < 3

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'Failed to save runway update'}), 500

    # Trigger state refresh (non-blocking)
    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    # If materially changed, fire change impact
    if abs(new_fin_score - old_fin_score) >= 10:
        try:
            from src.services.change_impact_trigger import maybe_create_change_impact
            venture_id = getattr(profile, 'venture_id', None)
            maybe_create_change_impact(
                user_id=user.id,
                venture_id=venture_id,
                phase=1,
                old_score=old_fin_score,
                new_score=new_fin_score,
                change_description=f'User updated runway estimate to {runway_months} months.',
            )
            db.session.commit()
        except Exception:
            db.session.rollback()

    return jsonify({
        'runway_months': runway_months,
        'blocker_resolved': blocker_resolved,
        'new_financial_score': new_fin_score,
        'message': (
            'Runway updated. Re-run your Phase 1 assessment to check if blockers are resolved.'
            if blocker_resolved
            else 'Runway recorded. Complete stabilization tasks and reach 3+ months runway to unlock next phases.'
        ),
    }), 200


# ── TASK-10: Version History ──────────────────────────────────────────────────
@phase1_bp.route('/phase1/history', methods=['GET'])
@limiter.limit('60 per hour')
def get_phase1_history():
    """Return a bounded page of the authenticated user's profile history."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    profiles, pagination = _paginate_history(
        FounderReadinessProfile.query
        .filter_by(user_id=user.id),
        FounderReadinessProfile.version.desc(),
        FounderReadinessProfile.id.desc(),
    )
    return jsonify({
        'phase': 1,
        'phase_label': 'Self Discovery',
        'deliverable': 'Founder Readiness Profile',
        'versions': [
            {
                'version':         p.version,
                'is_latest':       p.is_latest,
                'overall_level':   p.overall_readiness_level,
                'overall_score':   p.confidence_score,
                'blockers':        p.active_blockers or [],
                'created_at':      p.created_at.isoformat() if p.created_at else None,
            }
            for p in profiles
        ],
        **pagination,
    }), 200
