from flask import Blueprint, jsonify, request

from src.services.growth_strategy_engine import GrowthStrategyEngine
from src.utils.auth import verify_session_token

growth_strategy_bp = Blueprint('growth_strategy', __name__)


@growth_strategy_bp.post('/growth-strategy/evaluate')
def evaluate_growth_strategy():
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    result = GrowthStrategyEngine.evaluate(request.get_json(silent=True) or {})
    result['user_id'] = user.id
    return jsonify(result), 200
