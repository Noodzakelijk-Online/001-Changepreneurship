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
from src.utils.phase_access import require_phase_unlocked, venture_scoped_first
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
    record = venture_scoped_first(PrototypeTestData, user_id, venture_id)
    if not record:
        record = PrototypeTestData(
            user_id=user_id,
            venture_id=venture_id,
            responses={},
        )
        db.session.add(record)
        db.session.flush()
    elif venture_id is not None and record.venture_id is None:
        record.venture_id = venture_id
    return record


# ΓöÇΓöÇΓöÇ GET /api/v1/phase7/prototype-test ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase7_bp.route('/phase7/prototype-test', methods=['GET'])
@limiter.limit('60 per hour')
def get_prototype_test():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    record = venture_scoped_first(PrototypeTestData, user.id, venture.id if venture else None)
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
    try:
        from src.services.knowledge_graph_engine import KnowledgeGraphEngine
        KnowledgeGraphEngine().record_phase_save_watermarks(
            user.id,
            'business_prototype_testing',
            venture_id=venture.id if venture else None,
        )
    except Exception:
        pass

    return jsonify({'saved': True, 'total_responses': len(merged)}), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase7/readiness ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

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

    venture = _active_venture(user.id)
    venture_id = venture.id if venture else None
    record = venture_scoped_first(PrototypeTestData, user.id, venture_id)
    if not record:
        return jsonify({'error': 'No prototype test data found'}), 400

    can_submit, msg = validate_for_submit(record.responses or {})
    if not can_submit:
        return jsonify({'error': msg}), 422

    venture_dict = {'venture_name': venture.idea_raw or 'Your Venture'} if venture else {}
    upstream_plan = _load_upstream_plan(user.id, venture_id)

    report_data = generate_report(venture_dict, record.responses or {}, upstream_plan=upstream_plan)

    assessment = assess_scale_readiness(record.responses or {})
    decision   = report_data['decision']

    result = PrototypeTestResult(
        user_id        = user.id,
        venture_id     = venture_id,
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
    try:
        from src.services.knowledge_graph_engine import KnowledgeGraphEngine
        KnowledgeGraphEngine().record_phase_save_watermarks(
            user.id,
            'business_prototype_testing',
            venture_id=venture.id if venture else None,
        )
    except Exception:
        pass

    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    # --- Action Loop: auto-create follow-on action for Phase 7 ---
    try:
        from src.utils.action_loop import create_phase_action
        is_blocked = not report_data.get('ready_to_scale', False)
        create_phase_action(
            user_id=user.id, phase_num=7,
            extra_data={'venture_id': venture.id} if venture else {},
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

    venture = _active_venture(user.id)
    venture_id = venture.id if venture else None

    # 1. Return existing report
    result = venture_scoped_first(
        PrototypeTestResult,
        user.id,
        venture_id,
        order_col=PrototypeTestResult.generated_at.desc(),
    )
    if result:
        return jsonify({'report': result.to_dict()}), 200

    # 2. Auto-generate from saved PrototypeTestData responses
    data_record = venture_scoped_first(PrototypeTestData, user.id, venture_id)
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
        upstream_plan = _load_upstream_plan(user.id, venture_id)
        report_data = generate_report(venture_dict, responses, upstream_plan=upstream_plan)
        assessment_result = assess_scale_readiness(responses)
        new_result = PrototypeTestResult(
            user_id=user.id,
            venture_id=venture_id,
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


def _load_upstream_plan(user_id: int, venture_id: int | None) -> dict:
    """Gather planned Phase 4/5/6 benchmarks for Phase 7 plan-vs-actual comparison."""
    from src.models.business_pillars import BusinessPillarsBlueprint
    from src.models.concept_testing import ConceptTestResult
    from src.models.business_development import BusinessDevData

    blueprint = venture_scoped_first(
        BusinessPillarsBlueprint,
        user_id,
        venture_id,
        order_col=BusinessPillarsBlueprint.generated_at.desc(),
    )
    concept = venture_scoped_first(
        ConceptTestResult,
        user_id,
        venture_id,
        order_col=ConceptTestResult.generated_at.desc(),
    )
    dev_data = venture_scoped_first(
        BusinessDevData,
        user_id,
        venture_id,
        order_col=BusinessDevData.updated_at.desc(),
    )
    bp_data = (blueprint.blueprint_data or {}) if blueprint else {}
    raw_fm = bp_data.get('financial_model') if isinstance(bp_data.get('financial_model'), dict) else {}
    fm = dict(raw_fm)
    projections = fm.get('projections')
    if isinstance(projections, list) and projections:
        y1_proj = next(
            (p for p in projections if isinstance(p, dict) and p.get('year') == 1),
            projections[0] if isinstance(projections[0], dict) else None,
        )
        if y1_proj is not None:
            fm.setdefault('year_1_revenue', y1_proj.get('revenue'))
            fm.setdefault('year_1_costs', y1_proj.get('costs'))

    p5_res = (concept.result_data or {}) if concept else {}
    p5_resp_summary = p5_res.get('response_summary') if isinstance(p5_res.get('response_summary'), dict) else {}
    p5_upstream_ctx = p5_res.get('upstream_context') if isinstance(p5_res.get('upstream_context'), dict) else {}
    p5_conv_rate = p5_resp_summary.get('conversion_rate')
    if p5_conv_rate is None:
        p5_conv_rate = p5_upstream_ctx.get('conversion_rate_pct')

    p6_resp = (dev_data.responses or {}) if dev_data else {}
    p6_roadmap = {
        k: v for k, v in p6_resp.items()
        if k in ('bd-s2-1', 'bd-s2-2', 'bd-s3-1', 'bd-s5-3', 'bd-s5-4', 'bd-s5-5')
    }
    if p6_resp.get('bd-s5-3'):
        p6_roadmap['next_30_days'] = p6_resp.get('bd-s5-3')

    return {
        'financial_model': fm,
        'phase5_summary': {
            'adoption_signal': concept.adoption_signal if concept else None,
            'decision': concept.decision if concept else None,
            'conversion_rate': p5_conv_rate,
            'commitments': p5_res.get('commitments') or p5_res.get('evidence_basis'),
        },
        'phase6_roadmap': p6_roadmap,
    }


@phase7_bp.route('/phase7/history', methods=['GET'])
@limiter.limit('60 per hour')
def get_phase7_history():
    """Return bounded prototype test result history for the active venture."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    venture = _active_venture(user.id)
    query = PrototypeTestResult.query.filter(False)
    if venture:
        query = PrototypeTestResult.query.filter_by(
            user_id=user.id,
            venture_id=venture.id,
        )
    rows = (
        query.order_by(PrototypeTestResult.generated_at.desc(), PrototypeTestResult.id.desc())
        .limit(100)
        .all()
    )
    return jsonify({
        'phase': 7,
        'phase_label': 'Prototype Testing',
        'deliverable': 'Business Prototype Test Report',
        'total': len(rows),
        'page': 1,
        'per_page': 100,
        'pages': 1 if rows else 0,
        'has_next': False,
        'has_previous': False,
        'versions': [
            {
                'version': i + 1,
                'is_latest': i == 0,
                'decision': r.decision,
                'scale_readiness': r.scale_readiness,
                'scale_score': r.scale_score,
                'ready_to_scale': r.ready_to_scale,
                'created_at': r.generated_at.isoformat() if r.generated_at else None,
            }
            for i, r in enumerate(rows)
        ],
    }), 200
