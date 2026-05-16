"""
Onboarding API v1 — S3-1 Canonical Onboarding
===============================================
POST /api/v1/onboarding/intake   — save initial venture orientation snapshot
GET  /api/v1/onboarding/state    — get current onboarding state for the user

The intake endpoint:
  1. Validates and persists the OnboardingSnapshot record (upsert per user).
  2. Creates RiskRecord entries for identified risks.
  3. Triggers VentureState recompute.
  4. Returns the full snapshot + first required action.

CEO doc Section 3.1: "The first user experience must create real clarity and
one concrete next action."

Rules:
  - localStorage may cache UX only; this record is the truth.
  - A user with no completed onboarding snapshot is treated as pre-onboarding.
  - Re-onboarding is allowed (upsert replaces previous snapshot).
  - No-evidence user must get evidence/validation next action, not build/launch advice.
"""
import logging
from datetime import datetime

from flask import Blueprint, jsonify, request

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

onboarding_v1_bp = Blueprint('onboarding_v1', __name__)

# ── Starting point → recommended phase (1-7) ─────────────────────────────────
_STARTING_POINT_PHASE = {
    'vague_idea':            1,
    'no_idea':               1,
    'impact':                1,
    'returning':             1,
    'restart_after_failure': 1,
    'clear_idea':            2,
    'side_hustle':           3,
    'team_venture':          2,
    'regulated_high_risk':   1,
}

# ── Snapshot computation — delegates to FirstSnapshotService (P5-2) ──────────

def _compute_snapshot(starting_point: str, answers: dict) -> dict:
    """
    Deterministic snapshot from intake answers.
    Returns: stage, biggest_risk, next_step, do_not_do_yet, all_risks + P5-2 fields.
    """
    from src.services.first_snapshot_service import FirstSnapshotService
    return FirstSnapshotService().compute(starting_point, answers)


# ─── POST /api/v1/onboarding/intake ─────────────────────────────────────────

@onboarding_v1_bp.route('/onboarding/intake', methods=['POST'])
@limiter.limit('120 per hour')
def onboarding_intake():
    """
    Save (or update) the initial venture orientation snapshot.

    Expected JSON body:
      {
        starting_point: str,         // vague_idea | clear_idea | side_hustle | no_idea | impact | returning
        answers: {
          q_problem:  str,
          q_who:      str,
          q_evidence: str,
          q_runway:   str,
          q_time:     str,
        },
      }

    Returns:
      {
        snapshot: {...},
        first_next_action: str,
        venture_state_refreshed: bool,
      }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True) or {}
    starting_point = (data.get('starting_point') or '').strip()
    answers        = data.get('answers') or {}

    VALID_STARTING_POINTS = {
        'vague_idea', 'clear_idea', 'side_hustle',
        'no_idea', 'impact', 'returning',
        # P5-2: additional starting points
        'team_venture', 'regulated_high_risk', 'restart_after_failure',
    }
    if starting_point and starting_point not in VALID_STARTING_POINTS:
        return jsonify({'error': f'Invalid starting_point: {starting_point}'}), 400

    computed = _compute_snapshot(starting_point, answers)

    recommended_phase = _STARTING_POINT_PHASE.get(starting_point, 1)

    from src.models.onboarding import OnboardingSnapshot
    from src.models.assessment import db
    from src.models.venture_record import VentureRecord

    # Find the user's active venture (for the FK link)
    venture = (
        VentureRecord.query
        .filter_by(user_id=user.id, is_active=True)
        .order_by(VentureRecord.version.desc())
        .first()
    )
    venture_id = venture.id if venture else None

    # Upsert: one canonical record per user
    snapshot = OnboardingSnapshot.query.filter_by(user_id=user.id).first()
    if snapshot is None:
        snapshot = OnboardingSnapshot(user_id=user.id)
        db.session.add(snapshot)

    snapshot.venture_id = venture_id
    snapshot.starting_point = starting_point or None
    snapshot.problem_statement = (answers.get('q_problem') or '').strip() or None
    snapshot.target_user = (answers.get('q_who') or '').strip() or None
    snapshot.existing_evidence = (answers.get('q_evidence') or '').strip() or None
    snapshot.runway_months = (answers.get('q_runway') or '').strip() or None
    snapshot.time_per_week = (answers.get('q_time') or '').strip() or None
    snapshot.venture_stage = computed['stage']
    snapshot.biggest_risk = computed['biggest_risk']
    snapshot.recommended_starting_phase = recommended_phase
    snapshot.first_next_action = computed['next_step']
    snapshot.do_not_do_yet = computed['do_not_do_yet']
    snapshot.all_risks = computed['all_risks']
    # P5-2: store enhanced fields in raw_intake alongside raw answers
    snapshot.raw_intake = {
        **data,
        '_snapshot': {
            'founder_readiness': computed.get('founder_readiness'),
            'idea_clarity': computed.get('idea_clarity'),
            'evidence_signal': computed.get('evidence_signal'),
            'initial_phase_route': computed.get('initial_phase_route'),
            'confidence': computed.get('confidence'),
            'confidence_reason': computed.get('confidence_reason'),
            'is_regulated': computed.get('is_regulated', False),
            'regulatory_caution': computed.get('regulatory_caution'),
        },
    }
    snapshot.completed = True
    snapshot.completed_at = datetime.utcnow()
    snapshot.updated_at = datetime.utcnow()

    # Create RiskRecord entries for identified risks (S4-1 integration)
    try:
        from src.models.vos_records import RiskRecord
        for i, risk_text in enumerate(computed['all_risks'][:3]):  # cap at 3 auto-risks
            existing = RiskRecord.query.filter_by(
                user_id=user.id,
                risk_text=risk_text,
            ).first()
            if not existing:
                severity = 5 - i  # first risk is most severe
                risk = RiskRecord(
                    user_id=user.id,
                    venture_id=venture_id,
                    phase=recommended_phase,
                    risk_text=risk_text,
                    risk_type='ONBOARDING',
                    severity=max(1, severity),
                )
                db.session.add(risk)
    except Exception:
        logger.warning('[Onboarding] could not create RiskRecords for user_id=%d', user.id)

    # Detect user type from onboarding answers and persist to User model
    detected_user_type = 'STANDARD'
    try:
        from src.services.user_type_detection_service import UserTypeDetectionService
        _utype_text = ' '.join([
            starting_point or '',
            answers.get('q_problem', ''),
            answers.get('q_who', ''),
            answers.get('q_evidence', ''),
            answers.get('q_runway', ''),
            answers.get('q_time', ''),
            answers.get('q_fear', ''),
            answers.get('q_regulatory', ''),
        ])
        _utype_svc = UserTypeDetectionService()
        detected_user_type = _utype_svc.detect_from_text(_utype_text)
        if not getattr(user, 'user_type', None) or user.user_type == 'STANDARD':
            _utype_svc.update_user_type(user, detected_user_type)
    except Exception:
        logger.warning('[Onboarding] user type detection failed for user_id=%d', user.id)

    db.session.commit()

    # Trigger venture state refresh (non-blocking)
    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
    except Exception:
        pass

    # Build a concrete first_action_path URL from initial_phase_route
    _PHASE_ROUTE_SLUGS = {
        1: 'self-discovery-assessment',
        2: 'idea-discovery-assessment',
        3: 'market-research',
        4: 'business-pillars',
        5: 'product-concept-testing',
        6: 'business-development',
        7: 'business-prototype-testing',
    }
    phase_num = computed.get('initial_phase_route') or recommended_phase
    first_action_path = f'/assessment/{_PHASE_ROUTE_SLUGS.get(phase_num, "self-discovery-assessment")}'

    return jsonify({
        'snapshot': snapshot.to_dict(),
        'first_next_action': snapshot.first_next_action,
        'first_action_path': first_action_path,
        'recommended_phase': phase_num,
        'user_type': detected_user_type,
        'venture_state_refreshed': True,
        # P5-2: enhanced snapshot fields for UI display
        'founder_readiness': computed.get('founder_readiness'),
        'idea_clarity': computed.get('idea_clarity'),
        'evidence_signal': computed.get('evidence_signal'),
        'initial_phase_route': computed.get('initial_phase_route'),
        'confidence': computed.get('confidence'),
        'confidence_reason': computed.get('confidence_reason'),
        'is_regulated': computed.get('is_regulated', False),
        'regulatory_caution': computed.get('regulatory_caution'),
    }), 201


# ─── GET /api/v1/onboarding/snapshot  — P5-2 ─────────────────────────────────

@onboarding_v1_bp.route('/onboarding/snapshot', methods=['GET'])
@limiter.limit('60 per hour')
def get_onboarding_snapshot():
    """
    P5-2: Return the full first snapshot including enhanced classification fields.

    Returns:
      {
        completed: bool,
        snapshot: {...} | null,
        founder_readiness: HIGH|MEDIUM|LOW|null,
        idea_clarity: CLEAR|ROUGH|NONE|null,
        evidence_signal: EXISTS|WEAK|NONE|null,
        initial_phase_route: 1-7|null,
        confidence: HIGH|MEDIUM|LOW|null,
        confidence_reason: str|null,
        is_regulated: bool,
        regulatory_caution: str|null,
      }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.onboarding import OnboardingSnapshot

    snapshot = OnboardingSnapshot.query.filter_by(user_id=user.id).first()
    if not snapshot:
        return jsonify({
            'completed': False,
            'snapshot': None,
            'founder_readiness': None,
            'idea_clarity': None,
            'evidence_signal': None,
            'initial_phase_route': None,
            'confidence': None,
            'confidence_reason': None,
            'is_regulated': False,
            'regulatory_caution': None,
        }), 200

    # Extract P5-2 fields from raw_intake._snapshot if stored, else recompute
    raw = snapshot.raw_intake or {}
    stored_snap = raw.get('_snapshot', {}) if isinstance(raw, dict) else {}
    answers = raw.get('answers', {}) if isinstance(raw, dict) else {}

    if not stored_snap and snapshot.starting_point:
        # Recompute from stored answers (backward compat)
        from src.services.first_snapshot_service import FirstSnapshotService
        computed = FirstSnapshotService().compute(snapshot.starting_point or '', answers)
        stored_snap = {
            'founder_readiness': computed.get('founder_readiness'),
            'idea_clarity': computed.get('idea_clarity'),
            'evidence_signal': computed.get('evidence_signal'),
            'initial_phase_route': computed.get('initial_phase_route'),
            'confidence': computed.get('confidence'),
            'confidence_reason': computed.get('confidence_reason'),
            'is_regulated': computed.get('is_regulated', False),
            'regulatory_caution': computed.get('regulatory_caution'),
        }

    payload = {
        'completed': snapshot.completed,
        'snapshot': snapshot.to_dict(),
        **stored_snap,
    }
    # Compatibility alias for older callers that treated the snapshot as the
    # top-level response. Canonical data remains under `snapshot`.
    payload.setdefault('starting_point', snapshot.starting_point)
    payload.setdefault('recommended_phase', snapshot.recommended_starting_phase)
    payload.setdefault('first_next_action', snapshot.first_next_action)
    return jsonify(payload), 200


# ─── GET /api/v1/onboarding/state ────────────────────────────────────────────

@onboarding_v1_bp.route('/onboarding/state', methods=['GET'])
@limiter.limit('60 per hour')
def onboarding_state():
    """
    Return the current onboarding state for the authenticated user.

    Returns:
      {
        completed: bool,
        snapshot: {...} | null,
      }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.onboarding import OnboardingSnapshot

    snapshot = OnboardingSnapshot.query.filter_by(user_id=user.id).first()

    return jsonify({
        'completed': snapshot.completed if snapshot else False,
        'snapshot': snapshot.to_dict() if snapshot else None,
    }), 200


# ---------------------------------------------------------------------------
# GET /api/v1/onboarding/export  — S6-2: First export-ready deliverable
# Initial Venture Orientation Snapshot as a canonical export document.
# ---------------------------------------------------------------------------
@onboarding_v1_bp.route('/onboarding/export', methods=['GET'])
@limiter.limit('30 per hour')
def export_onboarding_snapshot():
    """
    S6-2: Export the Initial Venture Orientation Snapshot as a canonical
    print-ready HTML document.

    Requirements:
      - User must have completed onboarding (snapshot.completed = True).
      - Blockers/evidence gaps are surfaced in the document.
      - Cannot be labeled EXTERNAL_READY if blockers exist.

    Returns: text/html (print-ready) or JSON for programmatic use.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.onboarding import OnboardingSnapshot
    snapshot = OnboardingSnapshot.query.filter_by(
        user_id=user.id, completed=True
    ).order_by(OnboardingSnapshot.id.desc()).first()

    if not snapshot:
        return jsonify({
            'error': 'No completed onboarding snapshot found. Complete onboarding first.',
            'external_ready': False,
        }), 404

    # Pull VentureState for blockers/evidence context
    from src.services.venture_state_service import VentureStateService
    state = VentureStateService().get_or_compute(user.id)
    phase_gates = state.get('phase_gates', {})
    evidence_summary = state.get('evidence_summary', {})

    blockers = []
    for gate_key, gate in phase_gates.items():
        if gate.get('status') == 'BLOCKED':
            for b in (gate.get('blockers') or []):
                blockers.append(f'Phase {gate.get("phase_id", "?")} — {b}')

    evidence_count = evidence_summary.get('total', 0)
    validated_count = evidence_summary.get('validated', 0)
    direct_behavioral = evidence_summary.get('direct_behavioral', 0)

    # S6-1/S6-2 rule: cannot be EXTERNAL_READY while blockers or evidence gaps exist
    # The onboarding snapshot is external-ready when:
    #   1. No blockers exist
    #   2. Phase 1 (self_discovery) is at least DRAFT_COMPLETE OR direct/behavioral evidence exists
    gate_1 = phase_gates.get('self_discovery', {})
    phase_1_done = gate_1.get('status') in ('DRAFT_COMPLETE', 'VALIDATED_COMPLETE')
    external_ready = len(blockers) == 0 and (phase_1_done or direct_behavioral >= 1)

    # Build RiskRecord list from DB
    risk_items = []
    try:
        from src.models.vos_records import RiskRecord
        risks = RiskRecord.query.filter_by(
            user_id=user.id, status='OPEN'
        ).order_by(RiskRecord.severity.desc()).all()
        risk_items = [r.to_dict() for r in risks]
    except Exception:
        pass

    # ── Accept: json format query param ──────────────────────────────────────
    fmt = request.args.get('format', 'html').lower()
    if fmt == 'json':
        return jsonify({
            'deliverable_type': 'INITIAL_VENTURE_ORIENTATION_SNAPSHOT',
            'external_ready': external_ready,
            'status': 'APPROVED' if external_ready else 'DRAFT',
            'blockers': blockers,
            'snapshot': snapshot.to_dict(),
            'evidence_summary': {
                'total': evidence_count,
                'validated': validated_count,
                'direct_behavioral': direct_behavioral,
            },
            'open_risks': risk_items,
        }), 200

    # ── HTML export ──────────────────────────────────────────────────────────
    from datetime import datetime, timezone
    now_str = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    external_label = 'APPROVED — EXTERNAL READY' if external_ready else 'DRAFT — INTERNAL ONLY'
    external_color = '#059669' if external_ready else '#d97706'

    blockers_html = ''
    if blockers:
        items = ''.join(f'<li style="margin:4px 0">{b}</li>' for b in blockers)
        blockers_html = f'''
        <div style="background:#fef2f2;border:1px solid #fca5a5;border-radius:8px;padding:16px;margin-bottom:20px">
          <p style="font-weight:700;color:#dc2626;margin:0 0 8px">⚠ Blockers — resolve before sharing externally</p>
          <ul style="margin:0;padding-left:20px;color:#dc2626;font-size:13px">{items}</ul>
        </div>'''

    risks_html = ''
    if risk_items:
        rows = ''
        for r in risk_items[:5]:
            sev = r.get('severity', 3)
            color = '#dc2626' if sev >= 4 else '#d97706' if sev >= 3 else '#059669'
            rows += f'<tr><td style="padding:6px 8px;color:{color};font-weight:700">{sev}/5</td><td style="padding:6px 8px">{r.get("risk_text","")[:100]}</td><td style="padding:6px 8px;color:#6b7280">{r.get("risk_type","")}</td></tr>'
        risks_html = f'''
        <div style="margin-bottom:20px">
          <p style="font-weight:600;font-size:14px;margin:0 0 8px">Open Risks</p>
          <table style="width:100%;border-collapse:collapse;font-size:13px">
            <thead><tr style="background:#f9fafb"><th style="padding:6px 8px;text-align:left">Severity</th><th style="padding:6px 8px;text-align:left">Risk</th><th style="padding:6px 8px;text-align:left">Type</th></tr></thead>
            <tbody>{rows}</tbody>
          </table>
        </div>'''

    def field(label, value):
        if not value:
            return ''
        return f'''<div style="margin-bottom:14px;padding-bottom:14px;border-bottom:1px solid #e5e7eb">
          <p style="font-size:11px;color:#6b7280;text-transform:uppercase;letter-spacing:0.05em;margin:0 0 4px">{label}</p>
          <p style="margin:0;color:#111827;font-size:14px;line-height:1.6">{value}</p>
        </div>'''

    dnd = snapshot.do_not_do_yet or []
    dnd_html = ''.join(f'<li style="margin:4px 0">{item}</li>' for item in dnd) if dnd else '<li>—</li>'

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>Venture Orientation Snapshot — {user.username}</title>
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
    <h1 style="font-size:22px;font-weight:700;margin:0 0 4px">Initial Venture Orientation Snapshot</h1>
    <p style="font-size:14px;color:#4b5563;margin:0 0 12px">{user.username}</p>
    <span style="font-size:12px;font-weight:700;padding:3px 10px;border-radius:99px;background:{external_color}20;color:{external_color};border:1px solid {external_color}40">{external_label}</span>
  </div>

  {blockers_html}

  <div style="margin-bottom:24px">
    <h2 style="font-size:16px;font-weight:600;margin:0 0 12px;color:#374151">Venture Foundation</h2>
    {field("Venture Stage", snapshot.venture_stage)}
    {field("Problem Statement", snapshot.problem_statement)}
    {field("Target User / Customer", snapshot.target_user)}
    {field("Existing Evidence", snapshot.existing_evidence)}
    {field("Starting Point", snapshot.starting_point)}
  </div>

  <div style="margin-bottom:24px">
    <h2 style="font-size:16px;font-weight:600;margin:0 0 12px;color:#374151">Constraints &amp; Capacity</h2>
    {field("Runway", snapshot.runway_months)}
    {field("Time Available", snapshot.time_per_week)}
    {field("Biggest Risk", snapshot.biggest_risk)}
    {field("Recommended Starting Phase", str(snapshot.recommended_starting_phase))}
  </div>

  <div style="margin-bottom:24px">
    <h2 style="font-size:16px;font-weight:600;margin:0 0 12px;color:#374151">First Next Action</h2>
    <div style="background:#f0fdf4;border:1px solid #bbf7d0;border-radius:8px;padding:14px">
      <p style="margin:0;color:#166534;font-size:14px;font-weight:500">{snapshot.first_next_action or "—"}</p>
    </div>
  </div>

  <div style="margin-bottom:24px">
    <h2 style="font-size:16px;font-weight:600;margin:0 0 12px;color:#374151">What NOT to do yet</h2>
    <ul style="margin:0;padding-left:20px;color:#374151;font-size:14px">{dnd_html}</ul>
  </div>

  {risks_html}

  <div style="margin-bottom:24px">
    <h2 style="font-size:16px;font-weight:600;margin:0 0 12px;color:#374151">Evidence Status</h2>
    <p style="font-size:13px;color:#374151;margin:0">Total evidence items: <strong>{evidence_count}</strong>
    · Validated: <strong>{validated_count}</strong>
    · Direct/Behavioral: <strong>{direct_behavioral}</strong></p>
  </div>

  <div style="margin-top:32px;padding-top:16px;border-top:1px solid #e5e7eb;font-size:11px;color:#9ca3af">
    Exported {now_str} · Changepreneurship Platform · Status: {external_label}
  </div>
</body>
</html>'''

    from flask import make_response
    resp = make_response(html)
    resp.headers['Content-Type'] = 'text/html; charset=utf-8'
    resp.headers['Content-Disposition'] = (
        f'attachment; filename="venture_orientation_snapshot_{user.username}.html"'
    )
    return resp
