"""
Phase 6 API ΓÇö Sprint 12
========================
CEO Section 6: "Can we build the necessary business components so the venture can actually function?"

Endpoints:
  GET  /api/v1/phase6/business-dev      ΓÇö load current responses
  PATCH /api/v1/phase6/business-dev     ΓÇö upsert responses
  GET  /api/v1/phase6/readiness         ΓÇö live readiness assessment
  POST /api/v1/phase6/submit            ΓÇö generate Personalized Venture Environment
  GET  /api/v1/phase6/environment       ΓÇö latest Venture Environment
"""
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify

from src.models.assessment import db
from src.models.business_development import BusinessDevData, VentureEnvironment
from src.models.venture_record import VentureRecord
from src.services.phase6_business_dev_service import Phase6BusinessDevService
from src.utils.auth import verify_session_token
from src.utils.phase_access import require_phase_unlocked
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

phase6_bp = Blueprint('phase6', __name__)
_svc = Phase6BusinessDevService()


def _active_venture(user_id: int) -> VentureRecord | None:
    return (
        VentureRecord.query
        .filter_by(user_id=user_id, is_active=True)
        .order_by(VentureRecord.version.desc())
        .first()
    )


def _get_or_create_data(user_id: int, venture_id: int | None) -> BusinessDevData:
    record = BusinessDevData.query.filter_by(user_id=user_id).first()
    if not record:
        record = BusinessDevData(
            user_id=user_id,
            venture_id=venture_id,
            responses={},
        )
        db.session.add(record)
        db.session.flush()
    return record


# ΓöÇΓöÇΓöÇ GET /api/v1/phase6/business-dev ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase6_bp.route('/phase6/business-dev', methods=['GET'])
@limiter.limit('60 per hour')
def get_business_dev():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    record = BusinessDevData.query.filter_by(user_id=user.id).first()
    if not record:
        return jsonify({'responses': {}, 'completed': False, 'completion_pct': 0}), 200

    total_q = 19
    answered = sum(1 for v in (record.responses or {}).values()
                   if v is not None and str(v).strip())
    pct = int(min(answered / total_q, 1.0) * 100)

    return jsonify({
        'responses':      record.responses or {},
        'completed':      record.completed,
        'completion_pct': pct,
        'updated_at':     record.updated_at.isoformat() if record.updated_at else None,
    }), 200


# ΓöÇΓöÇΓöÇ PATCH /api/v1/phase6/business-dev ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase6_bp.route('/phase6/business-dev', methods=['PATCH'])
@limiter.limit('120 per hour')
def upsert_business_dev():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    body = request.get_json(silent=True) or {}
    new_responses = body.get('responses', {})
    if not isinstance(new_responses, dict):
        return jsonify({'error': 'responses must be a dict'}), 422

    venture = _active_venture(user.id)
    record  = _get_or_create_data(user.id, venture.id if venture else None)

    merged = {**(record.responses or {}), **new_responses}
    record.responses  = merged
    record.updated_at = datetime.utcnow()
    db.session.commit()

    total_q = 19
    answered = sum(1 for v in merged.values() if v is not None and str(v).strip())
    pct = int(min(answered / total_q, 1.0) * 100)

    return jsonify({
        'responses':      merged,
        'completion_pct': pct,
        'updated_at':     record.updated_at.isoformat(),
    }), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase6/readiness ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase6_bp.route('/phase6/readiness', methods=['GET'])
@limiter.limit('60 per hour')
def readiness():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    record = BusinessDevData.query.filter_by(user_id=user.id).first()
    responses = record.responses if record else {}
    result = _svc.assess_readiness(responses)
    return jsonify(result), 200


# ΓöÇΓöÇΓöÇ POST /api/v1/phase6/submit ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase6_bp.route('/phase6/submit', methods=['POST'])
@limiter.limit('20 per hour')
def submit_business_dev():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    locked = require_phase_unlocked(user.id, 'business_development')
    if locked:
        return locked

    record = BusinessDevData.query.filter_by(user_id=user.id).first()
    if not record:
        return jsonify({'error': 'No business development data found. Save responses first.'}), 404

    ok, msg = _svc.validate_for_submit(record.responses or {})
    if not ok:
        return jsonify({'error': msg}), 422

    venture = _active_venture(user.id)
    env_dict = _svc.generate_environment(venture, record.responses)

    env_row = VentureEnvironment(
        user_id=user.id,
        venture_id=venture.id if venture else None,
        environment_data=env_dict,
        readiness_score=env_dict['readiness_score'],
        operational_ready=env_dict['operational_ready'],
        decision=env_dict['decision'],
    )
    db.session.add(env_row)

    record.completed  = True
    record.updated_at = datetime.utcnow()
    db.session.commit()

    # --- Action Loop: auto-create follow-on action for Phase 6 ---
    try:
        from src.utils.action_loop import create_phase_action
        is_blocked = not env_dict.get('operational_ready', False)
        create_phase_action(
            user_id=user.id, phase_num=6,
            is_blocked=is_blocked,
            score=env_dict.get('readiness_score'),
            db=db,
        )
    except Exception as exc:
        logger.warning("Phase 6 action loop failed for user %s: %s \u2014 skipping", user.id, exc)

    payload = env_row.to_dict()
    payload['environment'] = env_row.environment_data or {}
    return jsonify(payload), 201


# ΓöÇΓöÇΓöÇ GET /api/v1/phase6/environment ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase6_bp.route('/phase6/environment', methods=['GET'])
@limiter.limit('60 per hour')
def get_environment():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    # 1. Return existing environment
    row = (
        VentureEnvironment.query
        .filter_by(user_id=user.id)
        .order_by(VentureEnvironment.generated_at.desc())
        .first()
    )
    if row:
        payload = row.to_dict()
        payload['environment'] = row.environment_data or {}
        return jsonify(payload), 200

    # 2. Auto-generate from saved BusinessDevData responses
    venture = _active_venture(user.id)
    data_record = BusinessDevData.query.filter_by(user_id=user.id).first()
    responses = {}

    if data_record and data_record.responses:
        responses = data_record.responses
    else:
        # Fallback: build from AssessmentResponse table
        from src.models.assessment import Assessment, AssessmentResponse
        assessment = (
            Assessment.query
            .filter_by(user_id=user.id, phase_id='business_development', is_completed=True)
            .order_by(Assessment.started_at.desc())
            .first()
        )
        if assessment:
            resp_rows = AssessmentResponse.query.filter_by(assessment_id=assessment.id).all()
            responses = {r.question_id: r.get_response_value() for r in resp_rows if r.get_response_value()}

    if not responses:
        return jsonify({'environment': None}), 200

    try:
        env_dict = _svc.generate_environment(venture, responses)
        env_row = VentureEnvironment(
            user_id=user.id,
            venture_id=venture.id if venture else None,
            environment_data=env_dict,
            readiness_score=env_dict['readiness_score'],
            operational_ready=env_dict['operational_ready'],
            decision=env_dict['decision'],
        )
        db.session.add(env_row)
        if data_record:
            data_record.completed = True
        db.session.commit()
        payload = env_row.to_dict()
        payload['environment'] = env_row.environment_data or {}
        return jsonify(payload), 200
    except Exception as exc:
        logger.warning("Phase 6 environment auto-gen failed for user %s: %s", user.id, exc)
        return jsonify({'environment': None}), 200
