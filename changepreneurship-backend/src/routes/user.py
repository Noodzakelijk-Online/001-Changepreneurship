from flask import Blueprint, jsonify, request
from datetime import datetime
import math
from src.models.assessment import User, db
from src.utils.auth import verify_session_token

user_bp = Blueprint('user', __name__)

@user_bp.route('/users', methods=['GET'])
def get_users():
    """Return only the authenticated user's own data."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    # Never expose the full user list — return only the caller's record
    return jsonify([user.to_dict()])

@user_bp.route('/users', methods=['POST'])
def create_user():
    """Retire the legacy account-creation path.

    There is no administrator role model behind this route, so allowing every
    authenticated user to create accounts here bypasses the validated public
    registration flow. Account creation belongs to ``/api/auth/register``.
    """
    _current_user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    return jsonify({
        'error': 'This endpoint is retired',
        'detail': 'Use POST /api/auth/register for account creation.',
    }), 410

@user_bp.route('/users/<int:user_id>', methods=['GET'])
def get_user(user_id):
    current_user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    if current_user.id != user_id:
        return jsonify({'error': 'Forbidden'}), 403
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    return jsonify(user.to_dict())

@user_bp.route('/users/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    """Retire the legacy account-update path.

    Account settings are updated through the canonical self-service endpoint,
    which validates the supported fields and does not accept an arbitrary user
    identifier from the caller.
    """
    current_user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    if current_user.id != user_id:
        return jsonify({'error': 'Forbidden'}), 403
    return jsonify({
        'error': 'This endpoint is retired',
        'detail': 'Use PATCH /api/v1/users/me for account updates.',
    }), 410

@user_bp.route('/users/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    """Retired legacy deletion route.

    Account deletion must go through the privacy endpoint, which requires an
    explicit confirmation and removes the full set of personal data. Keeping a
    second, partial deletion path here risks leaving user-owned records behind.
    """
    _current_user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    if _current_user.id != user_id:
        return jsonify({'error': 'Forbidden'}), 403
    return jsonify({
        'error': 'This endpoint is retired',
        'detail': 'Use POST /api/v1/privacy/delete-account with explicit confirmation.',
    }), 410


# ---------------------------------------------------------------------------
# GET /api/v1/user/runway  — current financial runway snapshot
# ---------------------------------------------------------------------------
@user_bp.route('/user/runway', methods=['GET'])
def get_runway():
    """Return current financial runway for the authenticated user."""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    from src.models.founder_profile import FounderReadinessProfile
    profile = (
        FounderReadinessProfile.query
        .filter_by(user_id=user.id, is_latest=True)
        .first()
    )
    if not profile:
        return jsonify({'runway': None}), 200

    raw = profile.raw_ai_analysis
    snapshot = raw.get('runway_snapshot') if isinstance(raw, dict) else None
    if not isinstance(snapshot, dict):
        snapshot = None
    return jsonify({
        'financial_readiness_score': profile.financial_readiness_score,
        'financial_readiness_level': profile.financial_readiness_level,
        'runway_months': snapshot.get('runway_months') if snapshot else None,
        'current_savings': snapshot.get('current_savings') if snapshot else None,
        'monthly_expenses': snapshot.get('monthly_expenses') if snapshot else None,
        'has_income': snapshot.get('has_income') if snapshot else None,
        'updated_at': snapshot.get('updated_at') if snapshot else None,
        'stale': _is_runway_stale(snapshot),
    }), 200


# ---------------------------------------------------------------------------
# PATCH /api/v1/user/runway  — update financial runway without re-doing Phase 1
# ---------------------------------------------------------------------------
@user_bp.route('/user/runway', methods=['PATCH'])
def update_runway():
    """
    Update financial runway from current savings + expenses.
    Recalculates financial_readiness_score/level in FounderReadinessProfile.
    Body: { current_savings: float, monthly_expenses: float, has_income: bool }
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({'error': 'Expected a JSON object'}), 422
    if any(isinstance(data.get(field), bool) for field in ('current_savings', 'monthly_expenses')):
        return jsonify({'error': 'current_savings, monthly_expenses must be numbers'}), 422
    if not isinstance(data.get('has_income', False), bool):
        return jsonify({'error': 'has_income must be a boolean'}), 422
    try:
        savings = float(data['current_savings'])
        expenses = float(data['monthly_expenses'])
        has_income = data.get('has_income', False)
    except (KeyError, TypeError, ValueError, OverflowError):
        return jsonify({'error': 'current_savings, monthly_expenses must be numbers'}), 422

    if not math.isfinite(savings) or savings < 0:
        return jsonify({'error': 'current_savings must be finite and >= 0'}), 422
    if not math.isfinite(expenses) or expenses <= 0:
        return jsonify({'error': 'monthly_expenses must be > 0'}), 422

    runway_months = round(savings / expenses, 1)
    if not math.isfinite(runway_months):
        return jsonify({'error': 'Calculated runway must be finite'}), 422

    # Recalculate financial readiness using rule engine
    from src.models.founder_profile import FounderReadinessProfile
    from src.services.phase1_rule_engine import Phase1RuleEngine
    engine = Phase1RuleEngine()
    dim = engine.evaluate_financial_readiness(
        runway_months=runway_months,
        income_stable=has_income,
        debt_pressure_level=0,  # conservative default — don't worsen
        has_dependants=False,
        high_debt=False,
    )

    profile = (
        FounderReadinessProfile.query
        .filter_by(user_id=user.id, is_latest=True)
        .first()
    )
    if not profile:
        return jsonify({'error': 'Complete Phase 1 first to enable runway tracking.'}), 404

    if profile.raw_ai_analysis is not None and not isinstance(profile.raw_ai_analysis, dict):
        return jsonify({'error': 'Existing profile analysis needs review before updating runway.'}), 422

    profile.financial_readiness_score = dim.score
    profile.financial_readiness_level = dim.level
    # A fresh dict is required: this is plain SQLAlchemy JSON, not MutableDict.
    existing_raw = dict(profile.raw_ai_analysis or {})
    existing_raw['runway_snapshot'] = {
        'current_savings': savings,
        'monthly_expenses': expenses,
        'has_income': has_income,
        'runway_months': runway_months,
        'updated_at': datetime.utcnow().isoformat(),
    }
    profile.raw_ai_analysis = existing_raw
    db.session.commit()

    return jsonify({
        'runway_months': runway_months,
        'financial_readiness_score': dim.score,
        'financial_readiness_level': dim.level,
        'warnings': dim.warnings or [],
        'blockers': [b.get('reason', '') for b in (dim.blockers or [])],
    }), 200


def _is_runway_stale(snapshot: dict | None) -> bool:
    """Runway is stale if it hasn't been updated in 28 days."""
    if not snapshot or not snapshot.get('updated_at'):
        return True
    try:
        updated = datetime.fromisoformat(snapshot['updated_at'])
        return (datetime.utcnow() - updated).days > 28
    except Exception:
        return True
