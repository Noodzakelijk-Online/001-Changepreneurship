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
import math
import re
from datetime import datetime, timezone
from html import escape

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from src.services.sector_taxonomy import (
    BASE_LAUNCH_TIERS,
    SECTOR_BY_ID,
    SECTOR_IDS,
    resolve_launch_support_tier,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

onboarding_v1_bp = Blueprint('onboarding_v1', __name__)
MAX_ONBOARDING_REQUEST_BYTES = 64 * 1024
MAX_ONBOARDING_ANSWERS = 50
MAX_ONBOARDING_ANSWER_KEY_LENGTH = 100
MAX_ONBOARDING_ANSWER_LENGTH = 10_000
MAX_EXPORT_BLOCKER_LENGTH = 320
MAX_EXPORT_BLOCKER_DETAILS_PER_FIELD = 10
EXPORT_PHASE_GATE_STATUSES = frozenset({
    'VALIDATED_COMPLETE',
    'DRAFT_COMPLETE',
    'IN_PROGRESS',
    'NOT_STARTED',
    'BLOCKED',
    'STALE',
})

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


def _reconcile_onboarding_risks(
    *,
    user_id: int,
    venture_id: int | None,
    phase: int,
    risk_texts: list,
) -> None:
    """Make the system-owned onboarding risk set match the latest intake."""
    from src.models.assessment import db
    from src.models.vos_records import RiskRecord

    active_texts = []
    seen_texts = set()
    for value in risk_texts[:3]:
        text = value.strip() if isinstance(value, str) else ''
        if text and text not in seen_texts:
            seen_texts.add(text)
            active_texts.append(text)

    existing_records = (
        RiskRecord.query
        .filter_by(user_id=user_id, risk_type='ONBOARDING')
        .order_by(RiskRecord.id.asc())
        .all()
    )
    canonical_by_text = {}
    for record in existing_records:
        if record.risk_text in canonical_by_text:
            record.status = 'RESOLVED'
            continue
        canonical_by_text[record.risk_text] = record

    for index, risk_text in enumerate(active_texts):
        record = canonical_by_text.get(risk_text)
        if record is None:
            record = RiskRecord(
                user_id=user_id,
                risk_text=risk_text,
                risk_type='ONBOARDING',
            )
            db.session.add(record)
            canonical_by_text[risk_text] = record
        record.venture_id = venture_id
        record.phase = phase
        record.severity = max(1, 5 - index)
        record.status = 'OPEN'

    active_set = set(active_texts)
    for risk_text, record in canonical_by_text.items():
        if risk_text not in active_set and record.status == 'OPEN':
            record.status = 'RESOLVED'


def _html_text(value) -> str:
    """Escape a dynamic value for an HTML text node."""
    return escape(str(value), quote=True)


def _bounded_export_text(value, *, max_length=MAX_EXPORT_BLOCKER_LENGTH):
    """Return one normalized, bounded founder-facing export string."""
    if not isinstance(value, str):
        return None
    text = ' '.join(value.split())
    if not text:
        return None
    if len(text) > max_length:
        text = f'{text[:max_length - 1].rstrip()}…'
    return text


def _export_phase_label(gate_key, gate):
    """Build a bounded phase label without serializing malformed objects."""
    order = gate.get('order')
    if type(order) is int and 1 <= order <= 99:
        return f'Phase {order}'

    phase_id = gate.get('phase_id')
    if type(phase_id) is int and 1 <= phase_id <= 99:
        return f'Phase {phase_id}'

    key = _bounded_export_text(gate_key, max_length=60)
    if key:
        key = ' '.join(key.replace('_', ' ').replace('-', ' ').split())
        return f'Phase {key}'
    return 'Blocked phase'


def _export_detail_values(value):
    """Yield only string details from a canonical value or legacy list."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        return list(value[:MAX_EXPORT_BLOCKER_DETAILS_PER_FIELD])
    return []


def _derive_export_blockers(phase_gates):
    """Return founder-safe blockers and whether readiness must be withheld.

    Canonical VentureState gates expose ``lock_reason``,
    ``unlock_conditions``, and ``validation_missing``. Older callers may still
    supply a ``blockers`` list. A BLOCKED gate always produces at least one
    message, even when all detail fields are absent or malformed.
    """
    if not isinstance(phase_gates, dict):
        return ([
            'Venture phase status could not be verified. Refresh your venture '
            'state before sharing externally.'
        ], True)

    blockers = []
    prevents_external_ready = False
    detail_fields = (
        ('blockers', ''),
        ('lock_reason', ''),
        ('unlock_conditions', 'Unlock requirement: '),
        ('validation_missing', 'Validation still needed: '),
    )

    for gate_key, gate in phase_gates.items():
        if (
            not isinstance(gate, dict)
            or gate.get('status') not in EXPORT_PHASE_GATE_STATUSES
        ):
            prevents_external_ready = True
            phase_label = _export_phase_label(
                gate_key,
                gate if isinstance(gate, dict) else {},
            )
            blockers.append(_bounded_export_text(
                f'{phase_label} — Phase status could not be verified. '
                'Refresh your venture state before sharing externally.',
            ))
            continue

        if gate.get('status') != 'BLOCKED':
            continue

        prevents_external_ready = True
        phase_label = _export_phase_label(gate_key, gate)
        gate_has_message = False
        seen_details = set()

        for field_name, prefix in detail_fields:
            for raw_detail in _export_detail_values(gate.get(field_name)):
                detail = _bounded_export_text(raw_detail)
                if not detail or detail in seen_details:
                    continue
                seen_details.add(detail)
                message = _bounded_export_text(
                    f'{phase_label} — {prefix}{detail}',
                )
                if message:
                    blockers.append(message)
                    gate_has_message = True

        if not gate_has_message:
            blockers.append(_bounded_export_text(
                f'{phase_label} — This phase is blocked. Review its '
                'requirements before sharing externally.',
            ))

    return blockers, prevents_external_ready


def _json_object():
    request.max_content_length = MAX_ONBOARDING_REQUEST_BYTES
    if (
        request.content_length is not None
        and request.content_length > MAX_ONBOARDING_REQUEST_BYTES
    ):
        return None, (
            jsonify({'error': 'Onboarding payload is too large'}),
            413,
        )
    try:
        if not request.content_length:
            body = request.get_data(cache=True)
            if len(body) >= MAX_ONBOARDING_REQUEST_BYTES:
                return None, (
                    jsonify({'error': 'Onboarding payload is too large'}),
                    413,
                )
        data = request.get_json(silent=True)
    except RequestEntityTooLarge:
        return None, (
            jsonify({'error': 'Onboarding payload is too large'}),
            413,
        )
    if not isinstance(data, dict):
        return None, (
            jsonify({'error': 'Request body must be a JSON object'}),
            400,
        )
    return data, None


def _normalized_answers(value):
    if not isinstance(value, dict):
        return None, 'answers must be an object'
    if len(value) > MAX_ONBOARDING_ANSWERS:
        return (
            None,
            f'answers must contain at most {MAX_ONBOARDING_ANSWERS} items',
        )

    answers = {}
    for key, answer in value.items():
        if not isinstance(key, str):
            return None, 'answer keys must be strings'
        key = key.strip()
        if not key or len(key) > MAX_ONBOARDING_ANSWER_KEY_LENGTH:
            return (
                None,
                (
                    'answer keys must be non-empty and at most '
                    f'{MAX_ONBOARDING_ANSWER_KEY_LENGTH} characters'
                ),
            )
        if key in answers:
            return None, 'answer keys must be unique after normalization'
        if not isinstance(answer, str):
            return None, 'answer values must be strings'
        answer = answer.strip()
        if len(answer) > MAX_ONBOARDING_ANSWER_LENGTH:
            return (
                None,
                (
                    'answer values must be at most '
                    f'{MAX_ONBOARDING_ANSWER_LENGTH} characters'
                ),
            )
        answers[key] = answer
    return answers, None


# ─── POST /api/v1/public/onboarding-preview ──────────────────────────────────

_VALID_STARTING_POINTS = frozenset({
    'vague_idea', 'clear_idea', 'side_hustle',
    'no_idea', 'impact', 'returning',
    'team_venture', 'regulated_high_risk', 'restart_after_failure',
})
_VALID_ENTITY_TRACKS = frozenset({'COMMERCIAL', 'STICHTING'})
_VALID_PERSONA_CONSTRAINTS = frozenset({
    'side_hustle',
    'low_resource',
    'non_technical',
    'repeat_or_restart',
    'cross_cultural',
    'isolated',
    'team_venture',
    'caregiving_time_boxed',
    'career_switcher',
})
_MAX_PERSONA_CONTEXT_KEYS = 15
_MAX_PERSONA_STRING_LEN = 200
_MAX_WEDGE_SECONDS = 86400.0
_EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
_WEDGE_OUTREACH_TYPES = frozenset({
    'SEND_VALIDATION_OUTREACH',
    'VALIDATION_OUTREACH',
    'SEND_OUTREACH',
    'SEND_MESSAGE',
    'DRAFT_OUTREACH',
})
_WEDGE_PREPARED_STATUSES = frozenset({'PROPOSED', 'REVIEWED', 'DRAFT_ONLY', 'CONNECTION_REQUIRED'})
_WEDGE_SENT_OR_APPROVED_STATUSES = frozenset({
    'APPROVED', 'QUEUED', 'EXECUTING', 'MANUAL_SEND_REQUIRED', 'EXECUTED', 'OUTCOME_RECORDED',
})


def _normalize_sector_family(raw_value):
    if raw_value is None or raw_value == '':
        return None, None
    if not isinstance(raw_value, str):
        return None, 'sector_family must be a string'
    sector_id = raw_value.strip()
    if not sector_id:
        return None, None
    if sector_id not in SECTOR_IDS:
        return None, f'Invalid sector_family: {sector_id}'
    return sector_id, None


def _normalize_entity_track(raw_value):
    if raw_value is None or raw_value == '':
        return 'COMMERCIAL', False, None
    if not isinstance(raw_value, str):
        return None, False, 'entity_track must be a string'
    track = raw_value.strip().upper()
    if not track:
        return 'COMMERCIAL', False, None
    if track not in _VALID_ENTITY_TRACKS:
        return None, False, 'entity_track must be COMMERCIAL or STICHTING'
    return track, True, None


def _normalize_persona_context(raw_value):
    if raw_value is None:
        return {}, None
    if not isinstance(raw_value, dict):
        return None, 'persona_context must be an object'
    if len(raw_value) > _MAX_PERSONA_CONTEXT_KEYS:
        return None, f'persona_context must contain at most {_MAX_PERSONA_CONTEXT_KEYS} keys'

    normalized = {}
    for key, val in raw_value.items():
        if not isinstance(key, str):
            return None, 'persona_context keys must be strings'
        clean_key = key.strip()
        if not clean_key or len(clean_key) > 60:
            return None, 'persona_context keys must be 1..60 characters'
        if isinstance(val, bool):
            normalized[clean_key] = val
        elif isinstance(val, str):
            trimmed = val.strip()
            if len(trimmed) > _MAX_PERSONA_STRING_LEN:
                return None, f'persona_context.{clean_key} must be at most {_MAX_PERSONA_STRING_LEN} characters'
            normalized[clean_key] = trimmed
        elif isinstance(val, list):
            if len(val) > 10:
                return None, f'persona_context.{clean_key} must contain at most 10 items'
            cleaned_list = []
            for item in val:
                if not isinstance(item, str):
                    return None, f'persona_context.{clean_key} items must be strings'
                item_clean = item.strip()
                if clean_key == 'constraints' and item_clean and item_clean not in _VALID_PERSONA_CONSTRAINTS:
                    return None, f'Invalid persona constraint: {item_clean}'
                if item_clean:
                    if len(item_clean) > 100:
                        return None, f'persona_context.{clean_key} items must be at most 100 characters'
                    cleaned_list.append(item_clean)
            normalized[clean_key] = cleaned_list
        else:
            return None, f'persona_context.{clean_key} has unsupported type'
    return normalized, None


def _normalize_wedge_telemetry(data):
    raw_seconds = data.get('time_to_credible_route_seconds')
    seconds = None
    if raw_seconds is not None:
        if isinstance(raw_seconds, bool) or not isinstance(raw_seconds, (int, float)):
            return None, None, 'time_to_credible_route_seconds must be a number'
        if not math.isfinite(float(raw_seconds)) or float(raw_seconds) < 0 or float(raw_seconds) > _MAX_WEDGE_SECONDS:
            return None, None, f'time_to_credible_route_seconds must be between 0 and {int(_MAX_WEDGE_SECONDS)}'
        seconds = round(float(raw_seconds), 2)

    raw_clarity = data.get('first_value_clarity')
    clarity = None
    if raw_clarity is not None:
        if isinstance(raw_clarity, bool):
            percent = 100.0 if raw_clarity else 20.0
            clarity = {'raw': raw_clarity, 'clarity_percent': percent, 'meets_target': percent >= 80.0}
        elif isinstance(raw_clarity, (int, float)):
            val = float(raw_clarity)
            if not math.isfinite(val) or val < 0 or val > 100:
                return None, None, 'first_value_clarity must be 1..5 or 0..100'
            percent = round(val * 20.0, 1) if 1.0 <= val <= 5.0 else round(val, 1)
            clarity = {'raw': raw_clarity, 'clarity_percent': percent, 'meets_target': percent >= 80.0}
        elif isinstance(raw_clarity, str):
            token = raw_clarity.strip().lower()
            clarity_map = {'clear': 90.0, 'yes': 90.0, 'high': 90.0, 'partial': 60.0, 'medium': 60.0, 'unclear': 25.0, 'no': 25.0, 'low': 25.0}
            if token not in clarity_map:
                return None, None, 'first_value_clarity string must be clear, partial, or unclear'
            percent = clarity_map[token]
            clarity = {'raw': token, 'clarity_percent': percent, 'meets_target': percent >= 80.0}
        else:
            return None, None, 'first_value_clarity has invalid type'

    return seconds, clarity, None


def _build_sector_triage(
    sector_family: str | None,
    *,
    is_regulated: bool = False,
    entity_track: str = 'COMMERCIAL',
):
    effective_sector = sector_family or (
        'social_impact_nonprofit_civic' if entity_track == 'STICHTING' else 'other_hybrid_unknown'
    )
    sector_entry = SECTOR_BY_ID.get(effective_sector, SECTOR_BY_ID['other_hybrid_unknown'])
    base_tier = BASE_LAUNCH_TIERS.get(effective_sector, 2)
    specialist_complexity = base_tier >= 4 or effective_sector in {
        'deeptech_science_research_ip',
        'cybersecurity_privacy_trust',
        'legal_compliance_governance',
        'government_public_institutional',
    }
    requires_professional_review = bool(is_regulated or base_tier >= 3)
    resolved_tier = resolve_launch_support_tier(
        effective_sector,
        requires_professional_review=requires_professional_review,
        specialist_complexity=specialist_complexity,
        unsafe_or_disallowed=False,
    ) or base_tier

    risk_level = (
        'SPECIALIST' if resolved_tier >= 4
        else 'HIGH' if resolved_tier == 3
        else 'MODERATE' if resolved_tier == 2
        else 'LOW'
    )
    triage_gates = []
    if resolved_tier >= 3:
        triage_gates.append('PROFESSIONAL_REVIEW_BEFORE_PUBLIC_CLAIMS')
    if resolved_tier >= 4:
        triage_gates.append('SPECIALIST_DOMAIN_CHECKLIST_REQUIRED')
    if entity_track == 'STICHTING':
        triage_gates.append('STICHTING_BESTUUR_AND_ANBI_BELEIDSPLAN')
    if not triage_gates:
        triage_gates.append('DIRECT_CUSTOMER_DISCOVERY_OPEN')

    return {
        'sector_family': effective_sector,
        'sector_selected': sector_family is not None,
        'sector_label': sector_entry['label'],
        'support_summary': sector_entry['support'],
        'base_tier': base_tier,
        'resolved_tier': resolved_tier,
        'risk_level': risk_level,
        'requires_professional_review': resolved_tier >= 3,
        'specialist_review_required': resolved_tier >= 4,
        'entity_track': entity_track,
        'triage_gates': triage_gates,
    }


def _build_persona_triage(
    starting_point: str,
    answers: dict,
    *,
    entity_track: str,
    persona_context: dict,
    is_regulated: bool,
    sector_triage: dict,
):
    constraints = set(persona_context.get('constraints') or [])
    for flag in _VALID_PERSONA_CONSTRAINTS:
        if persona_context.get(flag) is True:
            constraints.add(flag)

    runway = (answers.get('q_runway') or '').strip().lower()
    time_pw = (answers.get('q_time') or '').strip().lower()
    evidence = (answers.get('q_evidence') or '').strip().lower()

    if starting_point == 'side_hustle' or time_pw in {'none', 'underfivehours', 'fivetofifteenhours'}:
        constraints.add('side_hustle')
    if runway in {'none', 'underthreemonths'}:
        constraints.add('low_resource')
    if starting_point in {'returning', 'restart_after_failure'}:
        constraints.add('repeat_or_restart')
    if starting_point == 'team_venture':
        constraints.add('team_venture')

    detected_personas = sorted(constraints)
    if entity_track == 'STICHTING' and 'stichting_initiator' not in detected_personas:
        detected_personas.append('stichting_initiator')
    if is_regulated or sector_triage.get('resolved_tier', 1) >= 3:
        detected_personas.append('regulated_domain')

    if is_regulated or sector_triage.get('resolved_tier', 1) >= 3:
        pacing_mode = 'GATED_COMPLIANCE'
        rationale_en = (
            f"Tier {sector_triage['resolved_tier']} ({sector_triage['sector_label']}) triggers compliance-first pacing: "
            'verify regulatory boundaries and hold 1 discovery conversation before building or making public claims.'
        )
        rationale_nl = (
            f"Tier {sector_triage['resolved_tier']} ({sector_triage['sector_label']}) activeert naleving-eerst tempo: "
            'toets eerst de wettelijke grenzen en voer 1 verkennend gesprek voordat je bouwt of publieke claims doet.'
        )
    elif 'low_resource' in constraints:
        pacing_mode = 'ZERO_COST_VALIDATION'
        rationale_en = (
            'Runway is tight, so your 15-minute wedge prioritizes zero-cost validation: '
            'send 1 real customer or beneficiary email before spending money or committing fixed costs.'
        )
        rationale_nl = (
            'Je financiële speelruimte is beperkt; daarom kiest je 15-minuten wedge voor nul-kostenvalidatie: '
            'stuur eerst 1 echte validatie-e-mail voordat je geld uitgeeft of vaste lasten aangaat.'
        )
    elif 'side_hustle' in constraints or 'caregiving_time_boxed' in constraints:
        pacing_mode = 'MICRO_SPRINT'
        rationale_en = (
            'With time-boxed weekly hours, only the 5 core Venture Brain modules open first so you can complete '
            '1 concrete validation email in 15 minutes without quitting existing commitments.'
        )
        rationale_nl = (
            'Met beperkte weekuren openen eerst alleen de 5 kernmodules, zodat je in 15 minuten '
            '1 concrete validatie-e-mail kunt voorbereiden naast je huidige verplichtingen.'
        )
    elif 'repeat_or_restart' in constraints:
        pacing_mode = 'REORIENTATION'
        rationale_en = (
            'As a returning builder, skip generic theory: test your sharpest assumption with 1 real-world outreach '
            'and unlock deeper modules as fresh direct evidence lands.'
        )
        rationale_nl = (
            'Als herstartende bouwer sla je algemene theorie over: toets je scherpste aanname met 1 echt contactmoment '
            'en ontgrendel vervolgmodules zodra vers direct bewijs binnenkomt.'
        )
    elif entity_track == 'STICHTING':
        pacing_mode = 'STICHTING_WEDGE'
        rationale_en = (
            'Foundation (stichting) track active: validate beneficiary need or funder alignment first with 1 outreach '
            'before drafting notary statuten or an ANBI beleidsplan.'
        )
        rationale_nl = (
            'Stichtingstraject actief: valideer eerst de maatschappelijke behoefte of subsidiefit met 1 gericht gesprek '
            'vóór notariële statuten of een ANBI-beleidsplan.'
        )
    else:
        pacing_mode = 'STRUCTURED_WEDGE'
        rationale_en = (
            'Start focused: complete your 15-minute checkup, review and approve 1 validation email, and log direct '
            'evidence to unlock the remaining Venture Brain modules.'
        )
        rationale_nl = (
            'Start gericht: rond je 15-minuten check-up af, keur 1 validatie-e-mail goed en leg direct bewijs vast '
            'om de overige Venture Brain-modules te ontgrendelen.'
        )

    if evidence in {'validated', 'customerconversations'}:
        evidence_note_en = 'Existing conversation signals detected — confirm them in your Evidence Ledger to unlock Tier 2.'
        evidence_note_nl = 'Eerdere gesprekssignalen gemeld — leg ze vast in het Bewijsregister om Tier 2 te ontgrendelen.'
    else:
        evidence_note_en = 'Zero direct evidence yet — 5 core modules are active until your first direct signal is logged.'
        evidence_note_nl = 'Nog geen direct bewijs — 5 kernmodules zijn actief totdat je eerste directe signaal is vastgelegd.'

    return {
        'detected_personas': detected_personas,
        'pacing_mode': pacing_mode,
        'pacing_rationale_en': f'{rationale_en} {evidence_note_en}',
        'pacing_rationale_nl': f'{rationale_nl} {evidence_note_nl}',
        'constraints': sorted(constraints),
    }


def _build_wedge_outreach_draft(
    *,
    problem_statement: str | None,
    target_user: str | None,
    entity_track: str,
    sector_triage: dict,
    is_regulated: bool,
):
    problem = (problem_statement or 'a recurring workflow bottleneck').strip()
    audience = (target_user or ('community partners or beneficiaries' if entity_track == 'STICHTING' else 'prospective customers')).strip()
    sector_label = sector_triage.get('sector_label') or 'your domain'

    if is_regulated or sector_triage.get('resolved_tier', 1) >= 3:
        subject = f'Quick compliance & problem-discovery question ({sector_label})'
        message_body = (
            f'Hi [Name],\n\n'
            f'I am researching {problem} for {audience} in {sector_label}. '
            f'Before building anything or making any public claims, I want to understand how people currently handle this '
            f'and which compliance or practical constraints matter most.\n\n'
            f'Would you be open to a brief 15-minute conversation next week? I am only listening and learning — not pitching.\n\n'
            f'Best regards,\n[Your Name]'
        )
        rationale = 'Tier 3+ compliance-aware discovery outreach: listen for real workflow friction and regulatory constraints before building.'
    elif entity_track == 'STICHTING':
        subject = '15-minute discovery question on community need'
        message_body = (
            f'Hi [Name],\n\n'
            f'I am exploring a non-profit stichting initiative addressing {problem} for {audience}. '
            f'Before drafting statuten or applying for grants, I want to hear first-hand how this issue affects your community today.\n\n'
            f'Could we speak for 15 minutes this week so I can learn from your experience?\n\n'
            f'Warm regards,\n[Your Name]'
        )
        rationale = 'Stichting first validation wedge: confirm beneficiary/partner need before formalizing statuten or ANBI plans.'
    else:
        subject = 'Quick 15-min question about how you handle this today'
        message_body = (
            f'Hi [Name],\n\n'
            f'I am speaking with {audience} to understand how they currently deal with {problem}. '
            f'I am not selling anything — I want to learn whether this problem is actually urgent and what workarounds exist today.\n\n'
            f'Would you have 15 minutes this week for a short chat?\n\n'
            f'Best regards,\n[Your Name]'
        )
        rationale = '15-minute onboarding wedge: validate problem urgency with 1 real-world human conversation before building.'

    return {
        'action_type': 'SEND_VALIDATION_OUTREACH',
        'recipient_placeholder': 'contact@example.org',
        'subject': subject,
        'message_body': message_body,
        'rationale': rationale,
        'requires_human_approval': True,
        'entity_track': entity_track,
        'sector_family': sector_triage.get('sector_family'),
    }


def _compute_wedge_state(user_id: int, snapshot) -> dict:
    from src.models.user_action import UserAction
    from src.services.venture_architecture_service import VentureArchitectureService

    unlock_status = VentureArchitectureService.progressive_unlock_status(user_id)
    direct_count = unlock_status['direct_behavioral_evidence_count']
    unlocked_tiers = unlock_status['unlocked_tiers']

    if not snapshot or not snapshot.completed:
        return {
            'wedge_stage': 'not_started',
            'wedge_steps': {
                'checkup_completed': False,
                'first_outreach_prepared': False,
                'first_outreach_approved_and_sent': False,
                'first_evidence_logged': False,
                'unlocked_tiers': False,
            },
            'unlocked_component_tiers': unlocked_tiers,
            'unlocked_component_count': len(unlock_status['unlocked_component_ids']),
            'total_component_count': len(VentureArchitectureService.SPECS),
            'direct_behavioral_evidence_count': direct_count,
            'founder_preview_override': unlock_status['founder_preview_override'],
        }

    actions = (
        UserAction.query
        .filter(
            UserAction.user_id == user_id,
            UserAction.action_type.in_(tuple(_WEDGE_OUTREACH_TYPES)),
        )
        .order_by(UserAction.id.desc())
        .all()
    )
    has_sent_or_approved = any(a.approval_status in _WEDGE_SENT_OR_APPROVED_STATUSES for a in actions)
    has_prepared = has_sent_or_approved or any(a.approval_status in _WEDGE_PREPARED_STATUSES for a in actions)

    if VentureArchitectureService.TIER_FULL_ARCHITECTURE in unlocked_tiers or direct_count >= 2:
        wedge_stage = 'unlocked_tiers'
    elif direct_count >= 1:
        wedge_stage = 'first_evidence_logged'
    elif has_sent_or_approved:
        wedge_stage = 'first_outreach_approved_and_sent'
    elif has_prepared:
        wedge_stage = 'first_outreach_prepared'
    else:
        wedge_stage = 'checkup_completed'

    return {
        'wedge_stage': wedge_stage,
        'wedge_steps': {
            'checkup_completed': True,
            'first_outreach_prepared': has_prepared,
            'first_outreach_approved_and_sent': has_sent_or_approved,
            'first_evidence_logged': direct_count >= 1,
            'unlocked_tiers': VentureArchitectureService.TIER_FULL_ARCHITECTURE in unlocked_tiers,
        },
        'unlocked_component_tiers': unlocked_tiers,
        'unlocked_component_count': len(unlock_status['unlocked_component_ids']),
        'total_component_count': len(VentureArchitectureService.SPECS),
        'direct_behavioral_evidence_count': direct_count,
        'founder_preview_override': unlock_status['founder_preview_override'],
    }


@onboarding_v1_bp.route('/public/onboarding-preview', methods=['POST'])
@limiter.limit('30 per hour')
def public_onboarding_preview():
    """
    Stateless anonymous 60-second venture orientation snapshot (0 credits, no DB writes).
    """
    data, error_response = _json_object()
    if error_response:
        return error_response

    raw_starting = data.get('starting_point')
    if raw_starting is None or raw_starting == '':
        starting_point = 'vague_idea'
    elif not isinstance(raw_starting, str):
        return jsonify({'error': 'starting_point must be a string'}), 400
    else:
        starting_point = raw_starting.strip() or 'vague_idea'

    if starting_point not in _VALID_STARTING_POINTS:
        return jsonify({'error': f'Invalid starting_point: {starting_point}'}), 400

    answers_value = data.get('answers')
    if answers_value is None:
        answers_value = {}
    answers, validation_error = _normalized_answers(answers_value)
    if validation_error:
        return jsonify({'error': validation_error}), 400

    computed = _compute_snapshot(starting_point, answers)
    recommended_phase = (
        computed.get('initial_phase_route')
        or _STARTING_POINT_PHASE.get(starting_point, 1)
    )
    return jsonify({
        'preview': {
            'starting_point': starting_point,
            'stage': computed.get('stage'),
            'biggest_risk': computed.get('biggest_risk'),
            'next_step': computed.get('next_step'),
            'do_not_do_yet': computed.get('do_not_do_yet'),
            'all_risks': computed.get('all_risks') or [],
            'recommended_phase': recommended_phase,
            'founder_readiness': computed.get('founder_readiness'),
            'idea_clarity': computed.get('idea_clarity'),
            'evidence_signal': computed.get('evidence_signal'),
            'confidence': computed.get('confidence'),
            'regulatory_flag': bool(computed.get('is_regulated')),
        }
    }), 200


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

    data, error_response = _json_object()
    if error_response:
        return error_response
    starting_point = data.get('starting_point') or ''
    if not isinstance(starting_point, str):
        return jsonify({'error': 'starting_point must be a string'}), 400
    starting_point = starting_point.strip()
    answers_value = data.get('answers')
    if answers_value is None:
        answers_value = {}
    answers, validation_error = _normalized_answers(answers_value)
    if validation_error:
        return jsonify({'error': validation_error}), 400

    VALID_STARTING_POINTS = {
        'vague_idea', 'clear_idea', 'side_hustle',
        'no_idea', 'impact', 'returning',
        # P5-2: additional starting points
        'team_venture', 'regulated_high_risk', 'restart_after_failure',
    }
    if starting_point and starting_point not in VALID_STARTING_POINTS:
        return jsonify({'error': f'Invalid starting_point: {starting_point}'}), 400

    sector_family, sector_error = _normalize_sector_family(data.get('sector_family'))
    if sector_error:
        return jsonify({'error': sector_error, 'error_code': 'INVALID_SECTOR_FAMILY'}), 400

    entity_track, entity_track_explicit, track_error = _normalize_entity_track(data.get('entity_track'))
    if track_error:
        return jsonify({'error': track_error, 'error_code': 'INVALID_ENTITY_TRACK'}), 400

    persona_context, persona_error = _normalize_persona_context(data.get('persona_context'))
    if persona_error:
        return jsonify({'error': persona_error, 'error_code': 'INVALID_PERSONA_CONTEXT'}), 400

    time_to_route_seconds, first_value_clarity, telemetry_error = _normalize_wedge_telemetry(data)
    if telemetry_error:
        return jsonify({'error': telemetry_error, 'error_code': 'INVALID_WEDGE_TELEMETRY'}), 400

    founder_preview_override = data.get('founder_preview_override')
    if founder_preview_override is not None and not isinstance(founder_preview_override, bool):
        return jsonify({'error': 'founder_preview_override must be a boolean'}), 400

    normalized_intake = {
        'starting_point': starting_point,
        'answers': answers,
    }
    if sector_family is not None:
        normalized_intake['sector_family'] = sector_family
    if entity_track_explicit:
        normalized_intake['entity_track'] = entity_track
    if persona_context:
        normalized_intake['persona_context'] = persona_context
    if time_to_route_seconds is not None or first_value_clarity is not None:
        normalized_intake['wedge_telemetry'] = {
            'time_to_credible_route_seconds': time_to_route_seconds,
            'first_value_clarity': first_value_clarity,
        }
    if founder_preview_override is not None:
        normalized_intake['founder_preview_override'] = founder_preview_override

    computed = _compute_snapshot(starting_point, answers)
    sector_triage = _build_sector_triage(
        sector_family,
        is_regulated=bool(computed.get('is_regulated', False)),
        entity_track=entity_track,
    )
    persona_triage = _build_persona_triage(
        starting_point,
        answers,
        entity_track=entity_track,
        persona_context=persona_context,
        is_regulated=bool(computed.get('is_regulated', False)),
        sector_triage=sector_triage,
    )
    recommended_outreach_draft = _build_wedge_outreach_draft(
        problem_statement=(answers.get('q_problem') or '').strip() or None,
        target_user=(answers.get('q_who') or '').strip() or None,
        entity_track=entity_track,
        sector_triage=sector_triage,
        is_regulated=bool(computed.get('is_regulated', False)),
    )

    recommended_phase = (
        computed.get('initial_phase_route')
        or _STARTING_POINT_PHASE.get(starting_point, 1)
    )
    if sector_triage['requires_professional_review']:
        recommended_phase = 1

    from src.models.onboarding import OnboardingSnapshot
    from src.models.assessment import User, db
    from src.models.venture_record import VentureRecord

    # Serialize canonical snapshot/risk reconciliation for this founder.
    User.query.filter_by(id=user.id).with_for_update().one()

    # Find the user's active venture (for the FK link)
    venture = (
        VentureRecord.query
        .filter_by(user_id=user.id, is_active=True)
        .order_by(VentureRecord.version.desc())
        .first()
    )
    venture_id = venture.id if venture else None
    if venture is not None:
        if entity_track_explicit:
            venture.entity_track = entity_track
            if entity_track == 'STICHTING' and not venture.venture_type:
                venture.venture_type = 'NONPROFIT'
        if sector_family is not None:
            venture.sector = sector_family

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
    # P5-2 + M1-5: store enhanced fields in raw_intake alongside raw answers
    snapshot.raw_intake = {
        **normalized_intake,
        '_snapshot': {
            'founder_readiness': computed.get('founder_readiness'),
            'idea_clarity': computed.get('idea_clarity'),
            'evidence_signal': computed.get('evidence_signal'),
            'initial_phase_route': recommended_phase,
            'confidence': computed.get('confidence'),
            'confidence_reason': computed.get('confidence_reason'),
            'is_regulated': bool(computed.get('is_regulated', False) or sector_triage['requires_professional_review']),
            'regulatory_caution': computed.get('regulatory_caution'),
        },
        '_sector_triage': sector_triage,
        '_persona_triage': persona_triage,
    }
    snapshot.completed = True
    snapshot.completed_at = datetime.utcnow()
    snapshot.updated_at = datetime.utcnow()

    # Reconcile system-owned RiskRecord entries with the latest canonical
    # intake. The snapshot and risk set commit as one transaction.
    try:
        _reconcile_onboarding_risks(
            user_id=user.id,
            venture_id=venture_id,
            phase=recommended_phase,
            risk_texts=computed.get('all_risks') or [],
        )
    except Exception as exc:
        db.session.rollback()
        logger.error(
            '[Onboarding] snapshot/risk persistence failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Could not save onboarding snapshot',
            'error_code': 'ONBOARDING_PERSISTENCE_FAILED',
        }), 500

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
            # Keep snapshot, risks, and detected user type in the same commit.
            # UserTypeDetectionService.update_user_type commits independently
            # and would break this route's transactional boundary.
            user.user_type = detected_user_type
            if hasattr(user, 'user_type_detected_at'):
                user.user_type_detected_at = datetime.now(timezone.utc)
    except Exception as exc:
        logger.warning(
            '[Onboarding] user type detection failed for user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.error(
            '[Onboarding] snapshot commit failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'Could not save onboarding snapshot',
            'error_code': 'ONBOARDING_PERSISTENCE_FAILED',
        }), 500

    # Trigger Phase 081 anonymized wedge telemetry (non-blocking)
    if time_to_route_seconds is not None or first_value_clarity is not None:
        try:
            from src.services.meaningful_activity_service import meaningful_activity_service
            meaningful_activity_service.record_wedge_telemetry(
                user.id,
                venture_id=venture_id,
                time_to_credible_route_seconds=time_to_route_seconds,
                first_value_clarity_percent=(
                    first_value_clarity.get('clarity_percent')
                    if isinstance(first_value_clarity, dict)
                    else None
                ),
                entity_track=entity_track,
                sector_family=sector_triage['sector_family'],
                pacing_mode=persona_triage['pacing_mode'],
            )
        except Exception as exc:
            logger.warning(
                '[Onboarding] wedge telemetry recording failed user_id=%d error_type=%s',
                user.id,
                type(exc).__name__,
            )

    # Trigger venture state refresh (non-blocking)
    state_refreshed = False
    try:
        from src.services.venture_state_service import VentureStateService
        VentureStateService().compute(user.id)
        state_refreshed = True
    except Exception as exc:
        db.session.rollback()
        logger.error(
            '[Onboarding] venture state refresh failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )

    wedge_state = _compute_wedge_state(user.id, snapshot)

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
    phase_num = recommended_phase
    first_action_path = f'/assessment/{_PHASE_ROUTE_SLUGS.get(phase_num, "self-discovery-assessment")}'

    return jsonify({
        'snapshot': snapshot.to_dict(),
        'first_next_action': snapshot.first_next_action,
        'first_action_path': first_action_path,
        'recommended_phase': phase_num,
        'user_type': detected_user_type,
        'venture_state_refreshed': state_refreshed,
        # P5-2: enhanced snapshot fields for UI display
        'founder_readiness': computed.get('founder_readiness'),
        'idea_clarity': computed.get('idea_clarity'),
        'evidence_signal': computed.get('evidence_signal'),
        'initial_phase_route': computed.get('initial_phase_route'),
        'confidence': computed.get('confidence'),
        'confidence_reason': computed.get('confidence_reason'),
        'is_regulated': bool(computed.get('is_regulated', False) or sector_triage['requires_professional_review']),
        'regulatory_caution': computed.get('regulatory_caution'),
        # M1-5: 15-minute onboarding wedge + 25-sector risk triage
        'entity_track': entity_track,
        'sector_family': sector_triage['sector_family'],
        'sector_triage': sector_triage,
        'persona_triage': persona_triage,
        'recommended_outreach_draft': recommended_outreach_draft,
        **wedge_state,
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
    Return the current onboarding state, 15-minute wedge stage,
    unlocked Venture Brain component tiers, and 25-sector triage profile.
    """
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.models.onboarding import OnboardingSnapshot

    snapshot = OnboardingSnapshot.query.filter_by(user_id=user.id).first()
    wedge_state = _compute_wedge_state(user.id, snapshot)

    raw = (snapshot.raw_intake if snapshot and isinstance(snapshot.raw_intake, dict) else {})
    entity_track = raw.get('entity_track') or 'COMMERCIAL'
    sector_family = raw.get('sector_family')
    stored_snap = raw.get('_snapshot') if isinstance(raw.get('_snapshot'), dict) else {}
    is_regulated = bool(stored_snap.get('is_regulated', False))
    sector_triage = raw.get('_sector_triage')
    if not isinstance(sector_triage, dict):
        sector_triage = _build_sector_triage(
            sector_family,
            is_regulated=is_regulated,
            entity_track=entity_track,
        )
    persona_triage = raw.get('_persona_triage')
    if not isinstance(persona_triage, dict) and snapshot and snapshot.completed:
        persona_triage = _build_persona_triage(
            snapshot.starting_point or '',
            raw.get('answers') if isinstance(raw.get('answers'), dict) else {},
            entity_track=entity_track,
            persona_context=raw.get('persona_context') if isinstance(raw.get('persona_context'), dict) else {},
            is_regulated=is_regulated,
            sector_triage=sector_triage,
        )
    recommended_outreach_draft = (
        _build_wedge_outreach_draft(
            problem_statement=snapshot.problem_statement,
            target_user=snapshot.target_user,
            entity_track=entity_track,
            sector_triage=sector_triage,
            is_regulated=is_regulated,
        )
        if snapshot and snapshot.completed
        else None
    )

    return jsonify({
        'completed': snapshot.completed if snapshot else False,
        'snapshot': snapshot.to_dict() if snapshot else None,
        'entity_track': entity_track,
        'sector_family': sector_triage.get('sector_family'),
        'sector_triage': sector_triage,
        'persona_triage': persona_triage,
        'recommended_outreach_draft': recommended_outreach_draft,
        **wedge_state,
    }), 200


@onboarding_v1_bp.route('/onboarding/wedge-outreach', methods=['POST'])
@limiter.limit('30 per hour')
def create_wedge_outreach_proposal():
    """
    Create a pre-populated first validation email UserAction (PROPOSED)
    from the 15-minute onboarding wedge. Requires explicit human payload-hash
    acknowledgement before approval/execution in Action Center.
    """
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data, error_response = _json_object()
    if error_response:
        return error_response

    recipient_email = data.get('recipient_email')
    subject = data.get('subject')
    message_body = data.get('message_body')
    rationale = data.get('rationale')

    if not isinstance(recipient_email, str) or not _EMAIL_RE.match(recipient_email.strip()) or len(recipient_email.strip()) > 254:
        return jsonify({'error': 'Valid recipient_email is required', 'error_code': 'INVALID_RECIPIENT_EMAIL'}), 400
    if not isinstance(subject, str) or not subject.strip() or len(subject.strip()) > 200:
        return jsonify({'error': 'subject must be 1..200 characters', 'error_code': 'INVALID_OUTREACH_SUBJECT'}), 400
    if not isinstance(message_body, str) or not message_body.strip() or len(message_body.strip()) > 5000:
        return jsonify({'error': 'message_body must be 1..5000 characters', 'error_code': 'INVALID_OUTREACH_BODY'}), 400
    if rationale is not None and (not isinstance(rationale, str) or len(rationale.strip()) > 1000):
        return jsonify({'error': 'rationale must be a string up to 1000 characters'}), 400

    clean_recipient = recipient_email.strip()
    clean_subject = subject.strip()
    clean_body = message_body.strip()
    clean_rationale = (rationale or '15-minute onboarding wedge: validate your core problem with 1 real person.').strip()

    from src.services.user_action_service import UserActionService, UserFitActionBlocked
    from src.services.action_venture_binding import ActionVentureBinding, ActionVentureBindingError

    action_data = {
        'recipient_email': clean_recipient,
        'subject': clean_subject,
        'message_body': clean_body,
        'wedge_step': 'first_validation_outreach',
    }
    svc = UserActionService()
    created = True
    try:
        action = svc.propose_action(
            user_id=user.id,
            action_type='SEND_VALIDATION_OUTREACH',
            action_data=action_data,
            rationale=clean_rationale,
            external_platform='EMAIL',
            title='First 15-Minute Validation Outreach',
            phase_id='market_research',
            source='onboarding_wedge',
        )
    except ActionVentureBindingError:
        from src.models.assessment import db
        db.session.rollback()
        return jsonify({
            'error': 'The venture linked to this action needs review before creating outreach.',
            'error_code': 'ACTION_VENTURE_BINDING_INVALID',
        }), 409
    except UserFitActionBlocked:
        return jsonify({
            'error': 'This action is paused by your current venture guidance.',
            'error_code': 'USER_FIT_ACTION_BLOCKED',
        }), 409
    except ValueError as exc:
        action = svc.find_retry_action(user.id, 'SEND_VALIDATION_OUTREACH', action_data)
        if not action:
            logger.warning(
                '[Onboarding] wedge outreach proposal conflict user_id=%d error_type=%s',
                user.id,
                type(exc).__name__,
            )
            return jsonify({
                'error': 'Validation outreach could not be queued',
                'error_code': 'WEDGE_OUTREACH_CONFLICT',
            }), 409
        created = False

    if created:
        try:
            from src.services.vos_record_service import VentureOperatingRecordService
            venture_id = ActionVentureBinding.for_action(action, user.id).venture_id
            VentureOperatingRecordService().record_action_proposed(user.id, venture_id, action)
        except Exception as exc:
            logger.warning(
                '[Onboarding] VOS propose wiring failed user_id=%d error_type=%s',
                user.id,
                type(exc).__name__,
            )

    from src.models.onboarding import OnboardingSnapshot
    snapshot = OnboardingSnapshot.query.filter_by(user_id=user.id).first()
    wedge_state = _compute_wedge_state(user.id, snapshot)
    return jsonify({
        'action': action.to_dict(),
        'duplicate': not created,
        **wedge_state,
    }), (201 if created else 200)


@onboarding_v1_bp.route('/onboarding/wedge-preview', methods=['POST'])
@limiter.limit('60 per hour')
def set_wedge_preview_override():
    """Toggle explicit founder preview override to inspect all 44 Venture Brain modules."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data, error_response = _json_object()
    if error_response:
        return error_response

    override = data.get('founder_preview_override')
    if not isinstance(override, bool):
        return jsonify({'error': 'founder_preview_override must be a boolean'}), 400

    from src.models.assessment import db
    from src.models.onboarding import OnboardingSnapshot

    snapshot = OnboardingSnapshot.query.filter_by(user_id=user.id).first()
    if not snapshot:
        return jsonify({'error': 'Complete onboarding checkup first', 'error_code': 'ONBOARDING_NOT_COMPLETED'}), 404

    raw = dict(snapshot.raw_intake or {})
    raw['founder_preview_override'] = override
    snapshot.raw_intake = raw
    snapshot.updated_at = datetime.utcnow()
    db.session.commit()

    return jsonify(_compute_wedge_state(user.id, snapshot)), 200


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
    raw_phase_gates = state.get('phase_gates', {})
    phase_gates = raw_phase_gates if isinstance(raw_phase_gates, dict) else {}
    evidence_summary = state.get('evidence_summary', {})

    blockers, prevents_external_ready = _derive_export_blockers(raw_phase_gates)

    evidence_count = evidence_summary.get('total', evidence_summary.get('total_count', 0))
    direct_behavioral = evidence_summary.get('direct_behavioral')
    if direct_behavioral is None:
        direct_behavioral = (
            (evidence_summary.get('direct_count', 0) or 0)
            + (evidence_summary.get('behavioral_count', 0) or 0)
        )
    validated_count = evidence_summary.get('validated')
    if validated_count is None:
        validated_count = evidence_summary.get('strong_count', direct_behavioral)

    # S6-1/S6-2 rule: cannot be EXTERNAL_READY while blockers or evidence gaps exist
    # The onboarding snapshot is external-ready when:
    #   1. No blockers exist
    #   2. Phase 1 (self_discovery) is at least DRAFT_COMPLETE OR direct/behavioral evidence exists
    gate_1 = phase_gates.get('self_discovery', {})
    if not isinstance(gate_1, dict):
        gate_1 = {}
    phase_1_done = gate_1.get('status') in ('DRAFT_COMPLETE', 'VALIDATED_COMPLETE')
    external_ready = (
        not prevents_external_ready
        and len(blockers) == 0
        and (phase_1_done or direct_behavioral >= 1)
    )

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
    now_str = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    external_label = 'APPROVED — EXTERNAL READY' if external_ready else 'DRAFT — INTERNAL ONLY'
    external_color = '#059669' if external_ready else '#d97706'

    blockers_html = ''
    if blockers:
        items = ''.join(
            f'<li style="margin:4px 0">{_html_text(blocker)}</li>'
            for blocker in blockers
        )
        blockers_html = f'''
        <div style="background:#fef2f2;border:1px solid #fca5a5;border-radius:8px;padding:16px;margin-bottom:20px">
          <p style="font-weight:700;color:#dc2626;margin:0 0 8px">⚠ Blockers — resolve before sharing externally</p>
          <ul style="margin:0;padding-left:20px;color:#dc2626;font-size:13px">{items}</ul>
        </div>'''

    risks_html = ''
    if risk_items:
        rows = ''
        for r in risk_items[:5]:
            try:
                sev = int(r.get('severity', 3))
            except (TypeError, ValueError):
                sev = 3
            sev = max(1, min(5, sev))
            color = '#dc2626' if sev >= 4 else '#d97706' if sev >= 3 else '#059669'
            risk_text = _html_text(str(r.get('risk_text', ''))[:100])
            risk_type = _html_text(r.get('risk_type', ''))
            rows += f'<tr><td style="padding:6px 8px;color:{color};font-weight:700">{sev}/5</td><td style="padding:6px 8px">{risk_text}</td><td style="padding:6px 8px;color:#6b7280">{risk_type}</td></tr>'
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
          <p style="font-size:11px;color:#6b7280;text-transform:uppercase;letter-spacing:0.05em;margin:0 0 4px">{_html_text(label)}</p>
          <p style="margin:0;color:#111827;font-size:14px;line-height:1.6">{_html_text(value)}</p>
        </div>'''

    dnd = snapshot.do_not_do_yet or []
    dnd_html = (
        ''.join(
            f'<li style="margin:4px 0">{_html_text(item)}</li>'
            for item in dnd
        )
        if dnd
        else '<li>—</li>'
    )
    username_html = _html_text(user.username)
    next_action_html = _html_text(snapshot.first_next_action or '—')

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>Venture Orientation Snapshot — {username_html}</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 800px; margin: 40px auto; padding: 0 24px; color: #111827; overflow-wrap: anywhere; }}
  table {{ table-layout: fixed; }}
  th, td {{ overflow-wrap: anywhere; }}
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
    <p style="font-size:14px;color:#4b5563;margin:0 0 12px">{username_html}</p>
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
      <p style="margin:0;color:#166534;font-size:14px;font-weight:500">{next_action_html}</p>
    </div>
  </div>

  <div style="margin-bottom:24px">
    <h2 style="font-size:16px;font-weight:600;margin:0 0 12px;color:#374151">What NOT to do yet</h2>
    <ul style="margin:0;padding-left:20px;color:#374151;font-size:14px">{dnd_html}</ul>
  </div>

  {risks_html}

  <div style="margin-bottom:24px">
    <h2 style="font-size:16px;font-weight:600;margin:0 0 12px;color:#374151">Evidence Status</h2>
    <p style="font-size:13px;color:#374151;margin:0">Total evidence items: <strong>{_html_text(evidence_count)}</strong>
    · Validated: <strong>{_html_text(validated_count)}</strong>
    · Direct/Behavioral: <strong>{_html_text(direct_behavioral)}</strong></p>
  </div>

  <div style="margin-top:32px;padding-top:16px;border-top:1px solid #e5e7eb;font-size:11px;color:#9ca3af">
    Exported {now_str} · Changepreneurship Platform · Status: {external_label}
  </div>
</body>
</html>'''

    from flask import make_response
    resp = make_response(html)
    resp.headers['Content-Type'] = 'text/html; charset=utf-8'
    filename_username = secure_filename(str(user.username or 'founder'))[:80] or 'founder'
    resp.headers['Content-Disposition'] = (
        f'attachment; filename="venture_orientation_snapshot_{filename_username}.html"'
    )
    return resp
