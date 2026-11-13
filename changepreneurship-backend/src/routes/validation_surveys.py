"""Customer validation micro-surveys — shareable zero-PII problem validation links."""

from __future__ import annotations

import logging
import secrets
from datetime import date

from flask import Blueprint, jsonify, request

from src.models.assessment import db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.startup_growth import ValidationSurveyLink, ValidationSurveyResponse
from src.models.venture_record import VentureRecord
from src.models.vos_records import AssumptionRecord
from src.routes.venture_state import trigger_state_refresh
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

validation_surveys_bp = Blueprint('validation_surveys', __name__)

_VALID_FREQUENCIES = frozenset({'daily', 'weekly', 'monthly', 'rarely', 'never'})
_MAX_RESPONSES_PER_LINK = 500


def _generate_unique_slug() -> str:
    for _ in range(8):
        candidate = secrets.token_urlsafe(9).replace('-', '').replace('_', '').lower()[:12]
        if len(candidate) >= 8 and not ValidationSurveyLink.query.filter_by(slug=candidate).first():
            return candidate
    return secrets.token_hex(6)


@validation_surveys_bp.route('/validation-surveys', methods=['POST'])
@limiter.limit('30 per hour')
def create_validation_survey():
    """Create a shareable public validation micro-survey link for the authenticated founder."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    title = (data.get('title') or '').strip()
    problem_prompt = (data.get('problem_prompt') or '').strip()
    target_segment = (data.get('target_segment') or '').strip() or None
    assumption_id = data.get('assumption_id')

    if len(title) < 3 or len(title) > 200:
        return jsonify({'error': 'title must be between 3 and 200 characters'}), 400
    if len(problem_prompt) < 10 or len(problem_prompt) > 2000:
        return jsonify({'error': 'problem_prompt must be between 10 and 2000 characters'}), 400
    if target_segment and len(target_segment) > 160:
        return jsonify({'error': 'target_segment must be at most 160 characters'}), 400

    resolved_assumption_id = None
    if assumption_id is not None and assumption_id != '':
        if isinstance(assumption_id, bool) or not isinstance(assumption_id, int):
            return jsonify({'error': 'assumption_id must be an integer'}), 400
        assumption = AssumptionRecord.query.filter_by(id=assumption_id, user_id=user.id).first()
        if assumption is None:
            return jsonify({'error': 'Referenced assumption was not found'}), 404
        resolved_assumption_id = assumption.id

    venture = (
        VentureRecord.query
        .filter_by(user_id=user.id, is_active=True)
        .order_by(VentureRecord.version.desc(), VentureRecord.id.desc())
        .first()
    )
    link = ValidationSurveyLink(
        user_id=user.id,
        venture_id=venture.id if venture else None,
        assumption_id=resolved_assumption_id,
        slug=_generate_unique_slug(),
        title=title,
        problem_prompt=problem_prompt,
        target_segment=target_segment,
        is_active=True,
    )
    db.session.add(link)
    db.session.commit()

    return jsonify({'survey': link.to_dict()}), 201


@validation_surveys_bp.route('/validation-surveys', methods=['GET'])
def list_validation_surveys():
    """List validation micro-survey links and recent responses owned by the current founder."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    links = (
        ValidationSurveyLink.query
        .filter_by(user_id=user.id)
        .order_by(ValidationSurveyLink.created_at.desc(), ValidationSurveyLink.id.desc())
        .limit(50)
        .all()
    )
    payload = []
    for link in links:
        responses = (
            ValidationSurveyResponse.query
            .filter_by(survey_link_id=link.id, user_id=user.id)
            .order_by(ValidationSurveyResponse.created_at.desc(), ValidationSurveyResponse.id.desc())
            .limit(10)
            .all()
        )
        entry = link.to_dict()
        entry['recent_responses'] = [r.to_dict() for r in responses]
        payload.append(entry)

    return jsonify({'surveys': payload}), 200


@validation_surveys_bp.route('/validation-surveys/<int:survey_id>', methods=['PATCH'])
@limiter.limit('60 per hour')
def update_validation_survey(survey_id: int):
    """Enable or pause a founder's validation micro-survey link."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get('is_active'), bool):
        return jsonify({'error': 'is_active boolean is required'}), 400

    link = ValidationSurveyLink.query.filter_by(id=survey_id, user_id=user.id).first()
    if link is None:
        return jsonify({'error': 'Validation survey not found'}), 404

    link.is_active = data['is_active']
    db.session.commit()
    return jsonify({'survey': link.to_dict()}), 200


@validation_surveys_bp.route('/public/validation-surveys/<slug>', methods=['GET'])
@limiter.limit('120 per hour')
def get_public_validation_survey(slug: str):
    """Return safe public metadata for an active validation micro-survey link."""
    clean_slug = (slug or '').strip().lower()
    link = ValidationSurveyLink.query.filter_by(slug=clean_slug, is_active=True).first()
    if link is None:
        return jsonify({'error': 'Validation survey link is inactive or not found'}), 404

    return jsonify({
        'survey': {
            'slug': link.slug,
            'title': link.title,
            'problem_prompt': link.problem_prompt,
            'target_segment': link.target_segment,
        }
    }), 200


@validation_surveys_bp.route('/public/validation-surveys/<slug>/respond', methods=['POST'])
@limiter.limit('20 per hour')
def submit_public_validation_survey(slug: str):
    """Accept an anonymous customer response and convert it directly into founder EvidenceLedgerEntry."""
    clean_slug = (slug or '').strip().lower()
    link = ValidationSurveyLink.query.filter_by(slug=clean_slug, is_active=True).first()
    if link is None:
        return jsonify({'error': 'Validation survey link is inactive or not found'}), 404

    if (link.response_count or 0) >= _MAX_RESPONSES_PER_LINK:
        return jsonify({'error': 'This validation survey has reached its response limit'}), 429

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    pain_severity = data.get('pain_severity')
    if isinstance(pain_severity, bool) or not isinstance(pain_severity, int) or pain_severity < 1 or pain_severity > 5:
        return jsonify({'error': 'pain_severity must be an integer between 1 and 5'}), 400

    problem_frequency = (data.get('problem_frequency') or '').strip().lower()
    if problem_frequency not in _VALID_FREQUENCIES:
        return jsonify({'error': 'problem_frequency must be one of daily, weekly, monthly, rarely, never'}), 400

    current_workaround = (data.get('current_workaround') or '').strip() or None
    if current_workaround and len(current_workaround) > 500:
        return jsonify({'error': 'current_workaround must be at most 500 characters'}), 400

    open_feedback = (data.get('open_feedback') or '').strip()
    if len(open_feedback) < 5 or len(open_feedback) > 1500:
        return jsonify({'error': 'open_feedback must be between 5 and 1500 characters'}), 400

    would_try_solution = data.get('would_try_solution', False)
    if not isinstance(would_try_solution, bool):
        return jsonify({'error': 'would_try_solution must be a boolean'}), 400

    strength = 'DIRECT' if (pain_severity >= 4 or len(open_feedback) >= 40) else 'INDIRECT'
    workaround_part = f' Workaround: {current_workaround}.' if current_workaround else ''
    try_part = ' Would try solution: Yes.' if would_try_solution else ' Would try solution: No.'
    summary = (
        f'[Micro-survey "{link.title}"] Pain {pain_severity}/5 ({problem_frequency}).'
        f'{workaround_part}{try_part} Feedback: {open_feedback}'
    )[:1900]

    evidence_entry = EvidenceLedgerEntry(
        user_id=link.user_id,
        venture_id=link.venture_id,
        phase=3,
        evidence_type='survey',
        strength=strength,
        description=summary,
        collected_at=date.today(),
        externally_validated=False,
        validated_by=None,
    )
    db.session.add(evidence_entry)
    db.session.flush()

    response_row = ValidationSurveyResponse(
        survey_link_id=link.id,
        user_id=link.user_id,
        pain_severity=pain_severity,
        problem_frequency=problem_frequency,
        current_workaround=current_workaround,
        open_feedback=open_feedback,
        would_try_solution=would_try_solution,
        evidence_entry_id=evidence_entry.id,
    )
    db.session.add(response_row)
    link.response_count = (link.response_count or 0) + 1

    if link.assumption_id is not None:
        assumption = AssumptionRecord.query.filter_by(id=link.assumption_id, user_id=link.user_id).first()
        if assumption is not None:
            updated_ids = list(assumption.evidence_ids or []) + [evidence_entry.id]
            assumption.evidence_ids = updated_ids
            assumption.provenance = 'EVIDENCE'
            if assumption.assumption_type in ('HYPOTHESIS', 'USER_BELIEF', 'AI_RESEARCH', 'DESK_RESEARCH'):
                assumption.assumption_type = 'PARTIAL_VALIDATION' if len(updated_ids) >= 3 else 'WEAK_SIGNAL'
            elif assumption.assumption_type == 'WEAK_SIGNAL' and len(updated_ids) >= 3:
                assumption.assumption_type = 'PARTIAL_VALIDATION'
            if assumption.status == 'UNTESTED':
                assumption.status = 'TESTED'

    db.session.commit()

    try:
        trigger_state_refresh(link.user_id)
    except Exception:
        logger.warning('[ValidationSurveys] state refresh failed user_id=%d', link.user_id)

    return jsonify({'submitted': True, 'evidence_recorded': True}), 201
