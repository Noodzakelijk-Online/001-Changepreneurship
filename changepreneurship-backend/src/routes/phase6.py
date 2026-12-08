"""
Phase 6 API ΓÇö Sprint 12
========================
CEO Section 6: "Can we build the necessary business components so the venture can actually function?"

Endpoints:
  GET  /api/v1/phase6/business-dev      ΓÇö load current responses
  PATCH /api/v1/phase6/business-dev     ΓÇö upsert responses
  GET  /api/v1/phase6/readiness         ΓÇö live readiness assessment
  POST /api/v1/phase6/submit            ΓÇö generate Personalized Venture Environment
  GET  /api/v1/phase6/environment       ΓÇö latest Venture Environment
"""
import logging
import hashlib
import json
from datetime import datetime

from flask import Blueprint, request, jsonify

from src.models.assessment import db
from src.models.business_development import BusinessDevData, VentureEnvironment
from src.models.business_pillars import BusinessPillarsBlueprint
from src.models.venture_record import VentureRecord
from src.models.vos_records import DocumentRecord
from src.services.phase6_business_dev_service import Phase6BusinessDevService
from src.utils.auth import verify_session_token
from src.utils.phase_access import require_phase_unlocked, venture_scoped_first
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

phase6_bp = Blueprint('phase6', __name__)
_svc = Phase6BusinessDevService()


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


def _active_venture(user_id: int) -> VentureRecord | None:
    return (
        VentureRecord.query
        .filter_by(user_id=user_id, is_active=True)
        .order_by(VentureRecord.version.desc())
        .first()
    )


def _get_or_create_data(user_id: int, venture_id: int | None) -> BusinessDevData:
    record = venture_scoped_first(BusinessDevData, user_id, venture_id)
    if not record:
        record = BusinessDevData(
            user_id=user_id,
            venture_id=venture_id,
            responses={},
        )
        db.session.add(record)
        db.session.flush()
    elif venture_id is not None and record.venture_id is None:
        record.venture_id = venture_id
    return record


# ΓöÇΓöÇΓöÇ GET /api/v1/phase6/business-dev ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase6_bp.route('/phase6/business-dev', methods=['GET'])
@limiter.limit('60 per hour')
def get_business_dev():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    record = venture_scoped_first(BusinessDevData, user.id, venture.id if venture else None)
    if not record:
        return jsonify({'responses': {}, 'completed': False, 'completion_pct': 0}), 200

    total_q = 21  # bd-s1-1..4, bd-s2-1..4, bd-s3-1..4, bd-s4-1..4, bd-s5-1..5
    answered = sum(1 for v in (record.responses or {}).values()
                   if v is not None and str(v).strip())
    pct = int(min(answered / total_q, 1.0) * 100)

    return jsonify({
        'responses':      record.responses or {},
        'completed':      record.completed,
        'completion_pct': pct,
        'updated_at':     record.updated_at.isoformat() if record.updated_at else None,
    }), 200


# ΓöÇΓöÇΓöÇ PATCH /api/v1/phase6/business-dev ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase6_bp.route('/phase6/business-dev', methods=['PATCH'])
@limiter.limit('120 per hour')
def upsert_business_dev():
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
    changed = merged != (record.responses or {})
    record.responses  = merged
    record.updated_at = datetime.utcnow()
    if changed:
        stale_phase6_documents(user.id, venture.id if venture else None)
    db.session.commit()
    try:
        from src.services.knowledge_graph_engine import KnowledgeGraphEngine
        KnowledgeGraphEngine().record_phase_save_watermarks(
            user.id,
            'business_development',
            venture_id=venture.id if venture else None,
        )
    except Exception:
        pass

    total_q = 21  # bd-s1-1..4, bd-s2-1..4, bd-s3-1..4, bd-s4-1..4, bd-s5-1..5
    answered = sum(1 for v in merged.values() if v is not None and str(v).strip())
    pct = int(min(answered / total_q, 1.0) * 100)

    return jsonify({
        'responses':      merged,
        'completion_pct': pct,
        'updated_at':     record.updated_at.isoformat(),
    }), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase6/readiness ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

def readiness():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    record = BusinessDevData.query.filter_by(user_id=user.id).first()
    responses = record.responses if record else {}
    result = _svc.assess_readiness(responses)
    return jsonify(result), 200


# ΓöÇΓöÇΓöÇ POST /api/v1/phase6/submit ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase6_bp.route('/phase6/submit', methods=['POST'])
@limiter.limit('20 per hour')
def submit_business_dev():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    locked = require_phase_unlocked(user.id, 'business_development')
    if locked:
        return locked

    venture = _active_venture(user.id)
    venture_id = venture.id if venture else None
    record = venture_scoped_first(BusinessDevData, user.id, venture_id)
    if not record:
        return jsonify({'error': 'No business development data found. Save responses first.'}), 404

    ok, msg = _svc.validate_for_submit(record.responses or {})
    if not ok:
        return jsonify({'error': msg}), 422

    from src.models.concept_testing import ConceptTestResult
    from src.models.ecosystem import EvidenceLedgerEntry
    from src.models.vos_records import RiskRecord

    phase4_blueprint = venture_scoped_first(
        BusinessPillarsBlueprint,
        user.id,
        venture_id,
        order_col=BusinessPillarsBlueprint.id.desc(),
    )
    phase5_row = venture_scoped_first(
        ConceptTestResult,
        user.id,
        venture_id,
        order_col=ConceptTestResult.generated_at.desc(),
    )
    blueprint_data = phase4_blueprint.blueprint_data if phase4_blueprint else None
    phase5_payload = phase5_row.to_dict() if phase5_row else None

    env_dict = _svc.generate_environment(
        venture,
        record.responses,
        phase4_blueprint=blueprint_data,
        phase5_result=phase5_payload,
    )

    env_row = VentureEnvironment(
        user_id=user.id,
        venture_id=venture_id,
        environment_data=env_dict,
        readiness_score=env_dict['readiness_score'],
        operational_ready=env_dict['operational_ready'],
        decision=env_dict['decision'],
    )
    db.session.add(env_row)
    db.session.flush()

    source_records = [
        {'type': 'BusinessDevData', 'id': record.id},
        {'type': 'VentureEnvironment', 'id': env_row.id},
    ]
    if phase4_blueprint:
        source_records.append({'type': 'BusinessPillarsBlueprint', 'id': phase4_blueprint.id})
    if phase5_row:
        source_records.append({'type': 'ConceptTestResult', 'id': phase5_row.id})

    ev_query = EvidenceLedgerEntry.query.filter_by(user_id=user.id)
    if venture_id is not None:
        ev_rows = ev_query.filter(
            (EvidenceLedgerEntry.venture_id == venture_id) | (EvidenceLedgerEntry.venture_id.is_(None))
        ).all()
    else:
        ev_rows = ev_query.all()
    fresh_evidence_ids = [ev.id for ev in ev_rows if not ev.is_stale]
    doc_source_ids = [f"{sr['type']}:{sr['id']}" for sr in source_records if sr.get('id') is not None]

    source_payload = {
        'responses': record.responses or {},
        'phase4_blueprint': blueprint_data or {},
    }
    source_version = hashlib.sha256(
        json.dumps(source_payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    ).hexdigest()
    generated_documents = _svc.generate_documents(
        venture=venture,
        responses=record.responses or {},
        environment=env_dict,
        phase4_blueprint=blueprint_data,
        source_records=source_records,
    )
    stale_phase6_documents(user.id, venture_id)
    document_records = []
    for document_type, generated in generated_documents.items():
        document = DocumentRecord(
            user_id=user.id,
            venture_id=venture_id,
            phase=6,
            document_type=document_type,
            title=generated['title'],
            status='GENERATED',
            source_ids=doc_source_ids,
            evidence_ids=fresh_evidence_ids,
            source_version=source_version,
            document_content=generated['document_content'],
        )
        db.session.add(document)
        document_records.append(document)

    # Sync Phase 6 founder-entered top risks & mitigations into VOS RiskRecord
    top_risks_text = str((record.responses or {}).get('bd-s5-1') or '').strip()[:1000]
    mitigation_text = str((record.responses or {}).get('bd-s5-2') or '').strip()[:1000] or None
    if top_risks_text:
        existing_risk = RiskRecord.query.filter_by(
            user_id=user.id,
            venture_id=venture_id,
            phase=6,
            risk_type='PHASE6_DEV',
        ).first()
        if existing_risk:
            existing_risk.risk_text = top_risks_text
            existing_risk.mitigation = mitigation_text
        else:
            db.session.add(RiskRecord(
                user_id=user.id,
                venture_id=venture_id,
                phase=6,
                risk_text=top_risks_text,
                risk_type='PHASE6_DEV',
                severity=3,
                status='OPEN',
                mitigation=mitigation_text,
                source_version='phase6_risk_register_v1',
            ))

    record.completed  = True
    record.updated_at = datetime.utcnow()
    db.session.commit()

    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    # --- Action Loop: auto-create follow-on action for Phase 6 ---
    try:
        from src.utils.action_loop import create_phase_action
        is_blocked = not env_dict.get('operational_ready', False)
        create_phase_action(
            user_id=user.id, phase_num=6,
            extra_data={'venture_id': venture.id} if venture else {},
            is_blocked=is_blocked,
            score=env_dict.get('readiness_score'),
            db=db,
        )
    except Exception as exc:
        logger.warning(
            "Phase 6 action loop failed user_id=%s error_type=%s \u2014 skipping",
            user.id,
            type(exc).__name__,
        )

    payload = env_row.to_dict()
    payload['environment'] = env_row.environment_data or {}
    payload['documents'] = [document.to_dict() for document in document_records]
    return jsonify(payload), 201


def stale_phase6_documents(user_id: int, venture_id: int | None):
    """Mark generated Phase 6 projections stale when a source is edited."""
    _svc.mark_generated_documents_stale(user_id, venture_id)


@phase6_bp.route('/phase6/documents', methods=['GET'])
@limiter.limit('60 per hour')
def get_phase6_documents():
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    venture_id = venture.id if venture else None
    documents = []
    for document_type in ('PITCH_DECK', 'FINANCIAL_MODEL', 'SOP'):
        document = None
        if venture_id is not None:
            document = (
                DocumentRecord.query
                .filter_by(
                    user_id=user.id,
                    venture_id=venture_id,
                    phase=6,
                    document_type=document_type,
                )
                .order_by(DocumentRecord.id.desc())
                .first()
            )
        if document is None:
            document = (
                DocumentRecord.query
                .filter_by(
                    user_id=user.id,
                    venture_id=None,
                    phase=6,
                    document_type=document_type,
                )
                .order_by(DocumentRecord.id.desc())
                .first()
            )
        if document:
            documents.append(document.to_detail_dict())
    return jsonify({'documents': documents}), 200


# ΓöÇΓöÇΓöÇ GET /api/v1/phase6/environment ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

@phase6_bp.route('/phase6/environment', methods=['GET'])
@limiter.limit('60 per hour')
def get_environment():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = _active_venture(user.id)
    venture_id = venture.id if venture else None

    # 1. Return existing environment
    row = venture_scoped_first(
        VentureEnvironment,
        user.id,
        venture_id,
        order_col=VentureEnvironment.generated_at.desc(),
    )
    if row:
        payload = row.to_dict()
        payload['environment'] = row.environment_data or {}
        return jsonify(payload), 200

    # 2. Auto-generate from saved BusinessDevData responses
    data_record = venture_scoped_first(BusinessDevData, user.id, venture_id)
    responses = {}

    if data_record and data_record.responses:
        responses = data_record.responses
    else:
        # Fallback: build from AssessmentResponse table
        from src.models.assessment import Assessment, AssessmentResponse
        assessment = (
            Assessment.query
            .filter_by(user_id=user.id, phase_id='business_development', is_completed=True)
            .order_by(Assessment.started_at.desc())
            .first()
        )
        if assessment:
            resp_rows = AssessmentResponse.query.filter_by(assessment_id=assessment.id).all()
            responses = {r.question_id: r.get_response_value() for r in resp_rows if r.get_response_value()}

    if not responses:
        return jsonify({'environment': None}), 200

    try:
        env_dict = _svc.generate_environment(venture, responses)
        env_row = VentureEnvironment(
            user_id=user.id,
            venture_id=venture.id if venture else None,
            environment_data=env_dict,
            readiness_score=env_dict['readiness_score'],
            operational_ready=env_dict['operational_ready'],
            decision=env_dict['decision'],
        )
        db.session.add(env_row)
        if data_record:
            data_record.completed = True
        db.session.commit()
        payload = env_row.to_dict()
        payload['environment'] = env_row.environment_data or {}
        return jsonify(payload), 200
    except Exception as exc:
        logger.warning(
            "Phase 6 environment auto-gen failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({'environment': None}), 200


# ── TASK-10: Version History ──────────────────────────────────────────────────
@phase6_bp.route('/phase6/history', methods=['GET'])
@limiter.limit('60 per hour')
def get_phase6_history():
    """Return bounded environment history for the authenticated user's active venture."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    venture = _active_venture(user.id)
    query = VentureEnvironment.query.filter(False)
    if venture:
        query = VentureEnvironment.query.filter_by(
            user_id=user.id,
            venture_id=venture.id,
        )
    rows, pagination = _paginate_history(
        query,
        VentureEnvironment.generated_at.desc(),
        VentureEnvironment.id.desc(),
    )
    first_offset = (pagination['page'] - 1) * pagination['per_page']
    return jsonify({
        'phase': 6,
        'phase_label': 'Business Development',
        'deliverable': 'Venture Environment',
        'versions': [
            {
                'version':           first_offset + i + 1,
                'is_latest':         first_offset + i == 0,
                'decision':          r.decision,
                'readiness_score':   r.readiness_score,
                'operational_ready': r.operational_ready,
                'created_at':        r.generated_at.isoformat() if r.generated_at else None,
            }
            for i, r in enumerate(rows)
        ],
        **pagination,
    }), 200


# ── S2-2: GET /api/v1/venture-environment/workspace ──────────────────────────
@phase6_bp.route('/venture-environment/workspace', methods=['GET'])
@limiter.limit('60 per hour')
def get_venture_workspace():
    """
    S2-2: Venture Environment working workspace.
    Returns 12 component modules aggregated from VOS records, deliverables,
    phase data, and post-journey roadmap.

    Each module:
      {
        id, title, description, status, exists,
        missing_because, action, source_records, preview
      }
    Status: COMPLETE | PARTIAL | DRAFT | MISSING | BLOCKED
    """
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    uid = user.id
    venture = _active_venture(uid)
    vid = venture.id if venture else None

    # ── Collect data from various sources ────────────────────────────────────
    from src.models.vos_records import (
        DocumentRecord, TaskRecord, MetricRecord, RiskRecord, DecisionRecord,
    )
    from src.models.venture_record import VentureRecord
    from src.models.ecosystem import EvidenceLedgerEntry

    def _count(model, **filters):
        try:
            return model.query.filter_by(user_id=uid, **filters).count()
        except Exception:
            return 0

    def _first(model, **filters):
        try:
            return model.query.filter_by(user_id=uid, **filters).order_by(model.id.desc()).first()
        except Exception:
            return None

    # VOS record counts
    doc_count        = _count(DocumentRecord)
    doc_approved     = _count(DocumentRecord, status='APPROVED')
    task_count       = _count(TaskRecord)
    task_active      = _count(TaskRecord, status='APPROVED')
    task_done        = _count(TaskRecord, status='COMPLETED')
    metric_count     = _count(MetricRecord)
    risk_count       = _count(RiskRecord)
    decision_count   = _count(DecisionRecord)
    evidence_count   = _count(EvidenceLedgerEntry)

    # Phase 6 environment
    ve = (
        VentureEnvironment.query.filter_by(user_id=uid)
        .order_by(VentureEnvironment.generated_at.desc()).first()
    )
    env_data = ve.environment_data or {} if ve else {}
    env_score = ve.readiness_score if ve else None

    # VentureRecord
    vr = venture

    # Post-journey roadmap preview (non-blocking)
    roadmap_preview = None
    try:
        from src.services.post_journey_decision_service import PostJourneyDecisionService
        from src.services.venture_state_service import VentureStateService
        _state = VentureStateService().get_or_compute(uid)
        # Reuse the canonical decision's mode-specific roadmap. In-progress
        # journeys intentionally have none; never invent an operations plan.
        decision = PostJourneyDecisionService().compute(uid, state=_state)
        roadmap_preview = decision.get('next_30_60_90')
    except Exception:
        pass

    # Deliverables (non-blocking)
    deliverables_status = {}
    try:
        from src.services.venture_state_service import VentureStateService
        _state = VentureStateService().get_or_compute(uid)
        _dlvs = _state.get('deliverables', {})
        deliverables_status = {k: v.get('status') for k, v in _dlvs.items()}
    except Exception:
        pass

    # ── Build component modules ───────────────────────────────────────────────
    def _module(id_, title, description, exists, source_records=None, preview=None,
                status_override=None, missing_because=None, action=None,
                action_disabled=False):
        if status_override:
            status = status_override
        elif not exists:
            status = 'MISSING'
        else:
            status = 'COMPLETE'
        return {
            'id': id_,
            'title': title,
            'description': description,
            'status': status,
            'exists': exists,
            'missing_because': missing_because,
            'action': None if action_disabled else (action or (
                {'type': 'VIEW', 'url': '/deliverables', 'label': 'View'}
                if exists else
                {'type': 'COMPLETE_PHASE', 'url': '/assessment', 'label': 'Complete phase to generate'}
            )),
            'source_records': source_records or [],
            'preview': preview,
        }

    phase_6_done = ve is not None
    phase_7_done = deliverables_status.get('phase_7') in ('APPROVED', 'DRAFT', 'CURRENT')

    # 1. Venture Summary
    venture_name = (vr.idea_raw or vr.idea_clarified or '') if vr else ''
    mod_venture_summary = _module(
        'venture_summary', 'Approved Venture Summary',
        'Core venture statement, validated assumptions, and evidence basis.',
        exists=bool(vr and venture_name),
        preview={'name': venture_name[:120]} if venture_name else None,
        action={'type': 'VIEW', 'url': '/venture-profile', 'label': 'View venture profile'},
        missing_because=None if vr else 'Complete Phase 2 to create your venture record',
    )

    # 2. Business Plan
    bp_status = deliverables_status.get('phase_4')
    mod_business_plan = _module(
        'business_plan', 'Business / Venture Plan',
        '10-pillar business plan with revenue model, cost structure, and operating strategy.',
        exists=bool(bp_status),
        status_override='APPROVED' if bp_status == 'APPROVED' else ('DRAFT' if bp_status else None),
        preview={'phase': 4, 'status': bp_status} if bp_status else None,
        action={'type': 'EXPORT', 'url': '/export/phase_4', 'label': 'Export plan'} if bp_status else
               {'type': 'COMPLETE_PHASE', 'url': '/assessment', 'label': 'Complete Phase 4'},
        missing_because=None if bp_status else 'Complete Phase 4 (Business Pillars) to generate your plan',
    )

    # 3. Pitch Materials
    def _phase6_document(document_type):
        if vid is not None:
            scoped = (
                DocumentRecord.query.filter_by(
                    user_id=uid,
                    venture_id=vid,
                    phase=6,
                    document_type=document_type,
                )
                .order_by(DocumentRecord.id.desc())
                .first()
            )
            if scoped is not None:
                return scoped
        return (
            DocumentRecord.query.filter_by(
                user_id=uid,
                venture_id=None,
                phase=6,
                document_type=document_type,
            )
            .order_by(DocumentRecord.id.desc())
            .first()
        )

    def _document_module(module_id, title, description, document_type):
        document = _phase6_document(document_type)
        status = 'MISSING' if not document else (
            'STALE' if document.status == 'STALE' else 'DRAFT'
        )
        return _module(
            module_id,
            title,
            description,
            exists=bool(document),
            status_override=status,
            preview={'status': document.status, 'source_version': document.source_version}
                if document else None,
            action={'type': 'VIEW', 'url': '/venture-environment?tab=documents',
                    'label': 'Review generated draft'} if document else
                   {'type': 'COMPLETE_PHASE', 'url': '/assessment',
                    'label': 'Complete Phase 6 to generate'},
            missing_because='Submit Phase 6 to generate this founder-review draft.'
                if not document else None,
        )

    mod_pitch = _document_module(
        'pitch_materials', 'Pitch Materials',
        'A founder-review outline built from your saved venture inputs.', 'PITCH_DECK',
    )

    # 4. Financial Model
    mod_finance = _document_module(
        'financial_model', 'Financial Model',
        'A source-linked financial overview; numeric projections appear only when supported by Phase 4 data.',
        'FINANCIAL_MODEL',
    )

    # 5. Task Board
    mod_tasks = _module(
        'task_board', 'Task Board',
        f'Active tasks from approved actions. {task_active} active, {task_done} completed.',
        exists=bool(task_count > 0),
        source_records=[{'type': 'TaskRecord', 'count': task_count, 'active': task_active}],
        preview={'active': task_active, 'done': task_done, 'total': task_count},
        action={'type': 'VIEW', 'url': '/action-center', 'label': 'View tasks'},
        status_override='PARTIAL' if task_count > 0 and task_done < task_count else
                        ('COMPLETE' if task_done >= task_count > 0 else 'MISSING'),
        missing_because='Approve actions to create tasks in your task board' if task_count == 0 else None,
    )

    # 6. SOPs / Workflows
    mod_sops = _document_module(
        'sops_workflows', 'Operating Procedures',
        'A practical operating outline assembled from your processes, tools, support, and roadmap.',
        'SOP',
    )

    # 7. Outreach Templates
    from src.models.user_action import UserAction
    outreach_count = 0
    try:
        outreach_count = UserAction.query.filter(
            UserAction.user_id == uid,
            UserAction.action_type.in_(['DRAFT_OUTREACH', 'DRAFT_FOLLOWUP', 'SEND_OUTREACH']),
            UserAction.approval_status.in_(['APPROVED', 'EXECUTED', 'OUTCOME_RECORDED']),
        ).count()
    except Exception:
        pass
    mod_outreach = _module(
        'outreach_templates', 'Outreach Templates',
        f'Customer, investor, mentor, and partner outreach templates. {outreach_count} created.',
        exists=bool(outreach_count > 0),
        preview={'count': outreach_count},
        action={'type': 'VIEW', 'url': '/action-center', 'label': 'View outreach actions'},
        missing_because='Approve outreach actions in Action Center to build your template library' if outreach_count == 0 else None,
    )

    # 8. Risk Register
    mod_risks = _module(
        'risk_register', 'Risk Register',
        f'Strategic and operational risks. {risk_count} recorded.',
        exists=bool(risk_count > 0),
        source_records=[{'type': 'RiskRecord', 'count': risk_count}],
        preview={'count': risk_count},
        action={'type': 'VIEW', 'url': '/venture-profile', 'label': 'View risk register'},
        status_override='PARTIAL' if risk_count > 0 else None,
        missing_because='Complete Phase 4 and record strategic risks' if risk_count == 0 else None,
    )

    # 9. Dashboard Metrics
    mod_metrics = _module(
        'dashboard_metrics', 'Dashboard Metrics',
        f'Venture metrics and benchmarks. {metric_count} recorded.',
        exists=bool(metric_count > 0),
        source_records=[{'type': 'MetricRecord', 'count': metric_count}],
        preview={'count': metric_count},
        action={'type': 'VIEW', 'url': '/value-zone', 'label': 'View metrics'},
        status_override='PARTIAL' if metric_count > 0 else None,
        missing_because='Record outcomes and execute actions to build your metrics dashboard' if metric_count == 0 else None,
    )

    # 10. Tool Recommendations
    tools = (env_data.get('tool_recommendations') or env_data.get('recommended_tools') or [])
    mod_tools = _module(
        'tool_recommendations', 'Tool & Integration Recommendations',
        'Recommended tools for operations, sales, finance, and communication.',
        exists=bool(tools or phase_6_done),
        preview={'tools': tools[:5] if tools else [], 'phase_6_complete': phase_6_done},
        action={'type': 'VIEW', 'url': '/venture-environment', 'label': 'Review tools'},
        missing_because='Complete Phase 6 to generate tool recommendations' if not phase_6_done else None,
    )

    # 11. Evidence & Decision Log
    mod_decisions = _module(
        'evidence_decisions', 'Evidence & Decision Log',
        f'{evidence_count} evidence entries, {decision_count} decisions recorded.',
        exists=bool(evidence_count > 0 or decision_count > 0),
        source_records=[
            {'type': 'EvidenceLedgerEntry', 'count': evidence_count},
            {'type': 'DecisionRecord', 'count': decision_count},
        ],
        preview={'evidence_count': evidence_count, 'decision_count': decision_count},
        action={'type': 'VIEW', 'url': '/evidence', 'label': 'View evidence ledger'},
        status_override='PARTIAL' if (evidence_count > 0 or decision_count > 0) else None,
        missing_because='Record action outcomes to build your evidence and decision log' if evidence_count == 0 else None,
    )

    # 12. 30/60/90 Roadmap Preview
    roadmap_items_count = 0
    roadmap_workstreams = []
    if roadmap_preview and isinstance(roadmap_preview, dict):
        for period in ('days_0_30', 'days_31_60', 'days_61_90'):
            roadmap_items_count += len(roadmap_preview.get(period) or [])
        roadmap_workstreams = roadmap_preview.get('workstreams', [])

    mod_roadmap = _module(
        'roadmap_preview', '30/60/90-Day Roadmap Preview',
        f'Post-journey operating roadmap. {roadmap_items_count} items across {len(roadmap_workstreams)} workstreams.',
        exists=bool(roadmap_items_count > 0),
        preview={
            'items': roadmap_items_count,
            'workstreams': roadmap_workstreams[:4],
        } if roadmap_items_count else None,
        action={'type': 'VIEW', 'url': '/post-journey', 'label': 'View full roadmap'},
        missing_because='Complete Phase 7 to unlock your 30/60/90-day roadmap' if not phase_7_done else None,
    )

    components = [
        mod_venture_summary, mod_business_plan, mod_pitch, mod_finance,
        mod_tasks, mod_sops, mod_outreach, mod_risks,
        mod_metrics, mod_tools, mod_decisions, mod_roadmap,
    ]

    complete_count = sum(1 for c in components if c['status'] == 'COMPLETE')
    partial_count  = sum(1 for c in components if c['status'] == 'PARTIAL')
    exists_count   = sum(1 for c in components if c['exists'])
    planned_count  = sum(1 for c in components if c['status'] == 'PLANNED')
    actionable_total = len(components) - planned_count

    return jsonify({
        'components': components,
        'total': len(components),
        'planned_count': planned_count,
        'actionable_total': actionable_total,
        'complete_count': complete_count,
        'partial_count': partial_count,
        'exists_count': exists_count,
        'readiness_score': env_score,
        'phase_6_complete': phase_6_done,
        'source_version': 'venture_workspace_v1',
    }), 200
