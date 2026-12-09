"""
Post-Journey API — P0 + M1-4 Handover Boundary
==============================================
Endpoints:
  GET  /api/v1/post-journey/decision          — post-journey status and operating mode decision
  GET  /api/v1/post-journey/roadmap           — 30/60/90-day roadmap for the recommended mode
  GET  /api/v1/post-journey/export-package    — full export bundle (P7 of plan)
  GET  /api/v1/post-journey/modes             — list of all available operating modes
  GET  /api/v1/post-journey/launch-readiness  — 0-credit launch-readiness certification gate
  GET  /api/v1/post-journey/handover-bundle   — 0-credit Day-1 Handover Bundle for 019-FAB (json|csv|pdf)

CEO §2.4: Completion is a graduation into an operating mode, not a dead end.
"""
import logging

from flask import Blueprint, jsonify, make_response, request

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.public_error import public_error_message

logger = logging.getLogger(__name__)

post_journey_bp = Blueprint('post_journey', __name__)

# ---------------------------------------------------------------------------
# GET /api/v1/post-journey/decision
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/decision', methods=['GET'])
@limiter.limit('120 per hour')
def get_post_journey_decision():
    """
    Returns post-journey graduation status, recommended operating mode,
    and next responsible action.

    200 response when journey is post-journey.
    200 with journey_stage=IN_PROGRESS when phases not complete.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.services.post_journey_decision_service import PostJourneyDecisionService
        decision = PostJourneyDecisionService().compute(user.id)
        return jsonify(decision), 200
    except Exception as exc:
        logger.error(
            '[PostJourney] decision failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'post_journey_decision_failed'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/post-journey/roadmap?mode=operations
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/roadmap', methods=['GET'])
@limiter.limit('600 per hour')
def get_post_journey_roadmap():
    """
    Returns 30/60/90-day roadmap for a given operating mode.
    Query param: mode (default: from decision service)
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    mode_id = request.args.get('mode', None)

    try:
        # Get decision to determine mode if not specified
        from src.services.post_journey_decision_service import PostJourneyDecisionService
        from src.services.post_journey_roadmap_service import PostJourneyRoadmapService
        from src.services.venture_state_service import VentureStateService

        state = VentureStateService().get_or_compute(user.id)
        decision_service = PostJourneyDecisionService()
        decision = decision_service.compute(user.id, state=state)
        phase7_report = decision.get('business_prototype_test_report') or decision_service.get_phase7_report(user.id)

        if mode_id is None:
            mode_id = decision.get('recommended_mode', 'operations')

        roadmap = PostJourneyRoadmapService().build(
            user_id=user.id,
            mode_id=mode_id,
            state=state,
            phase7_report=phase7_report,
        )

        return jsonify({
            'decision_summary': {
                'graduation_status':  decision.get('graduation_status'),
                'graduation_label':   decision.get('graduation_label'),
                'recommended_mode':   decision.get('recommended_mode'),
                'mode_label':         decision.get('mode_label'),
                'phase7_decision':    decision.get('phase7_decision'),
            },
            'roadmap': roadmap,
        }), 200
    except Exception as exc:
        logger.error(
            '[PostJourney] roadmap failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'post_journey_roadmap_failed'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/post-journey/modes
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/modes', methods=['GET'])
@limiter.limit('120 per hour')
def get_post_journey_modes():
    """
    Returns the full list of operating modes a graduated founder can switch into.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.services.post_journey_decision_service import (
        _STATUS_TO_MODE, GRADUATION_STATUS_LABELS
    )

    modes = [
        {
            'mode_id': v['mode_id'],
            'mode_label': v['mode_label'],
            'description': v['description'],
            'primary_url': v['primary_url'],
        }
        for v in _STATUS_TO_MODE.values()
    ]

    # Deduplicate by mode_id (some statuses share a mode)
    seen = set()
    unique_modes = []
    for m in modes:
        if m['mode_id'] not in seen:
            seen.add(m['mode_id'])
            unique_modes.append(m)

    return jsonify({'modes': unique_modes}), 200


# ---------------------------------------------------------------------------
# GET /api/v1/post-journey/export-package
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/export-package', methods=['GET'])
@limiter.limit('20 per hour')
def get_export_package():
    """
    P7: Returns a complete export bundle containing:
      - venture_summary
      - phase_gates summary
      - phase 7 report
      - post-journey decision
      - roadmap
      - founder matrix
      - evidence summary
      - deliverables summary

    Intended for: mentor sharing, board prep, investor review.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.services.venture_state_service import VentureStateService
        from src.services.post_journey_decision_service import PostJourneyDecisionService
        from src.services.post_journey_roadmap_service import PostJourneyRoadmapService

        state = VentureStateService().get_or_compute(user.id)
        decision_service = PostJourneyDecisionService()
        decision = decision_service.compute(user.id, state=state)
        mode_id = decision.get('recommended_mode', 'operations')
        phase7_report = decision.get('business_prototype_test_report') or decision_service.get_phase7_report(user.id)
        roadmap = PostJourneyRoadmapService().build(user.id, mode_id, state=state, phase7_report=phase7_report)

        # Build clean phase gates summary for export
        phase_gates = state.get('phase_gates', {})
        gates_summary = {
            pid: {
                'name': g.get('name'),
                'status': g.get('status'),
                'validated': g.get('validated'),
                'completed_at': g.get('completed_at'),
            }
            for pid, g in phase_gates.items()
        }

        # Deliverables summary with export readiness labels.
        deliverables = {
            dk: {
                'exists': dv.get('exists'),
                'status': dv.get('effective_status') or dv.get('status'),
                'confidence_score': dv.get('confidence_score'),
                'readiness_label': _artifact_readiness(dv, state, decision),
            }
            for dk, dv in (state.get('deliverables') or {}).items()
        }
        artifacts = _build_export_artifacts(state, decision, roadmap, phase7_report, deliverables)

        founder_matrix = state.get('founder_matrix', {})
        founder_matrix_summary = {
            'primary_overlay': founder_matrix.get('primary_overlay'),
            'confidence': founder_matrix.get('confidence'),
            'recommended_route': founder_matrix.get('recommended_route'),
            'operating_recommendation': founder_matrix.get('operating_recommendation'),
            'overlay_details': founder_matrix.get('overlay_details'),
        }

        from datetime import datetime
        return jsonify({
            'export_type': 'post_journey_package',
            'generated_at': datetime.utcnow().isoformat(),
            'user_id': user.id,
            'venture_summary': state.get('venture_summary'),
            'phase_gates_summary': gates_summary,
            'validated_count': state.get('validated_complete_count', 0),
            'evidence_summary': state.get('evidence_summary'),
            'deliverables_summary': deliverables,
            'artifacts': artifacts,
            'business_prototype_test_report': phase7_report,
            'export_readiness': _export_readiness(artifacts),
            'founder_matrix_summary': founder_matrix_summary,
            'post_journey_decision': decision,
            'roadmap': roadmap,
            'source_version': state.get('source_version'),
        }), 200

    except Exception as exc:
        logger.error(
            '[PostJourney] export-package failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'export_package_failed'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/post-journey/launch-readiness  (M1-4 / [FEAT-VOS-03])
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/launch-readiness', methods=['GET'])
@limiter.limit('120 per hour')
def get_launch_readiness():
    """Evaluate 0-credit Launch-Readiness Certification Gate (LAUNCH_READY vs BLOCKED)."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.services.launch_handover_service import (
        LaunchHandoverService,
        OutOfScopePostLaunchError,
        validate_prelaunch_scope,
    )
    from src.services.stichting_anbi_service import (
        STICHTING_VALIDATION_ERRORS,
        normalize_entity_track,
        normalize_legal_form,
    )

    try:
        validate_prelaunch_scope(
            operation=request.args.get('operation'),
            scope=request.args.get('scope'),
        )
    except OutOfScopePostLaunchError as exc:
        logger.info('[PostJourney] out-of-scope post-launch request user_id=%d', user.id)
        return jsonify(exc.to_dict()), 422

    try:
        raw_legal_form = request.args.get('legal_form')
        raw_entity_track = request.args.get('entity_track')
        norm_form = normalize_legal_form(raw_legal_form) if raw_legal_form else None
        norm_track = normalize_entity_track(raw_entity_track, norm_form) if (raw_entity_track or norm_form) else None
    except ValueError as exc:
        return jsonify({
            'error': public_error_message(
                exc,
                STICHTING_VALIDATION_ERRORS,
                'Invalid entity_track or legal_form parameter',
            ),
            'error_code': 'INVALID_ENTITY_PARAMETERS',
        }), 400

    try:
        result = LaunchHandoverService().evaluate_launch_readiness(
            user.id,
            entity_track=norm_track,
            legal_form=norm_form,
        )
        return jsonify(result), 200
    except Exception as exc:
        logger.error(
            '[PostJourney] launch-readiness failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'launch_readiness_failed'}), 500


# ---------------------------------------------------------------------------
# GET /api/v1/post-journey/handover-bundle  (M1-4 / 019-FAB)
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/handover-bundle', methods=['GET'])
@limiter.limit('30 per hour')
def get_handover_bundle():
    """Export 0-credit Day-1 Handover Bundle (json|csv|pdf) for 019-FAB import."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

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
        logger.info('[PostJourney] out-of-scope handover request user_id=%d', user.id)
        return jsonify(exc.to_dict()), 422

    output_format = (request.args.get('format') or 'json').strip().lower()
    if output_format not in {'json', 'csv', 'pdf'}:
        return jsonify({
            'error': 'Unsupported handover format. Choose json, csv, or pdf.',
            'error_code': 'INVALID_HANDOVER_FORMAT',
        }), 400

    try:
        svc = LaunchHandoverService()
        bundle = svc.build_handover_bundle(user.id)
    except Exception as exc:
        logger.error(
            '[PostJourney] handover-bundle failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'handover_bundle_failed'}), 500

    if output_format == 'json':
        return jsonify(bundle), 200

    if output_format == 'csv':
        csv_text = svc.render_handover_csv(bundle)
        resp = make_response(csv_text)
        resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
        resp.headers['Content-Disposition'] = 'attachment; filename="019-fab-day1-handover-bundle.csv"'
        return resp

    try:
        pdf_bytes = svc.render_handover_pdf(bundle)
    except Exception as exc:
        logger.error(
            '[PostJourney] handover-bundle PDF failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            'error': 'PDF export is temporarily unavailable. Download JSON or CSV instead.',
            'error_code': 'PDF_EXPORT_UNAVAILABLE',
            'json_fallback_url': '/api/v1/post-journey/handover-bundle?format=json',
        }), 503

    resp = make_response(pdf_bytes)
    resp.headers['Content-Type'] = 'application/pdf'
    resp.headers['Content-Disposition'] = 'attachment; filename="019-fab-day1-handover-bundle.pdf"'
    return resp


# ---------------------------------------------------------------------------
# POST /api/v1/post-journey/closure-plan  (TASK-19)
# ---------------------------------------------------------------------------
@post_journey_bp.route('/post-journey/closure-plan', methods=['POST'])
@limiter.limit('30 per hour')
def get_closure_plan():
    """
    TASK-19: Return structured next-steps for PIVOT_REQUIRED or REJECTED_NOT_VIABLE_CURRENT_FORM.
    CEO §2.5 rule 10: platform must never say "no" without explaining "what next".
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.services.venture_state_service import VentureStateService
        from src.services.post_journey_decision_service import PostJourneyDecisionService

        state = VentureStateService().get_or_compute(user.id)
        decision = PostJourneyDecisionService().compute(user.id, state=state)
        graduation_status = decision.get('graduation_status', '')

        if graduation_status not in ('REJECTED_NOT_VIABLE_CURRENT_FORM', 'PIVOT_REQUIRED'):
            return jsonify({'error': 'Not in closure or pivot state'}), 400

        key_lessons = _derive_key_lessons(state)
        salvageable = _derive_salvageable_assets(state, decision)
        pivot_options = _generate_pivot_options(state, decision, graduation_status)
        next_30_days = _generate_next_30_day_tasks(graduation_status, pivot_options)

        return jsonify({
            'graduation_status': graduation_status,
            'key_lessons': key_lessons,
            'salvageable_assets': salvageable,
            'pivot_options': pivot_options,
            'next_30_days': next_30_days,
        }), 200

    except Exception as exc:
        logger.error(
            '[PostJourney] closure-plan failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'closure_plan_failed'}), 500


def _derive_key_lessons(state: dict) -> list:
    lessons = []
    evidence = state.get('evidence_summary') or {}
    direct = (evidence.get('direct_count') or 0) + (evidence.get('behavioral_count') or 0)
    blockers = state.get('blockers') or []

    if direct > 0:
        lessons.append(f'You gathered {direct} pieces of real-world evidence — that knowledge travels with you.')
    if blockers:
        b = blockers[0]
        lessons.append(f'Key blocker surfaced: {b.get("description") or b.get("reason", "unresolved blocker")}.')
    phase_gates = state.get('phase_gates') or {}
    validated = [pid for pid, g in phase_gates.items() if g.get('status') == 'VALIDATED_COMPLETE']
    if validated:
        lessons.append(f'You validated {len(validated)} phase(s) — the method and discipline are yours to keep.')
    if not lessons:
        lessons.append('Every attempt produces learning. The patterns you found are data for your next venture.')
    return lessons


def _derive_salvageable_assets(state: dict, decision: dict) -> list:
    assets = []
    evidence = state.get('evidence_summary') or {}
    if (evidence.get('direct_count') or 0) > 0:
        assets.append({
            'type': 'CUSTOMER_KNOWLEDGE',
            'description': 'Conversations and interviews with real potential customers — reusable for pivots.',
        })
    if state.get('venture_summary'):
        assets.append({
            'type': 'PROBLEM_DEFINITION',
            'description': 'Defined problem statement and target user hypothesis — often transferable to adjacent ideas.',
        })
    phase_gates = state.get('phase_gates') or {}
    if phase_gates.get('business_pillars', {}).get('status') in ('COMPLETED', 'VALIDATED_COMPLETE'):
        assets.append({
            'type': 'BUSINESS_MODEL_RESEARCH',
            'description': 'Revenue model and cost structure research — reusable if you pivot to a related domain.',
        })
    if not assets:
        assets.append({
            'type': 'FOUNDER_PROFILE',
            'description': 'Your founder readiness profile is fully built and stays active for your next venture.',
        })
    return assets


def _generate_pivot_options(state: dict, decision: dict, graduation_status: str) -> list:
    options = []
    evidence = state.get('evidence_summary') or {}
    direct = (evidence.get('direct_count') or 0) + (evidence.get('behavioral_count') or 0)
    phase_gates = state.get('phase_gates') or {}

    # Option 1: different customer segment
    if direct < 3:
        options.append({
            'title': 'Target a different customer segment',
            'rationale': 'Your idea may solve a real problem for a more specific group. Rerun market research with a narrower segment.',
            'first_step': 'Identify a specific sub-group of your original target market and conduct 5 interviews.',
        })

    # Option 2: services-first if product-market fit was weak
    mvr_status = phase_gates.get('market_research', {}).get('status', '')
    if mvr_status not in ('VALIDATED_COMPLETE',):
        options.append({
            'title': 'Launch as a service before building a product',
            'rationale': 'A consulting or freelance service in your domain generates cash and validates demand before any product investment.',
            'first_step': 'Define one specific service you can offer manually to 3 paying clients within 30 days.',
        })

    # Option 3: monetization pivot
    options.append({
        'title': 'Change the revenue model',
        'rationale': 'The core idea may be viable but priced incorrectly. Test a services-first, subscription, or freemium model.',
        'first_step': 'Run a 2-week pricing experiment with a landing page and direct outreach.',
    })

    return options[:3]


def _generate_next_30_day_tasks(graduation_status: str, pivot_options: list) -> list:
    tasks = []
    if graduation_status == 'PIVOT_REQUIRED':
        tasks.append({'task': 'Export your venture documentation', 'why': 'Preserve your work before pivoting.', 'days_to_complete': 1})
        if pivot_options:
            tasks.append({'task': pivot_options[0]['first_step'], 'why': pivot_options[0]['rationale'], 'days_to_complete': 14})
        tasks.append({'task': 'Run 5 customer interviews in the new direction', 'why': 'Validate the pivot hypothesis before investing more time.', 'days_to_complete': 21})
        tasks.append({'task': 'Re-submit Phase 3 (Market Research) with new data', 'why': 'Reset the market validity score with fresh evidence.', 'days_to_complete': 30})
    else:  # REJECTED_NOT_VIABLE_CURRENT_FORM
        tasks.append({'task': 'Export and archive your venture documentation', 'why': 'Keep your work. Patterns repeat across ventures.', 'days_to_complete': 1})
        tasks.append({'task': 'Rest for 2 weeks before any new venture commitment', 'why': 'Cognitive recovery improves decision quality.', 'days_to_complete': 14})
        tasks.append({'task': 'Review your founder readiness profile for next idea criteria', 'why': 'Your strengths and constraints will shape what works next.', 'days_to_complete': 21})
        tasks.append({'task': 'Start a new idea through onboarding', 'why': 'Your profile, learning, and evidence stay active.', 'days_to_complete': 30})
    return tasks


_READINESS_REASONS = {
    'EXTERNAL_READY': 'Approved, post-journey, and backed by enough direct evidence to share externally.',
    'INTERNAL_ONLY': 'Approved or drafted but not yet verified against external evidence standards.',
    'NEEDS_REVIEW': 'Status or evidence requires a founder review before this artifact can be shared.',
    'STALE': 'Deliverable was invalidated or superseded and has not been re-validated.',
    'BLOCKED': 'A hard blocker or missing deliverable prevents this artifact from being used.',
}


def _artifact_readiness(deliverable: dict, state: dict, decision: dict):
    """Return (label, reason) for a deliverable."""
    status = deliverable.get('effective_status') or deliverable.get('status')
    evidence = state.get('evidence_summary') or {}
    direct = (evidence.get('direct_count') or 0) + (evidence.get('behavioral_count') or 0)
    blockers = [b for b in (state.get('blockers') or []) if (b.get('level') or 0) >= 4]
    has_blocker = bool(blockers)
    rc = state.get('reality_checks') or {}
    reality_blocked = bool(
        isinstance(rc, dict)
        and (rc.get('launch_ready_blocked') or int(rc.get('blocking_count') or 0) > 0)
    )

    if has_blocker:
        blocker_title = blockers[0].get('title') or 'hard blocker present'
        label = 'BLOCKED'
        reason = f'Hard blocker: {blocker_title}.'
    elif reality_blocked:
        label = 'BLOCKED'
        reason = 'Critical math or assumption reality-check errors block external readiness.'
    elif status in ('STALE', 'INVALIDATED'):
        label = 'STALE'
        reason = 'This deliverable was invalidated or superseded. Re-run the relevant phase to refresh it.'
    elif not deliverable.get('exists') or status in (None, 'MISSING'):
        label = 'BLOCKED'
        reason = 'Deliverable does not exist or was never completed.'
    elif status == 'APPROVED' and direct >= 2 and decision.get('journey_stage') == 'POST_JOURNEY':
        label = 'EXTERNAL_READY'
        reason = f'Approved in post-journey with {direct} pieces of direct/behavioral evidence.'
    elif status in ('APPROVED', 'DRAFT'):
        label = 'INTERNAL_ONLY'
        reason = 'Approved or drafted, but evidence count ({}) is below the external-sharing threshold.'.format(direct)
    else:
        label = 'NEEDS_REVIEW'
        reason = 'Deliverable status ({}) has not been confirmed as approved.'.format(status or 'unknown')

    return label, reason


def _build_export_artifacts(
    state: dict,
    decision: dict,
    roadmap: dict,
    phase7_report: dict,
    deliverables: dict,
) -> list:
    def artifact(artifact_id, title, readiness, reason, source, warnings=None):
        return {
            'artifact_id': artifact_id,
            'title': title,
            'readiness_label': readiness,
            'readiness_reason': reason,
            'source': source,
            'warnings': warnings or [],
        }

    def deliverable_artifact(artifact_id, title, d_key, source):
        d = deliverables.get(d_key, {})
        label = d.get('readiness_label', 'NEEDS_REVIEW')
        reason = d.get('readiness_reason') or _READINESS_REASONS.get(label, '')
        return artifact(artifact_id, title, label, reason, source)

    readiness = decision.get('readiness') or {}
    evidence = state.get('evidence_summary') or {}
    direct = (evidence.get('direct_count') or 0) + (evidence.get('behavioral_count') or 0)

    if not phase7_report:
        phase7_ready = 'BLOCKED'
        phase7_reason = 'Phase 7 Business Prototype Test Report was not completed.'
    elif readiness.get('export') == 'EXTERNAL_READY':
        phase7_ready = 'EXTERNAL_READY'
        phase7_reason = f'Phase 7 report present and journey stage is post-journey with {direct} evidence entries.'
    else:
        phase7_ready = 'INTERNAL_ONLY'
        phase7_reason = 'Phase 7 report exists but evidence count or export readiness does not meet external-sharing threshold.'

    roadmap_label = 'INTERNAL_ONLY' if roadmap else 'BLOCKED'
    roadmap_reason = ('30/60/90 plan generated from post-journey decision.' if roadmap
                      else 'No roadmap has been generated yet for this venture.')

    return [
        artifact('venture_snapshot', 'Venture Snapshot', 'INTERNAL_ONLY',
                 'Venture state is always internal — it contains live operational data and blockers.', 'venture_state'),
        artifact('founder_readiness_summary', 'Founder Readiness Summary', 'INTERNAL_ONLY',
                 'Founder matrix data is for internal reflection and advisor sharing only.', 'founder_matrix'),
        deliverable_artifact('clarified_venture_concept', 'Clarified Venture Concept', 'venture_concept', 'deliverables'),
        deliverable_artifact('market_validity_report', 'Market Validity Report', 'market_validity_report', 'deliverables'),
        deliverable_artifact('business_pillars_blueprint', 'Business Pillars Blueprint', 'business_pillars_blueprint', 'deliverables'),
        deliverable_artifact('concept_test_result', 'Concept Test Result', 'concept_test_result', 'deliverables'),
        deliverable_artifact('venture_environment', 'Venture Environment', 'venture_environment', 'deliverables'),
        artifact('business_prototype_test_report', 'Business Prototype Test Report', phase7_ready, phase7_reason, 'phase7_report'),
        artifact('risk_register', 'Risk Register', 'INTERNAL_ONLY',
                 'Risk register is for internal planning; share only with advisors or investors under NDA.',
                 'venture_state.risk_basis', decision.get('risk_basis') or []),
        artifact('roadmap_30_60_90', '30/60/90 Roadmap', roadmap_label, roadmap_reason, 'post_journey_roadmap'),
        artifact('evidence_ledger_summary', 'Evidence Ledger Summary', 'INTERNAL_ONLY',
                 'Raw evidence entries are internal — summarise before sharing externally.', 'evidence_summary'),
        artifact('graduation_verdict', 'Graduation Verdict', 'INTERNAL_ONLY',
                 'The post-journey decision and operating mode recommendation is for founder use.', 'post_journey_decision'),
    ]


def _export_readiness(artifacts: list) -> dict:
    counts = {}
    for item in artifacts:
        label = item.get('readiness_label', 'NEEDS_REVIEW')
        counts[label] = counts.get(label, 0) + 1
    return {
        'counts': counts,
        'has_external_ready': counts.get('EXTERNAL_READY', 0) > 0,
        'has_blockers': counts.get('BLOCKED', 0) > 0,
        'allowed_labels': ['EXTERNAL_READY', 'INTERNAL_ONLY', 'NEEDS_REVIEW', 'STALE', 'BLOCKED'],
    }
