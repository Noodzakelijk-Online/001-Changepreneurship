"""
Phase 4 API ΓÇö Sprint 10
========================
CEO Section 4: "Can this idea become a coherent business?"

Endpoints:
  GET  /api/v1/phase4/pillars          ΓÇö load current pillar data
  PATCH /api/v1/phase4/pillars         ΓÇö upsert one or more pillars
  POST /api/v1/phase4/submit           ΓÇö assess coherence + generate blueprint
  GET  /api/v1/phase4/blueprint        ΓÇö latest blueprint
  GET  /api/v1/phase4/coherence        ΓÇö coherence assessment (no submit)
"""
import json
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify

from src.models.assessment import db, lock_user_rows_for_update
from src.models.business_pillars import (
    BusinessPillarsData, BusinessPillarsBlueprint,
)
from src.models.market_research import MarketContext, MarketValidityReport
from src.models.venture_record import VentureRecord
from src.services.assumption_tracker import (
    ASSUMPTION_TYPE_HYPOTHESIS,
    PROVENANCE_SYSTEM_RULE,
)
from src.services.phase4_pillars_service import Phase4PillarsService, PILLAR_KEYS
from src.utils.auth import verify_session_token
from src.utils.phase_access import require_phase_unlocked
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

phase4_bp = Blueprint('phase4', __name__)
_svc = Phase4PillarsService()

_PILLAR_RESPONSE_QUESTIONS = {
    'value_proposition': ('value-proposition-canvas',),
    'customer_structure': ('target-segments', 'segment-priority'),
    'revenue_model': ('revenue-model',),
    'cost_structure': ('financial-projections', 'funding-strategy'),
    'delivery_model': ('customer-acquisition', 'marketing-channels'),
    'market_positioning': ('unique-selling-proposition',),
    'operations': ('key-resources', 'key-partnerships', 'business-model-canvas'),
    'success_metrics': ('launch-timeline',),
    'strategic_risks': ('risk-register',),
}


def _flatten_assessment_responses(responses: dict) -> dict:
    """Flatten either section-grouped or question-keyed assessment answers."""
    flattened = {}
    known_question_ids = {
        question_id
        for question_ids in _PILLAR_RESPONSE_QUESTIONS.values()
        for question_id in question_ids
    }
    for key, value in responses.items():
        if key in known_question_ids or not isinstance(value, dict):
            flattened[key] = value
        else:
            flattened.update(_flatten_assessment_responses(value))
    return flattened


def _response_text(value) -> str:
    if value is None:
        return ''
    if isinstance(value, str):
        return value.strip()
    return json.dumps(value, ensure_ascii=False, sort_keys=True).strip()


def _derive_pillars_from_assessment_responses(responses: dict) -> dict:
    """Translate the Phase 4 questionnaire contract into canonical pillars."""
    flattened = _flatten_assessment_responses(responses)
    pillars = {}
    for pillar_key, question_ids in _PILLAR_RESPONSE_QUESTIONS.items():
        for question_id in question_ids:
            value = _response_text(flattened.get(question_id))
            if value:
                pillars[pillar_key] = value
                break
    section_extra = {}
    for qid in ('venture-financial-model', 'risk-register'):
        if qid in flattened and flattened[qid] not in (None, '', [], {}):
            section_extra[qid] = flattened[qid]
    if section_extra:
        pillars['_section_responses'] = {'financial-planning': section_extra}
    return pillars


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


def _venture_scoped_first(model, user_id: int, venture_id: int | None):
    """Query user record scoped to active venture with unscoped fallback."""
    if venture_id is not None:
        scoped = model.query.filter_by(user_id=user_id, venture_id=venture_id).first()
        if scoped is not None:
            return scoped
        legacy = model.query.filter_by(user_id=user_id, venture_id=None).first()
        if legacy is not None:
            return legacy
    return model.query.filter_by(user_id=user_id).first()


def _get_or_create_pillars(user_id: int, venture_id: int | None) -> BusinessPillarsData:
    """Return existing record or create a fresh one."""
    record = _venture_scoped_first(BusinessPillarsData, user_id, venture_id)
    if not record:
        record = BusinessPillarsData(
            user_id=user_id,
            venture_id=venture_id,
            pillars={},
        )
        db.session.add(record)
        db.session.flush()
    elif venture_id is not None and record.venture_id is None:
        record.venture_id = venture_id
    return record


# ΓöÇΓöÇΓöÇ GET /api/v1/phase4/pillars ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase4_bp.route('/phase4/pillars', methods=['GET'])
@limiter.limit('60 per hour')
def get_pillars():
    """Return the current Business Pillars state for the logged-in user."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    record = _venture_scoped_first(BusinessPillarsData, user.id, venture.id if venture else None)
    if not record:
        return jsonify({'pillars': {}, 'completed': False, 'completion_pct': 0}), 200

    filled = sum(1 for k in PILLAR_KEYS if (record.pillars or {}).get(k, '').strip())
    completion_pct = int(filled / len(PILLAR_KEYS) * 100)

    return jsonify({
        'pillars': record.pillars or {},
        'completed': record.completed,
        'completion_pct': completion_pct,
        'updated_at': record.updated_at.isoformat() if record.updated_at else None,
    }), 200


# ΓöÇΓöÇΓöÇ PATCH /api/v1/phase4/pillars ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase4_bp.route('/phase4/pillars', methods=['PATCH'])
@limiter.limit('60 per hour')
def update_pillars():
    """
    Upsert one or more pillar fields.
    Body: {pillar_key: "text", ...}  (any subset of the 10 pillar keys)
    Also accepts the frontend section-based responses under 'section_responses'.
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    venture = _active_venture(user.id)
    record = _get_or_create_pillars(user.id, venture.id if venture else None)

    current_pillars = dict(record.pillars or {})
    errors = []

    for key, value in data.items():
        if key in {'responses', 'section_responses'}:
            # The assessment UI saves the complete answer set so the canonical
            # blueprint can be generated before generic phase completion.
            if not isinstance(value, dict):
                errors.append(f'{key} must be an object')
                continue
            derived_pillars = _derive_pillars_from_assessment_responses(value)
            for pillar_key, pillar_value in derived_pillars.items():
                ok, msg = _svc.validate_pillar_update(pillar_key, pillar_value)
                if not ok:
                    errors.append(msg)
                    continue
                current_pillars[pillar_key] = pillar_value
            current_pillars['_section_responses'] = value
            continue

        ok, msg = _svc.validate_pillar_update(key, str(value) if value is not None else '')
        if not ok:
            errors.append(msg)
            continue
        current_pillars[key] = str(value).strip()

    if errors:
        return jsonify({'errors': errors}), 400

    source_changed = current_pillars != (record.pillars or {})
    record.pillars = current_pillars
    record.updated_at = datetime.utcnow()
    if source_changed:
        from src.services.phase6_business_dev_service import Phase6BusinessDevService
        Phase6BusinessDevService.mark_generated_documents_stale(
            user.id,
            venture.id if venture else None,
        )

    # Auto-complete if all 10 pillars filled
    filled = sum(1 for k in PILLAR_KEYS if current_pillars.get(k, '').strip())
    if filled == len(PILLAR_KEYS) and not record.completed:
        record.completed = True
        record.completed_at = datetime.utcnow() if hasattr(record, 'completed_at') else None

    db.session.commit()
    try:
        from src.services.knowledge_graph_engine import KnowledgeGraphEngine
        KnowledgeGraphEngine().record_phase_save_watermarks(
            user.id,
            'business_pillars',
            venture_id=venture.id if venture else None,
        )
    except Exception:
        pass

    completion_pct = int(filled / len(PILLAR_KEYS) * 100)
    return jsonify({
        'pillars': record.pillars,
        'completed': record.completed,
        'completion_pct': completion_pct,
    }), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase4/coherence ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

def get_coherence():
    """Return coherence assessment of current pillars without saving anything."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    record = BusinessPillarsData.query.filter_by(user_id=user.id).first()
    pillars = record.pillars if record else {}

    assessment = _svc.assess_coherence(pillars or {})
    return jsonify({'coherence': assessment}), 200


# ΓöÇΓöÇΓöÇ POST /api/v1/phase4/submit ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase4_bp.route('/phase4/submit', methods=['POST'])
@limiter.limit('10 per hour')
def submit_phase4():
    """
    Assess coherence and generate the Business Pillars Blueprint.
    Returns the blueprint JSON and saves it.
    Requires: completed Phase 3 Market Research with a Market Validity Report.
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    locked = require_phase_unlocked(user.id, 'business_pillars')
    if locked:
        return locked

    venture = _active_venture(user.id)
    if not venture:
        return jsonify({'error': 'No active venture. Complete Phase 2 first.'}), 400

    # Evidence gate: Phase 3 must be complete before Phase 4 can be submitted
    mvr_check = MarketValidityReport.query.filter_by(user_id=user.id, venture_id=venture.id).first()
    if not mvr_check:
        return jsonify({
            'error': 'Market Research (Phase 3) must be completed before submitting Business Pillars.',
            'gate': 'phase3_required',
        }), 403

    record = _venture_scoped_first(BusinessPillarsData, user.id, venture.id)
    if not record:
        return jsonify({'error': 'No pillar data found. Fill in at least the critical pillars first.'}), 400

    pillars = record.pillars or {}
    coherence = _svc.assess_coherence(pillars)

    # Fetch market context for richer blueprint
    market_ctx = _venture_scoped_first(MarketContext, user.id, venture.id)
    market_data = market_ctx.to_dict() if market_ctx else None

    mvr_record = (
        MarketValidityReport.query
        .filter_by(user_id=user.id, venture_id=venture.id)
        .first()
    )
    mvr_data = mvr_record.report_data if mvr_record else None

    blueprint_data = _svc.generate_blueprint(
        venture_record=venture,
        pillars=pillars,
        market_data=market_data,
        mvr=mvr_data,
    )

    # Persist blueprint (upsert)
    lock_user_rows_for_update({user.id})
    (
        VentureRecord.query
        .filter_by(id=venture.id, user_id=user.id)
        .with_for_update()
        .one()
    )
    existing = BusinessPillarsBlueprint.query.filter_by(
        user_id=user.id, venture_id=venture.id
    ).first()
    if existing:
        prev_coherence = int(existing.coherence_score or 0)
        existing.blueprint_data = blueprint_data
        existing.coherence_score = coherence['coherence_score']
        existing.ready_for_concept_testing = blueprint_data['ready_for_concept_testing']
        existing.generated_at = datetime.utcnow()
        blueprint = existing
        from src.services.change_impact_trigger import maybe_create_change_impact
        maybe_create_change_impact(
            user_id=user.id,
            venture_id=venture.id,
            phase=4,
            old_score=prev_coherence,
            new_score=int(coherence['coherence_score'] or 0),
            change_description='Business Pillars blueprint updated with material coherence shift.',
        )
    else:
        blueprint = BusinessPillarsBlueprint(
            user_id=user.id,
            venture_id=venture.id,
            blueprint_data=blueprint_data,
            coherence_score=coherence['coherence_score'],
            ready_for_concept_testing=blueprint_data['ready_for_concept_testing'],
        )
        db.session.add(blueprint)

    # Mark pillars as completed if coherent
    if coherence['is_coherent']:
        record.completed = True
        record.updated_at = datetime.utcnow()

    db.session.commit()

    # --- Action Loop: auto-create follow-on action for Phase 4 ---
    try:
        from src.utils.action_loop import create_phase_action
        coherence_score = coherence.get('coherence_score', 0)
        is_blocked = not blueprint_data.get('ready_for_concept_testing', False)
        create_phase_action(
            user_id=user.id, phase_num=4,
            extra_data={'venture_id': venture.id} if venture else {},
            is_blocked=is_blocked,
            score=coherence_score,
            db=db,
        )
    except Exception as exc:
        logger.warning(
            "Phase 4 action loop failed user_id=%s error_type=%s — skipping",
            user.id,
            type(exc).__name__,
        )

    # --- TASK-03: Persist deterministic blueprint gaps as system hypotheses ---
    try:
        from src.models.vos_records import AssumptionRecord
        assumption_texts = []
        # Pricing/funding assumption (string field)
        pricing_note = blueprint_data.get('pricing_funding_assumptions') or ''
        if len(pricing_note.strip()) >= 15:
            assumption_texts.append(pricing_note.strip())
        # Coherence gaps (list)
        for gap in (coherence.get('gaps') or []):
            if isinstance(gap, str) and len(gap.strip()) >= 15:
                assumption_texts.append(gap.strip())
        # Major risks (string)
        risks_note = blueprint_data.get('major_risks') or ''
        if len(risks_note.strip()) >= 15:
            assumption_texts.append(risks_note.strip())
        source_version = 'phase4_blueprint_gap_rule_v1'
        lock_user_rows_for_update({user.id})
        (
            VentureRecord.query
            .filter_by(id=venture.id, user_id=user.id)
            .with_for_update()
            .one()
        )
        for text in assumption_texts[:5]:
            text = text[:500]
            existing = AssumptionRecord.query.filter_by(
                user_id=user.id,
                venture_id=venture.id,
                phase=4,
                assumption_text=text,
                source_version=source_version,
            ).first()
            if not existing:
                db.session.add(AssumptionRecord(
                    user_id=user.id,
                    venture_id=venture.id,
                    phase=4,
                    assumption_text=text,
                    assumption_type=ASSUMPTION_TYPE_HYPOTHESIS,
                    status='UNTESTED',
                    provenance=PROVENANCE_SYSTEM_RULE,
                    source_version=source_version,
                ))
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.warning(
            "Phase 4 assumption auto-create failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )

    # Sync structured Phase 4 risk register entries into VOS RiskRecord
    try:
        from src.models.vos_records import RiskRecord
        raw_risks = blueprint_data.get('risk_register') or []
        for entry in raw_risks[:10]:
            if not isinstance(entry, dict):
                continue
            risk_text = str(entry.get('risk') or '').strip()[:1000]
            if not risk_text:
                continue
            mitigation = str(entry.get('mitigation') or '').strip()[:1000] or None
            try:
                sev = min(5, max(1, int(float(entry.get('impact') or entry.get('likelihood') or 3))))
            except (TypeError, ValueError):
                sev = 3
            existing_risk = RiskRecord.query.filter_by(
                user_id=user.id,
                venture_id=venture.id,
                phase=4,
                risk_type='PHASE4_PILLARS',
                risk_text=risk_text,
            ).first()
            if existing_risk:
                existing_risk.severity = sev
                if mitigation:
                    existing_risk.mitigation = mitigation
            else:
                db.session.add(RiskRecord(
                    user_id=user.id,
                    venture_id=venture.id,
                    phase=4,
                    risk_text=risk_text,
                    risk_type='PHASE4_PILLARS',
                    severity=sev,
                    status='OPEN',
                    mitigation=mitigation,
                    source_version='phase4_risk_register_v1',
                ))
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.warning(
            "Phase 4 VOS risk sync failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )

    try:
        from src.services.knowledge_graph_engine import KnowledgeGraphEngine
        KnowledgeGraphEngine().record_phase_save_watermarks(
            user.id,
            'business_pillars',
            venture_id=venture.id if venture else None,
        )
    except Exception:
        pass

    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    # TASK-22: Phase gate evaluation — warn-only, never block (CEO §3.3)
    gates_summary = _evaluate_phase_gates(user.id, venture.id, phase_num=4)

    return jsonify({
        'blueprint': blueprint_data,
        'blueprint_id': blueprint.id,
        'coherence': coherence,
        'gates': gates_summary,
    }), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase4/blueprint ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase4_bp.route('/phase4/blueprint', methods=['GET'])
@limiter.limit('60 per hour')
def get_blueprint():
    """Return the latest saved Business Pillars Blueprint, auto-generating if needed."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    if not venture:
        return jsonify({'blueprint': None}), 200

    # 1. Return existing blueprint immediately
    blueprint = (
        BusinessPillarsBlueprint.query
        .filter_by(user_id=user.id, venture_id=venture.id)
        .first()
    )
    if blueprint:
        return jsonify({
            'blueprint': blueprint.blueprint_data,
            'coherence_score': blueprint.coherence_score,
            'ready_for_concept_testing': blueprint.ready_for_concept_testing,
            'generated_at': blueprint.generated_at.isoformat(),
        }), 200

    # 2. No blueprint yet — try to auto-generate from saved pillar data
    pillars_record = _venture_scoped_first(BusinessPillarsData, user.id, venture.id)
    pillars = {}

    if pillars_record and pillars_record.pillars:
        # Use existing pillar data (saved via PATCH /phase4/pillars)
        pillars = {
            k: v
            for k, v in pillars_record.pillars.items()
            if k in PILLAR_KEYS or k == '_section_responses'
        }
    else:
        # Fallback: build pillars from AssessmentResponse table
        from src.models.assessment import Assessment, AssessmentResponse
        assessment = (
            Assessment.query
            .filter_by(user_id=user.id, phase_id='business_pillars', is_completed=True)
            .order_by(Assessment.started_at.desc())
            .first()
        )
        if assessment:
            responses = AssessmentResponse.query.filter_by(assessment_id=assessment.id).all()
            pillars = _derive_pillars_from_assessment_responses({
                response.question_id: response.get_response_value()
                for response in responses
            })

    if not pillars:
        return jsonify({'blueprint': None}), 200

    try:
        coherence = _svc.assess_coherence(pillars)
        market_ctx = _venture_scoped_first(MarketContext, user.id, venture.id)
        mvr_record = MarketValidityReport.query.filter_by(user_id=user.id, venture_id=venture.id).first()
        blueprint_data = _svc.generate_blueprint(
            venture_record=venture,
            pillars=pillars,
            market_data=market_ctx.to_dict() if market_ctx else None,
            mvr=mvr_record.report_data if mvr_record else None,
        )
        new_bp = BusinessPillarsBlueprint(
            user_id=user.id,
            venture_id=venture.id,
            blueprint_data=blueprint_data,
            coherence_score=coherence['coherence_score'],
            ready_for_concept_testing=blueprint_data.get('ready_for_concept_testing', False),
        )
        db.session.add(new_bp)
        db.session.commit()
        return jsonify({
            'blueprint': blueprint_data,
            'coherence_score': coherence['coherence_score'],
            'ready_for_concept_testing': blueprint_data.get('ready_for_concept_testing', False),
            'generated_at': new_bp.generated_at.isoformat(),
        }), 200
    except Exception as exc:
        logger.warning(
            "Phase 4 blueprint auto-gen failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({'blueprint': None}), 200


# ── TASK-10: Version History ──────────────────────────────────────────────────
@phase4_bp.route('/phase4/history', methods=['GET'])
@limiter.limit('60 per hour')
def get_phase4_history():
    """Return bounded blueprint history for the authenticated user's active venture."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    venture = _active_venture(user.id)
    query = BusinessPillarsBlueprint.query.filter(False)
    if venture:
        query = BusinessPillarsBlueprint.query.filter_by(
            user_id=user.id,
            venture_id=venture.id,
        )
    blueprints, pagination = _paginate_history(
        query,
        BusinessPillarsBlueprint.generated_at.desc(),
        BusinessPillarsBlueprint.id.desc(),
    )
    first_offset = (pagination['page'] - 1) * pagination['per_page']
    return jsonify({
        'phase': 4,
        'phase_label': 'Business Pillars',
        'deliverable': 'Business Pillars Blueprint',
        'versions': [
            {
                'version':                first_offset + i + 1,
                'is_latest':              first_offset + i == 0,
                'coherence_score':        b.coherence_score,
                'ready_for_concept_testing': b.ready_for_concept_testing,
                'created_at':             b.generated_at.isoformat() if b.generated_at else None,
            }
            for i, b in enumerate(blueprints)
        ],
        **pagination,
    }), 200
