"""
Phase 2 API ΓÇö Sprint 3 (S3-02, S3-05)
========================================
Endpoints:
  POST /api/v1/phase2/submit            ΓÇö evaluate idea + generate CVC
  GET  /api/v1/phase2/venture           ΓÇö get active VentureRecord
  PUT  /api/v1/phase2/venture/<id>      ΓÇö update venture (versioned)
  POST /api/v1/phase2/assumptions/test  ΓÇö mark assumption as tested
  POST /api/v1/phase2/evidence          ΓÇö submit evidence item
"""
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify

from src.models.assessment import db
from src.models.venture_record import (
    VentureRecord,
    VENTURE_STATUS_CLARIFIED, VENTURE_STATUS_DRAFT,
)
from src.models.ecosystem import EvidenceLedgerEntry
from src.services.phase2_idea_service import Phase2IdeaService
from src.services.assumption_tracker import AssumptionTracker
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.phase_access import require_phase_unlocked

logger = logging.getLogger(__name__)

phase2_bp = Blueprint('phase2', __name__)

_phase2_service = Phase2IdeaService()
_assumption_tracker = AssumptionTracker()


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
    except Exception:
        return {'required_gates': [], 'all_required_met': True}


# ---------------------------------------------------------------------------
# POST /api/v1/phase2/submit
# ---------------------------------------------------------------------------
@phase2_bp.route('/phase2/submit', methods=['POST'])
@limiter.limit('20 per hour')
def submit_phase2():
    """
    Evaluate idea clarity (Layer 1) and generate CVC (Layer 3 template).
    Creates or updates the active VentureRecord.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    locked = require_phase_unlocked(user.id, 'idea_discovery')
    if locked:
        return locked

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    responses = data.get('responses', {})
    if not responses:
        return jsonify({'error': 'responses is required'}), 400

    # Layer 1: evaluate idea clarity
    result = _phase2_service.evaluate_idea_clarity(responses)

    # Layer 3: generate CVC if no hard block
    if result.can_generate_cvc:
        result = _phase2_service.generate_cvc_from_responses(responses, result)

    # Persist VentureRecord
    try:
        venture = _upsert_venture(user.id, responses, result)
        venture_id = venture.id
        venture_dict = venture.to_dict()
    except Exception as exc:
        logger.error(
            "Failed to persist VentureRecord user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to save venture record'}), 500

    # --- Action Loop: auto-create follow-on action for Phase 2 ---
    try:
        from src.utils.action_loop import create_phase_action
        is_blocked = bool(result.idea_block_level and result.idea_block_level >= 3)
        create_phase_action(
            user_id=user.id, phase_num=2,
            is_blocked=is_blocked,
            score=result.clarity_score,
            db=db,
        )
    except Exception as exc:
        logger.warning(
            "Phase 2 action loop failed user_id=%s error_type=%s — skipping",
            user.id,
            type(exc).__name__,
        )

    # --- TASK-03: Auto-persist AI-generated assumptions to AssumptionRecord table ---
    if result.cvc_generated and result.assumptions:
        try:
            from src.models.vos_records import AssumptionRecord
            for asmp in result.assumptions:
                claim = (asmp.get('claim') or '').strip()
                if not claim:
                    continue
                existing = AssumptionRecord.query.filter_by(
                    user_id=user.id, assumption_text=claim[:500]
                ).first()
                if not existing:
                    a_rec = AssumptionRecord(
                        user_id=user.id,
                        venture_id=venture_id,
                        phase=2,
                        assumption_text=claim[:500],
                        assumption_type='AI_RESEARCH',  # CEO invariant: never VERIFIED_FACT
                        status='UNTESTED',
                    )
                    db.session.add(a_rec)
            db.session.commit()
        except Exception as exc:
            logger.warning(
                "Phase 2 assumption auto-create failed user_id=%s error_type=%s",
                user.id,
                type(exc).__name__,
            )

    # TASK-22: Phase gate evaluation — warn-only, never block (CEO §3.3)
    gates_summary = _evaluate_phase_gates(user.id, venture_id, phase_num=2)

    return jsonify({
        'venture_id': venture_id,
        'gates': gates_summary,
        'idea_block_level': result.idea_block_level,
        'can_generate_cvc': result.can_generate_cvc,
        'clarity_score': result.clarity_score,
        'cvc_generated': result.cvc_generated,
        'missing_elements': result.missing_elements,
        'venture_type_hint': result.venture_type_hint,
        'blockers': [
            {
                'type': b.type,
                'level': b.level,
                'explanation': b.explanation,
                'what_is_blocked': b.what_is_blocked,
                'what_is_allowed': b.what_is_allowed,
                'unlock_condition': b.unlock_condition,
            }
            for b in result.blockers
        ],
        'cvc': {
            'problem_statement': result.problem_statement,
            'target_user_hypothesis': result.target_user_hypothesis,
            'value_proposition': result.value_proposition,
            'assumptions': result.assumptions,
            'open_questions': result.open_questions,
        } if result.cvc_generated else None,
        'venture': venture_dict,
    }), 200


# ---------------------------------------------------------------------------
# GET /api/v1/phase2/venture
# ---------------------------------------------------------------------------
@phase2_bp.route('/phase2/venture', methods=['GET'])
@limiter.limit('60 per hour')
def get_venture():
    """Return the user's active VentureRecord."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    venture = VentureRecord.query.filter_by(user_id=user.id, is_active=True).first()
    if not venture:
        return jsonify({'venture': None}), 200

    summary = _assumption_tracker.compute_summary(venture.assumptions or [], venture.id)
    d = venture.to_dict()
    d['assumption_summary'] = {
        'total': summary.total,
        'tested': summary.tested,
        'untested': summary.untested,
        'tested_pct': summary.tested_pct,
        'high_risk_untested_count': len(summary.high_risk_untested),
    }
    return jsonify({'venture': d}), 200


# ---------------------------------------------------------------------------
# PUT /api/v1/phase2/venture/<int:venture_id>
# ---------------------------------------------------------------------------
@phase2_bp.route('/phase2/venture/<int:venture_id>', methods=['PUT'])
@limiter.limit('30 per hour')
def update_venture(venture_id):
    """
    Update a venture (versioned).
    Strategic changes trigger ChangeImpactAnalyzer.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    venture = VentureRecord.query.filter_by(id=venture_id, user_id=user.id).first()
    if not venture:
        return jsonify({'error': 'Venture not found'}), 404

    data = request.get_json(silent=True) or {}

    # Allowed direct updates
    allowed_fields = [
        'idea_raw', 'idea_clarified', 'problem_statement',
        'target_user_hypothesis', 'value_proposition',
        'venture_type', 'founder_motivation_summary',
        'assumptions', 'open_questions', 'status',
    ]
    for field in allowed_fields:
        if field in data:
            setattr(venture, field, data[field])

    venture.updated_at = datetime.utcnow()
    db.session.commit()

    return jsonify({'venture': venture.to_dict()}), 200


# ---------------------------------------------------------------------------
# POST /api/v1/phase2/assumptions/test
# ---------------------------------------------------------------------------
@phase2_bp.route('/phase2/assumptions/test', methods=['POST'])
@limiter.limit('60 per hour')
def mark_assumption_tested():
    """
    User explicitly marks an assumption as tested.
    Updates VentureRecord.assumptions JSON.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True) or {}
    venture_id = data.get('venture_id')
    assumption_id = data.get('assumption_id')
    test_result = data.get('test_result')
    new_type = data.get('new_type')

    if not all([venture_id, assumption_id, test_result]):
        return jsonify({'error': 'venture_id, assumption_id, test_result required'}), 400

    venture = VentureRecord.query.filter_by(id=venture_id, user_id=user.id).first()
    if not venture:
        return jsonify({'error': 'Venture not found'}), 404

    assumptions = list(venture.assumptions or [])
    updated = False
    for a in assumptions:
        if a.get('id') == assumption_id:
            a['tested'] = True
            a['test_result'] = test_result
            a['tested_at'] = datetime.utcnow().isoformat()
            if new_type:
                a['assumption_type'] = new_type
            updated = True
            break

    if not updated:
        return jsonify({'error': 'Assumption not found'}), 404

    venture.assumptions = assumptions
    db.session.commit()

    summary = _assumption_tracker.compute_summary(assumptions, venture_id)
    return jsonify({
        'updated': True,
        'assumption_summary': {
            'total': summary.total,
            'tested': summary.tested,
            'tested_pct': summary.tested_pct,
        },
    }), 200


# ---------------------------------------------------------------------------
# POST /api/v1/phase2/evidence
# ---------------------------------------------------------------------------
@phase2_bp.route('/phase2/evidence', methods=['POST'])
@limiter.limit('30 per hour')
def submit_evidence():
    """Submit evidence (writes to EvidenceLedgerEntry — authoritative store)."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True) or {}

    venture_id = data.get('venture_id')
    evidence_type = data.get('evidence_type')
    strength = data.get('strength', 'BELIEF')
    description = data.get('description', '')

    if not evidence_type or not description:
        return jsonify({'error': 'evidence_type and description required'}), 400

    # Verify venture belongs to user
    if venture_id:
        venture = VentureRecord.query.filter_by(id=venture_id, user_id=user.id).first()
        if not venture:
            return jsonify({'error': 'Venture not found'}), 404

    # Write only to EvidenceLedgerEntry (authoritative store — EvidenceItem deprecated)
    entry = EvidenceLedgerEntry(
        user_id=user.id,
        venture_id=venture_id,
        phase=2,
        evidence_type=evidence_type,
        strength=strength,
        description=description,
        source_url=data.get('source', '')[:255],
    )
    db.session.add(entry)
    db.session.commit()

    return jsonify({'evidence_id': entry.id, 'evidence': {'id': entry.id, 'evidence_type': entry.evidence_type, 'strength': entry.strength, 'description': entry.description}}), 201


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------
def _upsert_venture(user_id: int, responses: dict, result) -> VentureRecord:
    """Create or update the active VentureRecord."""
    venture, _created = VentureRecord.get_or_create_active(
        user_id,
        version=1,
        idea_raw=responses.get('idea_description', ''),
        idea_clarified=responses.get('idea_clarified', ''),
        problem_statement=result.problem_statement,
        target_user_hypothesis=result.target_user_hypothesis,
        value_proposition=result.value_proposition,
        venture_type=result.venture_type_hint,
        founder_motivation_summary=responses.get('founder_motivation_summary', ''),
        assumptions=result.assumptions,
        open_questions=result.open_questions,
        status=VENTURE_STATUS_CLARIFIED if result.cvc_generated else VENTURE_STATUS_DRAFT,
    )

    # Update in place (keep version — major changes would bump version).
    if result.problem_statement:
        venture.problem_statement = result.problem_statement
    if result.target_user_hypothesis:
        venture.target_user_hypothesis = result.target_user_hypothesis
    if result.value_proposition:
        venture.value_proposition = result.value_proposition
    if result.assumptions:
        venture.assumptions = result.assumptions
    if result.open_questions:
        venture.open_questions = result.open_questions
    if responses.get('idea_description'):
        venture.idea_raw = responses['idea_description']
    if result.venture_type_hint and not venture.venture_type:
        venture.venture_type = result.venture_type_hint

    if result.cvc_generated and venture.status == VENTURE_STATUS_DRAFT:
        venture.status = VENTURE_STATUS_CLARIFIED
    venture.updated_at = datetime.utcnow()
    db.session.commit()
    return venture


# ── TASK-10: Version History ──────────────────────────────────────────────────
@phase2_bp.route('/phase2/history', methods=['GET'])
@limiter.limit('60 per hour')
def get_phase2_history():
    """Return a bounded page of the authenticated user's venture history."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    records, pagination = _paginate_history(
        VentureRecord.query
        .filter_by(user_id=user.id),
        VentureRecord.version.desc(),
        VentureRecord.id.desc(),
    )
    return jsonify({
        'phase': 2,
        'phase_label': 'Idea Discovery',
        'deliverable': 'Clarified Venture Concept',
        'versions': [
            {
                'version': r.version,
                'is_latest': r.is_active,
                'status': r.status,
                'venture_type': r.venture_type,
                'created_at': r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
        **pagination,
    }), 200
