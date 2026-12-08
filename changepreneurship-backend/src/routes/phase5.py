"""
Phase 5 API ΓÇö Sprint 11
========================
CEO Section 5: "Do real people respond positively to this specific concept?"

Endpoints:
  GET  /api/v1/phase5/concept-tests     ΓÇö load current responses
  PATCH /api/v1/phase5/concept-tests    ΓÇö upsert responses
  GET  /api/v1/phase5/adoption-signal   ΓÇö live adoption signal (no submit)
  POST /api/v1/phase5/submit            ΓÇö assess adoption + generate result
  GET  /api/v1/phase5/result            ΓÇö latest Product Concept Test Result
"""
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify

from src.models.assessment import db
from src.models.concept_testing import ConceptTestData, ConceptTestResult
from src.models.venture_record import VentureRecord
from src.services.phase5_concept_service import Phase5ConceptService
from src.utils.auth import verify_session_token
from src.utils.phase_access import require_phase_unlocked, venture_scoped_first
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

phase5_bp = Blueprint('phase5', __name__)
_svc = Phase5ConceptService()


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


def _evaluate_phase_gates(user_id: int, venture_id, phase_num: int) -> dict:
    """TASK-22: Non-blocking gate evaluation. Returns warn-only summary for phase response."""
    try:
        from src.services.phase_gate_evaluator import PhaseGateEvaluator
        verdicts = PhaseGateEvaluator().evaluate_all(user_id, venture_id)
        verdict = verdicts.get(phase_num, {})
        required = verdict.get('validation_missing', [])
        return {
            'required_gates': [{'reason': r, 'met': False} for r in required],
            'all_required_met': len(required) == 0,
        }
    except Exception as exc:
        logger.error(
            'Phase gate response unavailable user_id=%s phase=%s error_type=%s',
            user_id,
            phase_num,
            type(exc).__name__,
        )
        return {
            'required_gates': [],
            'all_required_met': False,
            'evaluation_status': 'UNAVAILABLE',
        }


def _active_venture(user_id: int) -> VentureRecord | None:
    return (
        VentureRecord.query
        .filter_by(user_id=user_id, is_active=True)
        .order_by(VentureRecord.version.desc())
        .first()
    )


def _get_or_create_data(user_id: int, venture_id: int | None) -> ConceptTestData:
    record = venture_scoped_first(ConceptTestData, user_id, venture_id)
    if not record:
        record = ConceptTestData(
            user_id=user_id,
            venture_id=venture_id,
            responses={},
        )
        db.session.add(record)
        db.session.flush()
    elif venture_id is not None and record.venture_id is None:
        record.venture_id = venture_id
    return record


# ΓöÇΓöÇΓöÇ GET /api/v1/phase5/concept-tests ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase5_bp.route('/phase5/concept-tests', methods=['GET'])
@limiter.limit('60 per hour')
def get_concept_tests():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    record = venture_scoped_first(ConceptTestData, user.id, venture.id if venture else None)
    if not record:
        return jsonify({'responses': {}, 'completed': False, 'completion_pct': 0}), 200

    total_q = 17  # total questions across all 4 sections
    answered = sum(1 for v in (record.responses or {}).values()
                   if v is not None and str(v).strip())
    pct = int(min(answered / total_q, 1.0) * 100)

    return jsonify({
        'responses':      record.responses or {},
        'completed':      record.completed,
        'completion_pct': pct,
        'updated_at':     record.updated_at.isoformat() if record.updated_at else None,
    }), 200


# ΓöÇΓöÇΓöÇ PATCH /api/v1/phase5/concept-tests ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase5_bp.route('/phase5/concept-tests', methods=['PATCH'])
@limiter.limit('120 per hour')
def upsert_concept_tests():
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
            'product_concept_testing',
            venture_id=venture.id if venture else None,
        )
    except Exception:
        pass

    total_q = 17
    answered = sum(1 for v in merged.values() if v is not None and str(v).strip())
    pct = int(min(answered / total_q, 1.0) * 100)

    return jsonify({
        'responses':      merged,
        'completion_pct': pct,
        'updated_at':     record.updated_at.isoformat(),
    }), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase5/adoption-signal ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

def adoption_signal():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    record = ConceptTestData.query.filter_by(user_id=user.id).first()
    responses = record.responses if record else {}
    result = _svc.assess_adoption(responses)
    return jsonify(result), 200


# ΓöÇΓöÇΓöÇ POST /api/v1/phase5/submit ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase5_bp.route('/phase5/submit', methods=['POST'])
@limiter.limit('20 per hour')
def submit_concept_test():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    locked = require_phase_unlocked(user.id, 'product_concept_testing')
    if locked:
        return locked

    venture = _active_venture(user.id)
    venture_id = venture.id if venture else None
    record = venture_scoped_first(ConceptTestData, user.id, venture_id)
    if not record:
        return jsonify({'error': 'No concept test data found. Save responses first.'}), 404

    ok, msg = _svc.validate_for_submit(record.responses or {})
    if not ok:
        return jsonify({'error': msg}), 422

    from src.models.business_pillars import BusinessPillarsBlueprint
    phase4_bp_row = venture_scoped_first(
        BusinessPillarsBlueprint,
        user.id,
        venture_id,
        order_col=BusinessPillarsBlueprint.id.desc(),
    )
    result_dict = _svc.generate_result(
        venture,
        record.responses,
        phase4_blueprint=phase4_bp_row.blueprint_data if phase4_bp_row else None,
    )

    # Persist result (allow multiple; latest is the one we return)
    result_row = ConceptTestResult(
        user_id=user.id,
        venture_id=venture_id,
        result_data=result_dict,
        adoption_signal=result_dict['adoption_signal'],
        decision=result_dict['decision'],
        ready_for_business_dev=result_dict['ready_for_business_dev'],
    )
    db.session.add(result_row)

    # Record traceable concept test evidence without bypassing external validation
    try:
        from src.models.ecosystem import EvidenceLedgerEntry
        summary = result_dict.get('response_summary') or {}
        contacts = summary.get('total_contacted') or 0
        conversions = summary.get('conversions') or 0
        if contacts > 0:
            ev_desc = (
                f"Phase 5 concept test: {contacts} participant(s) contacted, "
                f"{conversions} concrete commitment(s). Signal: {result_dict['adoption_signal']}."
            )
            ev_strength = 'BEHAVIORAL' if conversions > 0 else 'DIRECT'
            existing_ev = EvidenceLedgerEntry.query.filter_by(
                user_id=user.id,
                venture_id=venture_id,
                phase=5,
                evidence_type='EXPERIMENT',
            ).first()
            if existing_ev:
                existing_ev.strength = ev_strength
                existing_ev.description = ev_desc
                existing_ev.collected_at = datetime.utcnow().date()
            else:
                db.session.add(EvidenceLedgerEntry(
                    user_id=user.id,
                    venture_id=venture_id,
                    phase=5,
                    evidence_type='EXPERIMENT',
                    strength=ev_strength,
                    description=ev_desc,
                    collected_at=datetime.utcnow().date(),
                    externally_validated=False,
                    validated_by=None,
                ))
    except Exception as exc:
        logger.warning(
            "Phase 5 evidence sync failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )

    record.completed  = True
    record.updated_at = datetime.utcnow()
    db.session.commit()
    try:
        from src.services.knowledge_graph_engine import KnowledgeGraphEngine
        KnowledgeGraphEngine().record_phase_save_watermarks(
            user.id,
            'product_concept_testing',
            venture_id=venture.id if venture else None,
        )
    except Exception:
        pass

    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    # --- Action Loop: auto-create follow-on action for Phase 5 ---
    try:
        from src.utils.action_loop import create_phase_action
        is_blocked = not result_dict.get('ready_for_business_dev', False)
        create_phase_action(
            user_id=user.id, phase_num=5,
            extra_data={'venture_id': venture.id} if venture else {},
            is_blocked=is_blocked,
            db=db,
        )
    except Exception as exc:
        logger.warning(
            "Phase 5 action loop failed user_id=%s error_type=%s \u2014 skipping",
            user.id,
            type(exc).__name__,
        )

    # TASK-22: Phase gate evaluation — warn-only, never block (CEO §3.3)
    gates_summary = _evaluate_phase_gates(user.id, venture.id if venture else None, phase_num=5)
    payload = result_row.to_dict()
    payload['result'] = result_row.result_data or {}
    payload['gates'] = gates_summary
    return jsonify(payload), 201


# ΓöÇΓöÇΓöÇ GET /api/v1/phase5/result ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase5_bp.route('/phase5/result', methods=['GET'])
@limiter.limit('60 per hour')
def get_result():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    venture_id = venture.id if venture else None

    # 1. Return existing result
    row = venture_scoped_first(
        ConceptTestResult,
        user.id,
        venture_id,
        order_col=ConceptTestResult.generated_at.desc(),
    )
    if row:
        payload = row.to_dict()
        payload['result'] = row.result_data or {}
        return jsonify(payload), 200

    # 2. Auto-generate from saved ConceptTestData responses
    data_record = venture_scoped_first(ConceptTestData, user.id, venture_id)
    responses = {}

    if data_record and data_record.responses:
        responses = data_record.responses
    else:
        # Fallback: build from AssessmentResponse table
        from src.models.assessment import Assessment, AssessmentResponse
        assessment = (
            Assessment.query
            .filter_by(user_id=user.id, phase_id='product_concept_testing', is_completed=True)
            .order_by(Assessment.started_at.desc())
            .first()
        )
        if assessment:
            resp_rows = AssessmentResponse.query.filter_by(assessment_id=assessment.id).all()
            responses = {r.question_id: r.get_response_value() for r in resp_rows if r.get_response_value()}

    if not responses:
        return jsonify({'result': None}), 200

    try:
        result_dict = _svc.generate_result(venture, responses)
        result_row = ConceptTestResult(
            user_id=user.id,
            venture_id=venture.id if venture else None,
            result_data=result_dict,
            adoption_signal=result_dict['adoption_signal'],
            decision=result_dict['decision'],
            ready_for_business_dev=result_dict['ready_for_business_dev'],
        )
        db.session.add(result_row)
        if data_record:
            data_record.completed = True
        db.session.commit()
        payload = result_row.to_dict()
        payload['result'] = result_row.result_data or {}
        return jsonify(payload), 200
    except Exception as exc:
        logger.warning(
            "Phase 5 result auto-gen failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({'result': None}), 200


# ── TASK-10: Version History ──────────────────────────────────────────────────
@phase5_bp.route('/phase5/history', methods=['GET'])
@limiter.limit('60 per hour')
def get_phase5_history():
    """Return bounded result history for the authenticated user's active venture."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    venture = _active_venture(user.id)
    query = ConceptTestResult.query.filter(False)
    if venture:
        query = ConceptTestResult.query.filter_by(
            user_id=user.id,
            venture_id=venture.id,
        )
    results, pagination = _paginate_history(
        query,
        ConceptTestResult.generated_at.desc(),
        ConceptTestResult.id.desc(),
    )
    first_offset = (pagination['page'] - 1) * pagination['per_page']
    return jsonify({
        'phase': 5,
        'phase_label': 'Concept Testing',
        'deliverable': 'Concept Test Result',
        'versions': [
            {
                'version':    first_offset + i + 1,
                'is_latest':  first_offset + i == 0,
                'decision':   r.decision,
                'ready_for_business_dev': r.ready_for_business_dev,
                'created_at': r.generated_at.isoformat() if r.generated_at else None,
            }
            for i, r in enumerate(results)
        ],
        **pagination,
    }), 200
