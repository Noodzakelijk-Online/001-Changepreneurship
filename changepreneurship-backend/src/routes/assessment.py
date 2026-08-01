import json
import math
from hashlib import sha256
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from werkzeug.exceptions import RequestEntityTooLarge

from src.models.assessment import (
    Assessment,
    AssessmentResponse,
    EntrepreneurProfile,
    db,
    lock_user_rows_for_update,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import authenticated_user_or_ip, limiter

assessment_bp = Blueprint('assessment', __name__)

PHASE_NAMES = {
    'self_discovery': 'Self Discovery',
    'idea_discovery': 'Idea Discovery',
    'market_research': 'Market Research',
    'business_pillars': 'Business Pillars',
    'product_concept_testing': 'Product Concept Testing',
    'business_development': 'Business Development',
    'business_prototype_testing': 'Business Prototype Testing',
}

PHASE_QUESTION_TOTALS = {
    'self_discovery': 7,
    'idea_discovery': 8,
    'market_research': 13,
    'business_pillars': 13,
    'product_concept_testing': 3,
    'business_development': 3,
    'business_prototype_testing': 3,
}

DEFAULT_RESPONSE_PAGE_SIZE = 100
MAX_RESPONSE_PAGE_SIZE = 100
DEFAULT_ASSESSMENT_PAGE_SIZE = len(PHASE_NAMES)
MAX_ASSESSMENT_PAGE_SIZE = len(PHASE_NAMES)
MAX_RESPONSES_PER_ASSESSMENT = 100
MAX_SYNC_RESPONSE_ROWS = sum(PHASE_QUESTION_TOTALS.values())
MAX_QUESTION_TEXT_CHARS = 10_000
MAX_RESPONSE_VALUE_BYTES = 64 * 1024
MAX_ASSESSMENT_METADATA_BYTES = 64 * 1024
MAX_ASSESSMENT_REQUEST_BYTES = 512 * 1024


def _pagination_args(*, default_per_page, max_per_page):
    try:
        page = int(request.args.get('page', 1))
        requested_per_page = int(
            request.args.get(
                'per_page',
                request.args.get('limit', default_per_page),
            )
        )
    except (TypeError, ValueError):
        return None, {'error': 'page and per_page must be positive integers'}

    if page < 1 or requested_per_page < 1:
        return None, {'error': 'page and per_page must be positive integers'}
    return (page, min(requested_per_page, max_per_page)), None


def _pagination_metadata(*, page, per_page, total, returned):
    total_pages = (total + per_page - 1) // per_page
    has_previous = page > 1 and total > 0
    return {
        'page': page,
        'per_page': per_page,
        'total': total,
        'total_pages': total_pages,
        'returned': returned,
        'has_next': page < total_pages,
        'has_prev': has_previous,
        'has_previous': has_previous,
    }


def _json_object():
    request.max_content_length = MAX_ASSESSMENT_REQUEST_BYTES
    if (
        request.content_length is not None
        and request.content_length > MAX_ASSESSMENT_REQUEST_BYTES
    ):
        return None, ({'error': 'Assessment payload is too large'}, 413)
    try:
        if not request.content_length:
            body = request.get_data(cache=True)
            if len(body) >= MAX_ASSESSMENT_REQUEST_BYTES:
                return None, ({'error': 'Assessment payload is too large'}, 413)
        data = request.get_json(silent=True)
    except RequestEntityTooLarge:
        return None, ({'error': 'Assessment payload is too large'}, 413)
    if not isinstance(data, dict):
        return None, ({'error': 'A JSON object is required'}, 400)
    return data, None


def _json_size_error(value, *, field_name, max_bytes):
    try:
        serialized = json.dumps(value, allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        return f'{field_name} must be JSON serializable'
    if len(serialized.encode('utf-8')) > max_bytes:
        return f'{field_name} must not exceed {max_bytes} bytes'
    return None


def _response_value_error(value):
    if isinstance(value, (dict, list)):
        return _json_size_error(
            value,
            field_name='response_value',
            max_bytes=MAX_RESPONSE_VALUE_BYTES,
        )
    try:
        serialized = str(value)
    except (TypeError, ValueError, RecursionError):
        return 'response_value must be JSON serializable'
    if len(serialized.encode('utf-8')) > MAX_RESPONSE_VALUE_BYTES:
        return f'response_value must not exceed {MAX_RESPONSE_VALUE_BYTES} bytes'
    return None


def _response_fields_error(
    *,
    section_id,
    question_id,
    question_text,
    response_type,
    response_value,
):
    fields = (
        ('section_id', section_id, 100),
        ('question_id', question_id, 100),
        ('question_text', question_text, MAX_QUESTION_TEXT_CHARS),
        ('response_type', response_type, 50),
    )
    for name, value, max_chars in fields:
        if not isinstance(value, str) or not value.strip():
            return f'{name} must be a non-empty string'
        if len(value) > max_chars:
            return f'{name} must not exceed {max_chars} characters'
    return _response_value_error(response_value)


def _response_capacity_error(assessment_id, question_ids):
    incoming_ids = set(question_ids)
    if len(incoming_ids) > MAX_RESPONSES_PER_ASSESSMENT:
        return (
            f'An assessment cannot contain more than '
            f'{MAX_RESPONSES_PER_ASSESSMENT} questions'
        )
    existing_ids = set(
        db.session.scalars(
            select(AssessmentResponse.question_id).where(
                AssessmentResponse.assessment_id == assessment_id,
                AssessmentResponse.question_id.in_(incoming_ids),
            )
        ).all()
    )
    existing_count = db.session.scalar(
        select(func.count(AssessmentResponse.id)).where(
            AssessmentResponse.assessment_id == assessment_id
        )
    ) or 0
    if existing_count + len(incoming_ids - existing_ids) > MAX_RESPONSES_PER_ASSESSMENT:
        return (
            f'An assessment cannot contain more than '
            f'{MAX_RESPONSES_PER_ASSESSMENT} questions'
        )
    return None


def _get_or_create_assessment(*, user_id, phase_id, db_session=None):
    session = db.session if db_session is None else db_session
    lock_user_rows_for_update({user_id}, session=session)
    lookup = (
        select(Assessment)
        .where(
            Assessment.user_id == user_id,
            Assessment.phase_id == phase_id,
        )
        .with_for_update()
    )
    assessment = session.scalar(lookup)
    if assessment is not None:
        return assessment

    candidate_values = dict(
        user_id=user_id,
        phase_id=phase_id,
        phase_name=PHASE_NAMES[phase_id],
        started_at=datetime.utcnow(),
    )
    for attempt in range(4):
        candidate = Assessment(**candidate_values)
        try:
            with session.begin_nested():
                session.add(candidate)
                session.flush()
            return candidate
        except IntegrityError:
            # A concurrent first request inserted the durable user/phase row.
            assessment = session.scalar(lookup)
            if assessment is None:
                raise
            return assessment
        except OperationalError as exc:
            if (
                session.get_bind().dialect.name != 'sqlite'
                or 'locked' not in str(exc.orig).lower()
                or attempt == 3
            ):
                raise

            # WAL readers cannot upgrade a stale snapshot to a writer after a
            # concurrent insert. End that snapshot; subsequent attempts insert
            # directly, so the unique constraint resolves creator vs. winner.
            session.rollback()


def recompute_assessment_status(assessment, force_complete=False):
    was_completed = bool(assessment.is_completed)
    response_count = AssessmentResponse.query.filter_by(assessment_id=assessment.id).count()
    total_questions = PHASE_QUESTION_TOTALS.get(assessment.phase_id) or 1
    if force_complete or was_completed:
        # Once completed, do NOT lower progress — edits should not un-complete a phase
        progress = 100.0
    else:
        progress = min(100.0, round((response_count / total_questions) * 100, 2))

    assessment.progress_percentage = progress
    metadata = assessment.get_assessment_data() or {}
    metadata['response_count'] = response_count
    metadata['total_questions'] = total_questions
    metadata['last_synced_at'] = datetime.utcnow().isoformat()
    assessment.set_assessment_data(metadata)

    should_complete = force_complete or was_completed or response_count >= total_questions
    assessment.is_completed = bool(should_complete)
    if should_complete and not assessment.completed_at:
        assessment.completed_at = datetime.utcnow()
    elif not should_complete and not was_completed:
        # Only clear completed_at if it was never completed
        assessment.completed_at = None

    return assessment


def _upsert_assessment_response(
    assessment_id,
    *,
    section_id,
    question_id,
    question_text,
    response_type,
    response_value,
):
    response = AssessmentResponse.query.filter_by(
        assessment_id=assessment_id,
        question_id=question_id,
    ).first()
    if response is None:
        response = AssessmentResponse(
            assessment_id=assessment_id,
            question_id=question_id,
        )
        db.session.add(response)

    response.section_id = section_id
    response.question_text = question_text
    response.response_type = response_type
    response.set_response_value(response_value)
    response.updated_at = datetime.utcnow()
    return response


def _response_page(user_id):
    page_args, error = _pagination_args(
        default_per_page=DEFAULT_RESPONSE_PAGE_SIZE,
        max_per_page=MAX_RESPONSE_PAGE_SIZE,
    )
    if error:
        return None, error
    page, per_page = page_args
    query = db.session.query(
        AssessmentResponse,
        Assessment.phase_name,
    ).join(
        Assessment,
        AssessmentResponse.assessment_id == Assessment.id,
    ).filter(
        Assessment.user_id == user_id,
    )
    total = query.count()
    rows = query.order_by(
        AssessmentResponse.created_at.desc().nullslast(),
        AssessmentResponse.id.desc(),
    ).offset(
        (page - 1) * per_page
    ).limit(
        per_page
    ).all()
    return rows, _pagination_metadata(
        page=page,
        per_page=per_page,
        total=total,
        returned=len(rows),
    )


def normalize_assessment_completion(assessment):
    """
    Keep legacy rows consistent.
    Older flows could leave progress_percentage at 100 while is_completed was
    still false. Gates must treat 100% as completed and persist that truth.
    """
    if not assessment:
        return None
    if assessment.is_completed or (assessment.progress_percentage or 0) >= 100:
        return recompute_assessment_status(assessment, force_complete=True)
    return assessment

# ---------------------------------------------------------------------------
# Pipeline bridge: assessment completion → phase deliverable synthesis
# ---------------------------------------------------------------------------
_PHASE_ID_TO_NUM = {
    'self_discovery':           1,
    'idea_discovery':           2,
    'market_research':          3,
    'business_pillars':         4,
    'product_concept_testing':  5,
    'business_development':     6,
    'business_prototype_testing': 7,
}


def _build_response_map(assessment):
    """Return {question_id: value} dict from AssessmentResponse rows."""
    responses = AssessmentResponse.query.filter_by(assessment_id=assessment.id).all()
    return {r.question_id: r.get_response_value() for r in responses}


def _auto_bridge_pipeline(user_id: int, assessment, db):
    """
    When a new-pipeline assessment phase is marked complete, synthesise the
    corresponding old-pipeline deliverable if none exists yet.

    Currently bridges:
      idea_discovery    → VentureRecord (Phase 2)
      market_research   → MarketValidityReport (Phase 3)
      self_discovery    → FounderReadinessProfile (Phase 1) — handled by POST /phase1/submit

    For phases 4-7 the Phase*Service requires formatted pillar/test data that
    the assessment system doesn't collect in the same structure, so those are
    NOT bridged here — they're bridged by the phase-specific GET report
    endpoints when they exist, or by direct phase submit calls from the UI.

    Returns a small dict describing what was synthesised (for the response body).
    """
    phase_id = assessment.phase_id
    resp_map = _build_response_map(assessment)

    if phase_id == 'idea_discovery':
        return _bridge_phase2(user_id, resp_map, db)

    if phase_id == 'market_research':
        return _bridge_phase3(user_id, assessment, resp_map, db)

    return {'bridged': False, 'reason': f'no_bridge_for_{phase_id}'}


def _bridge_completed_assessment(user_id: int, assessment):
    """Run one bridge after a completed assessment is durable."""
    if not assessment.is_completed:
        return None
    phase_id = assessment.phase_id
    try:
        return _auto_bridge_pipeline(user_id, assessment, db)
    except Exception as exc:
        db.session.rollback()
        current_app.logger.warning(
            "Pipeline bridge failed for user_id=%s phase=%s (error_type=%s)",
            user_id,
            phase_id,
            type(exc).__name__,
        )
        if phase_id == 'market_research':
            # GET is intentionally read-only. The caller keeps Phase 3
            # assessment completion and report creation in one transaction, so
            # this rollback leaves the whole mutation safely retryable.
            raise
        return {'bridged': False, 'reason': 'bridge_failed'}


def _persist_assessment_with_bridge(user_id: int, assessment):
    """
    Persist Phase 3 completion and its required report atomically.

    Other phases preserve their established post-commit bridge behavior.
    """
    if assessment.is_completed and assessment.phase_id == 'market_research':
        bridge_result = _bridge_completed_assessment(user_id, assessment)
        db.session.commit()
        return bridge_result

    db.session.commit()
    return _bridge_completed_assessment(user_id, assessment)


def _bridge_phase2(user_id: int, resp_map: dict, db):
    """
    Create or update a VentureRecord from idea_discovery assessment responses.

    Current frontend QIDs (IdeaDiscoveryAssessment.jsx, problem-identification section):
      'problem-experiences'  → idea_raw + problem_statement
      'problem-observation'  → idea_raw supplement (merged)
      'value-proposition'    → value_proposition
      'target-customer'      → target_user_hypothesis
      'opportunity-criteria' → no VentureRecord field (scoring only)

    Legacy QIDs (kept for backward compat with older assessments in DB):
      'idea-description'     → idea_raw
      'problem-statement'    → problem_statement
      'venture-type'         → venture_type
      'motivation'           → founder_motivation_summary

    T-SOT-4/T-SOT-2: UPSERT — if VentureRecord already exists, fill in any blank
    canonical fields from the assessment. This handles the case where Phase 2 was
    previously bridged with old QIDs that didn't match, leaving fields empty.
    """
    from src.models.venture_record import VENTURE_STATUS_DRAFT, VentureRecord

    # Extract values from response map — try new QIDs first, then legacy aliases
    problem_experiences   = str(resp_map.get('problem-experiences') or resp_map.get('problem_experiences') or '').strip()
    problem_observation   = str(resp_map.get('problem-observation') or resp_map.get('problem_observation') or '').strip()
    # legacy
    idea_description      = str(resp_map.get('idea-description') or resp_map.get('idea_description') or '').strip()
    problem_statement_leg = str(resp_map.get('problem-statement') or resp_map.get('problem_statement') or '').strip()

    # Resolve canonical field values
    # idea_raw: combine problem_experiences + problem_observation for richest description
    idea_raw_parts = [p for p in [problem_experiences, problem_observation, idea_description] if p]
    idea_raw = '\n\n'.join(idea_raw_parts) if idea_raw_parts else ''
    # problem_statement: prefer new 'problem-experiences' over legacy 'problem-statement'
    problem_statement = problem_experiences or problem_statement_leg or idea_raw
    # target_user_hypothesis: 'target-customer' (both old and new same ID)
    target_user = str(resp_map.get('target-customer') or resp_map.get('target_customer') or '').strip()
    # value_proposition: 'value-proposition' (both old and new same ID)
    value_prop = str(resp_map.get('value-proposition') or resp_map.get('value_proposition') or '').strip()
    # venture_type, motivation (legacy)
    venture_type = str(resp_map.get('venture-type') or resp_map.get('venture_type') or 'FOR_PROFIT').strip().upper()
    motivation   = str(resp_map.get('motivation') or '').strip()

    _VALID_TYPES = {'FOR_PROFIT', 'NON_PROFIT', 'SOCIAL_ENTERPRISE', 'COOPERATIVE', 'HYBRID'}
    if venture_type not in _VALID_TYPES:
        venture_type = 'FOR_PROFIT'

    if not idea_raw and not problem_statement:
        return {'bridged': False, 'reason': 'insufficient_data'}

    existing, created = VentureRecord.get_or_create_active(
        user_id,
        version=1,
        status=VENTURE_STATUS_DRAFT,
        idea_raw=idea_raw or problem_statement,
        idea_clarified=idea_raw,
        problem_statement=problem_statement,
        target_user_hypothesis=target_user,
        value_proposition=value_prop,
        venture_type=venture_type,
        founder_motivation_summary=motivation,
    )
    if not created:
        # UPSERT: fill in any blank canonical fields
        updated_fields = []
        if not (existing.idea_raw or '').strip() and idea_raw:
            existing.idea_raw = idea_raw
            updated_fields.append('idea_raw')
        if not (existing.problem_statement or '').strip() and problem_statement:
            existing.problem_statement = problem_statement
            updated_fields.append('problem_statement')
        if not (existing.target_user_hypothesis or '').strip() and target_user:
            existing.target_user_hypothesis = target_user
            updated_fields.append('target_user_hypothesis')
        if not (existing.value_proposition or '').strip() and value_prop:
            existing.value_proposition = value_prop
            updated_fields.append('value_proposition')
        if updated_fields:
            db.session.commit()
            current_app.logger.info(
                'Pipeline bridge: updated VentureRecord %s fields %s for user %s',
                existing.id, updated_fields, user_id,
            )
            return {'bridged': True, 'upserted': True, 'venture_id': existing.id, 'updated_fields': updated_fields}
        return {'bridged': False, 'reason': 'venture_already_exists_and_complete', 'venture_id': existing.id}

    db.session.commit()

    current_app.logger.info(
        "Pipeline bridge: created VentureRecord %s for user %s from idea_discovery assessment",
        existing.id, user_id,
    )
    return {'bridged': True, 'upserted': False, 'venture_id': existing.id}


def _assessment_response_fingerprint(assessment, resp_map: dict) -> str:
    serialized = json.dumps(
        {
            'assessment_id': assessment.id,
            'responses': resp_map,
        },
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=False,
        default=str,
    )
    return sha256(serialized.encode('utf-8')).hexdigest()


def _bridge_phase3(user_id: int, assessment, resp_map: dict, db):
    """Create one Market Validity Report from a completed assessment."""
    from src.models.market_research import MarketValidityReport
    from src.models.venture_record import (
        VENTURE_STATUS_CLARIFIED,
        VENTURE_TYPE_FORPROFIT,
        VentureRecord,
    )
    from src.services.phase3_market_service import Phase3MarketService

    # The active venture is the stable per-user lock row. Holding its lock while
    # checking and inserting the unique report prevents concurrent completion
    # requests from generating the same deliverable twice on PostgreSQL.
    venture, venture_created = VentureRecord.get_or_create_active(
        user_id,
        version=1,
        venture_type=VENTURE_TYPE_FORPROFIT,
        assumptions=[],
        open_questions=[],
        status=VENTURE_STATUS_CLARIFIED,
    )
    response_fingerprint = _assessment_response_fingerprint(
        assessment,
        resp_map,
    )
    existing_report = MarketValidityReport.query.filter_by(
        user_id=user_id,
        venture_id=venture.id,
    ).first()
    if existing_report is not None:
        existing_data = (
            existing_report.report_data
            if isinstance(existing_report.report_data, dict)
            else {}
        )
        source = existing_data.get('_generation_source')
        if not isinstance(source, dict) or source.get('kind') != 'assessment':
            return {
                'bridged': False,
                'reason': 'authoritative_report_already_exists',
                'venture_id': venture.id,
                'report_id': existing_report.id,
            }
        if source.get('response_fingerprint') == response_fingerprint:
            return {
                'bridged': False,
                'reason': 'report_already_current',
                'venture_id': venture.id,
                'report_id': existing_report.id,
            }

    evidence_items = []
    validation_method = str(resp_map.get('customer-validation') or '')
    validation_text = str(resp_map.get('validation-methods') or '')
    if validation_method or validation_text:
        evidence_items.append({
            # These questions ask how the founder *will* validate. A plan is
            # not direct evidence that an interview, payment, or test happened.
            'strength': 'OPINION',
            'evidence_type': 'VALIDATION_PLAN',
            'description': (
                validation_text
                or f'Customer validation via {validation_method}'
            )[:500],
            'source': 'assessment',
        })

    metrics = str(resp_map.get('success-metrics') or '')
    if metrics:
        evidence_items.append({
            'strength': 'OPINION',
            'evidence_type': 'VALIDATION_CRITERIA',
            'description': metrics[:500],
            'source': 'assessment',
        })

    try:
        urgency = int(resp_map.get('problem-urgency') or 5)
    except (TypeError, ValueError):
        urgency = 5
    urgency = max(1, min(10, urgency))
    evidence_items.append({
        'strength': 'OPINION',
        'evidence_type': 'PROBLEM_VALIDATION',
        'description': f'Problem urgency rated {urgency}/10',
        'source': 'assessment',
    })

    journey = str(resp_map.get('customer-journey') or '')
    if journey:
        evidence_items.append({
            'strength': 'OPINION',
            'evidence_type': 'CUSTOMER_JOURNEY_HYPOTHESIS',
            'description': journey[:500],
            'source': 'assessment',
        })

    competitors = []
    competitor_rows = resp_map.get('competitor-identification', [])
    if isinstance(competitor_rows, list):
        for competitor in competitor_rows:
            if not isinstance(competitor, dict):
                continue
            name = str(
                competitor.get('title') or competitor.get('name') or ''
            ).strip()
            if not name:
                continue
            competitors.append({
                'name': name[:200],
                'description': str(
                    competitor.get('description') or ''
                )[:500],
            })

    persona = str(resp_map.get('primary-persona') or '')
    pain_intensity = {
        10: 'CRITICAL',
        9: 'CRITICAL',
        8: 'HIGH',
        7: 'HIGH',
        6: 'MEDIUM',
        5: 'MEDIUM',
    }.get(urgency, 'LOW' if urgency < 4 else 'MEDIUM')
    market_data = {
        'pain_intensity': pain_intensity,
        # Planning answers cannot establish willingness to pay. Only the
        # authoritative Phase 3 evidence/market-data flow may assert it.
        'willingness_to_pay': False,
        'target_segment': persona[:300],
    }

    report_data = Phase3MarketService().generate_market_validity_report(
        venture_record=venture,
        evidence_items=evidence_items,
        competitors=competitors,
        market_data=market_data,
    )
    report_data = dict(report_data)
    report_data['_generation_source'] = {
        'kind': 'assessment',
        'assessment_id': assessment.id,
        'response_fingerprint': response_fingerprint,
    }
    if existing_report is None:
        report = MarketValidityReport(
            user_id=user_id,
            venture_id=venture.id,
            report_data=report_data,
        )
        db.session.add(report)
        refreshed = False
    else:
        existing_report.report_data = report_data
        existing_report.generated_at = datetime.utcnow()
        report = existing_report
        refreshed = True
    db.session.flush()
    return {
        'bridged': True,
        'refreshed': refreshed,
        'venture_created': venture_created,
        'venture_id': venture.id,
        'report_id': report.id,
    }


@assessment_bp.route('/phases', methods=['GET'])
@limiter.limit('60 per minute; 600 per hour', key_func=authenticated_user_or_ip)
def get_assessment_phases():
    """Get all assessment phases with user progress"""
    try:
        user, session, error, status_code = verify_session_token()
        if error:
            return jsonify(error), status_code

        # Define all phases
        phases = [
            {
                'id': 'self_discovery',
                'name': 'Self Discovery',
                'description': 'Understand your entrepreneurial personality and motivations',
                'phase_group': 'Foundation & Strategy',
                'duration': '60-90 minutes',
                'order': 1
            },
            {
                'id': 'idea_discovery',
                'name': 'Idea Discovery',
                'description': 'Transform insights into concrete business opportunities',
                'phase_group': 'Foundation & Strategy',
                'duration': '90-120 minutes',
                'order': 2
            },
            {
                'id': 'market_research',
                'name': 'Market Research',
                'description': 'Validate assumptions and understand competitive dynamics',
                'phase_group': 'Foundation & Strategy',
                'duration': '2-3 weeks',
                'order': 3
            },
            {
                'id': 'business_pillars',
                'name': 'Business Pillars',
                'description': 'Define foundational elements for strategic planning',
                'phase_group': 'Foundation & Strategy',
                'duration': '1-2 weeks',
                'order': 4
            },
            {
                'id': 'product_concept_testing',
                'name': 'Product Concept Testing',
                'description': 'Validate product concepts with real customer feedback',
                'phase_group': 'Implementation & Testing',
                'duration': '2-4 weeks',
                'order': 5
            },
            {
                'id': 'business_development',
                'name': 'Business Development',
                'description': 'Strategic decision-making and resource optimization',
                'phase_group': 'Implementation & Testing',
                'duration': '1-2 weeks',
                'order': 6
            },
            {
                'id': 'business_prototype_testing',
                'name': 'Business Prototype Testing',
                'description': 'Complete business model validation in real market conditions',
                'phase_group': 'Implementation & Testing',
                'duration': '3-6 weeks',
                'order': 7
            }
        ]
        
        # Get user's assessment progress
        user_assessments = Assessment.query.filter_by(user_id=user.id).all()
        assessment_dict = {}
        changed = False
        for assessment in user_assessments:
            before = (
                bool(assessment.is_completed),
                float(assessment.progress_percentage or 0),
                assessment.completed_at,
            )
            normalize_assessment_completion(assessment)
            after = (
                bool(assessment.is_completed),
                float(assessment.progress_percentage or 0),
                assessment.completed_at,
            )
            changed = changed or before != after
            assessment_dict[assessment.phase_id] = assessment
        if changed:
            db.session.commit()
        
        # Add progress information to each phase
        # T-SOT-4: Enrich with canonical status from VentureState (single source of truth)
        # Legacy fields (is_completed, progress_percentage) kept for form-UI compat only.
        # Frontend must NOT use is_completed for product gating — use canonical_status instead.
        try:
            from src.services.canonical_phase_status_adapter import (
                CanonicalPhaseStatusAdapter,
            )
            adapter = CanonicalPhaseStatusAdapter(user.id)
            canonical_loaded = True
        except Exception:
            adapter = None
            canonical_loaded = False

        for phase in phases:
            assessment = assessment_dict.get(phase['id'])
            if assessment:
                phase['started_at'] = assessment.started_at.isoformat() if assessment.started_at else None
                phase['completed_at'] = assessment.completed_at.isoformat() if assessment.completed_at else None
                phase['is_completed'] = assessment.is_completed            # form-level only
                phase['progress_percentage'] = assessment.progress_percentage  # form-level only
                phase['assessment_id'] = assessment.id
                phase['form_completed'] = assessment.is_completed          # explicit alias
                phase['form_progress_percentage'] = assessment.progress_percentage
            else:
                phase['started_at'] = None
                phase['completed_at'] = None
                phase['is_completed'] = False          # form-level only
                phase['progress_percentage'] = 0.0    # form-level only
                phase['assessment_id'] = None
                phase['form_completed'] = False
                phase['form_progress_percentage'] = 0.0

            # Canonical status from VentureState (the platform truth)
            if canonical_loaded and adapter:
                display = adapter.get_phase_progress_display(phase['id'])
                phase['canonical_status'] = display['canonical_status']
                phase['validated_complete'] = display['validated_complete']
                phase['draft_complete'] = display['draft_complete']
                phase['locked'] = display['locked']
                phase['validation_missing'] = display['validation_missing']
            else:
                # Fallback: derive from form fields only (degraded, never use for gating)
                phase['canonical_status'] = None
                phase['validated_complete'] = False
                phase['draft_complete'] = False
                phase['locked'] = False
                phase['validation_missing'] = []
        
        return jsonify({'phases': phases}), 200
        
    except Exception as exc:
        current_app.logger.error(
            "Get phases failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({'error': 'Internal server error'}), 500

@assessment_bp.route('/start/<phase_id>', methods=['POST'])
@limiter.limit('10 per minute; 60 per hour', key_func=authenticated_user_or_ip)
def start_assessment(phase_id):
    """Start or resume an assessment phase"""
    try:
        user, session, error, status_code = verify_session_token()
        if error:
            return jsonify(error), status_code
        
        if phase_id not in PHASE_NAMES:
            return jsonify({'error': 'Invalid phase ID'}), 400

        assessment = _get_or_create_assessment(
            user_id=user.id,
            phase_id=phase_id,
        )
        db.session.commit()
        
        return jsonify({
            'message': f'Assessment {PHASE_NAMES[phase_id]} started',
            'assessment': assessment.to_dict()
        }), 200
        
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(
            "Start assessment failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({'error': 'Internal server error'}), 500

@assessment_bp.route('/<int:assessment_id>/response', methods=['POST'])
@limiter.limit('30 per minute; 600 per hour', key_func=authenticated_user_or_ip)
def save_response(assessment_id):
    """Save assessment response"""
    try:
        user, session, error, status_code = verify_session_token()
        if error:
            return jsonify(error), status_code
        
        data, json_error = _json_object()
        if json_error:
            payload, status = json_error
            return jsonify(payload), status

        lock_user_rows_for_update({user.id})
        # Verify assessment belongs to user
        assessment = Assessment.query.filter_by(
            id=assessment_id,
            user_id=user.id
        ).with_for_update().first()
        
        if not assessment:
            return jsonify({'error': 'Assessment not found'}), 404
        
        section_id = data.get('section_id')
        question_id = data.get('question_id')
        question_text = data.get('question_text')
        response_type = data.get('response_type')
        response_value = data.get('response_value')
        
        validation_error = _response_fields_error(
            section_id=section_id,
            question_id=question_id,
            question_text=question_text,
            response_type=response_type,
            response_value=response_value,
        )
        if validation_error:
            return jsonify({'error': validation_error}), 400

        capacity_error = _response_capacity_error(
            assessment_id,
            [question_id],
        )
        if capacity_error:
            return jsonify({'error': capacity_error}), 400

        _upsert_assessment_response(
            assessment_id=assessment_id,
            section_id=section_id,
            question_id=question_id,
            question_text=question_text,
            response_type=response_type,
            response_value=response_value,
        )
        
        recompute_assessment_status(assessment)
        bridge_result = _persist_assessment_with_bridge(user.id, assessment)
        
        return jsonify({
            'message': 'Response saved successfully',
            'assessment': assessment.to_dict(),
            'bridge': bridge_result,
        }), 200
        
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(
            "Save response failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({'error': 'Internal server error'}), 500

@assessment_bp.route('/<int:assessment_id>/progress', methods=['PUT'])
@limiter.limit('30 per minute; 300 per hour', key_func=authenticated_user_or_ip)
def update_progress(assessment_id):
    """Update assessment progress"""
    try:
        user, session, error, status_code = verify_session_token()
        if error:
            return jsonify(error), status_code
        
        data, json_error = _json_object()
        if json_error:
            payload, status = json_error
            return jsonify(payload), status

        lock_user_rows_for_update({user.id})
        # Verify assessment belongs to user
        assessment = Assessment.query.filter_by(
            id=assessment_id,
            user_id=user.id
        ).with_for_update().first()
        
        if not assessment:
            return jsonify({'error': 'Assessment not found'}), 404
        
        if 'is_completed' in data and not isinstance(data['is_completed'], bool):
            return jsonify({'error': 'is_completed must be a boolean'}), 400
        is_completed = data.get('is_completed', False)
        assessment_data = data.get('assessment_data', {})
        if not isinstance(assessment_data, dict):
            return jsonify({'error': 'assessment_data must be an object'}), 400
        explicit_progress = 'progress_percentage' in data
        progress = None
        if explicit_progress:
            if isinstance(data.get('progress_percentage'), bool):
                return jsonify({
                    'error': 'Invalid progress_percentage. Must be a numeric value.'
                }), 400
            try:
                progress = float(data.get('progress_percentage'))
            except (TypeError, ValueError):
                return jsonify({'error': 'Invalid progress_percentage. Must be a numeric value.'}), 400
            if not math.isfinite(progress):
                return jsonify({
                    'error': 'Invalid progress_percentage. Must be a finite numeric value.'
                }), 400

        if assessment_data:
            existing = assessment.get_assessment_data() or {}
            merged = existing if isinstance(existing, dict) else {}
            merged = {**merged, **assessment_data}
            metadata_error = _json_size_error(
                merged,
                field_name='assessment_data',
                max_bytes=MAX_ASSESSMENT_METADATA_BYTES,
            )
            if metadata_error:
                return jsonify({'error': metadata_error}), 400
            assessment.set_assessment_data(merged)

        if explicit_progress and not is_completed:
            assessment.progress_percentage = max(0.0, min(100.0, progress))
            metadata = assessment.get_assessment_data() or {}
            metadata['last_synced_at'] = datetime.utcnow().isoformat()
            assessment.set_assessment_data(metadata)

            if assessment.progress_percentage >= 100.0:
                assessment.is_completed = True
                if not assessment.completed_at:
                    assessment.completed_at = datetime.utcnow()
        else:
            recompute_assessment_status(assessment, force_complete=bool(is_completed))
        
        bridge_result = _persist_assessment_with_bridge(user.id, assessment)
        
        return jsonify({
            'message': 'Progress updated successfully',
            'assessment': assessment.to_dict(),
            'bridge': bridge_result,
        }), 200
        
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(
            "Update progress failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({'error': 'Internal server error'}), 500

@assessment_bp.route('/<int:assessment_id>/responses', methods=['GET'])
@limiter.limit('60 per minute; 600 per hour', key_func=authenticated_user_or_ip)
def get_responses(assessment_id):
    """Get one deterministic, bounded page of responses for an assessment."""
    try:
        user, session, error, status_code = verify_session_token()
        if error:
            return jsonify(error), status_code
        
        # Verify assessment belongs to user
        assessment = Assessment.query.filter_by(
            id=assessment_id,
            user_id=user.id
        ).first()
        
        if not assessment:
            return jsonify({'error': 'Assessment not found'}), 404

        page_args, pagination_error = _pagination_args(
            default_per_page=DEFAULT_RESPONSE_PAGE_SIZE,
            max_per_page=MAX_RESPONSE_PAGE_SIZE,
        )
        if pagination_error:
            return jsonify(pagination_error), 400
        page, per_page = page_args
        query = AssessmentResponse.query.filter_by(
            assessment_id=assessment_id
        )
        total = query.count()
        responses = query.order_by(
            AssessmentResponse.created_at.asc().nullsfirst(),
            AssessmentResponse.id.asc(),
        ).offset(
            (page - 1) * per_page
        ).limit(
            per_page
        ).all()
        pagination = _pagination_metadata(
            page=page,
            per_page=per_page,
            total=total,
            returned=len(responses),
        )
        return jsonify({
            'assessment': assessment.to_dict(),
            'responses': [response.to_dict() for response in responses],
            'total_responses': total,
            'returned_responses': len(responses),
            'pagination': pagination,
        }), 200
        
    except Exception as exc:
        current_app.logger.error(
            "Get responses failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({'error': 'Internal server error'}), 500

@assessment_bp.route('/profile/update', methods=['PUT'])
@limiter.limit('10 per minute; 120 per hour', key_func=authenticated_user_or_ip)
def update_profile():
    """Update entrepreneur profile with assessment results"""
    try:
        user, session, error, status_code = verify_session_token()
        if error:
            return jsonify(error), status_code
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        profile = EntrepreneurProfile.get_or_create_for_user(user.id)
        
        # Update profile fields
        updatable_fields = [
            'entrepreneur_archetype', 'core_motivation', 'risk_tolerance', 'confidence_level',
            'opportunity_score', 'success_probability'
        ]
        
        for field in updatable_fields:
            if field in data:
                setattr(profile, field, data[field])
        
        # Update JSON fields
        json_fields = [
            'primary_opportunity', 'skills_assessment', 'market_analysis', 'competitive_analysis',
            'target_customers', 'business_model', 'financial_projections', 'go_to_market_strategy',
            'product_concept_results', 'business_development_plan', 'prototype_testing_results',
            'ai_recommendations'
        ]
        
        for field in json_fields:
            if field in data:
                profile.set_json_field(field, data[field])
        
        profile.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'message': 'Profile updated successfully',
            'profile': profile.to_dict()
        }), 200
        
    except Exception as exc:
        current_app.logger.error(
            "Update profile failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({'error': 'Internal server error'}), 500


@assessment_bp.route('/responses/user/<int:user_id>', methods=['GET'])
@limiter.limit('60 per minute; 600 per hour', key_func=authenticated_user_or_ip)
def get_user_responses(user_id):
    """Get all assessment responses for a specific user with question details"""
    try:
        # Authentication check
        user, session, error, status_code = verify_session_token()
        if error:
            return jsonify(error), status_code
        
        # Only allow users to see their own responses (or add admin check)
        if user.id != user_id:
            return jsonify({'error': 'Unauthorized'}), 403
        
        rows, pagination = _response_page(user_id)
        if rows is None:
            return jsonify(pagination), 400
        
        # Format responses with full details
        formatted_responses = []
        for response, phase_name in rows:
            formatted_responses.append({
                'id': response.id,
                'assessment_id': response.assessment_id,
                'phase_id': phase_name,
                'question_id': response.question_id,
                'question_text': response.question_text,
                'response_type': response.response_type,
                'response_value': response.response_value,
                'created_at': response.created_at.isoformat() if response.created_at else None,
                'updated_at': response.updated_at.isoformat() if response.updated_at else None
            })
        
        # Group by phase for easier frontend consumption
        phases_map = {}
        for resp in formatted_responses:
            phase_id = resp['phase_id']
            if phase_id not in phases_map:
                phases_map[phase_id] = []
            phases_map[phase_id].append(resp)
        
        return jsonify({
            'success': True,
            'total_responses': pagination['total'],
            'returned_responses': pagination['returned'],
            'responses': formatted_responses,
            'by_phase': phases_map,
            'pagination': pagination,
        }), 200
        
    except Exception as exc:
        current_app.logger.error(
            "Get user responses failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({'error': 'Internal server error'}), 500


# Compatibility routes for tests
@assessment_bp.route('/<phase_id>/submit', methods=['POST'])
@limiter.limit('10 per minute; 60 per hour', key_func=authenticated_user_or_ip)
def submit_phase_assessment(phase_id):
    """Submit assessment for a specific phase (compatibility route for tests)"""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    
    try:
        if phase_id not in PHASE_NAMES:
            return jsonify({'error': 'Invalid phase ID'}), 400

        data, json_error = _json_object()
        if json_error:
            payload, status = json_error
            return jsonify(payload), status

        responses_data = data.get('responses', {})
        if not isinstance(responses_data, dict):
            return jsonify({'error': 'responses must be an object'}), 400
        if len(responses_data) > MAX_RESPONSES_PER_ASSESSMENT:
            return jsonify({
                'error': (
                    f'An assessment cannot contain more than '
                    f'{MAX_RESPONSES_PER_ASSESSMENT} questions'
                )
            }), 400
        for question_key, answer in responses_data.items():
            validation_error = _response_fields_error(
                section_id='general',
                question_id=question_key,
                question_text=question_key,
                response_type='text',
                response_value=answer,
            )
            if validation_error:
                return jsonify({'error': validation_error}), 400

        assessment = _get_or_create_assessment(
            user_id=user.id,
            phase_id=phase_id,
        )
        capacity_error = _response_capacity_error(
            assessment.id,
            responses_data,
        )
        if capacity_error:
            db.session.rollback()
            return jsonify({'error': capacity_error}), 400

        for question_key, answer in responses_data.items():
            _upsert_assessment_response(
                assessment_id=assessment.id,
                section_id='general',  # Default section
                question_id=str(question_key),
                question_text=str(question_key),
                response_type='text',
                response_value=answer,
            )
        
        recompute_assessment_status(assessment, force_complete=True)
        
        bridge_result = _persist_assessment_with_bridge(user.id, assessment)
        
        return jsonify({
            'success': True,
            'message': f'{phase_id} assessment submitted successfully',
            'assessment_id': assessment.id,
            'bridge': bridge_result,
        }), 201
        
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(
            "Submit assessment failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({'error': 'Internal server error'}), 500


@assessment_bp.route('/responses', methods=['GET'])
@limiter.limit('60 per minute; 600 per hour', key_func=authenticated_user_or_ip)
def get_current_user_responses():
    """Get responses for current authenticated user (compatibility route)"""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    
    try:
        rows, pagination = _response_page(user.id)
        if rows is None:
            return jsonify(pagination), 400
        
        return jsonify({
            'success': True,
            'total_responses': pagination['total'],
            'returned_responses': pagination['returned'],
            'responses': [{
                'id': r.id,
                'question_id': r.question_id,
                'response_value': r.response_value,
                'created_at': r.created_at.isoformat() if r.created_at else None
            } for r, _phase_name in rows],
            'pagination': pagination,
        }), 200
        
    except Exception as exc:
        current_app.logger.error(
            "Get current-user responses failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({'error': 'Internal server error'}), 500


@assessment_bp.route('/<phase_id>/questions', methods=['GET'])
@limiter.limit('60 per minute; 600 per hour', key_func=authenticated_user_or_ip)
def get_phase_questions(phase_id):
    """Return backend assessment question-bank availability for a phase."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    total_questions = PHASE_QUESTION_TOTALS.get(phase_id)
    if total_questions is None:
        return jsonify({
            'success': False,
            'phase_id': phase_id,
            'error': 'Unknown assessment phase',
        }), 404

    return jsonify({
        'success': True,
        'phase_id': phase_id,
        'question_count': total_questions,
        'questions': [],
        'question_source': 'frontend-owned',
        'message': 'Question bank is frontend-owned in the current implementation; backend returns availability metadata only.',
    }), 200

@assessment_bp.route('/sync-all', methods=['GET'])
@limiter.limit('10 per minute; 120 per hour', key_func=authenticated_user_or_ip)
def sync_all_assessments():
    """Return a bounded page of assessments in the frontend compatibility shape."""
    try:
        user, session, error, status_code = verify_session_token()
        if error:
            return jsonify(error), status_code

        page_args, pagination_error = _pagination_args(
            default_per_page=DEFAULT_ASSESSMENT_PAGE_SIZE,
            max_per_page=MAX_ASSESSMENT_PAGE_SIZE,
        )
        if pagination_error:
            return jsonify(pagination_error), 400
        page, per_page = page_args

        assessment_query = Assessment.query.filter_by(
            user_id=user.id
        )
        total_assessments = assessment_query.count()
        completed_assessments = assessment_query.filter(
            Assessment.is_completed.is_(True)
        ).count()
        assessments = assessment_query.order_by(
            Assessment.id.asc()
        ).offset(
            (page - 1) * per_page
        ).limit(
            per_page
        ).all()
        pagination = _pagination_metadata(
            page=page,
            per_page=per_page,
            total=total_assessments,
            returned=len(assessments),
        )
        assessment_ids = [assessment.id for assessment in assessments]
        responses_by_assessment = {assessment_id: [] for assessment_id in assessment_ids}
        response_totals = {assessment_id: 0 for assessment_id in assessment_ids}
        if assessment_ids:
            ranked_responses = db.session.query(
                AssessmentResponse.id.label('response_id'),
                func.count(AssessmentResponse.id).over(
                    partition_by=AssessmentResponse.assessment_id
                ).label('response_total'),
                func.row_number().over(
                    partition_by=AssessmentResponse.assessment_id,
                    order_by=(
                        AssessmentResponse.created_at.asc().nullsfirst(),
                        AssessmentResponse.id.asc(),
                    ),
                ).label('response_rank'),
            ).filter(
                AssessmentResponse.assessment_id.in_(assessment_ids)
            ).subquery()
            response_rows = db.session.query(
                AssessmentResponse,
                ranked_responses.c.response_total,
            ).join(
                ranked_responses,
                AssessmentResponse.id == ranked_responses.c.response_id,
            ).filter(
                ranked_responses.c.response_rank
                <= MAX_RESPONSES_PER_ASSESSMENT
            ).order_by(
                ranked_responses.c.response_rank.asc(),
                AssessmentResponse.assessment_id.asc(),
            ).limit(
                MAX_SYNC_RESPONSE_ROWS
            ).all()
            for response, response_total in response_rows:
                responses_by_assessment[response.assessment_id].append(response)
                response_totals[response.assessment_id] = response_total
        
        # Build assessment data in exact format frontend expects
        assessment_payload = {}
        
        for assessment in assessments:
            responses = responses_by_assessment[assessment.id]
            response_total = response_totals[assessment.id]
            
            # Group responses by section
            sections = {}
            for response in responses:
                section_id = response.section_id or 'general'
                if section_id not in sections:
                    sections[section_id] = []
                sections[section_id].append({
                    'question_id': response.question_id,
                    'question_text': response.question_text,
                    'response_type': response.response_type,
                    'response_value': response.response_value
                })
            
            # Build phase data in frontend format
            assessment_payload[assessment.phase_id] = {
                'assessmentId': assessment.id,
                'phaseId': assessment.phase_id,
                'completed': assessment.is_completed,
                'progress': int(assessment.progress_percentage or 0),
                'startedAt': assessment.started_at.isoformat() if assessment.started_at else None,
                'completedAt': assessment.completed_at.isoformat() if assessment.completed_at else None,
                'responses': sections,
                'responseCount': response_total,
                'returnedResponseCount': len(responses),
                'responsesTruncated': response_total > len(responses),
                'responsesPagination': _pagination_metadata(
                    page=1,
                    per_page=max(1, len(responses)),
                    total=response_total,
                    returned=len(responses),
                ),
            }
        
        return jsonify({
            'success': True,
            'user_id': user.id,
            'username': user.username,
            'assessmentData': assessment_payload,
            'totalAssessments': total_assessments,
            'returnedAssessments': len(assessments),
            'completedAssessments': completed_assessments,
            'pagination': pagination,
        }), 200
        
    except Exception as exc:
        current_app.logger.error(
            "Assessment sync failed (error_type=%s)",
            type(exc).__name__,
        )
        return jsonify({'error': 'Internal server error'}), 500
