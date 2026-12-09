"""
VOS (Venture Operating System) API — Sprint S4-2 + P1-1
=========================================================
Endpoints:
  GET  /api/v1/vos/summary             — compact operating record summary
  GET  /api/v1/vos/assumptions         — paged assumption records
  GET  /api/v1/vos/contacts            — paged contact records
  GET  /api/v1/vos/outreach            — paged outreach records
  GET  /api/v1/vos/risks               — paged risk records
  GET  /api/v1/vos/decisions           — paged decision records
  POST /api/v1/vos/assumptions         — create assumption record manually
  POST /api/v1/vos/risks               — create risk record manually
  POST /api/v1/vos/decisions           — create decision record manually
  GET  /api/v1/vos/relationships       — paged relationship records
  GET  /api/v1/vos/tasks               — paged task records
  GET  /api/v1/vos/documents           — paged document records
  GET  /api/v1/vos/metrics             — paged metric records
  GET  /api/v1/vos/integrations        — paged integration records
  GET  /api/v1/vos/approvals           — paged approval records
  GET  /api/v1/vos/versions            — paged version records
  GET  /api/v1/vos/opportunities       — paged deal/opportunity pipeline
  POST /api/v1/vos/opportunities       — create an opportunity
  PATCH /api/v1/vos/opportunities/<id>/stage — record a pipeline transition
  GET  /api/v1/vos/opportunities/<id>/history — paged append-only stage history
  GET  /api/v1/vos/financial-records — paged owner-scoped financial records
  POST /api/v1/vos/financial-records — append a source-labelled financial record
  GET  /api/v1/vos/idea-records — paged owner-scoped internal idea history
  GET  /api/v1/vos/automation-jobs — paged owner-scoped job lifecycle history
"""
import logging
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, request, jsonify
from sqlalchemy.exc import IntegrityError

from src.models.assessment import db
from src.models.ecosystem import EvidenceLedgerEntry
from src.services.assumption_tracker import (
    ASSUMPTION_TYPE_HYPOTHESIS,
    ASSUMPTION_TYPE_AI_RESEARCH,
    ASSUMPTION_TYPE_USER_BELIEF,
    PROVENANCE_AI_PROVIDER,
    PROVENANCE_EVIDENCE,
    PROVENANCE_LEGACY_UNKNOWN,
    PROVENANCE_USER,
    USER_CREATABLE_ASSUMPTION_TYPES,
    evidence_supports_validation,
    strongest_assumption_type_from_evidence,
)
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


def _paginate_collection(query, collection_key, *order_by, extra=None):
    """Return a deterministic bounded page while preserving VOS response keys."""
    try:
        page = max(int(request.args.get('page', 1)), 1)
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = min(max(int(request.args.get('per_page', 20)), 1), 100)
    except (TypeError, ValueError):
        per_page = 20

    total = query.count()
    pages = (total + per_page - 1) // per_page
    page = min(page, pages) if pages else 1
    records = (
        query.order_by(*order_by)
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    payload = {
        collection_key: [record.to_dict() for record in records],
        'count': total,
        'page': page,
        'per_page': per_page,
        'pages': pages,
        'has_next': page < pages,
        'has_previous': page > 1,
    }
    if extra:
        payload.update(extra)
    return payload


def _normalize_evidence_ids(raw_ids):
    """Validate a bounded evidence-link payload without accepting bools."""
    if not isinstance(raw_ids, list) or len(raw_ids) > 100:
        return None, 'evidence_ids must be an array of at most 100 IDs'
    if any(
        isinstance(value, bool)
        or not isinstance(value, int)
        or value <= 0
        for value in raw_ids
    ):
        return None, 'evidence_ids must contain positive integer IDs'
    return list(dict.fromkeys(raw_ids)), None


def _load_owned_evidence(user_id: int, venture_id, evidence_ids):
    """Resolve evidence only from the authenticated owner's venture scope."""
    if not evidence_ids:
        return [], None
    entries = EvidenceLedgerEntry.query.filter(
        EvidenceLedgerEntry.id.in_(evidence_ids),
        EvidenceLedgerEntry.user_id == user_id,
    ).all()
    if {entry.id for entry in entries} != set(evidence_ids):
        return None, 'One or more evidence IDs were not found'
    if any(entry.venture_id not in (None, venture_id) for entry in entries):
        return None, 'Evidence belongs to another venture'
    return entries, None


# ---------------------------------------------------------------------------
# GET /api/v1/vos/summary — S4-2 main endpoint
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/summary', methods=['GET'])
@limiter.limit('120 per hour')
def vos_summary():
    """
    S4-2: Compact venture operating record summary.
    Answers: assumptions, contacts, outreach, risks, decisions, recent_changes.

    P1-1: VOS upgraded to v1_structural — all registered record families have
    structural support (models + read endpoints). v1_full requires event-write
    coverage tests for every family.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture_id = _get_venture_id(user.id)
    summary = _vos_service.get_summary(user.id, venture_id)

    # P1-1: all registered record families have models and read endpoints.
    summary['version'] = 'v1_structural'
    summary['implemented_record_types'] = [
        'assumptions', 'contacts', 'outreach', 'risks', 'decisions',
        'relationships', 'tasks', 'documents', 'metrics', 'integrations',
        'approvals', 'versions', 'opportunities', 'financial_records', 'idea_records',
        'automation_jobs',
    ]
    summary['missing_record_types'] = []

    # P1-1: per-family operational status audit
    try:
        record_operational_status = _vos_service.compute_operational_status(user.id, venture_id)
    except Exception as exc:
        logger.error(
            '[VOS] operational status computation failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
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
            f'VOS is v1_structural: all 16 registered record families have structural support (models + read '
            f'endpoints). v1_full requires all record types to have product-event write paths. '
            f'Missing write paths: {", ".join(missing_write_paths)}.'
        )
    else:
        summary['not_full_reason'] = (
            'VOS is v1_structural with all write paths wired. '
            'v1_full upgrade requires all 16 registered record families to have write-path tests passing.'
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
    tested_count = q.filter(AssumptionRecord.status != 'UNTESTED').count()
    ai_count = q.filter(AssumptionRecord.assumption_type == 'AI_RESEARCH').count()
    return jsonify(_paginate_collection(
        q,
        'assumptions',
        *orderings[sort],
        extra={
            'tested_count': tested_count,
            'ai_count': ai_count,
            'sort': sort,
        },
    )), 200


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

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400
    unsupported = set(data) - {'assumption_text', 'assumption_type', 'phase'}
    if unsupported:
        return jsonify({
            'error': 'Unsupported assumption fields',
            'fields': sorted(unsupported),
        }), 400

    raw_text = data.get('assumption_text')
    if not isinstance(raw_text, str):
        return jsonify({'error': 'assumption_text must be a string'}), 400
    text = raw_text.strip()
    if not text:
        return jsonify({'error': 'assumption_text is required'}), 400
    if len(text) > 500:
        return jsonify({'error': 'assumption_text must be 500 characters or fewer'}), 400

    raw_type = data.get('assumption_type', ASSUMPTION_TYPE_HYPOTHESIS)
    if not isinstance(raw_type, str):
        return jsonify({'error': 'assumption_type must be a string'}), 400
    assumption_type = raw_type.strip().upper()
    if assumption_type not in USER_CREATABLE_ASSUMPTION_TYPES:
        return jsonify({
            'error': 'Manual assumptions may only be HYPOTHESIS or USER_BELIEF',
        }), 400

    phase = data.get('phase')
    if phase is not None and (
        isinstance(phase, bool)
        or not isinstance(phase, int)
        or phase not in range(1, 8)
    ):
        return jsonify({'error': 'phase must be an integer from 1 to 7'}), 400

    from src.models.vos_records import AssumptionRecord
    venture_id = _get_venture_id(user.id)

    rec = AssumptionRecord(
        user_id=user.id,
        venture_id=venture_id,
        phase=phase,
        assumption_text=text,
        assumption_type=assumption_type,
        status='UNTESTED',
        provenance=PROVENANCE_USER,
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
    Update status or evidence links. Confidence is always evidence-derived.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    from src.models.vos_records import AssumptionRecord
    rec = AssumptionRecord.query.filter_by(id=assumption_id, user_id=user.id).first()
    if not rec:
        return jsonify({'error': 'Assumption not found'}), 404

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400
    if 'assumption_type' in data:
        return jsonify({
            'error': 'assumption_type is derived from linked evidence and cannot be supplied',
        }), 400
    unsupported = set(data) - {'status', 'evidence_ids'}
    if unsupported:
        return jsonify({
            'error': 'Unsupported assumption fields',
            'fields': sorted(unsupported),
        }), 400
    if not data:
        return jsonify({'error': 'No supported changes were supplied'}), 400

    allowed_statuses = {'UNTESTED', 'TESTED', 'VALIDATED', 'INVALIDATED'}

    requested_status = None
    if 'status' in data:
        if not isinstance(data['status'], str):
            return jsonify({'error': 'status must be a string'}), 400
        requested_status = data['status'].strip().upper()
        if requested_status not in allowed_statuses:
            return jsonify({'error': 'Invalid assumption status'}), 400

    if 'evidence_ids' in data:
        evidence_ids, evidence_error = _normalize_evidence_ids(
            data['evidence_ids']
        )
        if evidence_error:
            return jsonify({'error': evidence_error}), 400
    else:
        evidence_ids, evidence_error = _normalize_evidence_ids(
            rec.evidence_ids or []
        )
        if evidence_error:
            return jsonify({'error': 'Stored evidence links are invalid'}), 409

    evidence_entries, evidence_error = _load_owned_evidence(
        user.id,
        rec.venture_id,
        evidence_ids,
    )
    if evidence_error:
        return jsonify({'error': evidence_error}), 400

    supports_validation = evidence_supports_validation(evidence_entries)
    if requested_status == 'VALIDATED' and not supports_validation:
        return jsonify({
            'error': 'VALIDATED requires fresh direct or behavioral evidence',
        }), 400

    if 'evidence_ids' in data:
        rec.evidence_ids = evidence_ids

    if evidence_entries:
        rec.assumption_type = strongest_assumption_type_from_evidence(
            evidence_entries
        )
        rec.provenance = PROVENANCE_EVIDENCE
    elif not (
        rec.assumption_type == ASSUMPTION_TYPE_AI_RESEARCH
        and rec.provenance == PROVENANCE_AI_PROVIDER
    ):
        if rec.assumption_type not in {
            ASSUMPTION_TYPE_HYPOTHESIS,
            ASSUMPTION_TYPE_USER_BELIEF,
        }:
            rec.assumption_type = ASSUMPTION_TYPE_HYPOTHESIS
        if 'evidence_ids' in data and rec.provenance == PROVENANCE_EVIDENCE:
            rec.provenance = PROVENANCE_LEGACY_UNKNOWN

    if requested_status is not None:
        rec.status = requested_status
    elif rec.status == 'VALIDATED' and not supports_validation:
        # Removing or weakening the backing evidence revokes validation.
        rec.status = 'TESTED'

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
    return jsonify(_paginate_collection(
        q,
        'contacts',
        ContactRecord.updated_at.desc(),
        ContactRecord.id.desc(),
    )), 200


# ---------------------------------------------------------------------------
# POST /api/v1/vos/contacts
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/contacts', methods=['POST'])
@limiter.limit('60 per hour')
def create_contact():
    """Create a contact record (customer, mentor, investor, partner)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'name is required'}), 400

    from src.models.vos_records import ContactRecord
    venture_id = _get_venture_id(user.id)

    rec = ContactRecord(
        user_id=user.id,
        venture_id=venture_id,
        name=name[:200],
        contact_type=(data.get('contact_type') or 'CUSTOMER').upper()[:50],
        email=(data.get('email') or '').strip()[:200] or None,
        notes=(data.get('notes') or '').strip() or None,
        status=(data.get('status') or 'ACTIVE').upper()[:30],
    )
    db.session.add(rec)
    db.session.commit()

    return jsonify({'contact': rec.to_dict()}), 201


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
    return jsonify(_paginate_collection(
        q,
        'outreach',
        OutreachRecord.updated_at.desc(),
        OutreachRecord.id.desc(),
    )), 200


# ---------------------------------------------------------------------------
# POST /api/v1/vos/outreach
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/outreach', methods=['POST'])
@limiter.limit('60 per hour')
def create_outreach():
    """Create an outreach communication record."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    from src.models.vos_records import OutreachRecord, ContactRecord
    venture_id = _get_venture_id(user.id)

    contact_id = data.get('contact_record_id')
    if contact_id:
        contact = ContactRecord.query.filter_by(id=contact_id, user_id=user.id).first()
        if not contact:
            return jsonify({'error': 'contact_record_id not found for user'}), 404

    rec = OutreachRecord(
        user_id=user.id,
        venture_id=venture_id,
        phase=data.get('phase'),
        contact_record_id=contact_id,
        channel=(data.get('channel') or 'EMAIL').upper()[:50],
        message_type=(data.get('message_type') or 'VALIDATION_INTERVIEW').upper()[:50],
        status=(data.get('status') or 'DRAFTED').upper()[:30],
    )
    db.session.add(rec)
    db.session.commit()

    return jsonify({'outreach': rec.to_dict()}), 201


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
    return jsonify(_paginate_collection(
        q,
        'risks',
        RiskRecord.severity.desc(),
        RiskRecord.updated_at.desc(),
        RiskRecord.id.desc(),
    )), 200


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

    severity = data.get('severity', 3)
    if type(severity) is not int or not 1 <= severity <= 5:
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
    return jsonify(_paginate_collection(
        q,
        'decisions',
        DecisionRecord.updated_at.desc(),
        DecisionRecord.id.desc(),
    )), 200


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
    return jsonify(_paginate_collection(
        q,
        'relationships',
        RelationshipRecord.updated_at.desc(),
        RelationshipRecord.id.desc(),
    )), 200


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
    return jsonify(_paginate_collection(
        q,
        'tasks',
        TaskRecord.priority.desc(),
        TaskRecord.updated_at.desc(),
        TaskRecord.id.desc(),
    )), 200


# ---------------------------------------------------------------------------
# POST /api/v1/vos/tasks
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/tasks', methods=['POST'])
@limiter.limit('60 per hour')
def create_task():
    """Create a tracked task record."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    title = (data.get('title') or '').strip()
    if not title:
        return jsonify({'error': 'title is required'}), 400

    priority = data.get('priority', 3)
    if type(priority) is not int or not 1 <= priority <= 5:
        priority = 3

    from src.models.vos_records import TaskRecord
    venture_id = _get_venture_id(user.id)

    rec = TaskRecord(
        user_id=user.id,
        venture_id=venture_id,
        phase=data.get('phase'),
        task_type=(data.get('task_type') or 'MANUAL_EXECUTION').upper()[:50],
        title=title[:300],
        description=(data.get('description') or '').strip() or None,
        priority=priority,
        status=(data.get('status') or 'PROPOSED').upper()[:30],
    )
    db.session.add(rec)
    db.session.commit()

    return jsonify({'task': rec.to_dict()}), 201


# ---------------------------------------------------------------------------
# PATCH /api/v1/vos/tasks/<int:task_id>
# ---------------------------------------------------------------------------
@vos_bp.route('/vos/tasks/<int:task_id>', methods=['PATCH'])
@limiter.limit('120 per hour')
def update_task(task_id):
    """Update task status or priority."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import TaskRecord
    rec = TaskRecord.query.filter_by(id=task_id, user_id=user.id).first()
    if not rec:
        return jsonify({'error': 'task not found'}), 404

    data = request.get_json(silent=True) or {}
    if 'status' in data:
        new_status = str(data['status']).upper()[:30]
        rec.status = new_status
        if new_status == 'COMPLETED' and not rec.completed_at:
            rec.completed_at = datetime.utcnow()
    if 'priority' in data and type(data['priority']) is int and 1 <= data['priority'] <= 5:
        rec.priority = data['priority']
    if 'title' in data and str(data['title']).strip():
        rec.title = str(data['title']).strip()[:300]
    if 'description' in data:
        rec.description = str(data['description']).strip() or None

    rec.updated_at = datetime.utcnow()
    db.session.commit()

    return jsonify({'task': rec.to_dict()}), 200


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
    return jsonify(_paginate_collection(
        q,
        'documents',
        DocumentRecord.updated_at.desc(),
        DocumentRecord.id.desc(),
    )), 200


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
    return jsonify(_paginate_collection(
        q,
        'metrics',
        MetricRecord.recorded_at.desc(),
        MetricRecord.id.desc(),
    )), 200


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
    return jsonify(_paginate_collection(
        q,
        'integrations',
        IntegrationRecord.updated_at.desc(),
        IntegrationRecord.id.desc(),
    )), 200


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
    return jsonify(_paginate_collection(
        q,
        'approvals',
        ApprovalRecord.updated_at.desc(),
        ApprovalRecord.id.desc(),
    )), 200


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
    return jsonify(_paginate_collection(
        q,
        'versions',
        VersionRecord.created_at.desc(),
        VersionRecord.id.desc(),
    )), 200


_OPPORTUNITY_TYPES = {
    'CUSTOMER', 'PILOT', 'GRANT', 'MENTOR', 'COFOUNDER', 'FUNDER', 'PARTNER', 'SALE', 'OTHER',
}
_OPPORTUNITY_STAGES = {
    'DISCOVERED', 'QUALIFIED', 'ENGAGED', 'COMMITTED', 'WON', 'LOST', 'PAUSED',
}


@vos_bp.route('/vos/opportunities', methods=['GET'])
@limiter.limit('120 per hour')
def list_opportunities():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import OpportunityRecord
    venture_id = _get_venture_id(user.id)
    q = OpportunityRecord.query.filter_by(user_id=user.id)
    if venture_id:
        q = q.filter_by(venture_id=venture_id)
    return jsonify(_paginate_collection(
        q,
        'opportunities',
        OpportunityRecord.updated_at.desc(),
        OpportunityRecord.id.desc(),
    )), 200


@vos_bp.route('/vos/opportunities', methods=['POST'])
@limiter.limit('60 per hour')
def create_opportunity():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'A JSON object is required'}), 400
    opportunity_type = data.get('opportunity_type')
    if not isinstance(opportunity_type, str) or opportunity_type.strip().upper() not in _OPPORTUNITY_TYPES:
        return jsonify({'error': 'opportunity_type must be one of the supported opportunity types'}), 400
    title = data.get('title')
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
        return jsonify({'error': 'title must be a non-empty string of at most 200 characters'}), 400
    description = data.get('description')
    if description is not None and (not isinstance(description, str) or len(description) > 4000):
        return jsonify({'error': 'description must be text of at most 4000 characters'}), 400
    stage = data.get('stage', 'DISCOVERED')
    if not isinstance(stage, str) or stage.strip().upper() not in _OPPORTUNITY_STAGES:
        return jsonify({'error': 'stage must be a supported pipeline stage'}), 400

    raw_contact_id = data.get('contact_record_id')
    if raw_contact_id is not None and (
        isinstance(raw_contact_id, bool) or not isinstance(raw_contact_id, int) or raw_contact_id <= 0
    ):
        return jsonify({'error': 'contact_record_id must be a positive integer'}), 400

    estimated_value = data.get('estimated_value')
    currency = data.get('currency')
    if estimated_value is None and currency is not None:
        return jsonify({'error': 'currency requires estimated_value'}), 400
    if estimated_value is not None:
        if isinstance(estimated_value, bool) or not isinstance(estimated_value, (str, int, float)):
            return jsonify({'error': 'estimated_value must be a non-negative amount'}), 400
        try:
            estimated_value = Decimal(str(estimated_value))
            if (
                not estimated_value.is_finite()
                or estimated_value < 0
                or estimated_value.as_tuple().exponent < -2
                or estimated_value >= Decimal('10000000000')
            ):
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            return jsonify({'error': 'estimated_value must be a finite non-negative amount with at most two decimals'}), 400
        if (
            not isinstance(currency, str)
            or len(currency.strip()) != 3
            or not currency.strip().isascii()
            or not currency.strip().isalpha()
        ):
            return jsonify({'error': 'currency must be a three-letter code when estimated_value is provided'}), 400
        currency = currency.strip().upper()

    expected_decision_at = data.get('expected_decision_at')
    if expected_decision_at is not None:
        if not isinstance(expected_decision_at, str):
            return jsonify({'error': 'expected_decision_at must be an ISO date'}), 400
        try:
            expected_decision_at = date.fromisoformat(expected_decision_at)
        except ValueError:
            return jsonify({'error': 'expected_decision_at must be an ISO date'}), 400

    from src.models.vos_records import OpportunityRecord, OpportunityStageRecord
    venture_id = _get_venture_id(user.id)
    if raw_contact_id is not None:
        from src.models.vos_records import ContactRecord
        contact = ContactRecord.query.filter_by(id=raw_contact_id, user_id=user.id).first()
        if not contact or contact.venture_id not in (None, venture_id):
            return jsonify({'error': 'Contact not found in the current venture'}), 404

    record = OpportunityRecord(
        user_id=user.id,
        venture_id=venture_id,
        contact_record_id=raw_contact_id,
        opportunity_type=opportunity_type.strip().upper(),
        title=title.strip(),
        description=description.strip() if isinstance(description, str) else None,
        stage=stage.strip().upper(),
        estimated_value=estimated_value,
        currency=currency,
        expected_decision_at=expected_decision_at,
    )
    db.session.add(record)
    try:
        db.session.flush()
        db.session.add(OpportunityStageRecord(
            user_id=user.id,
            opportunity_id=record.id,
            from_stage=None,
            to_stage=record.stage,
            change_reason='Opportunity created',
        ))
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.error('[VOS] opportunity creation failed user_id=%s error_type=%s', user.id, type(exc).__name__)
        return jsonify({'error': 'Could not create opportunity'}), 500
    return jsonify({'opportunity': record.to_dict()}), 201


@vos_bp.route('/vos/opportunities/<int:opportunity_id>/stage', methods=['PATCH'])
@limiter.limit('60 per hour')
def update_opportunity_stage(opportunity_id):
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'A JSON object is required'}), 400
    stage = data.get('stage')
    if not isinstance(stage, str) or stage.strip().upper() not in _OPPORTUNITY_STAGES:
        return jsonify({'error': 'stage must be a supported pipeline stage'}), 400
    change_reason = data.get('change_reason')
    if change_reason is not None and (not isinstance(change_reason, str) or len(change_reason) > 500):
        return jsonify({'error': 'change_reason must be text of at most 500 characters'}), 400

    from src.models.vos_records import OpportunityRecord, OpportunityStageRecord
    venture_id = _get_venture_id(user.id)
    query = OpportunityRecord.query.filter_by(id=opportunity_id, user_id=user.id)
    if venture_id:
        query = query.filter_by(venture_id=venture_id)
    record = query.with_for_update().first()
    if not record:
        return jsonify({'error': 'Opportunity not found'}), 404
    next_stage = stage.strip().upper()
    if next_stage == record.stage:
        return jsonify({'opportunity': record.to_dict(), 'unchanged': True}), 200

    old_stage = record.stage
    record.stage = next_stage
    record.updated_at = datetime.utcnow()
    db.session.add(OpportunityStageRecord(
        user_id=user.id,
        opportunity_id=record.id,
        from_stage=old_stage,
        to_stage=next_stage,
        change_reason=change_reason.strip() if isinstance(change_reason, str) else None,
    ))
    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.error('[VOS] opportunity stage update failed user_id=%s error_type=%s', user.id, type(exc).__name__)
        return jsonify({'error': 'Could not update opportunity stage'}), 500
    return jsonify({'opportunity': record.to_dict()}), 200


@vos_bp.route('/vos/opportunities/<int:opportunity_id>/history', methods=['GET'])
@limiter.limit('120 per hour')
def list_opportunity_stage_history(opportunity_id):
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    from src.models.vos_records import OpportunityRecord, OpportunityStageRecord
    venture_id = _get_venture_id(user.id)
    opportunity_query = OpportunityRecord.query.filter_by(id=opportunity_id, user_id=user.id)
    if venture_id:
        opportunity_query = opportunity_query.filter_by(venture_id=venture_id)
    if not opportunity_query.first():
        return jsonify({'error': 'Opportunity not found'}), 404
    history_query = OpportunityStageRecord.query.filter_by(
        user_id=user.id,
        opportunity_id=opportunity_id,
    )
    payload = _paginate_collection(
        history_query,
        'history',
        OpportunityStageRecord.id.asc(),
    )
    return jsonify(payload), 200


@vos_bp.route('/vos/idea-records', methods=['GET'])
@limiter.limit('120 per hour')
def list_idea_records():
    """Read immutable internal idea snapshots for the authenticated owner."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import IdeaRecord
    query = IdeaRecord.query.filter_by(user_id=user.id)
    raw_venture_id = request.args.get('venture_id')
    if raw_venture_id is not None:
        try:
            venture_id = int(raw_venture_id)
        except (TypeError, ValueError):
            return jsonify({'error': 'venture_id must be a positive integer'}), 400
        if venture_id <= 0:
            return jsonify({'error': 'venture_id must be a positive integer'}), 400
        from src.models.venture_record import VentureRecord
        if not VentureRecord.query.filter_by(id=venture_id, user_id=user.id).first():
            return jsonify({'error': 'Venture not found'}), 404
        query = query.filter_by(venture_id=venture_id)
    return jsonify(_paginate_collection(
        query,
        'idea_records',
        IdeaRecord.version.desc(),
        IdeaRecord.id.desc(),
    )), 200


@vos_bp.route('/vos/automation-jobs', methods=['GET'])
@limiter.limit('120 per hour')
def list_automation_jobs():
    """Read the owner's append-only automation lifecycle events, not action payloads."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.user_action import UserAction
    from src.models.vos_records import AutomationJobRecord
    query = AutomationJobRecord.query.filter_by(user_id=user.id)
    raw_action_id = request.args.get('action_id')
    if raw_action_id is not None:
        try:
            action_id = int(raw_action_id)
        except (TypeError, ValueError):
            return jsonify({'error': 'action_id must be a positive integer'}), 400
        if action_id <= 0:
            return jsonify({'error': 'action_id must be a positive integer'}), 400
        if not UserAction.query.filter_by(id=action_id, user_id=user.id).first():
            return jsonify({'error': 'Action not found'}), 404
        query = query.filter_by(action_id=action_id)
    return jsonify(_paginate_collection(
        query,
        'automation_jobs',
        AutomationJobRecord.occurred_at.desc(),
        AutomationJobRecord.id.desc(),
    )), 200


_FINANCIAL_RECORD_KINDS = {
    'COST', 'REVENUE', 'RUNWAY', 'BUDGET', 'FUNDING_NEED',
    'SPENDING_LIMIT', 'CASH_OBSERVATION',
}
_FINANCIAL_RECORD_BASES = {'ACTUAL', 'OBSERVED', 'FORECAST', 'BUDGET', 'TARGET'}
_FINANCIAL_RECORD_FIELDS = {
    'record_kind', 'record_basis', 'amount', 'currency', 'unit',
    'period_start', 'period_end', 'source_label', 'source_note',
    'source_evidence_id', 'source_version', 'supersedes_record_id',
    'venture_id',
}


@vos_bp.route('/vos/financial-records', methods=['GET'])
@limiter.limit('120 per hour')
def list_financial_records():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.vos_records import FinancialRecord
    query = FinancialRecord.query.filter_by(user_id=user.id)
    raw_venture_id = request.args.get('venture_id')
    if raw_venture_id is not None:
        if raw_venture_id == 'unassigned':
            query = query.filter(FinancialRecord.venture_id.is_(None))
        else:
            try:
                venture_id = int(raw_venture_id)
            except (TypeError, ValueError):
                return jsonify({'error': 'venture_id must be a positive integer or unassigned'}), 400
            if venture_id <= 0:
                return jsonify({'error': 'venture_id must be a positive integer or unassigned'}), 400
            from src.models.venture_record import VentureRecord
            if not VentureRecord.query.filter_by(id=venture_id, user_id=user.id).first():
                return jsonify({'error': 'Venture not found'}), 404
            query = query.filter_by(venture_id=venture_id)
    return jsonify(_paginate_collection(
        query,
        'financial_records',
        FinancialRecord.created_at.desc(),
        FinancialRecord.id.desc(),
    )), 200


@vos_bp.route('/vos/financial-records', methods=['POST'])
@limiter.limit('60 per hour')
def create_financial_record():
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'A JSON object is required'}), 400
    unsupported_fields = sorted(set(data) - _FINANCIAL_RECORD_FIELDS)
    if unsupported_fields:
        return jsonify({
            'error': 'The request contains unsupported financial record fields',
            'unsupported_fields': unsupported_fields,
        }), 400

    record_kind = data.get('record_kind')
    if not isinstance(record_kind, str) or record_kind.strip().upper() not in _FINANCIAL_RECORD_KINDS:
        return jsonify({'error': 'record_kind must be a supported financial record kind'}), 400
    record_kind = record_kind.strip().upper()

    record_basis = data.get('record_basis')
    if not isinstance(record_basis, str) or record_basis.strip().upper() not in _FINANCIAL_RECORD_BASES:
        return jsonify({'error': 'record_basis must distinguish actual, observed, forecast, budget, or target'}), 400
    record_basis = record_basis.strip().upper()

    raw_amount = data.get('amount')
    if isinstance(raw_amount, bool) or not isinstance(raw_amount, (str, int, float)):
        return jsonify({'error': 'amount must be a non-negative finite number'}), 400
    try:
        amount = Decimal(str(raw_amount))
        if (
            not amount.is_finite()
            or amount < 0
            or amount.as_tuple().exponent < -2
            or amount >= Decimal('1000000000000')
        ):
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        return jsonify({'error': 'amount must be finite, non-negative, and have at most two decimals'}), 400

    currency = data.get('currency')
    unit = data.get('unit')
    if record_kind == 'RUNWAY':
        if currency is not None or unit != 'MONTHS':
            return jsonify({'error': 'RUNWAY amounts must use unit MONTHS and omit currency'}), 400
        currency = None
        unit = 'MONTHS'
    else:
        if unit is not None:
            return jsonify({'error': 'unit is supported only for RUNWAY records'}), 400
        if (
            not isinstance(currency, str)
            or len(currency.strip()) != 3
            or not currency.strip().isascii()
            or not currency.strip().isalpha()
        ):
            return jsonify({'error': 'currency must be a three-letter code'}), 400
        currency = currency.strip().upper()

    parsed_dates = {}
    for field in ('period_start', 'period_end'):
        value = data.get(field)
        if value is None:
            parsed_dates[field] = None
            continue
        if not isinstance(value, str):
            return jsonify({'error': f'{field} must be an ISO date'}), 400
        try:
            parsed_dates[field] = date.fromisoformat(value)
        except ValueError:
            return jsonify({'error': f'{field} must be an ISO date'}), 400
    if parsed_dates['period_start'] is None:
        return jsonify({'error': 'period_start is required to identify the financial record period'}), 400
    if (
        parsed_dates['period_start'] is not None
        and parsed_dates['period_end'] is not None
        and parsed_dates['period_start'] > parsed_dates['period_end']
    ):
        return jsonify({'error': 'period_start must not be after period_end'}), 400

    source_label = data.get('source_label')
    if not isinstance(source_label, str) or not source_label.strip() or len(source_label.strip()) > 120:
        return jsonify({'error': 'source_label must be non-empty text of at most 120 characters'}), 400
    source_note = data.get('source_note')
    if source_note is not None and (not isinstance(source_note, str) or len(source_note) > 1000):
        return jsonify({'error': 'source_note must be text of at most 1000 characters'}), 400

    from src.services.launch_handover_service import (
        OutOfScopePostLaunchError,
        validate_prelaunch_scope,
    )
    try:
        validate_prelaunch_scope(text_inputs=(source_label, source_note))
    except OutOfScopePostLaunchError as exc:
        logger.info('[VOS] out-of-scope post-launch financial record rejected user_id=%s', user.id)
        return jsonify(exc.to_dict()), 422

    source_version = data.get('source_version')
    if source_version is not None and (not isinstance(source_version, str) or len(source_version) > 100):
        return jsonify({'error': 'source_version must be text of at most 100 characters'}), 400

    source_evidence_id = data.get('source_evidence_id')
    if source_evidence_id is not None and (
        isinstance(source_evidence_id, bool)
        or not isinstance(source_evidence_id, int)
        or source_evidence_id <= 0
    ):
        return jsonify({'error': 'source_evidence_id must be a positive integer'}), 400

    supersedes_record_id = data.get('supersedes_record_id')
    if supersedes_record_id is not None and (
        isinstance(supersedes_record_id, bool)
        or not isinstance(supersedes_record_id, int)
        or supersedes_record_id <= 0
    ):
        return jsonify({'error': 'supersedes_record_id must be a positive integer'}), 400

    from src.models.vos_records import FinancialRecord
    if 'venture_id' not in data:
        # Backward compatibility for existing clients: attach an omitted scope
        # to the current venture. New clients can explicitly select a venture
        # or use null for a founder-level record.
        venture_id = _get_venture_id(user.id)
    else:
        venture_id = data.get('venture_id')
        if venture_id is not None and (
            isinstance(venture_id, bool)
            or not isinstance(venture_id, int)
            or venture_id <= 0
        ):
            return jsonify({'error': 'venture_id must be a positive integer or null'}), 400
        if venture_id is not None:
            from src.models.venture_record import VentureRecord
            if not VentureRecord.query.filter_by(id=venture_id, user_id=user.id).first():
                return jsonify({'error': 'Venture not found'}), 404
    if source_evidence_id is not None:
        evidence = EvidenceLedgerEntry.query.filter_by(
            id=source_evidence_id,
            user_id=user.id,
        ).first()
        if not evidence or evidence.venture_id not in (None, venture_id):
            return jsonify({'error': 'Evidence source not found in the current venture'}), 404

    if supersedes_record_id is not None:
        prior = FinancialRecord.query.filter_by(
            id=supersedes_record_id,
            user_id=user.id,
            venture_id=venture_id,
            record_kind=record_kind,
            record_basis=record_basis,
            currency=currency,
            unit=unit,
        ).with_for_update().first()
        if not prior:
            return jsonify({'error': 'Financial record to correct was not found in the current venture'}), 404
        if FinancialRecord.query.filter_by(supersedes_record_id=prior.id).first():
            return jsonify({'error': 'That financial record already has a correction'}), 409

    record = FinancialRecord(
        user_id=user.id,
        venture_id=venture_id,
        record_kind=record_kind,
        record_basis=record_basis,
        amount=amount,
        currency=currency,
        unit=unit,
        period_start=parsed_dates['period_start'],
        period_end=parsed_dates['period_end'],
        source_label=source_label.strip(),
        source_note=source_note.strip() if isinstance(source_note, str) else None,
        source_evidence_id=source_evidence_id,
        source_version=source_version.strip() if isinstance(source_version, str) else None,
        supersedes_record_id=supersedes_record_id,
    )
    db.session.add(record)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': 'That financial record already has a correction'}), 409
    except Exception as exc:
        db.session.rollback()
        logger.error('[VOS] financial record creation failed user_id=%s error_type=%s', user.id, type(exc).__name__)
        return jsonify({'error': 'Could not create financial record'}), 500
    return jsonify({'financial_record': record.to_dict()}), 201
