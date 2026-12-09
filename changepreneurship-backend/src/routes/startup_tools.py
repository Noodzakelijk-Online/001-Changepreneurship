"""
Startup Tools & Formation Routes
=================================
REST endpoints for:
- Legal entity diagnosis & KvK formation checklist (Commercial & Stichting/ANBI)
- Dutch Stichting & ANBI statutory compliance check, subsidy budget & beleidsplan export
- Co-founder equity split & 4-year vesting schedule
- Cash runway & unit economics simulation (CAC, LTV, burn rate)
"""
import logging

from flask import Blueprint, jsonify, make_response, request

from src.models.assessment import db
from src.models.venture_record import VentureRecord
from src.services.audience_document_service import (
    AudienceDocumentService,
    normalize_branding_mode,
)
from src.services.equity_vesting_service import EquityVestingService
from src.services.growth_strategy_engine import GrowthStrategyEngine
from src.services.runway_unit_economics_service import RunwayUnitEconomicsService
from src.services.startup_formation_service import StartupFormationService
from src.services.stichting_anbi_service import (
    STICHTING_VALIDATION_ERRORS,
    StichtingAnbiService,
    normalize_entity_track,
    normalize_legal_form,
)
from src.utils.auth import verify_session_token
from src.utils.public_error import public_error_message

logger = logging.getLogger(__name__)

startup_tools_bp = Blueprint('startup_tools', __name__)


def _persist_venture_track(user_id: int, entity_track: str | None, legal_form: str | None) -> None:
    """Persist entity_track / legal_form onto the user's active VentureRecord if present."""
    if not entity_track and not legal_form:
        return
    venture = (
        VentureRecord.query
        .filter_by(user_id=user_id, is_active=True)
        .order_by(VentureRecord.version.desc(), VentureRecord.id.desc())
        .first()
    )
    if venture is None:
        return
    if entity_track:
        venture.entity_track = entity_track
    if legal_form:
        venture.legal_form = legal_form
    db.session.commit()


@startup_tools_bp.route('/venture/legal-entity-recommendation', methods=['POST'])
def recommend_legal_entity():
    """Evaluate optimal legal structure (Eenmanszaak vs BV vs VOF vs Stichting/ANBI)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        return jsonify({'error': 'Payload must be a JSON object'}), 400

    try:
        result = StartupFormationService.evaluate(payload)
    except ValueError as exc:
        logger.warning(
            '[StartupTools] legal-entity-recommendation validation error=%s',
            type(exc).__name__,
        )
        return jsonify({
            'error': public_error_message(
                exc,
                STICHTING_VALIDATION_ERRORS,
                'Invalid legal entity parameters',
            ),
            'error_code': 'INVALID_ENTITY_PARAMETERS',
        }), 400

    if payload.get('persist_track'):
        _persist_venture_track(
            user.id,
            result.get('entity_track'),
            result.get('legal_form'),
        )

    result['user_id'] = user.id
    return jsonify(result), 200


@startup_tools_bp.route('/venture/formation-checklist', methods=['GET'])
def get_formation_checklist():
    """Retrieve full formation step-by-step checklist for entity code or active venture track."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    venture = (
        VentureRecord.query
        .filter_by(user_id=user.id, is_active=True)
        .order_by(VentureRecord.version.desc(), VentureRecord.id.desc())
        .first()
    )
    persisted_track = getattr(venture, 'entity_track', None) if venture else None
    persisted_legal_form = getattr(venture, 'legal_form', None) if venture else None

    raw_entity = request.args.get('entity')
    if raw_entity:
        entity_code = raw_entity.strip().upper()
    elif persisted_legal_form in ('stichting', 'stichting_anbi'):
        entity_code = persisted_legal_form.upper()
    elif persisted_track == 'STICHTING':
        entity_code = 'STICHTING_ANBI'
    else:
        entity_code = 'BV'

    checklist = StartupFormationService._build_checklist(entity_code)
    from dataclasses import asdict
    return jsonify({
        'entity_code': entity_code,
        'persisted_entity_track': persisted_track,
        'persisted_legal_form': persisted_legal_form,
        'checklist': [asdict(s) for s in checklist],
        'user_id': user.id,
    }), 200


@startup_tools_bp.route('/venture/stichting/anbi-check', methods=['POST'])
def check_stichting_anbi():
    """Evaluate Dutch Stichting & ANBI statutory compliance (Art. 2:285 BW & Art. 5b AWR)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        return jsonify({'error': 'Payload must be a JSON object'}), 400

    try:
        result = StichtingAnbiService.evaluate_anbi_readiness(payload)
    except ValueError as exc:
        logger.warning(
            '[StartupTools] stichting/anbi-check validation error=%s',
            type(exc).__name__,
        )
        return jsonify({
            'error': public_error_message(
                exc,
                STICHTING_VALIDATION_ERRORS,
                'Invalid Stichting ANBI check payload',
            ),
            'error_code': 'INVALID_STICHTING_ANBI_PAYLOAD',
        }), 400

    if payload.get('persist_track'):
        _persist_venture_track(user.id, 'STICHTING', result.get('legal_form'))

    result['user_id'] = user.id
    return jsonify(result), 200


@startup_tools_bp.route('/venture/stichting/subsidy-budget', methods=['POST'])
def calculate_stichting_subsidy_budget():
    """Build non-profit subsidy/grant budget, >=90% algemeen nut ratio, and SROI KPI scorecard."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        return jsonify({'error': 'Payload must be a JSON object'}), 400

    try:
        result = StichtingAnbiService.build_subsidy_budget(payload)
    except ValueError as exc:
        logger.warning(
            '[StartupTools] stichting/subsidy-budget validation error=%s',
            type(exc).__name__,
        )
        return jsonify({
            'error': public_error_message(
                exc,
                STICHTING_VALIDATION_ERRORS,
                'Invalid Stichting subsidy budget payload',
            ),
            'error_code': 'INVALID_STICHTING_BUDGET_PAYLOAD',
        }), 400

    result['user_id'] = user.id
    return jsonify(result), 200


@startup_tools_bp.route('/venture/stichting/beleidsplan-export', methods=['POST'])
def export_stichting_beleidsplan():
    """Export Dutch Stichting & ANBI Beleidsplan in JSON, Markdown, HTML, or PDF (0 credits)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        return jsonify({'error': 'Payload must be a JSON object'}), 400

    output_format = str(payload.get('format') or 'json').strip().lower()
    if output_format not in {'json', 'html', 'markdown', 'md', 'pdf'}:
        return jsonify({
            'error': 'target_format must be json, html, markdown, or pdf',
            'error_code': 'INVALID_EXPORT_FORMAT',
        }), 400

    branding_mode = normalize_branding_mode(payload.get('branding'))
    brand_name = str(payload.get('brand_name') or '')

    try:
        raw_legal_form = payload.get('legal_form')
        if raw_legal_form is not None:
            norm_form = normalize_legal_form(raw_legal_form)
            if norm_form not in ('stichting', 'stichting_anbi'):
                raise ValueError('legal_form must be stichting or stichting_anbi for stichting endpoints')
        if payload.get('entity_track') is not None:
            normalize_entity_track(payload.get('entity_track'))

        svc = AudienceDocumentService()
        doc_data = svc.generate_stichting_beleidsplan(
            user_id=user.id,
            branding=branding_mode,
            brand_name=brand_name,
            overrides=payload,
        )
    except ValueError as exc:
        logger.warning(
            '[StartupTools] stichting/beleidsplan-export validation error=%s',
            type(exc).__name__,
        )
        return jsonify({
            'error': public_error_message(
                exc,
                STICHTING_VALIDATION_ERRORS,
                'Invalid Stichting beleidsplan request',
            ),
            'error_code': 'INVALID_BELEIDSPLAN_REQUEST',
        }), 400

    if output_format == 'json':
        return jsonify({
            'document': doc_data,
            'markdown': svc.render_audience_markdown(doc_data),
            'user_id': user.id,
        }), 200

    if output_format in {'markdown', 'md'}:
        md_text = svc.render_audience_markdown(doc_data)
        resp = make_response(md_text)
        resp.headers['Content-Type'] = 'text/markdown; charset=utf-8'
        resp.headers['Content-Disposition'] = (
            f'attachment; filename="stichting_anbi_beleidsplan_{branding_mode.lower()}.md"'
        )
        return resp

    html_markup = svc.render_audience_html(doc_data)
    if output_format == 'html':
        resp = make_response(html_markup)
        resp.headers['Content-Type'] = 'text/html; charset=utf-8'
        resp.headers['Content-Disposition'] = (
            f'attachment; filename="stichting_anbi_beleidsplan_{branding_mode.lower()}.html"'
        )
        return resp

    try:
        from src.services.pdf_renderer import render_html_pdf
        pdf_bytes = render_html_pdf(html_markup)
    except Exception as exc:
        logger.error(
            '[StartupTools] Beleidsplan PDF rendering failed error_type=%s',
            type(exc).__name__,
        )
        return jsonify({
            'error': 'PDF export is temporarily unavailable. Download the HTML version instead.',
            'error_code': 'PDF_EXPORT_UNAVAILABLE',
        }), 503

    resp = make_response(pdf_bytes)
    resp.headers['Content-Type'] = 'application/pdf'
    resp.headers['Content-Disposition'] = (
        f'attachment; filename="stichting_anbi_beleidsplan_{branding_mode.lower()}.pdf"'
    )
    return resp


@startup_tools_bp.route('/venture/equity-split', methods=['POST'])
def calculate_equity_split():
    """Calculate contribution-weighted equity allocations and 4-year vesting schedule."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    payload = request.get_json(silent=True) or {}
    founders = payload.get('founders') or []
    result = EquityVestingService.calculate_split(founders)
    result['user_id'] = user.id
    return jsonify(result), 200


@startup_tools_bp.route('/venture/unit-economics-simulator', methods=['POST'])
def simulate_unit_economics():
    """Simulate startup cash runway, net burn, LTV, CAC, and 24-month cash flow."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    payload = request.get_json(silent=True) or {}
    result = RunwayUnitEconomicsService.simulate(payload)
    result['user_id'] = user.id
    return jsonify(result), 200


@startup_tools_bp.route('/venture/growth-strategy-simulator', methods=['POST'])
def simulate_growth_strategy():
    """Evaluate pricing, market expansion, and experiment readiness."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    payload = request.get_json(silent=True) or {}
    result = GrowthStrategyEngine.evaluate(payload)
    result['user_id'] = user.id
    return jsonify(result), 200
