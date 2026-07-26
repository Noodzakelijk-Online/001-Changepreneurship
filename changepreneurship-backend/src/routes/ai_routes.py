"""
AI Consensus API Routes
Multi-LLM business insights endpoints
"""
from flask import Blueprint, jsonify, request
from src.services.ai_consensus import AIConsensusService
from src.services.insights_report_service import InsightsReportService, SYSTEM_PROMPT
from src.services.phase_summary_service import PhaseSummaryService
from src.models.assessment import Assessment, AssessmentResponse, db
from src.utils.auth import verify_session_token
from src.utils.assessment_collector import collect_assessment_data
from src.services import credit_service
from src.models.credits import CATEGORY_AI_REASONING
from src.services.token_pricing import configured as token_pricing_configured, cost_eur, quote
from src.models.data_consent_log import has_consent, CATEGORY_AI_PROCESSING
from src.utils.limiter import limiter, authenticated_user_or_ip
import logging

logger = logging.getLogger(__name__)

ai_bp = Blueprint('ai', __name__, url_prefix='/api/ai')

INSIGHTS_REPORT_MAX_OUTPUT_TOKENS = 8192


@ai_bp.route('/consensus', methods=['GET'])
def get_consensus():
    """
    Generate AI consensus insights for current user
    
    Returns:
        JSON with multi-LLM consensus analysis
    """
    # Verify authentication
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    # CEO §12.3: sending assessment data to an external AI provider requires
    # explicit AI_PROCESSING consent — this was modeled in DataConsentLog but
    # never actually enforced at the call site.
    if not has_consent(user.id, CATEGORY_AI_PROCESSING):
        return jsonify({
            'success': False,
            'error': 'AI_PROCESSING consent is required before generating AI insights',
            'consent_required': [CATEGORY_AI_PROCESSING],
        }), 403

    try:
        assessment_data = collect_assessment_data(user.id)

        if not assessment_data['phases']:
            return jsonify({
                'success': False,
                'error': 'No assessments found',
                'message': 'Complete at least one assessment phase to get insights'
            }), 404

        phase_meta = {
            'total_phases': len(assessment_data['phases']),
            'completed_phases': sum(1 for p in assessment_data['phases'] if p.get('completed')),
            'phases': assessment_data['phases'],
        }

        consensus_service = AIConsensusService()
        result = consensus_service.generate_consensus(assessment_data['responses'], phase_meta, user_id=user.id)

        return jsonify(result), 200

    except Exception as e:
        logger.error(f"Consensus generation error: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@ai_bp.route('/executive-summary', methods=['GET'])
def get_executive_summary():
    """
    Get executive summary (alias for consensus endpoint for compatibility)
    """
    return get_consensus()

@ai_bp.route('/dashboard/executive-summary', methods=['GET'])
def get_dashboard_executive_summary():
    """
    Dashboard executive summary endpoint (for compatibility with frontend)
    """
    return get_consensus()


@ai_bp.route('/health', methods=['GET'])
def health_check():
    """Check AI service health and available LLMs"""
    service = AIConsensusService()

    # Sprint 4: service._available is the list of (provider, label) with a
    # configured key — this also fixes a pre-existing bug where this endpoint
    # read service.hf_key, an attribute that never existed (always AttributeError -> 500).
    available_llms = [label for _provider, label in service._available]

    return jsonify({
        'status': 'healthy',
        'available_llms': available_llms,
        'llm_count': len(available_llms),
        'fallback_enabled': True
    }), 200


# ---------------------------------------------------------------------------
# Full AI Insights Report (Entrepreneur + Venture + Alignment)
# ---------------------------------------------------------------------------

@ai_bp.route('/insights-report', methods=['GET'])
@limiter.limit('10 per hour', key_func=authenticated_user_or_ip)
def get_insights_report():
    """
    Generate the full AI-powered Entrepreneur & Venture insights report.

    The report is built by sending all assessment responses to the Groq LLM
    (llama-3.3-70b-versatile) with a structured JSON prompt, so every score,
    insight, sweet-spot and risk-zone is AI-reasoned — not deterministic.

    Query params:
        refresh=1  — bypass Redis cache and regenerate

    Returns:
        {
          success: true,
          report: { entrepreneur, venture, alignment, readiness, consensus, ... }
        }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    # CEO §12.3: explicit AI_PROCESSING consent required before sending
    # assessment data to the LLM provider.
    if not has_consent(user.id, CATEGORY_AI_PROCESSING):
        return jsonify({
            'success': False,
            'error': 'AI_PROCESSING consent is required before generating AI insights',
            'consent_required': [CATEGORY_AI_PROCESSING],
        }), 403

    charge_entry_id = None
    try:
        force_refresh = request.args.get('refresh', '0') == '1'
        service = InsightsReportService()

        # Bust cache if requested
        if force_refresh:
            service.invalidate_cache(user.id)

        assessment_data = collect_assessment_data(user.id)

        # Reserve a conservative token quote only for a live provider call,
        # then settle the receipt to its provider-reported actual usage.
        usage_quote = None
        will_call_llm = (force_refresh or not service.will_hit_cache(user.id, assessment_data)) and bool(service.groq_key)
        if will_call_llm:
            if not token_pricing_configured():
                return jsonify({
                    'success': False,
                    'error': 'Token pricing must be configured before live provider usage is enabled.',
                }), 503
            usage_quote = quote(
                SYSTEM_PROMPT + service._build_user_prompt(assessment_data),
                INSIGHTS_REPORT_MAX_OUTPUT_TOKENS,
            )
            allowed, info = credit_service.charge(
                user_id=user.id,
                action_type='ai_insights_report',
                category=CATEGORY_AI_REASONING,
                actual_cost_eur=usage_quote['actual_cost_eur'],
                description='AI Insights Report token usage',
                input_tokens=usage_quote['input_tokens'],
                output_tokens=usage_quote['output_tokens'],
                provider='groq',
                model=service.groq_model,
            )
            if not allowed:
                return jsonify({
                    'success': False,
                    'error': info.get('error', 'INSUFFICIENT_CREDITS'),
                    'balance': info.get('balance'),
                    'required_credits': info.get('required'),
                }), 402
            charge_entry_id = info.get('entry', {}).get('id')

        report = service.generate_report(user.id, assessment_data)

        # Fallbacks have no attributable provider cost.  Successful live calls
        # settle down to their exact provider usage and return unused credits.
        usage_receipt = None
        metering = report.pop('_metering', None)
        if charge_entry_id and (report.get('_fallback') or not metering):
            credit_service.refund(charge_entry_id, user.id)
        elif charge_entry_id:
            actual_cost = cost_eur(metering['input_tokens'], metering['output_tokens'])
            usage_receipt = credit_service.settle_quote(
                charge_entry_id, user.id, actual_cost,
                metering['input_tokens'], metering['output_tokens'],
                metering.get('provider'), metering.get('model'),
            )

        # P5-1: Wrap with governance envelope so every AI response is labeled
        governance_meta = {'label': 'AI_INTERPRETATION'}
        generation = None
        if report.get('_fallback'):
            governance_meta = {
                'label': 'NO_AI_RESULT',
                'reason': 'PROVIDER_UNAVAILABLE',
            }
            generation = {
                'mode': 'fallback',
                'retryable': True,
                'credits_charged': False,
                'message': 'The AI provider did not return a usable result. No AI analysis was generated, and any reserved credits were refunded. Please retry later.',
            }
        try:
            if not generation:
                from src.services.ai_context_builder import ai_context_builder
                ctx = ai_context_builder.build_venture_context(user.id)
                governance_meta = {
                    'label': 'AI_INTERPRETATION',
                    'source_version': ctx.get('source_version'),
                    'evidence_count': ctx.get('evidence', {}).get('total', 0),
                    'blockers_remain': bool(ctx.get('venture_state', {}).get('blockers')),
                    'cannot_override': ctx.get('governance', {}).get('cannot_override', []),
                }
        except Exception:
            pass

        return jsonify({
            'success': True,
            'report': report,
            'governance': governance_meta,
            'generation': generation,
            'usage_receipt': usage_receipt,
        }), 200

    except Exception as e:
        logger.error(f"[InsightsReport] Error for user {user.id}: {e}", exc_info=True)
        if charge_entry_id:
            try:
                # A failed commit can leave the session unusable until rollback.
                db.session.rollback()
                credit_service.refund(charge_entry_id, user.id)
            except Exception:
                logger.error(
                    "[InsightsReport] Failed to refund reserved charge %s for user %s",
                    charge_entry_id,
                    user.id,
                    exc_info=True,
                )
        return jsonify({
            'success': False,
            'error': str(e),
        }), 500


# ---------------------------------------------------------------------------
# Phase Completion Summary
# ---------------------------------------------------------------------------

@ai_bp.route('/phase-summary', methods=['POST'])
def get_phase_summary():
    """
    Generate a brief rule-based summary for a single completed assessment phase.
    Called immediately after the user finishes a phase.

    Request body:
        { "phase_id": "self_discovery" }

    Returns:
        {
          success: true,
          summary: { phase_id, score, headline, summary, key_findings, next_focus }
        }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json() or {}
    phase_id = (data.get('phase_id') or '').strip()
    if not phase_id:
        return jsonify({'success': False, 'error': 'phase_id is required'}), 400

    assessment = Assessment.query.filter_by(
        user_id=user.id, phase_id=phase_id
    ).first()
    if not assessment:
        return jsonify({
            'success': False,
            'error': f'No assessment found for phase: {phase_id}',
        }), 404

    responses = AssessmentResponse.query.filter_by(
        assessment_id=assessment.id
    ).all()

    service = PhaseSummaryService()
    summary = service.generate_summary(phase_id, assessment.phase_name, responses, user_id=user.id)

    return jsonify({'success': True, 'summary': summary}), 200


# ---------------------------------------------------------------------------
# GET /api/ai/context  — S7-1: Structured AI input contract inspection endpoint
# ---------------------------------------------------------------------------
@ai_bp.route('/context', methods=['GET'])
def get_ai_context():
    """
    S7-1: Returns the canonical context that will be injected into all AI
    generation for this user. Useful for debugging and transparency.

    Returns:
      { venture_context: {...}, context_prompt: str (first 500 chars preview) }
    """
    from src.utils.auth import verify_session_token
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    from src.services.ai_context_builder import ai_context_builder
    ctx = ai_context_builder.build_venture_context(user.id)
    prompt_preview = ai_context_builder.format_context_for_prompt(ctx)

    return jsonify({
        'venture_context': ctx,
        # Return full prompt for developer debugging; first 500 chars for API consumers
        'context_prompt_preview': prompt_preview[:500],
        'context_prompt_full': prompt_preview,
        'governance': ctx.get('governance', {}),
    }), 200
