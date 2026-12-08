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
import hashlib
import json
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify

from src.models.assessment import db, lock_user_rows_for_update
from src.models.market_research import CompetitorEntry, MarketContext, MarketValidityReport
from src.models.venture_record import (
    VentureRecord,
    VENTURE_STATUS_VALIDATED,
    EVIDENCE_STRENGTH_ORDER, EVIDENCE_TYPE_CHOICES,
)
from src.models.ecosystem import EvidenceLedgerEntry
from src.services.assumption_tracker import (
    ASSUMPTION_TYPE_HYPOTHESIS,
    PROVENANCE_SYSTEM_RULE,
)
from src.services.phase3_market_service import Phase3MarketService
from src.services.evidence_analysis_service import EvidenceAnalysisService
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.phase_access import require_phase_unlocked

logger = logging.getLogger(__name__)

phase3_bp = Blueprint('phase3', __name__)
_MAX_PAGE_SIZE = 100


def _paginate(query, *order_by, default_per_page=20):
    try:
        page = max(int(request.args.get('page', 1)), 1)
    except (TypeError, ValueError):
        page = 1
    per_page_arg = request.args.get('per_page')
    if per_page_arg is None:
        per_page_arg = request.args.get('limit', default_per_page)
    try:
        per_page = min(max(int(per_page_arg), 1), _MAX_PAGE_SIZE)
    except (TypeError, ValueError):
        per_page = default_per_page

    total = query.count()
    pages = (total + per_page - 1) // per_page
    page = min(page, pages) if pages else 1
    records = (
        query.order_by(*order_by)
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return records, {
        'count': total,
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
_svc = Phase3MarketService()


def _active_venture(
    user_id: int,
    *,
    for_update: bool = False,
) -> VentureRecord | None:
    query = (
        VentureRecord.query
        .filter_by(user_id=user_id, is_active=True)
        .order_by(VentureRecord.version.desc())
    )
    if for_update:
        query = query.with_for_update()
    return query.first()


def _phase3_report_fingerprint(
    venture,
    evidence_items,
    competitors,
    market_data,
):
    payload = {
        'venture': {
            'id': venture.id,
            'venture_type': venture.venture_type,
            'assumptions': venture.assumptions or [],
        },
        'evidence': [
            {
                'id': item.id,
                'strength': item.strength,
                'description': item.description,
                'stale_at': (
                    item.stale_at.isoformat()
                    if item.stale_at is not None
                    else None
                ),
                'is_stale': item.is_stale,
            }
            for item in sorted(evidence_items, key=lambda item: item.id)
        ],
        'competitors': [
            competitor.to_dict()
            for competitor in sorted(competitors, key=lambda item: item.id)
        ],
        'market_data': market_data,
    }
    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(serialized.encode('utf-8')).hexdigest()


def _public_report_data(report_data):
    if not isinstance(report_data, dict):
        return report_data
    public_data = dict(report_data)
    public_data.pop('_generation_source', None)
    return public_data


# ΓöÇΓöÇΓöÇ GET /api/v1/phase3/assumptions ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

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
    evidence_date = datetime.utcnow().date()
    raw_date = data.get('evidence_date')
    if raw_date:
        try:
            evidence_date = datetime.strptime(raw_date, '%Y-%m-%d').date()
        except (TypeError, ValueError):
            return jsonify({'error': 'evidence_date must be ISO date (YYYY-MM-DD)'}), 400
        if evidence_date > datetime.utcnow().date():
            return jsonify({'error': 'evidence_date cannot be in the future'}), 400

    # Write only to EvidenceLedgerEntry (authoritative store — EvidenceItem deprecated)
    try:
        stale_at = EvidenceAnalysisService.compute_stale_at(
            evidence_type,
            evidence_date,
        )
    except (OverflowError, ValueError):
        return jsonify({'error': 'evidence_date is outside the supported date range'}), 400

    entry = EvidenceLedgerEntry(
        user_id=user.id,
        venture_id=venture.id if venture else None,
        phase=3,
        evidence_type=evidence_type,
        strength=strength,
        description=description,
        source_url=data.get('source', '')[:255],
        collected_at=evidence_date,
        stale_at=stale_at,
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
        _items, pagination = _paginate(
            EvidenceLedgerEntry.query.filter(False),
            EvidenceLedgerEntry.created_at.desc(),
            EvidenceLedgerEntry.id.desc(),
        )
        return jsonify({'evidence': [], **pagination}), 200

    items, pagination = _paginate(
        EvidenceLedgerEntry.query.filter_by(
            user_id=user.id,
            venture_id=venture.id,
        ),
        EvidenceLedgerEntry.created_at.desc(),
        EvidenceLedgerEntry.id.desc(),
    )
    return jsonify({
        'evidence': [
            {
                'id': item.id,
                'evidence_type': item.evidence_type,
                'strength': item.strength,
                'description': item.description,
                'source_url': item.source_url,
                'phase': item.phase,
                'created_at': item.created_at.isoformat() if item.created_at else None,
            }
            for item in items
        ],
        **pagination,
    }), 200


# ΓöÇΓöÇΓöÇ DELETE /api/v1/phase3/evidence/<id> ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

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
        _entries, pagination = _paginate(
            CompetitorEntry.query.filter(False),
            CompetitorEntry.created_at,
            CompetitorEntry.id,
        )
        return jsonify({'competitors': [], **pagination}), 200

    entries, pagination = _paginate(
        CompetitorEntry.query.filter_by(
            user_id=user.id,
            venture_id=venture.id,
        ),
        CompetitorEntry.created_at,
        CompetitorEntry.id,
    )
    return jsonify({
        'competitors': [entry.to_dict() for entry in entries],
        **pagination,
    }), 200


# ΓöÇΓöÇΓöÇ DELETE /api/v1/phase3/competitors/<id> ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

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

    venture_id = venture.id if venture else None
    ctx = MarketContext.query.filter_by(user_id=user.id).first()
    if not ctx:
        ctx = MarketContext(user_id=user.id, venture_id=venture_id)
        db.session.add(ctx)
    elif ctx.venture_id != venture_id:
        # MarketContext is user-unique in the current schema. Rebind and reset
        # the row so a newly active venture cannot inherit the prior venture's
        # market assumptions.
        ctx.venture_id = venture_id
        ctx.target_segment = ''
        ctx.pain_intensity = 'MEDIUM'
        ctx.willingness_to_pay = False
        ctx.estimated_price_range = ''
        ctx.market_timing = ''
        ctx.market_size_note = ''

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

    venture = _active_venture(user.id)
    ctx = MarketContext.query.filter_by(
        user_id=user.id,
        venture_id=venture.id if venture else None,
    ).first()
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

    venture = _active_venture(user.id, for_update=True)
    if not venture:
        return jsonify({'error': 'No active venture. Complete Phase 2 first.'}), 400

    evidence_items = EvidenceLedgerEntry.query.filter_by(
        user_id=user.id,
        venture_id=venture.id,
    ).all()
    competitors = CompetitorEntry.query.filter_by(
        user_id=user.id,
        venture_id=venture.id,
    ).all()
    ctx = MarketContext.query.filter_by(
        user_id=user.id,
        venture_id=venture.id,
    ).first()

    market_data = ctx.to_dict() if ctx else {
        'pain_intensity': 'MEDIUM',
        'willingness_to_pay': False,
        'target_segment': '',
    }
    source_fingerprint = _phase3_report_fingerprint(
        venture,
        evidence_items,
        competitors,
        market_data,
    )
    existing = MarketValidityReport.query.filter_by(
        user_id=user.id,
        venture_id=venture.id,
    ).first()
    existing_data = (
        existing.report_data
        if existing is not None and isinstance(existing.report_data, dict)
        else {}
    )
    existing_source = existing_data.get('_generation_source')
    reused = (
        isinstance(existing_source, dict)
        and existing_source.get('kind') == 'phase3_evidence'
        and existing_source.get('input_fingerprint') == source_fingerprint
    )
    if reused:
        mvr_data = existing_data
        report = existing
        db.session.commit()
    else:
        mvr_data = _svc.generate_market_validity_report(
            venture_record=venture,
            evidence_items=evidence_items,
            competitors=[c.to_dict() for c in competitors],
            market_data=market_data,
        )
        mvr_data = dict(mvr_data)
        mvr_data['_generation_source'] = {
            'kind': 'phase3_evidence',
            'input_fingerprint': source_fingerprint,
        }

        # Persist MVR
        if existing:
            prev_validity = int(existing_data.get('validity_score') or 0)
            existing.report_data  = mvr_data
            existing.generated_at = datetime.utcnow()
            report = existing
            from src.services.change_impact_trigger import maybe_create_change_impact
            maybe_create_change_impact(
                user_id=user.id,
                venture_id=venture.id,
                phase=3,
                old_score=prev_validity,
                new_score=int(mvr_data.get('validity_score') or 0),
                change_description='Market Validity Report score updated materially after market/evidence changes.',
            )
        else:
            report = MarketValidityReport(
                user_id=user.id,
                venture_id=venture.id,
                report_data=mvr_data,
            )
            db.session.add(report)

        # Upgrade venture status if evidence is strong enough
        if (
            mvr_data['ready_for_business_pillars']
            and venture.status == 'CLARIFIED'
        ):
            venture.status = VENTURE_STATUS_VALIDATED

        db.session.commit()

    # --- Action Loop: auto-create follow-on action for Phase 3 ---
    try:
        from src.utils.action_loop import create_phase_action
        validity_score = mvr_data.get('validity_score', 0)
        is_blocked = not mvr_data.get('ready_for_business_pillars', False)
        create_phase_action(
            user_id=user.id, phase_num=3,
            extra_data={'venture_id': venture.id} if venture else {},
            is_blocked=is_blocked,
            score=validity_score,
            db=db,
        )
    except Exception as exc:
        logger.warning(
            "Phase 3 action loop failed user_id=%s error_type=%s — skipping",
            user.id,
            type(exc).__name__,
        )

    # --- TASK-03: Persist deterministic validation gaps as system hypotheses ---
    try:
        from src.models.vos_records import AssumptionRecord
        gaps = mvr_data.get('validation_gaps', [])
        assumption_texts = [g for g in gaps if isinstance(g, str) and len(g.strip()) >= 15]
        source_version = 'phase3_validation_gap_rule_v1'
        lock_user_rows_for_update({user.id})
        (
            VentureRecord.query
            .filter_by(id=venture.id, user_id=user.id)
            .with_for_update()
            .one()
        )
        for text in assumption_texts[:5]:
            text = text.strip()[:500]
            existing = AssumptionRecord.query.filter_by(
                user_id=user.id,
                venture_id=venture.id,
                phase=3,
                assumption_text=text,
                source_version=source_version,
            ).first()
            if not existing:
                db.session.add(AssumptionRecord(
                    user_id=user.id,
                    venture_id=venture.id,
                    phase=3,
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
            "Phase 3 assumption auto-create failed "
            "user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )

    # Sprint E2: refresh venture state snapshot (non-blocking)
    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    # TASK-22: Phase gate evaluation — warn-only, never block (CEO §3.3)
    gates_summary = _evaluate_phase_gates(user.id, venture.id, phase_num=3)

    return jsonify({
        'report': _public_report_data(mvr_data),
        'report_id': report.id,
        'gates': gates_summary,
        'reused': reused,
    }), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase3/report ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase3_bp.route('/phase3/report', methods=['GET'])
@limiter.limit('60 per hour')
def get_report():
    """Return the saved Market Validity Report without generating or writing."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    if not venture:
        return jsonify({'report': None}), 200

    report = (
        MarketValidityReport.query
        .filter_by(user_id=user.id, venture_id=venture.id)
        .first()
    )
    if report:
        return jsonify({
            'report': _public_report_data(report.report_data),
            'generated_at': report.generated_at.isoformat(),
        }), 200

    return jsonify({'report': None}), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase3/interview-script ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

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
    """Return bounded report history for the authenticated user's active venture."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    venture = _active_venture(user.id)
    query = MarketValidityReport.query.filter(False)
    if venture:
        query = MarketValidityReport.query.filter_by(
            user_id=user.id,
            venture_id=venture.id,
        )
    reports, pagination = _paginate(
        query,
        MarketValidityReport.generated_at.desc(),
        MarketValidityReport.id.desc(),
        default_per_page=100,
    )
    total = pagination.pop('count')
    first_offset = (pagination['page'] - 1) * pagination['per_page']
    return jsonify({
        'phase': 3,
        'phase_label': 'Market Research',
        'deliverable': 'Market Validity Report',
        'versions': [
            {
                'version':            first_offset + i + 1,
                'is_latest':          first_offset + i == 0,
                'deliverable_status': r.deliverable_status,
                'confidence_score':   r.confidence_score,
                'created_at':         r.generated_at.isoformat() if r.generated_at else None,
            }
            for i, r in enumerate(reports)
        ],
        'total': total,
        **pagination,
    }), 200
