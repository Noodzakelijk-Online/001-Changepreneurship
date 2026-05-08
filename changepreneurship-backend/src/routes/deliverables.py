"""
Deliverables API — Sprint P2
=============================
Endpoints:
  POST /api/v1/deliverables/<phase_key>/approve    — mark deliverable APPROVED
  POST /api/v1/deliverables/<phase_key>/regenerate — mark as DRAFT (re-gen on next submit)
  GET  /api/v1/export/<phase_key>                  — export deliverable as print-ready HTML
"""
import logging
from datetime import datetime, timezone

from flask import Blueprint, jsonify, make_response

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
    Find the most recent deliverable for this user.
    Most deliverables are tied to a VentureRecord (venture_id).
    Phase 1/2 may be tied directly to user_id.
    """
    # Try venture_id join first
    from src.models.venture_record import VentureRecord
    venture = VentureRecord.query.filter_by(user_id=user_id).order_by(
        VentureRecord.id.desc()
    ).first()

    if venture:
        # Try finding by venture_id
        if hasattr(model_class, 'venture_id'):
            rec = model_class.query.filter_by(venture_id=venture.id).order_by(
                model_class.id.desc()
            ).first()
            if rec:
                return rec, venture

    # Fallback: find by user_id directly
    if hasattr(model_class, 'user_id'):
        rec = model_class.query.filter_by(user_id=user_id).order_by(
            model_class.id.desc()
        ).first()
        return rec, venture

    return None, venture


# ---------------------------------------------------------------------------
# POST /api/v1/deliverables/<phase_key>/approve
# ---------------------------------------------------------------------------
@deliverables_bp.route('/deliverables/<phase_key>/approve', methods=['POST'])
@limiter.limit('60 per hour')
def approve_deliverable(phase_key: str):
    """Mark a deliverable as APPROVED."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        model_class, label = _load_model(phase_key)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

    rec, venture = _find_deliverable(model_class, user.id)
    if not rec:
        return jsonify({'error': f'No {label} found. Complete the phase first.'}), 404

    # Count current evidence for staleness tracking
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

    # Update status
    rec.deliverable_status = 'APPROVED'
    if hasattr(rec, 'evidence_count_at_generation'):
        rec.evidence_count_at_generation = evidence_count

    db.session.commit()
    trigger_state_refresh(user.id)

    logger.info('[P2] Deliverable approved user=%d phase=%s', user.id, phase_key)
    return jsonify({
        'phase_key': phase_key,
        'label': label,
        'status': 'APPROVED',
        'evidence_count_at_generation': evidence_count,
        'approved_at': datetime.now(timezone.utc).isoformat(),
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
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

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
# GET /api/v1/export/<phase_key>
# ---------------------------------------------------------------------------
@deliverables_bp.route('/export/<phase_key>', methods=['GET'])
@limiter.limit('30 per hour')
def export_deliverable(phase_key: str):
    """
    Export deliverable as a print-ready HTML document.
    Open in browser and use Ctrl+P / Print to PDF.
    Returns: text/html with Content-Disposition attachment.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        model_class, label = _load_model(phase_key)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 400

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
        if isinstance(val, (dict, list)):
            import json
            val_str = f'<pre style="white-space:pre-wrap;font-size:12px;color:#374151">{json.dumps(val, indent=2)}</pre>'
        else:
            val_str = f'<p style="margin:4px 0;color:#111827">{val}</p>'
        rows_html += f'''
        <div style="margin-bottom:16px;padding-bottom:16px;border-bottom:1px solid #e5e7eb">
          <p style="font-size:11px;color:#6b7280;text-transform:uppercase;letter-spacing:0.05em;margin:0 0 4px">{key}</p>
          {val_str}
        </div>'''

    status_color = {'APPROVED': '#059669', 'DRAFT': '#d97706', 'STALE': '#ea580c', 'INVALIDATED': '#dc2626'}.get(status, '#6b7280')
    confidence_html = f'<span style="font-size:13px;color:#6b7280">Confidence: <strong>{confidence}%</strong></span>' if confidence else ''
    evidence_html = f'<span style="font-size:13px;color:#6b7280;margin-left:16px">Evidence at generation: <strong>{evidence_count}</strong></span>' if evidence_count is not None else ''
    generated_html = f'<span style="font-size:13px;color:#6b7280;margin-left:16px">Generated: {str(generated_at)[:10]}</span>' if generated_at else ''
    invalidated_html = f'<div style="background:#fef2f2;border:1px solid #fca5a5;border-radius:6px;padding:10px;margin-bottom:16px;font-size:12px;color:#dc2626">Regeneration requested: {invalidated_reason}</div>' if invalidated_reason else ''
    venture_name = (
        getattr(venture, 'idea_clarified', None)
        or getattr(venture, 'idea_raw', None)
        or user.username
    ) if venture else user.username

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{label} — {venture_name}</title>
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
    <p style="font-size:14px;color:#4b5563;margin:0 0 12px">{venture_name}</p>
    <div style="display:flex;align-items:center;flex-wrap:wrap;gap:8px">
      <span style="font-size:12px;font-weight:700;padding:3px 10px;border-radius:99px;background:{status_color}20;color:{status_color};border:1px solid {status_color}40">{status}</span>
      {confidence_html}{evidence_html}{generated_html}
    </div>
  </div>
  {invalidated_html}
  {rows_html}
  <div style="margin-top:32px;padding-top:16px;border-top:1px solid #e5e7eb;font-size:11px;color:#9ca3af">
    Exported {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} · Changepreneurship Platform
    {f'· Confidence: {confidence}%' if confidence else ''}
    · Status: {status}
  </div>
</body>
</html>'''

    resp = make_response(html)
    resp.headers['Content-Type'] = 'text/html; charset=utf-8'
    resp.headers['Content-Disposition'] = (
        f'attachment; filename="{phase_key}_{label.lower().replace(" ", "_")}.html"'
    )
    return resp
