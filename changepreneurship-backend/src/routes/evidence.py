"""
Evidence Ledger API — Sprint E3
================================
POST   /api/v1/evidence                  — add evidence item to ledger
GET    /api/v1/evidence                  — list evidence (filterable by phase, strength, type, fresh)
GET    /api/v1/evidence/gaps             — gap analysis: what's missing per phase

Uses EvidenceLedgerEntry (Sprint E1 table) as the authoritative evidence store.
EvidenceItem (legacy Phase 3) is read for gap analysis but not written here.

After any write, triggers VentureStateService.compute() (non-blocking) so the
cached venture state snapshot immediately reflects the new evidence.
"""
import logging
from datetime import date, datetime
from typing import Optional

from flask import Blueprint, request, jsonify

from src.models.assessment import db
from src.models.ecosystem import EvidenceLedgerEntry
from src.services.evidence_analysis_service import (
    EvidenceAnalysisService,
    FRESHNESS_TTL_DAYS,
    DIRECT_STRENGTHS,
)
from src.models.venture_record import VentureRecord, EVIDENCE_STRENGTH_ORDER
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

evidence_bp = Blueprint('evidence', __name__)
_analysis_svc = EvidenceAnalysisService()

# Valid evidence types from CEO backlog
VALID_EVIDENCE_TYPES = {
    'customer_interview', 'market_signal', 'competitor_proof', 'survey',
    'prototype_test', 'revenue_signal', 'mentor_feedback', 'document_upload',
    'external_integration', 'letter_of_intent', 'pilot_result',
    'repeat_purchase', 'referral',
}

VALID_STRENGTHS = set(EVIDENCE_STRENGTH_ORDER)


# ---------------------------------------------------------------------------
# POST /api/v1/evidence
# POST /api/v1/evidence/ledger — compatibility alias used by older UI/tests
# ---------------------------------------------------------------------------
@evidence_bp.route('/evidence', methods=['POST'])
@evidence_bp.route('/evidence/ledger', methods=['POST'])
@limiter.limit('120 per hour')
def add_evidence():
    """
    Add a new evidence item to the ledger.

    Request body:
    {
      "evidence_type": "customer_interview",
      "strength": "DIRECT",
      "description": "30-min call with Maria, confirmed pain point",
      "source_url": "https://calendly.com/...",   // optional
      "collected_at": "2026-05-01",                // optional, ISO date
      "phase": 3                                    // optional, 1-7
    }

    Response:
    {
      "entry": { ...entry fields... },
      "changes_decision": { "would_change": bool, "reason": "..." },
      "strength_feedback": "This is DIRECT evidence — strong enough to unlock Phase 4.",
      "venture_state_refreshed": true
    }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    # --- Validate required fields ---
    # Canonical fields: evidence_type, strength, description.
    # Legacy `/evidence/ledger` callers used entry_type, confidence_level, summary.
    evidence_type = (data.get('evidence_type') or data.get('entry_type') or '').strip().lower()
    evidence_type = {
        'customer_interview': 'customer_interview',
        'customer interview': 'customer_interview',
    }.get(evidence_type, evidence_type)
    strength = (data.get('strength') or data.get('confidence_level') or 'BELIEF').strip().upper()
    strength = {
        'HIGH': 'DIRECT',
        'MEDIUM': 'INDIRECT',
        'LOW': 'BELIEF',
    }.get(strength, strength)
    description = (data.get('description') or data.get('summary') or '').strip()

    if not evidence_type:
        return jsonify({'error': 'evidence_type is required'}), 400
    if evidence_type not in VALID_EVIDENCE_TYPES:
        return jsonify({
            'error': f'Invalid evidence_type. Must be one of: {", ".join(sorted(VALID_EVIDENCE_TYPES))}'
        }), 400
    if strength not in VALID_STRENGTHS:
        return jsonify({
            'error': f'Invalid strength. Must be one of: {", ".join(EVIDENCE_STRENGTH_ORDER)}'
        }), 400
    if not description:
        return jsonify({'error': 'description is required'}), 400
    if len(description) > 2000:
        return jsonify({'error': 'description must be ≤ 2000 characters'}), 400
    if 'externally_validated' in data or 'validated_by' in data:
        return jsonify({
            'error': (
                'Evidence cannot be self-validated. Record its observed '
                'strength as Direct or Behavioral when the source supports it.'
            )
        }), 400

    # --- Optional fields ---
    source_url = (data.get('source_url') or '').strip() or None
    if source_url and len(source_url) > 2000:
        return jsonify({'error': 'source_url must be ≤ 2000 characters'}), 400

    phase = data.get('phase')
    if phase is not None:
        try:
            phase = int(phase)
            if phase not in range(1, 8):
                return jsonify({'error': 'phase must be 1–7'}), 400
        except (TypeError, ValueError):
            return jsonify({'error': 'phase must be an integer 1–7'}), 400

    collected_at = None
    raw_date = data.get('collected_at')
    if raw_date:
        try:
            collected_at = date.fromisoformat(str(raw_date))
        except (ValueError, TypeError):
            return jsonify({'error': 'collected_at must be ISO date (YYYY-MM-DD)'}), 400
        if collected_at > datetime.utcnow().date():
            return jsonify({'error': 'collected_at cannot be in the future'}), 400

    # --- Resolve active venture ---
    venture_id = _active_venture_id(user.id)

    # --- Compute stale_at ---
    try:
        stale_at = _analysis_svc.compute_stale_at(evidence_type, collected_at)
    except (OverflowError, ValueError):
        return jsonify({'error': 'collected_at is outside the supported date range'}), 400

    # --- Create entry ---
    entry = EvidenceLedgerEntry(
        user_id=user.id,
        venture_id=venture_id,
        phase=phase,
        evidence_type=evidence_type,
        strength=strength,
        description=description,
        source_url=source_url,
        collected_at=collected_at,
        stale_at=stale_at,
    )
    db.session.add(entry)
    db.session.commit()

    # --- Analyse decision impact ---
    decision_impact = _analysis_svc.changes_decision(entry.id, user.id)

    # --- Strength feedback message ---
    feedback = _strength_feedback_message(strength, evidence_type)

    # --- Refresh venture state (non-blocking) ---
    try:
        from src.routes.venture_state import trigger_state_refresh
        trigger_state_refresh(user.id)
        state_refreshed = True
    except Exception:
        state_refreshed = False

    # --- S6-1: Write VOS MetricRecord for evidence add event (non-blocking) ---
    try:
        from src.services.vos_record_service import VentureOperatingRecordService
        _vos = VentureOperatingRecordService()
        _vos.record_metric_event(
            user.id,
            venture_id,
            metric_type='EVIDENCE_ADDED',
            metric_value=1.0,
            event_source=strength,
            source_evidence_id=entry.id,
            phase=phase,
        )
    except Exception:
        pass

    # --- S7-1: Compute claim-level impact for this evidence ---
    evidence_impact = None
    try:
        from src.services.evidence_impact_service import EvidenceImpactService
        evidence_impact = EvidenceImpactService().compute_impact(
            evidence_type=evidence_type,
            strength=strength,
            phase=phase,
            description=description,
        )
    except Exception:
        pass

    return jsonify({
        'id': entry.id,
        'entry_type': entry.evidence_type.upper(),
        'evidence_type': entry.evidence_type,
        'strength': entry.strength,
        'description': entry.description,
        'entry': entry.to_dict(),
        'changes_decision': decision_impact,
        'strength_feedback': feedback,
        'venture_state_refreshed': state_refreshed,
        'impact': evidence_impact,
    }), 201


# ---------------------------------------------------------------------------
# GET /api/v1/evidence
# GET /api/v1/evidence/ledger — compatibility alias used by older UI/tests
# ---------------------------------------------------------------------------
@evidence_bp.route('/evidence', methods=['GET'])
@evidence_bp.route('/evidence/ledger', methods=['GET'])
@limiter.limit('300 per hour')
def list_evidence():
    """
    List evidence items from the ledger.

    Query params (all optional):
      phase=3           — filter by phase (1–7)
      strength=DIRECT   — filter by exact strength
      type=customer_interview  — filter by evidence_type
      fresh=true        — only non-stale items
      stale=true        — only stale items
      search=Maria      — search description or evidence type
      sort=newest       — newest (default), oldest, type, or phase
      page=1&per_page=25 — bounded result page (maximum 100 records)

    Response:
    {
      "entries": [...],
      "total": 5,
      "strength_distribution": {...},
      "has_direct": true
    }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    # Load the owner's ledger once, then derive the filtered page, summary, and
    # gap guidance from that immutable request snapshot. This prevents a
    # concurrent validation/addition from producing contradictory rows and
    # counts under PostgreSQL READ COMMITTED.
    owner_entries = EvidenceLedgerEntry.query.filter_by(user_id=user.id).all()
    filtered_entries = list(owner_entries)

    # Filters
    phase_filter = request.args.get('phase')
    if phase_filter:
        try:
            phase_value = int(phase_filter)
            filtered_entries = [entry for entry in filtered_entries if entry.phase == phase_value]
        except ValueError:
            pass

    strength_filter = (request.args.get('strength') or '').upper()
    if strength_filter and strength_filter in VALID_STRENGTHS:
        filtered_entries = [
            entry for entry in filtered_entries if entry.strength == strength_filter
        ]

    type_filter = (request.args.get('type') or '').lower()
    if type_filter and type_filter in VALID_EVIDENCE_TYPES:
        filtered_entries = [
            entry for entry in filtered_entries if entry.evidence_type == type_filter
        ]

    now = datetime.utcnow()
    fresh_filter = request.args.get('fresh', '').lower()
    stale_filter = request.args.get('stale', '').lower()
    if fresh_filter in ('1', 'true'):
        filtered_entries = [
            entry for entry in filtered_entries
            if entry.stale_at is None or entry.stale_at > now
        ]
    elif stale_filter in ('1', 'true'):
        filtered_entries = [
            entry for entry in filtered_entries
            if entry.stale_at is not None and entry.stale_at <= now
        ]

    search = (request.args.get('search') or '').strip()
    if search:
        needle = search[:200].casefold()
        filtered_entries = [
            entry for entry in filtered_entries
            if needle in (entry.description or '').casefold()
            or needle in (entry.evidence_type or '').casefold()
        ]

    sort = request.args.get('sort', 'newest')
    if sort not in {'newest', 'oldest', 'type', 'phase'}:
        sort = 'newest'

    if sort == 'oldest':
        filtered_entries.sort(key=lambda entry: (entry.created_at, entry.id))
    else:
        # Stable secondary ordering: newest first within type/phase groups.
        filtered_entries.sort(
            key=lambda entry: (entry.created_at, entry.id),
            reverse=True,
        )
        if sort == 'type':
            filtered_entries.sort(key=lambda entry: entry.evidence_type or '')
        elif sort == 'phase':
            filtered_entries.sort(
                key=lambda entry: (
                    entry.phase is None,
                    entry.phase if entry.phase is not None else 0,
                )
            )

    try:
        page = max(int(request.args.get('page', 1)), 1)
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = min(max(int(request.args.get('per_page', 25)), 1), 100)
    except (TypeError, ValueError):
        per_page = 25

    total = len(filtered_entries)
    matching_direct_count = sum(
        entry.strength in DIRECT_STRENGTHS and not entry.is_stale
        for entry in filtered_entries
    )
    pages = (total + per_page - 1) // per_page
    # A record can disappear between page requests (for example after
    # validation/deletion). Return the nearest canonical page instead of an
    # empty out-of-range page that hides earlier matching evidence.
    page = min(page, pages) if pages else 1
    offset = (page - 1) * per_page
    entries = filtered_entries[offset:offset + per_page]
    dist = _analysis_svc.strength_distribution(user.id, entries=owner_entries)
    summary = {
        'total': dist['ledger_count'],
        'direct_count': dist['direct_count'],
        'stale_count': sum(
            entry.stale_at is not None and entry.stale_at <= now
            for entry in owner_entries
        ),
        'fresh_count': sum(
            entry.stale_at is None or entry.stale_at > now
            for entry in owner_entries
        ),
        'strength_distribution': dist,
    }
    gaps = _analysis_svc.get_gaps(user.id, entries=owner_entries)

    return jsonify({
        'entries': [e.to_dict() for e in entries],
        'total': total,
        'page': page,
        'per_page': per_page,
        'pages': pages,
        'has_next': page < pages,
        'has_previous': page > 1,
        'sort': sort,
        'matching_direct_count': matching_direct_count,
        'strength_distribution': dist,
        'summary': summary,
        'gaps': gaps,
        'has_direct': dist['has_direct'],
    }), 200


# ---------------------------------------------------------------------------
# GET /api/v1/evidence/gaps
# ---------------------------------------------------------------------------
@evidence_bp.route('/evidence/gaps', methods=['GET'])
@limiter.limit('300 per hour')
def get_evidence_gaps():
    """
    Returns structured gap analysis: what evidence is missing to unblock phases.

    Response:
    {
      "has_gaps": true,
      "gaps_count": 1,
      "strength_distribution": { "BELIEF": 2, "DIRECT": 0, ... },
      "per_phase": [
        {
          "phase": 4,
          "phase_label": "Business Pillars",
          "block_level": "HARD_BLOCK",
          "current_evidence_count": 2,
          "current_direct_count": 0,
          "required_direct": 1,
          "direct_gap": 1,
          "what_counts": "Customer interview, survey, payment, LOI, or pilot",
          "examples": [...]
        }
      ],
      "critical_gap": { ... },
      "recommendation": "Conduct at least 1 customer interview ..."
    }
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        gaps = _analysis_svc.get_gaps(user.id)
        return jsonify(gaps), 200
    except Exception as exc:
        logger.error(
            '[Evidence] gaps failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to compute evidence gaps'}), 500


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _active_venture_id(user_id: int) -> Optional[int]:
    v = (
        VentureRecord.query
        .filter_by(user_id=user_id, is_active=True)
        .order_by(VentureRecord.version.desc())
        .first()
    )
    return v.id if v else None


def _strength_feedback_message(strength: str, evidence_type: str) -> str:
    """Returns a human-readable feedback string for the submitted evidence."""
    ttl = FRESHNESS_TTL_DAYS.get(evidence_type, 180)
    if strength == 'BEHAVIORAL':
        return (
            f'This is BEHAVIORAL evidence — the strongest form. '
            f'It will stay fresh for {ttl} days. '
            'Behavioral signals (payments, repeat usage) carry maximum weight.'
        )
    if strength == 'DIRECT':
        return (
            f'This is DIRECT evidence — strong customer signal. '
            f'It will stay fresh for {ttl} days. '
            'Direct evidence unlocks Phase 4 (Business Pillars).'
        )
    if strength == 'INDIRECT':
        return (
            f'This is INDIRECT evidence — good signal, but not direct customer proof. '
            f'Freshness: {ttl} days. '
            'Consider following up with a direct interview or survey.'
        )
    if strength == 'AI_RESEARCH':
        return (
            'This is AI-generated research — useful for desk research but '
            'does NOT count as direct customer validation. '
            'AI research alone cannot unlock Phase 4.'
        )
    if strength == 'DESK_RESEARCH':
        return (
            f'Secondary research recorded. Freshness: {ttl} days. '
            'Desk research is a starting point — validate it with direct customer contact.'
        )
    if strength == 'OPINION':
        return (
            'An opinion or anecdotal signal has been recorded. '
            'Consider converting this into a formal survey or interview.'
        )
    # BELIEF
    return (
        'Belief or assumption recorded. '
        'This is the weakest evidence type — actively seek to confirm or refute it.'
    )


def _extract_interview_items(raw_notes: str) -> list[dict]:
    """Deterministically extract structured evidence snippets from raw founder interview notes (0 credits)."""
    import re

    behavioral_markers = (
        'paid', 'invoice', 'letter of intent', 'loi', 'signed', 'deposit', 'subscribed',
        'betaald', 'factuur', 'contract', 'pilot gestart', 'aanbetaling',
    )
    direct_markers = (
        'problem', 'pain', 'cost', 'currently', 'workaround', 'spreadsheet', 'excel',
        'every week', 'every day', 'hours', 'manual', 'euro', '€', '$',
        'probleem', 'kosten', 'handmatig', 'uren', 'elke week', 'momenteel', 'uitbesteden',
    )
    revenue_markers = ('revenue', 'paid', 'price', '€', '$', 'budget', 'omzet', 'betaald', 'prijs')
    pilot_markers = ('pilot', 'prototype', 'test', 'trial', 'proef')

    normalized = raw_notes.replace('\r\n', '\n')
    candidates: list[str] = []
    for raw_line in normalized.split('\n'):
        cleaned = re.sub(r'^[\-\*\u2022\d\.\)\s]+', '', raw_line).strip()
        if not cleaned:
            continue
        if len(cleaned) > 360:
            for sentence in re.split(r'(?<=[.!?])\s+', cleaned):
                sent = sentence.strip()
                if len(sent) >= 12:
                    candidates.append(sent)
        elif len(cleaned) >= 12:
            candidates.append(cleaned)

    if not candidates and len(normalized.strip()) >= 20:
        candidates = [normalized.strip()[:360]]

    seen = set()
    extracted: list[dict] = []
    for snippet in candidates:
        key = snippet.lower()
        if key in seen:
            continue
        seen.add(key)
        lowered = snippet.lower()
        if any(m in lowered for m in behavioral_markers):
            strength = 'BEHAVIORAL'
            signal = 'Behavioral payment/commitment signal'
        elif any(m in lowered for m in direct_markers) or '"' in snippet or '“' in snippet:
            strength = 'DIRECT'
            signal = 'Direct observed customer pain / workflow'
        else:
            strength = 'INDIRECT'
            signal = 'Interview observation (validate quantified pain)'

        if any(m in lowered for m in revenue_markers):
            evidence_type = 'revenue_signal'
        elif any(m in lowered for m in pilot_markers):
            evidence_type = 'pilot_result'
        else:
            evidence_type = 'customer_interview'

        extracted.append({
            'evidence_type': evidence_type,
            'strength': strength,
            'description': snippet[:1900],
            'pain_or_signal': signal,
        })
        if len(extracted) >= 10:
            break

    return extracted


@evidence_bp.route('/evidence/extract-notes', methods=['POST'])
@limiter.limit('60 per hour')
def extract_interview_notes():
    """Extract (and optionally persist) structured evidence items from raw interview notes at 0 credit cost."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    raw_notes = data.get('raw_notes')
    if not isinstance(raw_notes, str):
        return jsonify({'error': 'raw_notes must be a string'}), 400
    cleaned_notes = raw_notes.strip()
    if len(cleaned_notes) < 20 or len(cleaned_notes) > 20_000:
        return jsonify({'error': 'raw_notes must be between 20 and 20,000 characters'}), 400

    phase = data.get('phase')
    if phase is not None and phase != '':
        if isinstance(phase, bool) or not isinstance(phase, int) or phase not in range(1, 8):
            return jsonify({'error': 'phase must be an integer 1–7'}), 400
    else:
        phase = 3

    persist = bool(data.get('persist', False))
    items = _extract_interview_items(cleaned_notes)
    persisted_entries = []

    if persist and items:
        venture_id = _active_venture_id(user.id)
        today = date.today()
        for item in items[:5]:
            stale_at = _analysis_svc.compute_stale_at(item['evidence_type'], today)
            entry = EvidenceLedgerEntry(
                user_id=user.id,
                venture_id=venture_id,
                phase=phase,
                evidence_type=item['evidence_type'],
                strength=item['strength'],
                description=item['description'],
                collected_at=today,
                stale_at=stale_at,
                externally_validated=False,
                validated_by=None,
            )
            db.session.add(entry)
            db.session.flush()
            persisted_entries.append(entry.to_dict())
        db.session.commit()

        try:
            from src.routes.venture_state import trigger_state_refresh
            trigger_state_refresh(user.id)
        except Exception:
            logger.warning('[Evidence] state refresh failed after notes extract user_id=%d', user.id)

    return jsonify({
        'items': items,
        'persisted_entries': persisted_entries,
        'credits_charged': 0,
    }), 200
