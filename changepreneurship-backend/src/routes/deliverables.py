"""
Deliverables API — Sprint P2
=============================
Endpoints:
  POST /api/v1/deliverables/<phase_key>/approve    — mark deliverable APPROVED
  POST /api/v1/deliverables/<phase_key>/regenerate — mark as DRAFT (re-gen on next submit)
  GET  /api/v1/export/<phase_key>                  — export deliverable as PDF or print-ready HTML
"""
import logging
from datetime import datetime, timezone
from html import escape as escape_html

from flask import Blueprint, jsonify, make_response, request

from src.models.assessment import db
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.routes.venture_state import trigger_state_refresh

logger = logging.getLogger(__name__)

deliverables_bp = Blueprint('deliverables', __name__)

# ---------------------------------------------------------------------------
# Phase key → (model_import_path, model_class_name, human_label)
# Lazy imports to avoid circular dependencies
# ---------------------------------------------------------------------------
_PHASE_MAP = {
    'phase_1': ('src.models.founder_profile',  'FounderReadinessProfile', 'Founder Readiness Profile'),
    'phase_2': ('src.models.venture_record',   'VentureRecord',           'Venture Record'),
    'phase_3': ('src.models.market_research',  'MarketValidityReport',    'Market Validity Report'),
    'phase_4': ('src.models.business_pillars', 'BusinessPillarsBlueprint','Business Pillars Blueprint'),
    'phase_5': ('src.models.concept_testing',  'ConceptTestResult',       'Concept Test Result'),
    'phase_6': ('src.models.business_development', 'VentureEnvironment',  'Venture Environment'),
    'phase_7': ('src.models.prototype_testing','PrototypeTestResult',     'Prototype Test Report'),
}


def _load_model(phase_key: str):
    """Return (ModelClass, human_label) or raise ValueError."""
    entry = _PHASE_MAP.get(phase_key)
    if not entry:
        raise ValueError(f'Unknown phase key: {phase_key}')
    module_path, class_name, label = entry
    import importlib
    module = importlib.import_module(module_path)
    return getattr(module, class_name), label


def _find_deliverable(model_class, user_id: int):
    """
    Resolve the current owner-bound artifact, never a newer archived venture.

    Match VentureState's latest profile, active venture and generated-report
    ordering. An active venture without a report must not inherit one from an
    archived venture. Legacy owner-only reports remain readable only while no
    active venture exists and their venture_id is null.
    """
    from src.models.venture_record import VentureRecord
    venture = VentureRecord.query.filter_by(user_id=user_id, is_active=True).order_by(
        VentureRecord.version.desc(), VentureRecord.id.desc()
    ).first()
    if model_class is VentureRecord:
        return venture, venture
    query = model_class.query.filter_by(user_id=user_id)
    if hasattr(model_class, 'is_latest'):
        query = query.filter_by(is_latest=True)
    if hasattr(model_class, 'venture_id'):
        query = query.filter_by(venture_id=venture.id if venture else None)
    if hasattr(model_class, 'generated_at'):
        query = query.order_by(model_class.generated_at.desc(), model_class.id.desc())
    elif hasattr(model_class, 'version'):
        query = query.order_by(model_class.version.desc(), model_class.id.desc())
    else:
        query = query.order_by(model_class.id.desc())
    return query.first(), venture


# ---------------------------------------------------------------------------
# GET /api/v1/deliverables  — S6-1: Unified deliverable registry
# ---------------------------------------------------------------------------

def _get_vos_links(user_id: int, phase_id: int, record=None, venture=None):
    """
    Fetch only records explicitly linked to this current deliverable identity.

    Phase-only legacy records cannot prove approval of a replacement draft.
    They remain preserved in the operating-record history, not attached here.
    """
    from src.models.vos_records import DocumentRecord, ApprovalRecord, VersionRecord
    if record is None:
        model_class, _label = _load_model(f'phase_{phase_id}')
        record, venture = _find_deliverable(model_class, user_id)
    if record is None:
        return None, None, None
    venture_id = venture.id if venture else None
    documents = DocumentRecord.query.filter_by(
        user_id=user_id, venture_id=venture_id, phase=phase_id, document_type='DELIVERABLE',
    ).filter(DocumentRecord.source_ids[0].as_integer() == record.id)
    is_approved = getattr(record, 'deliverable_status', None) == 'APPROVED'
    if not is_approved:
        documents = documents.filter(DocumentRecord.status != 'APPROVED')
    doc = documents.order_by(DocumentRecord.id.desc()).first()
    approval_query = (
        ApprovalRecord.query
        .filter_by(
            user_id=user_id, venture_id=venture_id, phase=phase_id, approval_type='DELIVERABLE',
            target_type='deliverable', target_id=record.id,
        )
    )
    approval = approval_query.order_by(ApprovalRecord.id.desc()).first() if is_approved else None
    if approval is not None and (approval.status != 'APPROVED' or approval.revoked_at is not None):
        # A later rejection/revocation must not reveal an older approval as the
        # current authorization, even while legacy source status is unchanged.
        approval = None
    version = (
        VersionRecord.query
        .filter_by(
            user_id=user_id, venture_id=venture_id, phase=phase_id,
            target_type='deliverable', target_id=record.id,
        )
        .order_by(VersionRecord.id.desc())
        .first()
    )
    return (
        doc.id if doc else None,
        approval.id if approval else None,
        version.id if version else None,
    )


@deliverables_bp.route('/deliverables', methods=['GET'])
@limiter.limit('120 per hour')
def list_deliverables():
    """
    S6-1: Unified deliverable registry.
    Returns canonical deliverable records for all 7 phases.

    Each entry includes:
      id, phase_key, phase_id, type, title, status, effective_status,
      external_ready, approved_at, stale_reason, source_ids, evidence_ids,
      source_version, created_at, updated_at.
      P4-1: document_id, approval_id, version_id linked from VOS records.

    Statuses: SPECULATIVE | DRAFT | CURRENT | NEEDS_REVIEW | OUTDATED |
    APPROVED | EXTERNAL_READY | BLOCKED | SUPERSEDED | ARCHIVED

    Rules:
      - DRAFT_COMPLETE phase output cannot be EXTERNAL_READY.
      - AI-generated output starts as DRAFT.
      - Only APPROVED deliverables are candidates for EXTERNAL_READY.
      - Staleness is derived from VentureState.deliverables.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.services.venture_state_service import VentureStateService

    state_service = VentureStateService()
    state = state_service.get_or_compute(user.id)
    phase_gates = state.get('phase_gates', {})

    # Do not show a regulated venture as externally ready. If this safety
    # lookup is unavailable, allow internal status visibility but fail closed
    # for every external-ready claim.
    try:
        from src.services.professional_review_service import ProfessionalReviewService

        professional_review = ProfessionalReviewService().detect_for_user(user.id)
        professional_review_check_available = True
    except Exception as exc:
        logger.error(
            '[Deliverables] professional-review status check failed user_id=%s error_type=%s',
            user.id,
            type(exc).__name__,
        )
        professional_review = {
            'is_regulated': False,
            'domain': None,
            'block_reason': 'Professional review requirements could not be verified.',
            'review_pack': [],
        }
        professional_review_check_available = False

    review_blocked = bool(professional_review.get('is_regulated'))
    review_unavailable = not professional_review_check_available
    reality_checks = state.get('reality_checks') or {}
    reality_blocked = bool(
        isinstance(reality_checks, dict)
        and (
            reality_checks.get('launch_ready_blocked')
            or int(reality_checks.get('blocking_count') or 0) > 0
        )
    )

    # S2-1: Deliverable enrichment service
    from src.services.deliverable_enrichment_service import (
        DeliverableEnrichmentService,
        normalize_deliverable_status,
    )
    _enricher = DeliverableEnrichmentService()

    # S2-1: Fetch recent evidence ledger entries for basis computation (non-blocking)
    recent_evidence = []
    try:
        from src.models.ecosystem import EvidenceLedgerEntry
        recent_evidence = [
            e.to_dict() for e in
            EvidenceLedgerEntry.query.filter_by(user_id=user.id)
            .order_by(EvidenceLedgerEntry.id.desc())
            .limit(20).all()
        ]
    except Exception:
        pass

    # Resolve the actual owner-scoped rows before enriching them. A cached
    # VentureState entry has no record ID, so copying its approval onto a newly
    # generated draft would be unsafe. Reuse the canonical status implementation
    # with these exact rows and the canonical gates instead of maintaining a
    # second phase-key map/readiness formula here.
    records = {}
    for phase_key, (module_path, class_name, _label) in _PHASE_MAP.items():
        try:
            import importlib
            module = importlib.import_module(module_path)
            model_class = getattr(module, class_name)
            records[phase_key] = _find_deliverable(model_class, user.id)
        except Exception:
            records[phase_key] = (None, None)

    state_deliverables = state_service._enrich_deliverables(
        {
            phase_key: state_service._deliverable_dict(records[phase_key][0], class_name)
            for phase_key, (_module_path, class_name, _label) in _PHASE_MAP.items()
        },
        phase_gates,
        state.get('evidence_summary', {}),
        state.get('source_version', {}),
        user.id,
        reality_checks=reality_checks,
    )

    registry = []

    for phase_key, (_module_path, class_name, label) in _PHASE_MAP.items():
        phase_id = int(phase_key.split('_')[1])
        rec, venture = records[phase_key]

        # P4-1: Look up VOS record links (non-blocking)
        document_id, approval_id, version_id = None, None, None
        try:
            document_id, approval_id, version_id = _get_vos_links(user.id, phase_id, rec, venture)
        except Exception:
            pass

        # S2-1: CEO Section 5 enrichment (non-blocking)
        enrichment = {}
        try:
            enrichment = _enricher.enrich(
                phase_key=phase_key,
                rec=rec,
                state=state,
                phase_gates=phase_gates,
                evidence_items=recent_evidence,
            )
        except Exception:
            logger.warning('[Deliverables] enrichment failed for %s', phase_key)

        if rec is None:
            registry.append({
                'phase_key': phase_key,
                'phase_id': phase_id,
                'type': class_name,
                'title': label,
                'status': 'SPECULATIVE',
                'effective_status': 'SPECULATIVE',
                'external_ready': False,
                'exists': False,
                'approved_at': None,
                'stale_reason': None,
                'stale_reasons': [],
                'source_ids': [],
                'evidence_ids': [],
                'source_version': None,
                'created_at': None,
                'updated_at': None,
                # P4-1: VOS links
                'document_id': document_id,
                'approval_id': approval_id,
                'version_id': version_id,
                # S2-1: CEO Section 5 contract fields
                **enrichment,
            })
            continue

        raw_status = getattr(rec, 'deliverable_status', 'DRAFT') or 'DRAFT'

        # Pull stale_reason from VentureState if available
        state_dlv = state_deliverables.get(phase_key, {})
        stale_reasons = state_dlv.get('stale_reasons', [])
        effective_status = normalize_deliverable_status(state_dlv.get('effective_status'))
        external_candidate = (
            raw_status == 'APPROVED'
            and state_dlv.get('external_ready') is True
            and effective_status == 'EXTERNAL_READY'
        )
        external_ready = (
            external_candidate
            and not review_blocked
            and not review_unavailable
            and not reality_blocked
        )
        if external_candidate and (review_blocked or reality_blocked):
            effective_status = 'BLOCKED'
        elif external_candidate and review_unavailable:
            effective_status = 'NEEDS_REVIEW'

        created_at = getattr(rec, 'created_at', None)
        updated_at = getattr(rec, 'updated_at', None) or created_at

        registry.append({
            'phase_key': phase_key,
            'phase_id': phase_id,
            'type': class_name,
            'title': label,
            'status': raw_status,
            'effective_status': effective_status,
            'external_ready': external_ready,
            'professional_review_blocked': (
                bool(state_dlv.get('professional_review_blocked'))
                or review_blocked or review_unavailable
            ),
            'reality_check_blocked': reality_blocked,
            'exists': True,
            'approved_at': None,  # no approved_at column yet — derived from status
            'stale_reason': stale_reasons[0] if stale_reasons else None,
            'stale_reasons': stale_reasons,
            'source_ids': [rec.id],
            'evidence_ids': [],
            'evidence_count_at_generation': getattr(rec, 'evidence_count_at_generation', None),
            'confidence_score': getattr(rec, 'confidence_score', None),
            'source_version': state.get('source_version', {}).get('inputs_hash'),
            'created_at': created_at.isoformat() if created_at else None,
            'updated_at': updated_at.isoformat() if updated_at else None,
            # P4-1: VOS links
            'document_id': document_id,
            'approval_id': approval_id,
            'version_id': version_id,
            # S2-1: CEO Section 5 contract fields
            **enrichment,
        })

    return jsonify({
        'deliverables': registry,
        'count': len(registry),
        'exists_count': sum(1 for d in registry if d.get('exists')),
        'approved_count': sum(1 for d in registry if d.get('status') == 'APPROVED'),
        'external_ready_count': sum(1 for d in registry if d.get('external_ready')),
        'source_version': state.get('source_version', {}).get('inputs_hash'),
        'professional_review': {
            'check_available': professional_review_check_available,
            'is_regulated': bool(professional_review.get('is_regulated')),
            'domain': professional_review.get('domain'),
            'block_reason': professional_review.get('block_reason') if review_blocked else (
                'Professional review requirements could not be verified.' if review_unavailable else None
            ),
            'review_pack': professional_review.get('review_pack') or [],
        },
        'reality_checks': {
            'status': reality_checks.get('status', 'insufficient_inputs') if isinstance(reality_checks, dict) else 'insufficient_inputs',
            'blocking_count': int(reality_checks.get('blocking_count') or 0) if isinstance(reality_checks, dict) else 0,
            'warning_count': int(reality_checks.get('warning_count') or 0) if isinstance(reality_checks, dict) else 0,
            'launch_ready_blocked': reality_blocked,
        },
    }), 200


# ---------------------------------------------------------------------------
# POST /api/v1/deliverables/<phase_key>/approve
# ---------------------------------------------------------------------------
@deliverables_bp.route('/deliverables/<phase_key>/approve', methods=['POST'])
@limiter.limit('60 per hour')
def approve_deliverable(phase_key: str):
    """
    P1-5: Mark a deliverable as APPROVED.

    Requires explicit { "approval_confirmed": true } in the request body to prevent
    accidental approvals from UI bugs or mis-clicks.
    Stores approval audit data (who, when, evidence count) in result_data-equivalent field.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    if not data.get('approval_confirmed'):
        return jsonify({
            'error': 'approval_confirmed must be true in request body to explicitly confirm approval'
        }), 400

    try:
        model_class, label = _load_model(phase_key)
    except ValueError:
        return jsonify({
            'error': 'Unknown phase key',
            'error_code': 'UNKNOWN_DELIVERABLE_PHASE',
        }), 400
    except Exception as exc:
        logger.error(
            '[Deliverables] model lookup failed phase=%s error_type=%s',
            phase_key,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Could not load deliverable',
            'error_code': 'DELIVERABLE_LOOKUP_FAILED',
        }), 500

    rec, venture = _find_deliverable(model_class, user.id)
    if not rec:
        return jsonify({'error': f'No {label} found. Complete the phase first.'}), 404

    # Count current evidence for staleness tracking and audit
    evidence_count = 0
    try:
        from src.models.ecosystem import EvidenceLedgerEntry
        venture_id = venture.id if venture else None
        if venture_id:
            evidence_count = EvidenceLedgerEntry.query.filter_by(
                user_id=user.id, venture_id=venture_id
            ).count()
    except Exception:
        evidence_count = 0

    approved_at = datetime.now(timezone.utc)

    # Update status
    rec.deliverable_status = 'APPROVED'
    if hasattr(rec, 'evidence_count_at_generation'):
        rec.evidence_count_at_generation = evidence_count

    # P1-5: Write audit data to confidence_score column or result_data equivalent
    # Use a JSON field if available (result_data), otherwise log separately
    audit_record = {
        'approved_by': f'user:{user.id}',
        'approved_at': approved_at.isoformat(),
        'evidence_count_at_approval': evidence_count,
        'phase_key': phase_key,
        # P0-3: Accept both approval_note (new) and legacy note key
        'approval_note': data.get('approval_note') or data.get('note') or '',
    }
    if hasattr(rec, 'result_data'):
        existing_result = rec.result_data or {}
        existing_result['approval_audit'] = audit_record
        rec.result_data = existing_result
    logger.info('[P2] Deliverable approved user=%d phase=%s evidence=%d', user.id, phase_key, evidence_count)

    db.session.commit()
    trigger_state_refresh(user.id)

    # P1-2: Record ApprovalRecord for the deliverable (non-blocking)
    try:
        from src.services.vos_record_service import VentureOperatingRecordService
        _vos = VentureOperatingRecordService()
        _phase_id = int(phase_key.split('_')[1])
        _vos.record_deliverable_approved(
            user.id,
            venture.id if venture else None,
            phase_key,
            getattr(rec, 'id', None),
            approval_note=data.get('approval_note') or data.get('note') or '',
            evidence_count=evidence_count,
            phase=_phase_id,  # P4-1: pass phase so DocumentRecord can be found/created by phase
        )
    except Exception:
        logger.warning('[Deliverables] VOS approve wiring failed user_id=%d', user.id)

    # P1-3: Record VersionRecord for this approval (non-blocking)
    try:
        from src.services.vos_record_service import VentureOperatingRecordService
        _vos2 = VentureOperatingRecordService()
        _phase_int2 = int(phase_key.split('_')[1]) if '_' in phase_key else None
        _vos2.record_version_created(
            user.id,
            venture.id if venture else None,
            target_type='deliverable',
            target_id=getattr(rec, 'id', None),
            source_version=f'{phase_key}_approved_{approved_at.strftime("%Y%m%dT%H%M%S")}',
            previous_source_version=None,
            change_reason='APPROVED',
            phase=_phase_int2,
        )
    except Exception:
        logger.warning('[Deliverables] VOS version record wiring failed user_id=%d', user.id)

    return jsonify({
        'phase_key': phase_key,
        'label': label,
        'status': 'APPROVED',
        'evidence_count_at_generation': evidence_count,
        'approved_at': approved_at.isoformat(),
        'audit': audit_record,
    }), 200


# ---------------------------------------------------------------------------
# POST /api/v1/deliverables/<phase_key>/regenerate
# ---------------------------------------------------------------------------
@deliverables_bp.route('/deliverables/<phase_key>/regenerate', methods=['POST'])
@limiter.limit('20 per hour')
def regenerate_deliverable(phase_key: str):
    """Mark deliverable as DRAFT so the user can re-submit the phase to regenerate."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        model_class, label = _load_model(phase_key)
    except ValueError:
        return jsonify({
            'error': 'Unknown phase key',
            'error_code': 'UNKNOWN_DELIVERABLE_PHASE',
        }), 400
    except Exception as exc:
        logger.error(
            '[Deliverables] model lookup failed phase=%s error_type=%s',
            phase_key,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Could not load deliverable',
            'error_code': 'DELIVERABLE_LOOKUP_FAILED',
        }), 500

    rec, _ = _find_deliverable(model_class, user.id)
    if not rec:
        return jsonify({'error': f'No {label} found.'}), 404

    rec.deliverable_status = 'DRAFT'
    if hasattr(rec, 'invalidated_reason'):
        rec.invalidated_reason = 'User requested regeneration'
    if hasattr(rec, 'invalidated_at'):
        rec.invalidated_at = datetime.now(timezone.utc)
    db.session.commit()
    trigger_state_refresh(user.id)

    # Map phase_key to assessment URL
    phase_urls = {
        'phase_1': '/assessment/self-discovery-assessment',
        'phase_2': '/assessment/idea-discovery',
        'phase_3': '/assessment/market-research',
        'phase_4': '/assessment/business-pillars-planning',
        'phase_5': '/assessment/product-concept-testing',
        'phase_6': '/assessment/business-development',
        'phase_7': '/assessment/business-prototype-testing',
    }
    return jsonify({
        'phase_key': phase_key,
        'label': label,
        'status': 'DRAFT',
        'message': f'{label} reset to DRAFT. Re-submit the phase to regenerate.',
        'resubmit_url': phase_urls.get(phase_key, '/assessment'),
    }), 200


# ---------------------------------------------------------------------------
# S7-04: Audience-specific document generation + branding modes
# GET /api/v1/export/audience/<target>
# GET /api/v1/export/audience
# POST /api/v1/deliverables/audience-export
# ---------------------------------------------------------------------------
@deliverables_bp.route('/export/audience/<target>', methods=['GET'])
@deliverables_bp.route('/export/audience', methods=['POST'])
@limiter.limit('30 per hour')
def export_audience_document(target: str = None):
    """
    S7-04: Generate and export audience-tailored venture blueprint documents.
    Supports MENTOR_BRIEF, INVESTOR_PITCH_DECK, BANK_BUSINESS_PLAN,
    GRANT_PROPOSAL, PARTNER_PROPOSAL, and COFOUNDER_BRIEF with branding modes
    (NO_BRANDING, CO_BRANDED, WHITE_LABEL).
    Returns PDF (format=pdf), HTML (format=html), Markdown (format=markdown|md),
    or JSON (format=json).
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    # Never let a regulated venture export audience deliverables before qualified review
    try:
        from src.services.professional_review_service import ProfessionalReviewService
        review = ProfessionalReviewService().detect_for_user(user.id)
    except Exception as exc:
        logger.error(
            '[Deliverables] professional-review gate failed user_id=%s error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Could not verify professional review requirements.',
            'error_code': 'PROFESSIONAL_REVIEW_CHECK_UNAVAILABLE',
        }), 503

    if review['is_regulated']:
        return jsonify({
            'error': 'A qualified professional review is required before exporting this audience document.',
            'error_code': 'PROFESSIONAL_REVIEW_REQUIRED',
            'external_ready_blocked': True,
            'domain': review['domain'],
            'review_pack': review['review_pack'],
        }), 403

    # Parse request data from query params or JSON body
    post_data = request.get_json(silent=True) if request.method == 'POST' else {}
    if not isinstance(post_data, dict):
        post_data = {}

    target_val = (
        target
        or request.args.get('target')
        or post_data.get('target')
        or ''
    )
    if not target_val:
        return jsonify({
            'error': 'Audience target is required. Choose from MENTOR_BRIEF, INVESTOR_PITCH_DECK, BANK_BUSINESS_PLAN, GRANT_PROPOSAL, PARTNER_PROPOSAL, COFOUNDER_BRIEF.',
            'error_code': 'MISSING_AUDIENCE_TARGET',
        }), 400

    from src.services.audience_document_service import (
        AUDIENCE_TARGETS,
        AudienceDocumentService,
        normalize_target_key,
        normalize_branding_mode,
    )

    canonical_target = normalize_target_key(target_val)
    if not canonical_target:
        return jsonify({
            'error': f'Unsupported audience target: {target_val}. Must be one of {list(AUDIENCE_TARGETS.keys())}',
            'error_code': 'INVALID_AUDIENCE_TARGET',
        }), 400

    output_format = (
        request.args.get('format')
        or post_data.get('format')
        or 'pdf'
    ).strip().lower()

    if output_format not in {'pdf', 'html', 'json', 'markdown', 'md'}:
        return jsonify({
            'error': 'Choose pdf, html, markdown, or json for the export format.',
            'error_code': 'INVALID_EXPORT_FORMAT',
        }), 400

    raw_branding = request.args.get('branding') or post_data.get('branding') or 'NO_BRANDING'
    branding_mode = normalize_branding_mode(raw_branding)
    brand_name = request.args.get('brand_name') or post_data.get('brand_name') or ''

    svc = AudienceDocumentService()
    try:
        doc_data = svc.generate_audience_document(
            user_id=user.id,
            target=canonical_target,
            branding=branding_mode,
            brand_name=brand_name,
        )
    except ValueError:
        return jsonify({
            'error': 'Invalid audience document request',
            'error_code': 'AUDIENCE_DOCUMENT_GENERATION_FAILED',
        }), 400

    if output_format == 'json':
        return jsonify({'document': doc_data}), 200

    target_slug = AUDIENCE_TARGETS[canonical_target]['slug']
    target_label = AUDIENCE_TARGETS[canonical_target]['label']

    if output_format in {'markdown', 'md'}:
        md_text = svc.render_audience_markdown(doc_data)
        resp = make_response(md_text)
        resp.headers['Content-Type'] = 'text/markdown; charset=utf-8'
        resp.headers['Content-Disposition'] = (
            f'attachment; filename="{target_slug}_{branding_mode.lower()}.md"'
        )
    elif output_format == 'html':
        html_markup = svc.render_audience_html(doc_data)
        resp = make_response(html_markup)
        resp.headers['Content-Type'] = 'text/html; charset=utf-8'
        resp.headers['Content-Disposition'] = (
            f'attachment; filename="{target_slug}_{branding_mode.lower()}.html"'
        )
    else:  # 'pdf'
        html_markup = svc.render_audience_html(doc_data)
        try:
            from src.services.pdf_renderer import render_html_pdf
            pdf_bytes = render_html_pdf(html_markup)
        except Exception as exc:
            logger.error(
                '[Deliverables] Audience PDF rendering failed target=%s error=%s',
                canonical_target,
                type(exc).__name__,
            )
            fallback_url = (
                f'/api/v1/export/audience/{canonical_target}?format=html&branding={branding_mode}'
                + (f'&brand_name={brand_name}' if brand_name else '')
            )
            return jsonify({
                'error': 'PDF export is temporarily unavailable. Download the HTML version instead.',
                'error_code': 'PDF_EXPORT_UNAVAILABLE',
                'html_fallback_url': fallback_url,
            }), 503

        resp = make_response(pdf_bytes)
        resp.headers['Content-Type'] = 'application/pdf'
        resp.headers['Content-Disposition'] = (
            f'attachment; filename="{target_slug}_{branding_mode.lower()}.pdf"'
        )

    # Record VOS traceability entries (non-blocking)
    try:
        from src.services.vos_record_service import VentureOperatingRecordService
        _vos = VentureOperatingRecordService()
        _now = datetime.now(timezone.utc)
        _vos.record_deliverable_exported(
            user.id,
            None,
            f'audience_{canonical_target.lower()}',
            target_label,
            phase=6,
            deliverable_status='GENERATED',
        )
        _vos.record_version_created(
            user.id,
            None,
            target_type='audience_export',
            target_id=None,
            source_version=f'{canonical_target.lower()}_{branding_mode.lower()}_{_now.strftime("%Y%m%dT%H%M%S")}',
            previous_source_version=None,
            change_reason='EXPORTED',
            phase=6,
        )
    except Exception:
        logger.warning('[Deliverables] VOS audience export tracking failed user_id=%d', user.id)

    return resp


# ---------------------------------------------------------------------------
# GET /api/v1/export/<phase_key>
# ---------------------------------------------------------------------------
@deliverables_bp.route('/export/<phase_key>', methods=['GET'])
@limiter.limit('30 per hour')
def export_deliverable(phase_key: str):
    """
    Export a deliverable as PDF or print-ready HTML fallback.
    Returns PDF when format=pdf; format=html (the default) preserves the
    original printable HTML download for browser/manual fallback.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    if phase_key == 'audience' or phase_key.startswith('audience/'):
        target_from_key = phase_key.split('/', 1)[1] if '/' in phase_key else None
        return export_audience_document(target=target_from_key)

    # Never let a regulated/high-risk venture export an external-ready
    # deliverable before qualified review. If canonical venture data cannot be
    # checked, fail closed rather than treating the venture as unregulated.
    try:
        from src.services.professional_review_service import ProfessionalReviewService

        review = ProfessionalReviewService().detect_for_user(user.id)
    except Exception as exc:
        logger.error(
            '[Deliverables] professional-review gate failed user_id=%s error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Could not verify professional review requirements.',
            'error_code': 'PROFESSIONAL_REVIEW_CHECK_UNAVAILABLE',
        }), 503
    if review['is_regulated']:
        return jsonify({
            'error': 'A qualified professional review is required before exporting this deliverable.',
            'error_code': 'PROFESSIONAL_REVIEW_REQUIRED',
            'external_ready_blocked': True,
            'domain': review['domain'],
            'review_pack': review['review_pack'],
        }), 403

    if phase_key == 'handover-bundle':
        from src.services.launch_handover_service import (
            LaunchHandoverService,
            OutOfScopePostLaunchError,
            validate_prelaunch_scope,
        )
        try:
            validate_prelaunch_scope(
                operation=request.args.get('operation'),
                scope=request.args.get('scope'),
            )
        except OutOfScopePostLaunchError as exc:
            return jsonify(exc.to_dict()), 422

        handover_format = request.args.get('format', 'json').strip().lower()
        if handover_format not in {'json', 'csv', 'pdf'}:
            return jsonify({
                'error': 'Choose json, csv, or pdf for the handover bundle format.',
                'error_code': 'INVALID_EXPORT_FORMAT',
            }), 400

        svc = LaunchHandoverService()
        bundle = svc.build_handover_bundle(user.id)
        if handover_format == 'json':
            return jsonify(bundle), 200
        if handover_format == 'csv':
            resp = make_response(svc.render_handover_csv(bundle))
            resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
            resp.headers['Content-Disposition'] = 'attachment; filename="019-fab-day1-handover-bundle.csv"'
            return resp
        try:
            pdf_bytes = svc.render_handover_pdf(bundle)
        except Exception as exc:
            logger.error(
                '[Deliverables] Handover PDF rendering failed user_id=%d error_type=%s',
                user.id,
                type(exc).__name__,
            )
            return jsonify({
                'error': 'PDF export is temporarily unavailable. Download JSON or CSV instead.',
                'error_code': 'PDF_EXPORT_UNAVAILABLE',
                'json_fallback_url': '/api/v1/export/handover-bundle?format=json',
            }), 503
        resp = make_response(pdf_bytes)
        resp.headers['Content-Type'] = 'application/pdf'
        resp.headers['Content-Disposition'] = 'attachment; filename="019-fab-day1-handover-bundle.pdf"'
        return resp

    output_format = request.args.get('format', 'html').strip().lower()
    if output_format not in {'html', 'pdf'}:
        return jsonify({
            'error': 'Choose html or pdf for the export format.',
            'error_code': 'INVALID_EXPORT_FORMAT',
        }), 400

    try:
        model_class, label = _load_model(phase_key)
    except ValueError:
        return jsonify({
            'error': 'Unknown phase key',
            'error_code': 'UNKNOWN_DELIVERABLE_PHASE',
        }), 400
    except Exception as exc:
        logger.error(
            '[Deliverables] model lookup failed phase=%s error_type=%s',
            phase_key,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Could not load deliverable',
            'error_code': 'DELIVERABLE_LOOKUP_FAILED',
        }), 500

    rec, venture = _find_deliverable(model_class, user.id)
    if not rec:
        return jsonify({'error': f'No {label} found. Complete the phase first.'}), 404

    status = getattr(rec, 'deliverable_status', 'DRAFT')
    confidence = getattr(rec, 'confidence_score', None)
    evidence_count = getattr(rec, 'evidence_count_at_generation', None)
    invalidated_reason = getattr(rec, 'invalidated_reason', None)
    generated_at = getattr(rec, 'created_at', None) or getattr(rec, 'updated_at', None)

    # Collect all text fields from the record (exclude private/meta columns)
    skip_cols = {
        'id', 'user_id', 'venture_id', 'assessment_session_id',
        'deliverable_status', 'confidence_score', 'evidence_count_at_generation',
        'invalidated_at', 'invalidated_reason', 'created_at', 'updated_at',
    }
    fields = []
    for col in model_class.__table__.columns:
        if col.name in skip_cols:
            continue
        val = getattr(rec, col.name, None)
        if val is not None and val != '':
            fields.append((col.name.replace('_', ' ').title(), val))

    # Build rows HTML
    rows_html = ''
    for key, val in fields:
        safe_key = escape_html(str(key), quote=True)
        if isinstance(val, (dict, list)):
            import json
            rendered_value = escape_html(
                json.dumps(val, indent=2, ensure_ascii=False),
                quote=True,
            )
            val_str = (
                '<pre style="white-space:pre-wrap;font-size:12px;color:#374151">'
                f'{rendered_value}</pre>'
            )
        else:
            val_str = (
                '<p style="margin:4px 0;color:#111827">'
                f'{escape_html(str(val), quote=True)}</p>'
            )
        rows_html += f'''
        <div style="margin-bottom:16px;padding-bottom:16px;border-bottom:1px solid #e5e7eb">
          <p style="font-size:11px;color:#6b7280;text-transform:uppercase;letter-spacing:0.05em;margin:0 0 4px">{safe_key}</p>
          {val_str}
        </div>'''

    status_color = {'APPROVED': '#059669', 'DRAFT': '#d97706', 'STALE': '#ea580c', 'INVALIDATED': '#dc2626'}.get(status, '#6b7280')
    confidence_html = f'<span style="font-size:13px;color:#6b7280">Confidence: <strong>{escape_html(str(confidence), quote=True)}%</strong></span>' if confidence else ''
    evidence_html = f'<span style="font-size:13px;color:#6b7280;margin-left:16px">Evidence at generation: <strong>{escape_html(str(evidence_count), quote=True)}</strong></span>' if evidence_count is not None else ''
    generated_html = f'<span style="font-size:13px;color:#6b7280;margin-left:16px">Generated: {escape_html(str(generated_at)[:10], quote=True)}</span>' if generated_at else ''
    invalidated_html = f'<div style="background:#fef2f2;border:1px solid #fca5a5;border-radius:6px;padding:10px;margin-bottom:16px;font-size:12px;color:#dc2626">Regeneration requested: {escape_html(str(invalidated_reason), quote=True)}</div>' if invalidated_reason else ''
    venture_name = (
        getattr(venture, 'idea_clarified', None)
        or getattr(venture, 'idea_raw', None)
        or user.username
    ) if venture else user.username

    safe_venture_name = escape_html(str(venture_name), quote=True)
    safe_status = escape_html(str(status), quote=True)
    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{label} — {safe_venture_name}</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 800px; margin: 40px auto; padding: 0 24px; color: #111827; }}
  @media print {{ body {{ margin: 0; padding: 20px; }} .no-print {{ display: none; }} }}
</style>
</head>
<body>
  <div class="no-print" style="background:#f9fafb;border:1px solid #e5e7eb;border-radius:8px;padding:12px;margin-bottom:24px;font-size:13px;color:#374151">
    Press <strong>Ctrl+P</strong> (or Cmd+P on Mac) to save as PDF.
  </div>
  <div style="border-bottom:2px solid #e5e7eb;margin-bottom:24px;padding-bottom:16px">
    <p style="font-size:12px;color:#9ca3af;margin:0 0 4px">CHANGEPRENEURSHIP PLATFORM</p>
    <h1 style="font-size:22px;font-weight:700;margin:0 0 8px">{label}</h1>
    <p style="font-size:14px;color:#4b5563;margin:0 0 12px">{safe_venture_name}</p>
    <div style="display:flex;align-items:center;flex-wrap:wrap;gap:8px">
      <span style="font-size:12px;font-weight:700;padding:3px 10px;border-radius:99px;background:{status_color}20;color:{status_color};border:1px solid {status_color}40">{safe_status}</span>
      {confidence_html}{evidence_html}{generated_html}
    </div>
  </div>
  {invalidated_html}
  {rows_html}
  <div style="margin-top:32px;padding-top:16px;border-top:1px solid #e5e7eb;font-size:11px;color:#9ca3af">
    Exported {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} · Changepreneurship Platform
    {f'· Confidence: {confidence}%' if confidence else ''}
    · Status: {safe_status}
  </div>
</body>
</html>'''

    if output_format == 'pdf':
        try:
            from src.services.pdf_renderer import render_html_pdf
            export_body = render_html_pdf(html)
        except Exception as exc:
            logger.error(
                '[Deliverables] PDF rendering failed phase=%s error_type=%s',
                phase_key,
                type(exc).__name__,
            )
            return jsonify({
                'error': 'PDF export is temporarily unavailable. Download the HTML version instead.',
                'error_code': 'PDF_EXPORT_UNAVAILABLE',
                'html_fallback_url': f'{request.path}?format=html',
            }), 503
        resp = make_response(export_body)
        resp.headers['Content-Type'] = 'application/pdf'
        extension = 'pdf'
    else:
        resp = make_response(html)
        resp.headers['Content-Type'] = 'text/html; charset=utf-8'
        extension = 'html'
    resp.headers['Content-Disposition'] = (
        f'attachment; filename="{phase_key}_{label.lower().replace(" ", "_")}.{extension}"'
    )

    # P1-2: Record DocumentRecord GENERATED (non-blocking)
    try:
        from src.services.vos_record_service import VentureOperatingRecordService
        _vos = VentureOperatingRecordService()
        _vos.record_deliverable_exported(
            user.id,
            venture.id if venture else None,
            phase_key,
            label,
            phase=int(phase_key.split('_')[1]),
            deliverable_id=rec.id,
            deliverable_status=status,
        )
    except Exception:
        logger.warning('[Deliverables] VOS export wiring failed user_id=%d', user.id)

    # P1-3: Record VersionRecord for this export (non-blocking)
    try:
        from src.services.vos_record_service import VentureOperatingRecordService
        _now = datetime.now(timezone.utc)
        _vos3 = VentureOperatingRecordService()
        _phase_int3 = int(phase_key.split('_')[1]) if '_' in phase_key else None
        _vos3.record_version_created(
            user.id,
            venture.id if venture else None,
            target_type='deliverable_export',
            target_id=getattr(rec, 'id', None),
            source_version=f'{phase_key}_exported_{_now.strftime("%Y%m%dT%H%M%S")}',
            previous_source_version=None,
            change_reason='EXPORTED',
            phase=_phase_int3,
        )
    except Exception:
        logger.warning('[Deliverables] VOS version export wiring failed user_id=%d', user.id)

    return resp


# ---------------------------------------------------------------------------
# GET /api/v1/export/venture-snapshot   P4-2: CEO-grade machine-readable export
# ---------------------------------------------------------------------------
@deliverables_bp.route('/export/venture-snapshot', methods=['GET'])
@limiter.limit('60 per hour')
def venture_snapshot_export():
    """
    P4-2: CEO-grade Initial Venture Orientation Snapshot.

    Machine-readable JSON export of the full venture picture:
      - known_facts, assumptions, missing_evidence
      - evidence_quality, blockers (top 5)
      - what_changed_recently (last 14 days)
      - next_responsible_action, what_not_to_do_yet
      - deliverables (phase-by-phase: id, status, external_ready, document_id, approval_id, version_id)
      - traceability (source_ids, evidence_ids, approved_at, approval_id)
      - snapshot_at, venture_mode, current_phase

    Rules:
      - Missing evidence is never hidden — missing_evidence list is always included.
      - Deliverables from DRAFT_COMPLETE phases are never marked external_ready.
      - Cannot be used as investor-ready while blockers or missing critical evidence.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.services.venture_cockpit_service import VentureCockpitService
    from src.services.venture_state_service import VentureStateService
    from src.models.ecosystem import EvidenceLedgerEntry
    from src.models.vos_records import AssumptionRecord

    cockpit = VentureCockpitService().build(user.id)
    state = VentureStateService().get_or_compute(user.id)

    # ── known facts ──────────────────────────────────────────────────────────
    known_facts = []
    try:
        entries = (
            EvidenceLedgerEntry.query
            .filter_by(user_id=user.id)
            .filter(EvidenceLedgerEntry.strength.in_(['DIRECT', 'BEHAVIORAL']))
            .order_by(EvidenceLedgerEntry.created_at.desc())
            .limit(20)
            .all()
        )
        for e in entries:
            known_facts.append({
                'evidence_id': e.id,
                'phase': getattr(e, 'phase', None),
                'title': (getattr(e, 'description', '') or '')[:80],
                'summary': (getattr(e, 'description', '') or '')[:200],
                'quality': getattr(e, 'strength', None),
                'source_type': getattr(e, 'evidence_type', None),
                'created_at': e.created_at.isoformat() if getattr(e, 'created_at', None) else None,
            })
    except Exception:
        pass

    # ── assumptions ──────────────────────────────────────────────────────────
    assumptions = []
    try:
        arecs = (
            AssumptionRecord.query
            .filter_by(user_id=user.id)
            .order_by(AssumptionRecord.id.desc())
            .limit(20)
            .all()
        )
        for a in arecs:
            assumptions.append({
                'assumption_id': a.id,
                'phase': getattr(a, 'phase', None),
                'description': (getattr(a, 'assumption_text', '') or '')[:200],
                'status': getattr(a, 'status', None),
            })
    except Exception:
        pass

    # ── missing evidence (phase gaps) ────────────────────────────────────────
    missing_evidence = []
    deliverables_map = state.get('deliverables', {})
    for phase_key_iter, dlv_data in deliverables_map.items():
        if isinstance(dlv_data, dict):
            stale_reasons = dlv_data.get('stale_reasons', [])
            eff = dlv_data.get('effective_status', 'INTERNAL')
            if eff in ('INTERNAL', 'MISSING', 'STALE') or stale_reasons:
                missing_evidence.append({
                    'phase_key': phase_key_iter,
                    'effective_status': eff,
                    'stale_reasons': stale_reasons,
                })

    # ── evidence quality ─────────────────────────────────────────────────────
    evidence_quality = cockpit.get('evidence_quality', {})

    # ── blockers ─────────────────────────────────────────────────────────────
    blockers = cockpit.get('top_blockers', [])

    # ── what changed recently (14 days) ──────────────────────────────────────
    what_changed = []
    try:
        from src.routes.venture_changes import _build_change_feed
        what_changed = _build_change_feed(user.id, limit=10, days=14)
    except Exception:
        pass

    # ── next responsible action ───────────────────────────────────────────────
    next_action = cockpit.get('next_action')

    # ── what not to do yet ────────────────────────────────────────────────────
    what_not_to_do = cockpit.get('do_not_do_warnings', [])

    # ── deliverables with VOS links ───────────────────────────────────────────
    deliverables_list = []
    for phase_key_iter, (mod_path, cls_name, lbl) in _PHASE_MAP.items():
        phase_id = int(phase_key_iter.split('_')[1])
        document_id, approval_id, version_id = None, None, None
        try:
            document_id, approval_id, version_id = _get_vos_links(user.id, phase_id)
        except Exception:
            pass
        dlv_data = deliverables_map.get(phase_key_iter, {})
        eff_status = dlv_data.get('effective_status', 'INTERNAL') if isinstance(dlv_data, dict) else 'INTERNAL'
        raw_status = dlv_data.get('status', eff_status) if isinstance(dlv_data, dict) else eff_status
        # VentureStateService owns the full readiness policy, including the
        # professional-review check. Do not recompute from approval + phase
        # status here or the export could bypass that fail-closed gate.
        external_ready = eff_status == 'EXTERNAL_READY'
        deliverables_list.append({
            'phase_key': phase_key_iter,
            'phase_id': phase_id,
            'label': lbl,
            'status': raw_status,
            'effective_status': eff_status,
            'external_ready': external_ready,
            'document_id': document_id,
            'approval_id': approval_id,
            'version_id': version_id,
            'stale_reasons': dlv_data.get('stale_reasons', []) if isinstance(dlv_data, dict) else [],
        })

    # ── traceability metadata ─────────────────────────────────────────────────
    from datetime import datetime, timezone
    traceability = {
        'snapshot_at': datetime.now(timezone.utc).isoformat(),
        'venture_id': cockpit.get('venture_id'),
        'current_phase': cockpit.get('current_phase'),
        'current_phase_id': cockpit.get('current_phase_id'),
        'venture_mode': cockpit.get('venture_mode'),
        'validated_phase_count': cockpit.get('validated_phase_count', 0),
        'draft_phase_count': cockpit.get('draft_phase_count', 0),
        'evidence_record_count': len(known_facts),
        'assumption_count': len(assumptions),
        'missing_evidence_count': len(missing_evidence),
    }

    # ── investor-ready guard ─────────────────────────────────────────────────
    investor_ready_blocked = bool(
        blockers or
        missing_evidence or
        cockpit.get('validated_phase_count', 0) < 3
    )

    snapshot = {
        'traceability': traceability,
        'venture_mode': cockpit.get('venture_mode'),
        'current_phase': cockpit.get('current_phase'),
        'current_phase_id': cockpit.get('current_phase_id'),
        'evidence_quality': evidence_quality,
        'known_facts': known_facts,
        'assumptions': assumptions,
        'missing_evidence': missing_evidence,
        'blockers': blockers,
        'what_changed_recently': what_changed,
        'next_responsible_action': next_action,
        'what_not_to_do_yet': what_not_to_do,
        'deliverables': deliverables_list,
        'investor_ready_blocked': investor_ready_blocked,
        'investor_ready_blocked_reason': (
            'Missing evidence, active blockers, or insufficient validated phases'
            if investor_ready_blocked else None
        ),
        'snapshot_at': traceability['snapshot_at'],
    }

    return jsonify({'snapshot': snapshot}), 200


# ---------------------------------------------------------------------------
# Phase C: Read-only Deliverable Share Links (/share/:token)
# ---------------------------------------------------------------------------

def _build_deliverable_share_snapshot(rec, model_class, label: str, venture, owner_username: str) -> dict:
    skip_cols = {
        'id', 'user_id', 'venture_id', 'assessment_session_id',
        'invalidated_at', 'invalidated_reason', 'created_at', 'updated_at',
    }
    fields = []
    for col in model_class.__table__.columns:
        if col.name in skip_cols:
            continue
        val = getattr(rec, col.name, None)
        if val is not None and val != '':
            fields.append({
                'label': col.name.replace('_', ' ').title(),
                'value': val,
            })
    venture_name = (
        getattr(venture, 'idea_clarified', None)
        or getattr(venture, 'idea_raw', None)
        or owner_username
    ) if venture else owner_username
    generated_at = getattr(rec, 'created_at', None) or getattr(rec, 'updated_at', None)
    return {
        'title': label,
        'venture_name': venture_name,
        'status': getattr(rec, 'deliverable_status', 'DRAFT'),
        'confidence_score': getattr(rec, 'confidence_score', None),
        'evidence_count_at_generation': getattr(rec, 'evidence_count_at_generation', None),
        'generated_at': generated_at.isoformat() if generated_at else None,
        'fields': fields[:30],
    }


@deliverables_bp.route('/deliverables/<phase_key>/share-links', methods=['POST'])
@limiter.limit('30 per hour')
def create_deliverable_share_link(phase_key: str):
    """Create a revocable, time-bounded read-only share snapshot link for a deliverable."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        model_class, label = _load_model(phase_key)
    except ValueError:
        return jsonify({'error': 'Unknown phase key'}), 400

    rec, venture = _find_deliverable(model_class, user.id)
    if not rec:
        return jsonify({'error': f'No {label} found. Complete the phase first.'}), 404

    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400
    expires_in_days = data.get('expires_in_days', 14)
    if isinstance(expires_in_days, bool) or not isinstance(expires_in_days, int) or expires_in_days < 1 or expires_in_days > 90:
        return jsonify({'error': 'expires_in_days must be an integer between 1 and 90'}), 400

    import hashlib
    import json
    import secrets
    from datetime import timedelta
    from src.models.startup_growth import DeliverableShareLink

    raw_token = secrets.token_urlsafe(24)
    token_hash = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
    snapshot_payload = _build_deliverable_share_snapshot(rec, model_class, label, venture, user.username)
    link = DeliverableShareLink(
        user_id=user.id,
        venture_id=venture.id if venture else None,
        phase_key=phase_key,
        token_hash=token_hash,
        title=label,
        snapshot_json=json.dumps(snapshot_payload, default=str),
        expires_at=datetime.utcnow() + timedelta(days=expires_in_days),
    )
    db.session.add(link)
    db.session.commit()

    payload = link.to_dict()
    payload['share_path'] = f'/share/{raw_token}'
    return jsonify({'share_link': payload}), 201


@deliverables_bp.route('/deliverables/share-links', methods=['GET'])
def list_deliverable_share_links():
    """List read-only deliverable share links created by the current founder."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.startup_growth import DeliverableShareLink
    links = (
        DeliverableShareLink.query
        .filter_by(user_id=user.id)
        .order_by(DeliverableShareLink.created_at.desc(), DeliverableShareLink.id.desc())
        .limit(50)
        .all()
    )
    return jsonify({'share_links': [link.to_dict() for link in links]}), 200


@deliverables_bp.route('/deliverables/share-links/<int:link_id>', methods=['DELETE'])
@limiter.limit('60 per hour')
def revoke_deliverable_share_link(link_id: int):
    """Revoke a previously generated deliverable share link."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.startup_growth import DeliverableShareLink
    link = DeliverableShareLink.query.filter_by(id=link_id, user_id=user.id).first()
    if not link:
        return jsonify({'error': 'Share link not found'}), 404

    if link.revoked_at is None:
        link.revoked_at = datetime.utcnow()
        db.session.commit()
    return jsonify({'revoked': True, 'share_link': link.to_dict()}), 200


@deliverables_bp.route('/public/shared-deliverables/<token>', methods=['GET'])
@limiter.limit('60 per hour')
def get_public_shared_deliverable(token: str):
    """Read-only public view of a non-revoked, unexpired deliverable snapshot."""
    clean_token = (token or '').strip()
    if len(clean_token) < 12 or len(clean_token) > 128:
        return jsonify({'error': 'Shared deliverable link is invalid, expired, or revoked.'}), 404

    import hashlib
    import json
    from src.models.startup_growth import DeliverableShareLink

    token_hash = hashlib.sha256(clean_token.encode('utf-8')).hexdigest()
    link = DeliverableShareLink.query.filter_by(token_hash=token_hash).first()
    if not link or not link.is_accessible():
        return jsonify({'error': 'Shared deliverable link is invalid, expired, or revoked.'}), 404

    link.view_count = (link.view_count or 0) + 1
    db.session.commit()

    return jsonify({
        'shared_deliverable': {
            'phase_key': link.phase_key,
            'title': link.title,
            'expires_at': link.expires_at.isoformat() if link.expires_at else None,
            'view_count': link.view_count,
            'snapshot': json.loads(link.snapshot_json),
        }
    }), 200
