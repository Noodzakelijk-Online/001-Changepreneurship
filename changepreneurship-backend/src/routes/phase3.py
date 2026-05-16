"""
Phase 3 API ΓÇö Sprint 9
=======================
CEO Section 3.3: "Does the world care?"

Endpoints:
  GET  /api/v1/phase3/assumptions            ΓÇö assumptions from Phase 2 CVC
  POST /api/v1/phase3/evidence               ΓÇö submit an evidence item
  GET  /api/v1/phase3/evidence               ΓÇö list evidence for active venture
  DELETE /api/v1/phase3/evidence/<id>        ΓÇö remove evidence item
  POST /api/v1/phase3/competitors            ΓÇö add a competitor
  GET  /api/v1/phase3/competitors            ΓÇö list competitors
  DELETE /api/v1/phase3/competitors/<id>     ΓÇö remove competitor
  POST /api/v1/phase3/submit                 ΓÇö evaluate + generate Market Validity Report
  GET  /api/v1/phase3/report                 ΓÇö latest Market Validity Report
  GET  /api/v1/phase3/interview-script       ΓÇö AI-prepared interview script
  PATCH /api/v1/phase3/market-data           ΓÇö save market context (pain, WTP, size)
"""
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify

from src.models.assessment import db
from src.models.assessment import Assessment
from src.models.market_research import CompetitorEntry, MarketContext, MarketValidityReport
from src.models.venture_record import (
    VentureRecord,
    VENTURE_STATUS_VALIDATED, VENTURE_STATUS_CLARIFIED,
    VENTURE_TYPE_FORPROFIT,
    EVIDENCE_STRENGTH_ORDER, EVIDENCE_TYPE_CHOICES,
)
from src.models.ecosystem import EvidenceLedgerEntry
from src.services.phase3_market_service import Phase3MarketService
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.phase_access import require_phase_unlocked

logger = logging.getLogger(__name__)

phase3_bp = Blueprint('phase3', __name__)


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
    except Exception:
        return {'required_gates': [], 'all_required_met': True}
_svc = Phase3MarketService()


def _active_venture(user_id: int) -> VentureRecord | None:
    return (
        VentureRecord.query
        .filter_by(user_id=user_id, is_active=True)
        .order_by(VentureRecord.version.desc())
        .first()
    )


# ΓöÇΓöÇΓöÇ GET /api/v1/phase3/assumptions ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/assumptions', methods=['GET'])
@limiter.limit('60 per hour')
def get_assumptions():
    """Return assumptions list from the active VentureRecord (Phase 2 CVC)."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    if not venture:
        return jsonify({'assumptions': [], 'message': 'Complete Phase 2 first'}), 200

    return jsonify({'assumptions': venture.assumptions or [], 'venture_id': venture.id}), 200


# ΓöÇΓöÇΓöÇ POST /api/v1/phase3/evidence ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/evidence', methods=['POST'])
@limiter.limit('60 per hour')
def add_evidence():
    """
    Submit an evidence item.
    Body: {evidence_type, strength, description, source?, evidence_date?, affects_dimensions?}
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    evidence_type = (data.get('evidence_type') or '').upper()
    strength      = (data.get('strength') or 'DIRECT').upper()
    description   = (data.get('description') or '').strip()

    if evidence_type not in EVIDENCE_TYPE_CHOICES:
        return jsonify({'error': f'Invalid evidence_type. Must be one of: {EVIDENCE_TYPE_CHOICES}'}), 400
    if strength not in EVIDENCE_STRENGTH_ORDER:
        return jsonify({'error': f'Invalid strength. Must be one of: {EVIDENCE_STRENGTH_ORDER}'}), 400
    if not description:
        return jsonify({'error': 'description is required'}), 400
    if len(description) > 2000:
        return jsonify({'error': 'description too long (max 2000 chars)'}), 400

    venture = _active_venture(user.id)

    # Parse optional date
    evidence_date = None
    raw_date = data.get('evidence_date')
    if raw_date:
        try:
            evidence_date = datetime.strptime(raw_date, '%Y-%m-%d').date()
        except ValueError:
            pass

    # Write only to EvidenceLedgerEntry (authoritative store — EvidenceItem deprecated)
    entry = EvidenceLedgerEntry(
        user_id=user.id,
        venture_id=venture.id if venture else None,
        phase=3,
        evidence_type=evidence_type,
        strength=strength,
        description=description,
        source_url=data.get('source', '')[:255],
    )
    db.session.add(entry)
    db.session.commit()

    return jsonify({'evidence': {'id': entry.id, 'evidence_type': entry.evidence_type, 'strength': entry.strength, 'description': entry.description}}), 201


# ΓöÇΓöÇΓöÇ GET /api/v1/phase3/evidence ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/evidence', methods=['GET'])
@limiter.limit('60 per hour')
def list_evidence():
    """List all evidence items for the user's active venture."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    if not venture:
        return jsonify({'evidence': []}), 200

    items = EvidenceLedgerEntry.query.filter_by(user_id=user.id).order_by(EvidenceLedgerEntry.created_at.desc()).all()
    return jsonify({'evidence': [{'id': i.id, 'evidence_type': i.evidence_type, 'strength': i.strength, 'description': i.description, 'source_url': i.source_url, 'phase': i.phase, 'created_at': i.created_at.isoformat() if i.created_at else None} for i in items], 'count': len(items)}), 200


# ΓöÇΓöÇΓöÇ DELETE /api/v1/phase3/evidence/<id> ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/evidence/<int:item_id>', methods=['DELETE'])
@limiter.limit('30 per hour')
def delete_evidence(item_id):
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    item = EvidenceLedgerEntry.query.filter_by(id=item_id, user_id=user.id).first()
    if not item:
        return jsonify({'error': 'Not found'}), 404

    db.session.delete(item)
    db.session.commit()
    return jsonify({'deleted': True}), 200


# ΓöÇΓöÇΓöÇ POST /api/v1/phase3/competitors ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/competitors', methods=['POST'])
@limiter.limit('60 per hour')
def add_competitor():
    """Add a competitor entry."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    ok, msg = _svc.validate_competitor(data)
    if not ok:
        return jsonify({'error': msg}), 400

    venture = _active_venture(user.id)

    entry = CompetitorEntry(
        user_id=user.id,
        venture_id=venture.id if venture else None,
        name=data['name'].strip()[:200],
        description=data.get('description', '')[:500],
        strengths=data.get('strengths', '')[:500],
        weaknesses=data.get('weaknesses', '')[:500],
        positioning=data.get('positioning', '')[:200],
        is_direct=bool(data.get('is_direct', True)),
    )
    db.session.add(entry)
    db.session.commit()

    return jsonify({'competitor': entry.to_dict()}), 201


# ΓöÇΓöÇΓöÇ GET /api/v1/phase3/competitors ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/competitors', methods=['GET'])
@limiter.limit('60 per hour')
def list_competitors():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    if not venture:
        return jsonify({'competitors': []}), 200

    entries = CompetitorEntry.query.filter_by(user_id=user.id).order_by(CompetitorEntry.created_at.asc()).all()
    return jsonify({'competitors': [e.to_dict() for e in entries], 'count': len(entries)}), 200


# ΓöÇΓöÇΓöÇ DELETE /api/v1/phase3/competitors/<id> ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/competitors/<int:entry_id>', methods=['DELETE'])
@limiter.limit('30 per hour')
def delete_competitor(entry_id):
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    entry = CompetitorEntry.query.filter_by(id=entry_id, user_id=user.id).first()
    if not entry:
        return jsonify({'error': 'Not found'}), 404

    db.session.delete(entry)
    db.session.commit()
    return jsonify({'deleted': True}), 200


# ΓöÇΓöÇΓöÇ PATCH /api/v1/phase3/market-data ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/market-data', methods=['PATCH'])
@limiter.limit('30 per hour')
def update_market_data():
    """
    Save market context: pain intensity, WTP, target segment, etc.
    Creates or updates MarketContext for the user.
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}

    PAIN_OPTIONS = ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')
    pain = (data.get('pain_intensity') or 'MEDIUM').upper()
    if pain not in PAIN_OPTIONS:
        return jsonify({'error': f'pain_intensity must be one of {PAIN_OPTIONS}'}), 400

    venture = _active_venture(user.id)

    ctx = MarketContext.query.filter_by(user_id=user.id).first()
    if not ctx:
        ctx = MarketContext(user_id=user.id, venture_id=venture.id if venture else None)
        db.session.add(ctx)

    ctx.target_segment        = (data.get('target_segment') or '')[:300]
    ctx.pain_intensity        = pain
    ctx.willingness_to_pay    = bool(data.get('willingness_to_pay', False))
    ctx.estimated_price_range = (data.get('estimated_price_range') or '')[:100]
    ctx.market_timing         = (data.get('market_timing') or '')[:200]
    ctx.market_size_note      = (data.get('market_size_note') or '')[:500]
    ctx.updated_at            = datetime.utcnow()

    db.session.commit()
    return jsonify({'market_data': ctx.to_dict()}), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase3/market-data ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/market-data', methods=['GET'])
@limiter.limit('60 per hour')
def get_market_data():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    ctx = MarketContext.query.filter_by(user_id=user.id).first()
    if not ctx:
        return jsonify({'market_data': None}), 200

    return jsonify({'market_data': ctx.to_dict()}), 200


# ΓöÇΓöÇΓöÇ POST /api/v1/phase3/submit ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/submit', methods=['POST'])
@limiter.limit('10 per hour')
def submit_phase3():
    """
    Evaluate all evidence + generate Market Validity Report.
    Saves the MVR to DB and updates VentureRecord status to VALIDATED if ready.
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    locked = require_phase_unlocked(user.id, 'market_research')
    if locked:
        return locked

    venture = _active_venture(user.id)
    if not venture:
        return jsonify({'error': 'No active venture. Complete Phase 2 first.'}), 400

    evidence_items = EvidenceLedgerEntry.query.filter_by(user_id=user.id).all()
    competitors    = CompetitorEntry.query.filter_by(user_id=user.id).all()
    ctx            = MarketContext.query.filter_by(user_id=user.id).first()

    market_data = ctx.to_dict() if ctx else {
        'pain_intensity': 'MEDIUM',
        'willingness_to_pay': False,
        'target_segment': '',
    }

    mvr_data = _svc.generate_market_validity_report(
        venture_record=venture,
        evidence_items=evidence_items,
        competitors=[c.to_dict() for c in competitors],
        market_data=market_data,
    )

    # Persist MVR
    existing = MarketValidityReport.query.filter_by(user_id=user.id, venture_id=venture.id).first()
    if existing:
        existing.report_data  = mvr_data
        existing.generated_at = datetime.utcnow()
        report = existing
    else:
        report = MarketValidityReport(
            user_id=user.id,
            venture_id=venture.id,
            report_data=mvr_data,
        )
        db.session.add(report)

    # Upgrade venture status if evidence is strong enough
    if mvr_data['ready_for_business_pillars'] and venture.status == 'CLARIFIED':
        venture.status = VENTURE_STATUS_VALIDATED

    db.session.commit()

    # --- Action Loop: auto-create follow-on action for Phase 3 ---
    try:
        from src.utils.action_loop import create_phase_action
        validity_score = mvr_data.get('validity_score', 0)
        is_blocked = not mvr_data.get('ready_for_business_pillars', False)
        create_phase_action(
            user_id=user.id, phase_num=3,
            is_blocked=is_blocked,
            score=validity_score,
            db=db,
        )
    except Exception as exc:
        logger.warning("Phase 3 action loop failed for user %s: %s — skipping", user.id, exc)

    # --- TASK-03: Auto-persist market validation gaps as AI_RESEARCH assumptions ---
    try:
        from src.models.vos_records import AssumptionRecord
        gaps = mvr_data.get('validation_gaps', [])
        assumption_texts = [g for g in gaps if isinstance(g, str) and len(g.strip()) >= 15]
        for text in assumption_texts[:5]:
            text = text.strip()[:500]
            existing = AssumptionRecord.query.filter_by(user_id=user.id, assumption_text=text).first()
            if not existing:
                db.session.add(AssumptionRecord(
                    user_id=user.id,
                    venture_id=venture.id,
                    phase=3,
                    assumption_text=text,
                    assumption_type='AI_RESEARCH',
                    status='UNTESTED',
                    source_version='AI_GENERATED',
                ))
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.warning("Phase 3 assumption auto-create failed for user %s: %s", user.id, exc)

    # Sprint E2: refresh venture state snapshot (non-blocking)
    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    # TASK-22: Phase gate evaluation — warn-only, never block (CEO §3.3)
    gates_summary = _evaluate_phase_gates(user.id, venture.id, phase_num=3)

    return jsonify({'report': mvr_data, 'report_id': report.id, 'gates': gates_summary}), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase3/report ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/report', methods=['GET'])
@limiter.limit('60 per hour')
def get_report():
    """Return the latest Market Validity Report.
    If none exists but the market_research assessment is completed,
    auto-generates and persists one from the assessment responses.
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    if not venture:
        # No VentureRecord yet — only proceed if market_research is completed
        mkt_done = (
            Assessment.query
            .filter_by(user_id=user.id, phase_id='market_research')
            .filter((Assessment.is_completed == True) | (Assessment.progress_percentage >= 100))
            .first()
        )
        if not mkt_done:
            return jsonify({'report': None}), 200
        # Auto-create a minimal VentureRecord so the report can be generated
        venture = VentureRecord(
            user_id=user.id,
            version=1,
            is_active=True,
            venture_type=VENTURE_TYPE_FORPROFIT,
            assumptions=[],
            open_questions=[],
            status=VENTURE_STATUS_CLARIFIED,
        )
        db.session.add(venture)
        try:
            db.session.flush()  # assign an ID without committing yet
        except Exception as exc:
            db.session.rollback()
            logger.warning("Could not auto-create VentureRecord for user %s: %s", user.id, exc)
            return jsonify({'report': None}), 200

    report = (
        MarketValidityReport.query
        .filter_by(user_id=user.id, venture_id=venture.id)
        .first()
    )
    if report:
        return jsonify({'report': report.report_data, 'generated_at': report.generated_at.isoformat()}), 200

    # ── No saved MVR — try to auto-generate from assessment responses ──────────
    from src.models.assessment import AssessmentResponse  # avoid circular at top
    assessment = (
        Assessment.query
        .filter_by(user_id=user.id, phase_id='market_research')
        .filter((Assessment.is_completed == True) | (Assessment.progress_percentage >= 100))
        .order_by(Assessment.id.desc())
        .first()
    )
    if not assessment:
        return jsonify({'report': None}), 200

    # Build a response dict keyed by question_id
    resp_map = {r.question_id: r.get_response_value() for r in assessment.responses}

    # ── Build evidence items ───────────────────────────────────────────────────
    evidence_items = []

    # Customer validation method → evidence strength
    validation_method = str(resp_map.get('customer-validation') or '')
    validation_text   = str(resp_map.get('validation-methods') or '')
    if validation_method or validation_text:
        if validation_method in ('interviews', 'yes_multiple', 'yes_briefly', 'pays'):
            strength = 'DIRECT'
        elif validation_method in ('surveys', 'prototype'):
            strength = 'INDIRECT'
        else:
            strength = 'OPINION'
        evidence_items.append({
            'strength': strength,
            'evidence_type': 'CUSTOMER_INTERVIEW',
            'description': (validation_text or f'Customer validation via {validation_method}')[:500],
            'source': 'assessment',
        })

    # Success metrics answer → DESK_RESEARCH
    metrics = str(resp_map.get('success-metrics') or '')
    if metrics:
        evidence_items.append({
            'strength': 'DESK_RESEARCH',
            'evidence_type': 'MARKET_RESEARCH',
            'description': metrics[:500],
            'source': 'assessment',
        })

    # Problem urgency (scale 1-10) → OPINION
    try:
        urgency_int = int(resp_map.get('problem-urgency') or 5)
    except (ValueError, TypeError):
        urgency_int = 5
    evidence_items.append({
        'strength': 'OPINION',
        'evidence_type': 'PROBLEM_VALIDATION',
        'description': f'Problem urgency rated {urgency_int}/10',
        'source': 'assessment',
    })

    # Customer journey → DESK_RESEARCH
    journey = str(resp_map.get('customer-journey') or '')
    if journey:
        evidence_items.append({
            'strength': 'DESK_RESEARCH',
            'evidence_type': 'CUSTOMER_JOURNEY',
            'description': journey[:500],
            'source': 'assessment',
        })

    # ── Build competitor list ──────────────────────────────────────────────────
    competitor_raw = resp_map.get('competitor-identification', [])
    if isinstance(competitor_raw, list):
        competitors = [
            {'name': c.get('title', ''), 'description': c.get('description', '')}
            for c in competitor_raw if isinstance(c, dict)
        ]
    else:
        competitors = []

    # ── Build market context ───────────────────────────────────────────────────
    persona = str(resp_map.get('primary-persona') or '')
    _pain_map = {10: 'CRITICAL', 9: 'CRITICAL', 8: 'HIGH', 7: 'HIGH', 6: 'MEDIUM', 5: 'MEDIUM'}
    pain_intensity = _pain_map.get(urgency_int, 'LOW' if urgency_int < 4 else 'MEDIUM')
    market_data = {
        'pain_intensity': pain_intensity,
        'willingness_to_pay': (
            validation_method in ('interviews', 'yes_multiple', 'pays')
            or 'pay' in validation_text.lower()
        ),
        'target_segment': persona[:300],
    }

    # ── Generate report ────────────────────────────────────────────────────────
    mvr_data = _svc.generate_market_validity_report(
        venture_record=venture,
        evidence_items=evidence_items,
        competitors=competitors,
        market_data=market_data,
    )

    # Save for future requests
    try:
        new_report = MarketValidityReport(
            user_id=user.id,
            venture_id=venture.id,
            report_data=mvr_data,
        )
        db.session.add(new_report)
        db.session.commit()
        generated_at = new_report.generated_at.isoformat() if new_report.generated_at else datetime.utcnow().isoformat()
    except Exception:
        db.session.rollback()
        generated_at = datetime.utcnow().isoformat()

    return jsonify({'report': mvr_data, 'generated_at': generated_at}), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase3/interview-script ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/interview-script', methods=['GET'])
@limiter.limit('20 per hour')
def get_interview_script():
    """Generate a personalised interview/outreach script from the venture concept."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    if not venture:
        return jsonify({'error': 'Complete Phase 2 first to generate interview script'}), 400

    script = _svc.generate_interview_script(venture)
    return jsonify({'script': script}), 200


# ── TASK-10: Version History ──────────────────────────────────────────────────
@phase3_bp.route('/phase3/history', methods=['GET'])
@limiter.limit('60 per hour')
def get_phase3_history():
    """Return version history of MarketValidityReport for the authenticated user."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    reports = (
        MarketValidityReport.query
        .filter_by(user_id=user.id)
        .order_by(MarketValidityReport.generated_at.desc())
        .all()
    )
    return jsonify({
        'phase': 3,
        'phase_label': 'Market Research',
        'deliverable': 'Market Validity Report',
        'versions': [
            {
                'version':            i + 1,
                'is_latest':          i == 0,
                'deliverable_status': r.deliverable_status,
                'confidence_score':   r.confidence_score,
                'created_at':         r.generated_at.isoformat() if r.generated_at else None,
            }
            for i, r in enumerate(reports)
        ],
    }), 200
