"""
Startup Tools & Formation Routes
=================================
REST endpoints for:
- Legal entity diagnosis & KvK formation checklist
- Co-founder equity split & 4-year vesting schedule
- Cash runway & unit economics simulation (CAC, LTV, burn rate)
"""
from flask import Blueprint, jsonify, request
from src.utils.auth import verify_session_token
from src.services.startup_formation_service import StartupFormationService
from src.services.equity_vesting_service import EquityVestingService
from src.services.runway_unit_economics_service import RunwayUnitEconomicsService
from src.services.growth_strategy_engine import GrowthStrategyEngine

startup_tools_bp = Blueprint('startup_tools', __name__)


@startup_tools_bp.route('/venture/legal-entity-recommendation', methods=['POST'])
def recommend_legal_entity():
    """Evaluate optimal legal structure (Eenmanszaak vs BV vs VOF vs Stichting)."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    payload = request.get_json(silent=True) or {}
    result = StartupFormationService.evaluate(payload)
    result['user_id'] = user.id
    return jsonify(result), 200


@startup_tools_bp.route('/venture/formation-checklist', methods=['GET'])
def get_formation_checklist():
    """Retrieve full formation step-by-step checklist for entity code."""
    user, session, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    entity_code = (request.args.get('entity') or 'BV').upper()
    checklist = StartupFormationService._build_checklist(entity_code)
    from dataclasses import asdict
    return jsonify({
        'entity_code': entity_code,
        'checklist': [asdict(s) for s in checklist],
        'user_id': user.id,
    }), 200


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
