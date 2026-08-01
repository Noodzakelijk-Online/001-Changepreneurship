"""
Phase 7 API ΓÇö Sprint 13
========================
CEO Section 7: "Does the venture work when real people, money, operations, and constraints are involved?"

Endpoints:
  GET  /api/v1/phase7/prototype-test    ΓÇö load current responses
  PATCH /api/v1/phase7/prototype-test   ΓÇö upsert responses
  GET  /api/v1/phase7/readiness         ΓÇö live scale readiness assessment
  POST /api/v1/phase7/submit            ΓÇö generate Business Prototype Test Report
  GET  /api/v1/phase7/report            ΓÇö latest Test Report
"""
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify

from src.models.assessment import db
from src.models.prototype_testing import PrototypeTestData, PrototypeTestResult
from src.models.venture_record import VentureRecord
from src.services.phase7_prototype_service import (
    assess_scale_readiness,
    generate_report,
    validate_for_submit,
    REQUIRED_FOR_SUBMIT,
)
from src.utils.auth import verify_session_token
from src.utils.phase_access import require_phase_unlocked
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

phase7_bp = Blueprint('phase7', __name__)

TOTAL_QUESTIONS = 12  # 6 sections ├ù 2 questions each


def _active_venture(user_id: int) -> VentureRecord | None:
    return (
        VentureRecord.query
        .filter_by(user_id=user_id, is_active=True)
        .order_by(VentureRecord.version.desc())
        .first()
    )


def _get_or_create_data(user_id: int, venture_id) -> PrototypeTestData:
    record = PrototypeTestData.query.filter_by(user_id=user_id).first()
    if not record:
        record = PrototypeTestData(
            user_id=user_id,
            venture_id=venture_id,
            responses={},
        )
        db.session.add(record)
        db.session.flush()
    return record


# ΓöÇΓöÇΓöÇ GET /api/v1/phase7/prototype-test ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase7_bp.route('/phase7/prototype-test', methods=['GET'])
@limiter.limit('60 per hour')
def get_prototype_test():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    record = PrototypeTestData.query.filter_by(user_id=user.id).first()
    if not record:
        return jsonify({'responses': {}, 'completed': False, 'completion_pct': 0}), 200

    answered = sum(1 for v in (record.responses or {}).values()
                   if v is not None and str(v).strip())
    pct = int(min(answered / TOTAL_QUESTIONS, 1.0) * 100)

    return jsonify({
        'responses':      record.responses or {},
        'completed':      record.completed,
        'completion_pct': pct,
        'updated_at':     record.updated_at.isoformat() if record.updated_at else None,
    }), 200


# ΓöÇΓöÇΓöÇ PATCH /api/v1/phase7/prototype-test ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase7_bp.route('/phase7/prototype-test', methods=['PATCH'])
@limiter.limit('120 per hour')
def upsert_prototype_test():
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

    return jsonify({'saved': True, 'total_responses': len(merged)}), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase7/readiness ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase7_bp.route('/phase7/readiness', methods=['GET'])
@limiter.limit('60 per hour')
def get_readiness():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    record = PrototypeTestData.query.filter_by(user_id=user.id).first()
    responses = record.responses if record else {}

    assessment = assess_scale_readiness(responses)
    can_submit, msg = validate_for_submit(responses)

    return jsonify({
        'scale_readiness': assessment['signal'],
        'scale_score':     assessment['score'],
        'components':      assessment['components'],
        'blockers':        assessment['blockers'],
        'can_submit':      can_submit,
        'submit_message':  msg if not can_submit else None,
    }), 200


# ΓöÇΓöÇΓöÇ POST /api/v1/phase7/submit ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase7_bp.route('/phase7/submit', methods=['POST'])
@limiter.limit('10 per hour')
def submit_prototype_test():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    locked = require_phase_unlocked(user.id, 'business_prototype_testing')
    if locked:
        return locked

    record = PrototypeTestData.query.filter_by(user_id=user.id).first()
    if not record:
        return jsonify({'error': 'No prototype test data found'}), 400

    can_submit, msg = validate_for_submit(record.responses or {})
    if not can_submit:
        return jsonify({'error': msg}), 422

    venture = _active_venture(user.id)
    venture_dict = {'venture_name': venture.idea_raw or 'Your Venture'} if venture else {}

    report_data = generate_report(venture_dict, record.responses or {})

    assessment = assess_scale_readiness(record.responses or {})
    decision   = report_data['decision']

    result = PrototypeTestResult(
        user_id        = user.id,
        venture_id     = venture.id if venture else None,
        result_data    = report_data,
        scale_readiness = assessment['signal'],
        scale_score    = assessment['score'],
        decision       = decision,
        ready_to_scale = report_data.get('ready_to_scale', False),
    )
    db.session.add(result)

    record.completed  = True
    record.updated_at = datetime.utcnow()
    db.session.commit()

    # --- Action Loop: auto-create follow-on action for Phase 7 ---
    try:
        from src.utils.action_loop import create_phase_action
        is_blocked = not report_data.get('ready_to_scale', False)
        create_phase_action(
            user_id=user.id, phase_num=7,
            is_blocked=is_blocked,
            score=assessment.get('score'),
            db=db,
        )
    except Exception as exc:
        logger.warning(
            "Phase 7 action loop failed user_id=%s error_type=%s — skipping",
            user.id,
            type(exc).__name__,
        )

    logger.info('Phase7 submit user=%s decision=%s score=%s', user.id, decision, assessment['score'])
    return jsonify({'success': True, 'report': result.to_dict()}), 201


# ΓöÇΓöÇΓöÇ GET /api/v1/phase7/report ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase7_bp.route('/phase7/report', methods=['GET'])
@limiter.limit('2000 per hour' if __import__('os').getenv('ENABLE_TEST_HELPERS', 'false').lower() in ('1', 'true', 'yes') else '60 per hour')
def get_report():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    # 1. Return existing report
    result = (
        PrototypeTestResult.query
        .filter_by(user_id=user.id)
        .order_by(PrototypeTestResult.generated_at.desc())
        .first()
    )
    if result:
        return jsonify({'report': result.to_dict()}), 200

    # 2. Auto-generate from saved PrototypeTestData responses
    venture = _active_venture(user.id)
    data_record = PrototypeTestData.query.filter_by(user_id=user.id).first()
    responses = {}

    if data_record and data_record.responses:
        responses = data_record.responses
    else:
        # Fallback: build from AssessmentResponse table
        from src.models.assessment import Assessment, AssessmentResponse
        assessment = (
            Assessment.query
            .filter_by(user_id=user.id, phase_id='business_prototype_testing', is_completed=True)
            .order_by(Assessment.started_at.desc())
            .first()
        )
        if assessment:
            resp_rows = AssessmentResponse.query.filter_by(assessment_id=assessment.id).all()
            responses = {r.question_id: r.get_response_value() for r in resp_rows if r.get_response_value()}

    if not responses:
        return jsonify({'report': None}), 200

    try:
        venture_dict = {'venture_name': venture.idea_raw or 'Your Venture'} if venture else {}
        report_data = generate_report(venture_dict, responses)
        assessment_result = assess_scale_readiness(responses)
        new_result = PrototypeTestResult(
            user_id=user.id,
            venture_id=venture.id if venture else None,
            result_data=report_data,
            scale_readiness=assessment_result['signal'],
            scale_score=assessment_result['score'],
            decision=report_data['decision'],
            ready_to_scale=report_data.get('ready_to_scale', False),
        )
        db.session.add(new_result)
        if data_record:
            data_record.completed = True
        db.session.commit()
        return jsonify({'report': new_result.to_dict()}), 200
    except Exception as exc:
        logger.warning(
            "Phase 7 report auto-gen failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({'report': None}), 200
