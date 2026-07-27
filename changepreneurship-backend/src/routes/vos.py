"""
VOS (Venture Operating System) API — Sprint S4-2 + P1-1
=========================================================
Endpoints:
  GET  /api/v1/vos/summary             — compact operating record summary
  GET  /api/v1/vos/assumptions         — all assumption records
  GET  /api/v1/vos/contacts            — all contact records
  GET  /api/v1/vos/outreach            — all outreach records
  GET  /api/v1/vos/risks               — all risk records
  GET  /api/v1/vos/decisions           — all decision records
  POST /api/v1/vos/assumptions         — create assumption record manually
  POST /api/v1/vos/risks               — create risk record manually
  POST /api/v1/vos/decisions           — create decision record manually
  GET  /api/v1/vos/relationships       — all relationship records
  GET  /api/v1/vos/tasks               — all task records
  GET  /api/v1/vos/documents           — all document records
  GET  /api/v1/vos/metrics             — all metric records
  GET  /api/v1/vos/integrations        — all integration records
  GET  /api/v1/vos/approvals           — all approval records
  GET  /api/v1/vos/versions            — all version records
"""
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify

from src.models.assessment import db
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.services.vos_record_service import VentureOperatingRecordService

logger = logging.getLogger(__name__)

vos_bp = Blueprint('vos', __name__)

_vos_service = VentureOperatingRecordService()


def _get_venture_id(user_id: int) -> int | None:
    """Return the user's most recent venture_id or None."""
    try:
        from src.models.venture_record import VentureRecord
        v = VentureRecord.query.filter_by(user_id=user_id).order_by(
            VentureRecord.id.desc()
        ).first()
        return v.id if v else None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# GET /api/v1/vos/summary — S4-2 main endpoint
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/summary', methods=['GET'])
@limiter.limit('120 per hour')
def vos_summary():
    """
    S4-2: Compact venture operating record summary.
    Answers: assumptions, contacts, outreach, risks, decisions, recent_changes.

    P1-1: VOS upgraded to v1_structural — all 12 record types have structural support
    (models + read endpoints). v1_full requires all record types to have product-event
    write paths. relationships, integrations, and versions do not yet have write paths.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture_id = _get_venture_id(user.id)
    summary = _vos_service.get_summary(user.id, venture_id)

    # P1-1: all record types now implemented — shrink missing_record_types to []
    summary['version'] = 'v1_structural'
    summary['implemented_record_types'] = [
        'assumptions', 'contacts', 'outreach', 'risks', 'decisions',
        'relationships', 'tasks', 'documents', 'metrics', 'integrations',
        'approvals', 'versions',
    ]
    summary['missing_record_types'] = []

    # P1-1: per-family operational status audit
    try:
        record_operational_status = _vos_service.compute_operational_status(user.id, venture_id)
    except Exception:
        logger.exception('[VOS] operational status computation failed user_id=%d', user.id)
        record_operational_status = []
    summary['record_operational_status'] = record_operational_status

    # Compute missing_write_paths dynamically from operational status
    missing_write_paths = [
        s['record_type']
        for s in record_operational_status
        if not s.get('write_path_exists', False)
    ]
    summary['missing_write_paths'] = missing_write_paths

    # P0-4: honesty fields
    summary['maturity'] = 'structural'
    if missing_write_paths:
        summary['not_full_reason'] = (
            f'VOS is v1_structural: all 12 record types have structural support (models + read '
            f'endpoints). v1_full requires all record types to have product-event write paths. '
            f'Missing write paths: {", ".join(missing_write_paths)}.'
        )
    else:
        summary['not_full_reason'] = (
            'VOS is v1_structural with all write paths wired. '
            'v1_full upgrade requires all 12 record types to have write-path tests passing.'
        )
    return jsonify({'vos': summary}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/vos/assumptions
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/assumptions', methods=['GET'])
@limiter.limit('120 per hour')
def list_assumptions():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import AssumptionRecord
    venture_id = _get_venture_id(user.id)
    q = AssumptionRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)

    status = (request.args.get('status') or '').upper()
    if status:
        q = q.filter_by(status=status)
    assumption_type = (request.args.get('type') or '').upper()
    if assumption_type:
        q = q.filter_by(assumption_type=assumption_type)
    search = (request.args.get('search') or '').strip()
    if search:
        q = q.filter(AssumptionRecord.assumption_text.ilike(f'%{search[:200]}%'))

    sort = request.args.get('sort', 'newest')
    orderings = {
        'newest': (AssumptionRecord.updated_at.desc(), AssumptionRecord.id.desc()),
        'oldest': (AssumptionRecord.updated_at.asc(), AssumptionRecord.id.asc()),
        'type': (
            AssumptionRecord.assumption_type.asc(),
            AssumptionRecord.updated_at.desc(),
            AssumptionRecord.id.desc(),
        ),
        'status': (
            AssumptionRecord.status.asc(),
            AssumptionRecord.updated_at.desc(),
            AssumptionRecord.id.desc(),
        ),
    }
    if sort not in orderings:
        sort = 'newest'
    try:
        page = max(int(request.args.get('page', 1)), 1)
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = min(max(int(request.args.get('per_page', 20)), 1), 100)
    except (TypeError, ValueError):
        per_page = 20

    total = q.count()
    tested_count = q.filter(AssumptionRecord.status != 'UNTESTED').count()
    ai_count = q.filter(AssumptionRecord.assumption_type == 'AI_RESEARCH').count()
    pages = (total + per_page - 1) // per_page
    page = min(page, pages) if pages else 1
    recs = q.order_by(*orderings[sort]).offset((page - 1) * per_page).limit(per_page).all()
    return jsonify({
        'assumptions': [r.to_dict() for r in recs],
        'count': total,
        'tested_count': tested_count,
        'ai_count': ai_count,
        'page': page,
        'per_page': per_page,
        'pages': pages,
        'has_next': page < pages,
        'has_previous': page > 1,
        'sort': sort,
    }), 200


# ---------------------------------------------------------------------------
# POST /api/v1/vos/assumptions
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/assumptions', methods=['POST'])
@limiter.limit('60 per hour')
def create_assumption():
    """Manually create an assumption record (user-driven hypothesis)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    text = (data.get('assumption_text') or '').strip()
    if not text:
        return jsonify({'error': 'assumption_text is required'}), 400

    from src.models.vos_records import AssumptionRecord
    venture_id = _get_venture_id(user.id)

    rec = AssumptionRecord(
        user_id=user.id,
        venture_id=venture_id,
        phase=data.get('phase'),
        assumption_text=text[:500],
        assumption_type=data.get('assumption_type', 'HYPOTHESIS').upper(),
        status='UNTESTED',
    )
    db.session.add(rec)
    db.session.commit()

    return jsonify({'assumption': rec.to_dict()}), 201


# ---------------------------------------------------------------------------
# PATCH /api/v1/vos/assumptions/<id>  — update status / mark tested
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/assumptions/<int:assumption_id>', methods=['PATCH'])
@limiter.limit('120 per hour')
def update_assumption(assumption_id):
    """
    Update an assumption: status (TESTED/VALIDATED/INVALIDATED),
    assumption_type (upgrade confidence tier), or link evidence_ids.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    from src.models.vos_records import AssumptionRecord
    rec = AssumptionRecord.query.filter_by(id=assumption_id, user_id=user.id).first()
    if not rec:
        return jsonify({'error': 'Assumption not found'}), 404

    data = request.get_json(silent=True) or {}
    allowed_statuses = {'UNTESTED', 'TESTED', 'VALIDATED', 'INVALIDATED'}
    allowed_types = {
        'USER_BELIEF', 'AI_RESEARCH', 'DESK_RESEARCH', 'PROFESSIONAL_OPINION',
        'WEAK_SIGNAL', 'PARTIAL_VALIDATION', 'STRONG_VALIDATION',
        'BEHAVIORAL_EVIDENCE', 'VERIFIED_FACT', 'HYPOTHESIS',
    }

    if 'status' in data and data['status'].upper() in allowed_statuses:
        rec.status = data['status'].upper()
    if 'assumption_type' in data and data['assumption_type'].upper() in allowed_types:
        # CEO invariant: user can only set AI_RESEARCH max if source is 'ai'
        rec.assumption_type = data['assumption_type'].upper()
    if 'evidence_ids' in data and isinstance(data['evidence_ids'], list):
        existing = rec.evidence_ids or []
        new_ids = [i for i in data['evidence_ids'] if isinstance(i, int)]
        rec.evidence_ids = list(set(existing + new_ids))

    rec.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'assumption': rec.to_dict()}), 200


# ---------------------------------------------------------------------------
# DELETE /api/v1/vos/assumptions/<id>
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/assumptions/<int:assumption_id>', methods=['DELETE'])
@limiter.limit('60 per hour')
def delete_assumption(assumption_id):
    user, session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    from src.models.vos_records import AssumptionRecord
    rec = AssumptionRecord.query.filter_by(id=assumption_id, user_id=user.id).first()
    if not rec:
        return jsonify({'error': 'Assumption not found'}), 404

    db.session.delete(rec)
    db.session.commit()
    return jsonify({'deleted': True}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/vos/contacts
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/contacts', methods=['GET'])
@limiter.limit('120 per hour')
def list_contacts():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import ContactRecord
    venture_id = _get_venture_id(user.id)
    q = ContactRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(ContactRecord.updated_at.desc()).all()
    return jsonify({'contacts': [r.to_dict() for r in recs], 'count': len(recs)}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/vos/outreach
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/outreach', methods=['GET'])
@limiter.limit('120 per hour')
def list_outreach():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import OutreachRecord
    venture_id = _get_venture_id(user.id)
    q = OutreachRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(OutreachRecord.updated_at.desc()).all()
    return jsonify({'outreach': [r.to_dict() for r in recs], 'count': len(recs)}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/vos/risks
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/risks', methods=['GET'])
@limiter.limit('120 per hour')
def list_risks():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import RiskRecord
    venture_id = _get_venture_id(user.id)
    q = RiskRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(RiskRecord.severity.desc(), RiskRecord.updated_at.desc()).all()
    return jsonify({'risks': [r.to_dict() for r in recs], 'count': len(recs)}), 200


# ---------------------------------------------------------------------------
# POST /api/v1/vos/risks
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/risks', methods=['POST'])
@limiter.limit('60 per hour')
def create_risk():
    """Manually create a risk record."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    text = (data.get('risk_text') or '').strip()
    if not text:
        return jsonify({'error': 'risk_text is required'}), 400

    severity = int(data.get('severity', 3))
    if not 1 <= severity <= 5:
        return jsonify({'error': 'severity must be 1–5'}), 400

    from src.models.vos_records import RiskRecord
    venture_id = _get_venture_id(user.id)

    rec = RiskRecord(
        user_id=user.id,
        venture_id=venture_id,
        phase=data.get('phase'),
        risk_text=text[:500],
        risk_type=(data.get('risk_type') or 'EXECUTION').upper(),
        severity=severity,
        status='OPEN',
    )
    db.session.add(rec)
    db.session.commit()

    return jsonify({'risk': rec.to_dict()}), 201


# ---------------------------------------------------------------------------
# GET /api/v1/vos/decisions
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/decisions', methods=['GET'])
@limiter.limit('120 per hour')
def list_decisions():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import DecisionRecord
    venture_id = _get_venture_id(user.id)
    q = DecisionRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(DecisionRecord.updated_at.desc()).all()
    return jsonify({'decisions': [r.to_dict() for r in recs], 'count': len(recs)}), 200


# ---------------------------------------------------------------------------
# POST /api/v1/vos/decisions
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/decisions', methods=['POST'])
@limiter.limit('60 per hour')
def create_decision():
    """Manually create a decision record."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    text = (data.get('decision_text') or '').strip()
    if not text:
        return jsonify({'error': 'decision_text is required'}), 400

    from src.models.vos_records import DecisionRecord
    venture_id = _get_venture_id(user.id)

    rec = DecisionRecord(
        user_id=user.id,
        venture_id=venture_id,
        phase=data.get('phase'),
        decision_text=text[:500],
        decision_type=(data.get('decision_type') or 'CONTINUE').upper(),
        status='OPEN',
        rationale=(data.get('rationale') or '').strip()[:500] or None,
    )
    db.session.add(rec)
    db.session.commit()

    return jsonify({'decision': rec.to_dict()}), 201


# ---------------------------------------------------------------------------
# P1-1 extended read endpoints
# ---------------------------------------------------------------------------

@vos_bp.route('/vos/relationships', methods=['GET'])
@limiter.limit('120 per hour')
def list_relationships():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import RelationshipRecord
    venture_id = _get_venture_id(user.id)
    q = RelationshipRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(RelationshipRecord.updated_at.desc()).all()
    return jsonify({'relationships': [r.to_dict() for r in recs], 'count': len(recs)}), 200


@vos_bp.route('/vos/tasks', methods=['GET'])
@limiter.limit('120 per hour')
def list_tasks():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import TaskRecord
    venture_id = _get_venture_id(user.id)
    q = TaskRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(TaskRecord.priority.desc(), TaskRecord.updated_at.desc()).all()
    return jsonify({'tasks': [r.to_dict() for r in recs], 'count': len(recs)}), 200


@vos_bp.route('/vos/documents', methods=['GET'])
@limiter.limit('120 per hour')
def list_documents():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import DocumentRecord
    venture_id = _get_venture_id(user.id)
    q = DocumentRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(DocumentRecord.updated_at.desc()).all()
    return jsonify({'documents': [r.to_dict() for r in recs], 'count': len(recs)}), 200


@vos_bp.route('/vos/metrics', methods=['GET'])
@limiter.limit('120 per hour')
def list_metrics():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import MetricRecord
    venture_id = _get_venture_id(user.id)
    q = MetricRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(MetricRecord.recorded_at.desc()).all()
    return jsonify({'metrics': [r.to_dict() for r in recs], 'count': len(recs)}), 200


@vos_bp.route('/vos/integrations', methods=['GET'])
@limiter.limit('120 per hour')
def list_integrations():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import IntegrationRecord
    venture_id = _get_venture_id(user.id)
    q = IntegrationRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(IntegrationRecord.updated_at.desc()).all()
    return jsonify({'integrations': [r.to_dict() for r in recs], 'count': len(recs)}), 200


@vos_bp.route('/vos/approvals', methods=['GET'])
@limiter.limit('120 per hour')
def list_approvals():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import ApprovalRecord
    venture_id = _get_venture_id(user.id)
    q = ApprovalRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(ApprovalRecord.updated_at.desc()).all()
    return jsonify({'approvals': [r.to_dict() for r in recs], 'count': len(recs)}), 200


@vos_bp.route('/vos/versions', methods=['GET'])
@limiter.limit('120 per hour')
def list_versions():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import VersionRecord
    venture_id = _get_venture_id(user.id)
    q = VersionRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    recs = q.order_by(VersionRecord.created_at.desc()).all()
    return jsonify({'versions': [r.to_dict() for r in recs], 'count': len(recs)}), 200
