"""
AI Consensus API Routes
Multi-LLM business insights endpoints
"""
from contextlib import contextmanager
import hashlib
from threading import Event, Thread

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import BadRequest
from src.services.ai_consensus import AIConsensusService
from src.services.insights_report_service import InsightsReportService
from src.services.ai_confidence_service import AIConfidenceService
from src.services.phase_summary_service import PhaseSummaryService
from src.models.assessment import Assessment, AssessmentResponse, User, db
from src.utils.auth import verify_session_token
from src.utils.assessment_collector import collect_assessment_data
from src.services import credit_service
from src.models.credits import (
    AI_INSIGHTS_ATTEMPT_PREFIX,
    AI_INSIGHTS_CREDIT_DESCRIPTION,
    CATEGORY_AI_REASONING,
    CreditLedgerEntry,
)
from src.services.token_pricing import configured as token_pricing_configured, cost_eur, quote
from src.models.data_consent_log import (
    CATEGORY_AI_PROCESSING,
    get_user_consent_status,
    has_consent,
)
from src.utils.limiter import limiter, authenticated_user_or_ip
from src.utils.operator_safety_stop import AI_PROVIDER, is_capability_stopped
import logging

logger = logging.getLogger(__name__)

ai_bp = Blueprint('ai', __name__, url_prefix='/api/ai')

INSIGHTS_REPORT_MAX_OUTPUT_TOKENS = InsightsReportService.MAX_OUTPUT_TOKENS
# The request has exactly two chat messages. This bound covers Groq/Llama role
# headers, separators, and assistant priming beyond the UTF-8 content bound.
INSIGHTS_REPORT_CHAT_FRAMING_TOKEN_BOUND = 256


@contextmanager
def _insights_generation_boundary(service, user_id, prompt):
    """Serialize an exact provider request across workers before charging."""
    lock_factory = getattr(service, 'generation_lock', None)
    if not callable(lock_factory):
        # Compatibility for narrow test doubles; the production service always
        # provides the distributed boundary.
        yield lambda: True
        return

    lock = lock_factory(user_id, prompt)
    if lock is None:
        yield None
        return

    try:
        acquired = lock.acquire(blocking=True)
    except Exception as exc:
        logger.error(
            "[InsightsReport] generation lock acquisition failed error_type=%s",
            type(exc).__name__,
        )
        yield None
        return

    if not acquired:
        yield None
        return

    extend = getattr(lock, 'extend', None)
    if not callable(extend):
        try:
            lock.release()
        except Exception:
            pass
        yield None
        return

    renewal_stop = Event()
    renewal_failed = Event()
    renewal_interval = max(
        0.05,
        min(float(service.GENERATION_LOCK_TTL) / 3, 30.0),
    )

    def renew_ownership():
        if renewal_failed.is_set():
            return False
        try:
            renewed = extend(
                service.GENERATION_LOCK_TTL,
                replace_ttl=True,
            )
        except Exception as exc:
            renewal_failed.set()
            logger.error(
                "[InsightsReport] generation lock renewal failed "
                "error_type=%s",
                type(exc).__name__,
            )
            return False
        if not renewed:
            renewal_failed.set()
            logger.error("[InsightsReport] generation lock renewal failed")
            return False
        return True

    def renew_lock():
        while not renewal_stop.wait(renewal_interval):
            if not renew_ownership():
                return

    renewal_thread = Thread(
        target=renew_lock,
        name='insights-generation-lock-renewal',
        daemon=True,
    )
    renewal_thread.start()

    try:
        yield renew_ownership
    finally:
        renewal_stop.set()
        renewal_thread.join(timeout=1)
        try:
            lock.release()
        except Exception as exc:
            logger.error(
                "[InsightsReport] generation lock release failed error_type=%s",
                type(exc).__name__,
            )


def _probe_insights_cache(service, user_id, prompt):
    """Return ``(available, report)`` without conflating Redis errors and misses."""
    cache_probe = getattr(service, 'probe_cached_report', None)
    if callable(cache_probe):
        return cache_probe(user_id, prompt)

    cache_reader = getattr(service, 'get_cached_report', None)
    if callable(cache_reader):
        return True, cache_reader(user_id, prompt)

    return True, None


def _insights_attempt_key(service, user_id, prompt) -> str:
    """Fingerprint the exact request for the durable credit-ledger fence."""
    cache_key_factory = getattr(service, '_cache_key', None)
    if callable(cache_key_factory):
        identity = cache_key_factory(user_id, prompt)
    else:
        # Compatibility for narrow provider doubles. The production service's
        # cache key includes the complete provider request and context identity.
        identity = '\0'.join((
            str(user_id),
            str(getattr(service, 'groq_model', '')),
            str(getattr(prompt, 'quote_text', prompt)),
        ))
    fingerprint = hashlib.sha256(identity.encode('utf-8')).hexdigest()
    return f'{AI_INSIGHTS_ATTEMPT_PREFIX}{fingerprint}'


def _generate_insights_report(
    service,
    user_id,
    assessment_data,
    *,
    prompt,
    allow_provider_dispatch,
    bypass_cache=False,
):
    kwargs = {
        'prompt': prompt,
        'allow_provider_dispatch': allow_provider_dispatch,
    }
    if hasattr(service, 'get_cached_report'):
        kwargs['bypass_cache'] = bypass_cache
    return service.generate_report(user_id, assessment_data, **kwargs)


def _refund_reserved_charge(entry_id: int, user_id: int) -> bool:
    return (
        credit_service.refund(entry_id, user_id)
        or credit_service.is_refund_confirmed(entry_id, user_id)
    )


def _lock_metered_ai_dispatch(user_id: int) -> str | None:
    """Lock and recheck the owner immediately before a live provider call.

    Consent writes and account deletion take the same stable User row lock.
    The caller keeps this transaction open through provider dispatch and the
    final credit settlement/refund.
    """
    consent = get_user_consent_status(user_id, for_update=True)
    locked_user = db.session.get(User, user_id, populate_existing=True)
    if locked_user is None or locked_user.password_hash == 'DELETED':
        return 'ACCOUNT_UNAVAILABLE'
    if not consent.get(CATEGORY_AI_PROCESSING, False):
        return 'AI_PROCESSING_CONSENT_REQUIRED'
    return None


def _refund_after_dispatch_failure(entry_id: int, user_id: int) -> bool:
    """Refund while retaining, or after safely reacquiring, the owner lock."""
    try:
        return _refund_reserved_charge(entry_id, user_id)
    except Exception:
        # A failed database statement can invalidate the transaction. Reacquire
        # the stable owner boundary before trying the refund in a fresh one.
        db.session.rollback()
        _lock_metered_ai_dispatch(user_id)
        return _refund_reserved_charge(entry_id, user_id)


def _billing_integrity_failure():
    return jsonify({
        'success': False,
        'error': 'The reserved credit refund could not be verified.',
        'error_code': 'BILLING_RECONCILIATION_REQUIRED',
        'retryable': False,
        'reconciliation_required': True,
    }), 503


def _metering_is_verifiable(metering) -> bool:
    if not isinstance(metering, dict):
        return False
    return all(
        isinstance(metering.get(key), int)
        and not isinstance(metering.get(key), bool)
        and metering[key] > 0
        for key in ('input_tokens', 'output_tokens')
    )


def _insights_confidence(assessment_data: dict) -> dict:
    """Label a provider report from the amount of real assessment context used."""
    phases = assessment_data.get('phases') or []
    responses = [
        response for items in (assessment_data.get('responses') or {}).values()
        for response in (items or [])
    ]
    answer_count = len(responses)
    completed_count = sum(1 for phase in phases if phase.get('completed'))
    problem = next(
        (
            str(response.get('response_value') or '')
            for response in responses
            if 'problem' in str(response.get('question_id') or response.get('question_text') or '').lower()
        ),
        '',
    )
    assessment = AIConfidenceService().assess_confidence(
        'INSIGHTS_REPORT',
        {
            'assessment_responses': f'{answer_count} assessment responses' if answer_count else '',
            'completed_phases': f'{completed_count} completed phases' if completed_count else '',
            'problem': problem,
        },
        output='AI insights report',
        context_richness=min(10, completed_count + min(answer_count, 7)),
    )
    return assessment.to_dict()


def _insights_governance_metadata(prepared_prompt) -> dict:
    governance_meta = {'label': 'AI_INTERPRETATION'}
    context_metadata = getattr(prepared_prompt, 'context', None)
    if context_metadata is None:
        return governance_meta
    return {
        'label': 'AI_INTERPRETATION',
        'source_version': context_metadata.source_version,
        'evidence_count': context_metadata.evidence_count,
        'blockers_remain': context_metadata.blockers_remain,
        'cannot_override': list(context_metadata.cannot_override),
    }


def _insights_success_response(
    report,
    *,
    governance,
    ai_confidence,
    usage_receipt,
    from_cache,
):
    """Serialize the complete success response before publishing fresh cache."""
    return jsonify({
        'success': True,
        'report': report,
        'governance': governance,
        'ai_confidence': ai_confidence,
        'usage_receipt': usage_receipt,
        'from_cache': from_cache,
    })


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

    except Exception as exc:
        logger.error(
            "Consensus generation failed user_id=%s error_code=AI_CONSENSUS_FAILED "
            "(error_type=%s)",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            'success': False,
            'error': 'Unable to generate AI consensus',
            'error_code': 'AI_CONSENSUS_FAILED',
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

@ai_bp.route('/insights-report', methods=['GET', 'POST'])
@limiter.limit('10 per hour', key_func=authenticated_user_or_ip)
def get_insights_report():
    """
    Generate the full AI-powered Entrepreneur & Venture insights report.

    The report is built by sending all assessment responses to the Groq LLM
    (llama-3.3-70b-versatile) with a structured JSON prompt, so every score,
    insight, sweet-spot and risk-zone is AI-reasoned — not deterministic.

    JSON body:
        {"refresh": true}  — bypass Redis cache and regenerate

    Returns:
        {
          success: true,
          report: { entrepreneur, venture, alignment, readiness, consensus, ... }
        }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    if request.method == 'GET':
        response = jsonify({
            'success': False,
            'error': 'Use POST to generate AI insights',
        })
        response.headers['Allow'] = 'POST'
        return response, 405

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
        raw_body = request.get_data(cache=True)
        if not raw_body:
            data = {}
        elif not request.is_json:
            return jsonify({
                'success': False,
                'error': 'Content-Type must be application/json',
            }), 415
        else:
            try:
                data = request.get_json(silent=False)
            except BadRequest:
                return jsonify({
                    'success': False,
                    'error': 'Request body contains invalid JSON',
                }), 400
        if not isinstance(data, dict):
            return jsonify({
                'success': False,
                'error': 'Request body must be a JSON object',
            }), 400
        force_refresh = data.get('refresh', False)
        if not isinstance(force_refresh, bool):
            return jsonify({
                'success': False,
                'error': 'refresh must be a boolean',
            }), 400
        service = InsightsReportService()
        assessment_data = collect_assessment_data(user.id)
        ai_confidence = _insights_confidence(assessment_data)
        prepared_prompt = None
        cached_before = None
        cache_available = True
        cache_hit = False
        cache_reader = getattr(service, 'get_cached_report', None)
        cache_probe = getattr(service, 'probe_cached_report', None)
        if callable(cache_reader) or callable(cache_probe):
            prepared_prompt = service.build_prompt(user.id, assessment_data)
            cache_available, cached_before = _probe_insights_cache(
                service,
                user.id,
                prepared_prompt,
            )
            cache_hit = cached_before is not None
        else:
            cache_hit = service.will_hit_cache(
                user.id,
                assessment_data,
            )
        usage_receipt = None
        from_cache = False
        governance_meta = _insights_governance_metadata(prepared_prompt)

        if cache_hit and not force_refresh and cached_before is not None:
            report = dict(cached_before)
            report['_from_cache'] = True
        elif cache_hit and not force_refresh:
            report = _generate_insights_report(
                service,
                user.id,
                assessment_data,
                prompt=prepared_prompt,
                allow_provider_dispatch=False,
            )
        elif (
            not bool(service.groq_key)
            or is_capability_stopped(AI_PROVIDER)
        ):
            report = _generate_insights_report(
                service,
                user.id,
                assessment_data,
                prompt=prepared_prompt,
                allow_provider_dispatch=False,
                bypass_cache=force_refresh,
            )
        else:
            if prepared_prompt is None:
                prepared_prompt = service.build_prompt(
                    user.id,
                    assessment_data,
                )
                governance_meta = _insights_governance_metadata(
                    prepared_prompt,
                )

            if not cache_available:
                return jsonify({
                    'success': False,
                    'error': 'AI request deduplication is temporarily unavailable.',
                    'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                    'retryable': True,
                    'credits_charged': False,
                }), 503

            baseline_revision = None
            cache_revision = getattr(service, 'cache_revision', None)
            if callable(cache_revision):
                baseline_revision = cache_revision(cached_before)

            with _insights_generation_boundary(
                service,
                user.id,
                prepared_prompt,
            ) as renew_generation_boundary:
                if not callable(renew_generation_boundary):
                    return jsonify({
                        'success': False,
                        'error': 'AI request deduplication is temporarily unavailable.',
                        'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                        'retryable': True,
                        'credits_charged': False,
                    }), 503

                (
                    current_cache_available,
                    current_cached,
                ) = _probe_insights_cache(
                    service,
                    user.id,
                    prepared_prompt,
                )
                if not current_cache_available:
                    return jsonify({
                        'success': False,
                        'error': 'AI request deduplication is temporarily unavailable.',
                        'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                        'retryable': True,
                        'credits_charged': False,
                    }), 503
                current_revision = (
                    cache_revision(current_cached)
                    if callable(cache_revision)
                    else None
                )
                use_current_cache = (
                    current_cached is not None
                    and (
                        not force_refresh
                        or current_revision != baseline_revision
                    )
                )

                if use_current_cache:
                    report = dict(current_cached)
                    report['_from_cache'] = True
                else:
                    if not token_pricing_configured():
                        return jsonify({
                            'success': False,
                            'error': 'Token pricing must be configured before live provider usage is enabled.',
                        }), 503
                    usage_quote = quote(
                        prepared_prompt.quote_text,
                        INSIGHTS_REPORT_MAX_OUTPUT_TOKENS,
                        framing_tokens=INSIGHTS_REPORT_CHAT_FRAMING_TOKEN_BOUND,
                    )
                    attempt_key = _insights_attempt_key(
                        service,
                        user.id,
                        prepared_prompt,
                    )
                    allowed, info = credit_service.charge(
                        user_id=user.id,
                        action_type='ai_insights_report',
                        category=CATEGORY_AI_REASONING,
                        actual_cost_eur=usage_quote['actual_cost_eur'],
                        description=AI_INSIGHTS_CREDIT_DESCRIPTION,
                        input_tokens=usage_quote['input_tokens'],
                        output_tokens=usage_quote['output_tokens'],
                        provider='groq',
                        model=service.groq_model,
                        attempt_key=attempt_key,
                    )
                    if not allowed:
                        if info.get('error') == 'ACTION_IN_PROGRESS':
                            return jsonify({
                                'success': False,
                                'error': 'AI request deduplication is temporarily unavailable.',
                                'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                                'retryable': True,
                                'credits_charged': False,
                            }), 503
                        return jsonify({
                            'success': False,
                            'error': info.get('error', 'INSUFFICIENT_CREDITS'),
                            'balance': info.get('balance'),
                            'required_credits': info.get('required'),
                        }), 402
                    charge_entry_id = info.get('entry', {}).get('id')
                    attempt_fenced = info.get('attempt_key') == attempt_key
                    if not charge_entry_id:
                        raise RuntimeError(
                            "Reserved credit entry was not confirmed"
                        )

                    dispatch_block = _lock_metered_ai_dispatch(user.id)
                    if dispatch_block:
                        charge_still_exists = (
                            CreditLedgerEntry.query
                            .filter_by(
                                id=charge_entry_id,
                                user_id=user.id,
                            )
                            .first()
                            is not None
                        )
                        # Account deletion purges the owner's ledger and balance
                        # before committing its tombstone. An absent reservation
                        # is already discharged only on this locked path.
                        if (
                            charge_still_exists
                            and not _refund_reserved_charge(
                                charge_entry_id,
                                user.id,
                            )
                        ):
                            return _billing_integrity_failure()
                        if (
                            not charge_still_exists
                            and dispatch_block != 'ACCOUNT_UNAVAILABLE'
                        ):
                            return _billing_integrity_failure()
                        if dispatch_block == 'ACCOUNT_UNAVAILABLE':
                            return jsonify({
                                'success': False,
                                'error': 'The account is no longer available.',
                                'error_code': dispatch_block,
                                'retryable': False,
                                'credits_charged': False,
                            }), 401
                        return jsonify({
                            'success': False,
                            'error': 'AI_PROCESSING consent is required before generating AI insights',
                            'error_code': dispatch_block,
                            'consent_required': [CATEGORY_AI_PROCESSING],
                            'retryable': False,
                            'credits_charged': False,
                        }), 403

                    if not renew_generation_boundary():
                        if not _refund_reserved_charge(
                            charge_entry_id,
                            user.id,
                        ):
                            return _billing_integrity_failure()
                        charge_entry_id = None
                        return jsonify({
                            'success': False,
                            'error': 'AI request deduplication is temporarily unavailable.',
                            'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 503

                    (
                        final_cache_available,
                        final_cached,
                    ) = _probe_insights_cache(
                        service,
                        user.id,
                        prepared_prompt,
                    )
                    if not final_cache_available:
                        if not _refund_reserved_charge(
                            charge_entry_id,
                            user.id,
                        ):
                            return _billing_integrity_failure()
                        charge_entry_id = None
                        return jsonify({
                            'success': False,
                            'error': 'AI request deduplication is temporarily unavailable.',
                            'error_code': 'AI_DEDUPLICATION_UNAVAILABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 503

                    final_revision = (
                        cache_revision(final_cached)
                        if callable(cache_revision)
                        else None
                    )
                    use_final_cache = (
                        final_cached is not None
                        and (
                            not force_refresh
                            or final_revision != baseline_revision
                        )
                    )
                    if use_final_cache:
                        if not _refund_reserved_charge(
                            charge_entry_id,
                            user.id,
                        ):
                            return _billing_integrity_failure()
                        charge_entry_id = None
                        cached_response = dict(final_cached)
                        return _insights_success_response(
                            cached_response,
                            governance=governance_meta,
                            ai_confidence=ai_confidence,
                            usage_receipt=None,
                            from_cache=True,
                        ), 200

                    report = _generate_insights_report(
                        service,
                        user.id,
                        assessment_data,
                        prompt=prepared_prompt,
                        allow_provider_dispatch=True,
                        bypass_cache=True,
                    )

                    usage_unverifiable = bool(
                        report.pop('_usage_unverifiable', False)
                    )
                    metering = report.pop('_metering', None)
                    if (
                        not report.get('_fallback')
                        and not _metering_is_verifiable(metering)
                    ):
                        usage_unverifiable = True
                        metering = None

                    if report.get('_fallback') or usage_unverifiable:
                        if not _refund_reserved_charge(
                            charge_entry_id,
                            user.id,
                        ):
                            return _billing_integrity_failure()
                        charge_entry_id = None
                    else:
                        actual_cost = cost_eur(
                            metering['input_tokens'],
                            metering['output_tokens'],
                        )
                        settled_entry_id = charge_entry_id
                        usage_receipt = credit_service.settle_quote(
                            charge_entry_id,
                            user.id,
                            actual_cost,
                            metering['input_tokens'],
                            metering['output_tokens'],
                            metering.get('provider'),
                            metering.get('model'),
                        )
                        if not usage_receipt:
                            raise RuntimeError(
                                "Reserved credit settlement was not confirmed"
                            )
                        # The provider usage is now durably settled. No later
                        # response/cache failure may refund an incurred cost.
                        charge_entry_id = None
                        if attempt_fenced:
                            usage_receipt = dict(usage_receipt)
                            usage_receipt['description'] = (
                                AI_INSIGHTS_CREDIT_DESCRIPTION
                            )
                        success_response = _insights_success_response(
                            report,
                            governance=governance_meta,
                            ai_confidence=ai_confidence,
                            usage_receipt=usage_receipt,
                            from_cache=False,
                        )

                        cache_publisher = getattr(
                            service,
                            'publish_cached_report',
                            None,
                        )
                        published = False
                        if callable(cache_publisher):
                            try:
                                published = cache_publisher(
                                    user.id,
                                    prepared_prompt,
                                    report,
                                )
                            except Exception as exc:
                                published = False
                                logger.error(
                                    "[InsightsReport] cache publication "
                                    "raised after settlement error_type=%s",
                                    type(exc).__name__,
                                )
                            if not published:
                                logger.warning(
                                    "[InsightsReport] settled result was "
                                    "returned without cache publication"
                                )
                        if published and attempt_fenced:
                            try:
                                resolved = credit_service.resolve_attempt(
                                    settled_entry_id,
                                    user.id,
                                    attempt_key,
                                    AI_INSIGHTS_CREDIT_DESCRIPTION,
                                )
                            except Exception as exc:
                                resolved = False
                                logger.error(
                                    "[InsightsReport] durable attempt fence "
                                    "resolution raised error_type=%s",
                                    type(exc).__name__,
                                )
                            if not resolved:
                                logger.error(
                                    "[InsightsReport] durable attempt fence "
                                    "remains after cache publication"
                                )
                        return success_response, 200

                    if usage_unverifiable:
                        return jsonify({
                            'success': False,
                            'error': 'The AI provider returned unverifiable usage. No AI result was accepted.',
                            'error_code': 'PROVIDER_USAGE_UNVERIFIABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 502

                    if report.get('_fallback'):
                        return jsonify({
                            'success': False,
                            'error': 'No usable AI result is currently available.',
                            'error_code': 'PROVIDER_UNAVAILABLE',
                            'retryable': True,
                            'credits_charged': False,
                        }), 503

        from_cache = bool(report.pop('_from_cache', False))

        if report.get('_fallback'):
            return jsonify({
                'success': False,
                'error': 'No usable AI result is currently available.',
                'error_code': 'PROVIDER_UNAVAILABLE',
                'retryable': True,
                'credits_charged': False,
            }), 503

        return _insights_success_response(
            report,
            governance=governance_meta,
            ai_confidence=ai_confidence,
            usage_receipt=usage_receipt,
            from_cache=from_cache,
        ), 200

    except Exception as exc:
        logger.error(
            "[InsightsReport] request failed error_type=%s",
            type(exc).__name__,
        )
        if charge_entry_id:
            try:
                if not _refund_after_dispatch_failure(charge_entry_id, user.id):
                    return _billing_integrity_failure()
            except Exception as refund_exc:
                logger.error(
                    "[InsightsReport] reserved-charge refund failed error_type=%s",
                    type(refund_exc).__name__,
                )
                return _billing_integrity_failure()
        return jsonify({
            'success': False,
            'error': 'Unable to generate AI insights',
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
