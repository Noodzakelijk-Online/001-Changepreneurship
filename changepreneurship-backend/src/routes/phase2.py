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
from src.models.venture_record import VentureRecord
from src.models.ecosystem import EvidenceLedgerEntry
from src.services.phase2_idea_service import Phase2IdeaService
from src.services.phase2_artifact_service import Phase2ArtifactService
from src.services.sector_taxonomy import SECTOR_IDS
from src.services.evidence_analysis_service import EvidenceAnalysisService
from src.services.assumption_tracker import (
    AssumptionTracker,
    PROVENANCE_EVIDENCE,
    normalize_assumption_list,
    strongest_assumption_type_from_evidence,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.phase_access import require_phase_unlocked

logger = logging.getLogger(__name__)

phase2_bp = Blueprint('phase2', __name__)

_phase2_service = Phase2IdeaService()
_phase2_artifact_service = Phase2ArtifactService(_phase2_service)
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
    if not isinstance(responses, dict) or not responses:
        return jsonify({'error': 'responses must be a non-empty object'}), 400
    sector_family = responses.get('sector_family')
    if sector_family and (
        not isinstance(sector_family, str) or sector_family not in SECTOR_IDS
    ):
        return jsonify({'error': 'sector_family is not a supported sector family'}), 400

    # Stage the VentureRecord and its normalized AssumptionRecord projection,
    # then commit both artifacts as one transaction.
    try:
        prev_venture = VentureRecord.query.filter_by(user_id=user.id, is_active=True).order_by(VentureRecord.version.desc()).first()
        prev_strategic = (
            (prev_venture.problem_statement or ''),
            (prev_venture.target_user_hypothesis or ''),
            (prev_venture.value_proposition or ''),
        ) if prev_venture else None
        artifact = _phase2_artifact_service.persist(
            user_id=user.id,
            responses=responses,
        )
        venture = artifact.venture
        result = artifact.phase_result
        if prev_venture is not None and not artifact.venture_created:
            next_strategic = (
                (venture.problem_statement or ''),
                (venture.target_user_hypothesis or ''),
                (venture.value_proposition or ''),
            )
            if next_strategic != prev_strategic:
                from src.services.change_impact_trigger import maybe_create_change_impact
                maybe_create_change_impact(
                    user_id=user.id,
                    venture_id=venture.id,
                    phase=2,
                    old_score=0,
                    new_score=max(20, int(result.clarity_score or 20)),
                    change_description='Phase 2 core venture concept updated (problem, target user, or value proposition).',
                )
        db.session.commit()
        venture_id = venture.id
        venture_dict = venture.to_dict()
    except Exception as exc:
        db.session.rollback()
        logger.error(
            "Failed to persist Phase 2 artifacts user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to save Phase 2 artifacts'}), 500

    # --- Action Loop: auto-create follow-on action for Phase 2 ---
    try:
        from src.utils.action_loop import create_phase_action
        is_blocked = bool(result.idea_block_level and result.idea_block_level >= 3)
        create_phase_action(
            user_id=user.id, phase_num=2,
            extra_data={'venture_id': venture.id} if venture else {},
            is_blocked=is_blocked,
            score=result.clarity_score,
            db=db,
        )
    except Exception as exc:
        db.session.rollback()
        logger.warning(
            "Phase 2 action loop failed user_id=%s error_type=%s — skipping",
            user.id,
            type(exc).__name__,
        )

    # TASK-22: Phase gate evaluation — warn-only, never block (CEO §3.3)
    gates_summary = _evaluate_phase_gates(user.id, venture_id, phase_num=2)

    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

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
def get_venture():
    """Return the user's active VentureRecord."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    venture = VentureRecord.query.filter_by(user_id=user.id, is_active=True).first()
    if not venture:
        return jsonify({'venture': None}), 200

    assumptions = normalize_assumption_list(venture.assumptions or [])
    summary = _assumption_tracker.compute_summary(assumptions, venture.id)
    d = venture.to_dict()
    d['assumptions'] = assumptions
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

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    # Allowed direct updates
    allowed_fields = {
        'idea_raw', 'idea_clarified', 'problem_statement',
        'target_user_hypothesis', 'value_proposition',
        'venture_type', 'founder_motivation_summary',
        'sector',
        'open_questions',
    }
    unsupported = set(data) - allowed_fields
    if unsupported:
        return jsonify({
            'error': 'Unsupported venture fields',
            'fields': sorted(unsupported),
        }), 400
    if not data:
        return jsonify({'error': 'No supported changes were supplied'}), 400
    if 'sector' in data and data['sector'] and (
        not isinstance(data['sector'], str) or data['sector'] not in SECTOR_IDS
    ):
        return jsonify({'error': 'sector is not a supported sector family'}), 400
    for field in allowed_fields:
        if field in data:
            setattr(venture, field, data[field])

    venture.updated_at = datetime.utcnow()
    from src.services.idea_record_service import append_idea_snapshot
    append_idea_snapshot(venture, 'FOUNDER_EDIT')
    db.session.commit()

    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    return jsonify({'venture': venture.to_dict()}), 200


# ---------------------------------------------------------------------------
# POST /api/v1/phase2/assumptions/test
# ---------------------------------------------------------------------------
def mark_assumption_tested():
    """
    User explicitly marks an assumption as tested.
    Updates VentureRecord.assumptions JSON.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400
    venture_id = data.get('venture_id')
    assumption_id = data.get('assumption_id')
    test_result = data.get('test_result')
    if 'new_type' in data or 'assumption_type' in data:
        return jsonify({
            'error': 'assumption_type is derived from linked evidence and cannot be supplied',
        }), 400
    evidence_ids = data.get('evidence_ids', [])

    if not all([venture_id, assumption_id, test_result]):
        return jsonify({'error': 'venture_id, assumption_id, test_result required'}), 400
    if (
        isinstance(venture_id, bool)
        or not isinstance(venture_id, int)
        or venture_id <= 0
    ):
        return jsonify({'error': 'venture_id must be a positive integer'}), 400
    if not isinstance(test_result, str) or not test_result.strip():
        return jsonify({'error': 'test_result must be a non-empty string'}), 400
    if len(test_result) > 5000:
        return jsonify({'error': 'test_result must be 5000 characters or fewer'}), 400
    if not isinstance(evidence_ids, list) or len(evidence_ids) > 100:
        return jsonify({'error': 'evidence_ids must be an array of at most 100 IDs'}), 400
    if any(
        isinstance(value, bool)
        or not isinstance(value, int)
        or value <= 0
        for value in evidence_ids
    ):
        return jsonify({'error': 'evidence_ids must contain positive integer IDs'}), 400
    evidence_ids = list(dict.fromkeys(evidence_ids))

    venture = VentureRecord.query.filter_by(id=venture_id, user_id=user.id).first()
    if not venture:
        return jsonify({'error': 'Venture not found'}), 404

    evidence_entries = []
    if evidence_ids:
        evidence_entries = EvidenceLedgerEntry.query.filter(
            EvidenceLedgerEntry.id.in_(evidence_ids),
            EvidenceLedgerEntry.user_id == user.id,
        ).all()
        evidence_by_id = {entry.id: entry for entry in evidence_entries}
        if set(evidence_by_id) != set(evidence_ids):
            return jsonify({'error': 'One or more evidence IDs were not found'}), 400
        if any(
            entry.venture_id not in (None, venture.id)
            for entry in evidence_entries
        ):
            return jsonify({'error': 'Evidence belongs to another venture'}), 400

    assumptions = normalize_assumption_list(venture.assumptions or [])
    updated = False
    updated_assumption = None
    for a in assumptions:
        if a.get('id') == assumption_id:
            a['tested'] = True
            a['test_result'] = test_result.strip()
            a['tested_at'] = datetime.utcnow().isoformat()
            if evidence_entries:
                a['evidence_ids'] = evidence_ids
                a['assumption_type'] = strongest_assumption_type_from_evidence(
                    evidence_entries
                )
                a['provenance'] = PROVENANCE_EVIDENCE
            updated = True
            updated_assumption = a
            break

    if not updated:
        return jsonify({'error': 'Assumption not found'}), 404

    venture.assumptions = assumptions
    from src.models.vos_records import AssumptionRecord
    assumption_record = AssumptionRecord.query.filter_by(
        user_id=user.id,
        venture_id=venture.id,
        phase=2,
        assumption_text=str(updated_assumption.get('claim') or '').strip()[:500],
    ).first()
    if assumption_record is not None:
        assumption_record.status = 'TESTED'
        if evidence_entries:
            assumption_record.evidence_ids = evidence_ids
            assumption_record.assumption_type = updated_assumption['assumption_type']
            assumption_record.provenance = PROVENANCE_EVIDENCE
    db.session.commit()

    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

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

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    venture_id = data.get('venture_id')
    evidence_type = data.get('evidence_type')
    strength = data.get('strength', 'BELIEF')
    description = data.get('description', '')
    source = data.get('source', '')

    if not isinstance(evidence_type, str) or not evidence_type.strip():
        return jsonify({'error': 'evidence_type and description required'}), 400
    if not isinstance(description, str) or not description.strip():
        return jsonify({'error': 'evidence_type and description required'}), 400
    if len(evidence_type.strip()) > 50 or len(description.strip()) > 5000:
        return jsonify({'error': 'Evidence fields exceed their allowed length'}), 400
    if not isinstance(strength, str) or strength.strip().upper() not in {
        'BELIEF',
        'OPINION',
        'DESK_RESEARCH',
        'AI_RESEARCH',
        'INDIRECT',
        'DIRECT',
        'BEHAVIORAL',
    }:
        return jsonify({'error': 'Invalid evidence strength'}), 400
    strength = strength.strip().upper()
    if not isinstance(source, str):
        return jsonify({'error': 'source must be a string'}), 400
    if venture_id is not None and (
        isinstance(venture_id, bool)
        or not isinstance(venture_id, int)
        or venture_id <= 0
    ):
        return jsonify({'error': 'venture_id must be a positive integer'}), 400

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
        evidence_type=evidence_type.strip(),
        strength=strength,
        description=description.strip(),
        source_url=source[:255],
        collected_at=datetime.utcnow().date(),
        stale_at=EvidenceAnalysisService.compute_stale_at(
            evidence_type.strip(),
        ),
    )
    db.session.add(entry)
    db.session.commit()

    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    return jsonify({'evidence_id': entry.id, 'evidence': {'id': entry.id, 'evidence_type': entry.evidence_type, 'strength': entry.strength, 'description': entry.description}}), 201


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
                'id': r.id,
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
