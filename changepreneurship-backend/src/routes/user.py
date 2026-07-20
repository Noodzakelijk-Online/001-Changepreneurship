from flask import Blueprint, jsonify, request
from datetime import datetime
from src.models.assessment import User, db
from src.utils.auth import verify_session_token

user_bp = Blueprint('user', __name__)

@user_bp.route('/profile', methods=['GET'])
@user_bp.route('/user/profile', methods=['GET'])
def get_profile():
    """Get current user profile (requires authentication)"""
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    
    return jsonify({
        'success': True,
        'user': user.to_dict()
    }), 200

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
    """Create a new user account. Requires authentication (admin path)."""
    current_user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json()
    if not data:
        return jsonify({'error': 'Request body required'}), 400

    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    password_hash = data.get('password_hash', '')

    if not username or not email or not password_hash:
        return jsonify({'error': 'username, email and password_hash are required'}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already in use'}), 409

    try:
        user = User(username=username, email=email, password_hash=password_hash)
        db.session.add(user)
        db.session.commit()
        return jsonify(user.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        from flask import current_app
        current_app.logger.error(f'[Users] Create user error: {e}')
        return jsonify({'error': 'Failed to create user'}), 500

@user_bp.route('/users/<int:user_id>', methods=['GET'])
def get_user(user_id):
    current_user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    user = User.query.get_or_404(user_id)
    return jsonify(user.to_dict())

@user_bp.route('/users/<int:user_id>', methods=['PUT'])
def update_user(user_id):
    current_user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code
    if current_user.id != user_id:
        return jsonify({'error': 'Forbidden'}), 403
    user = User.query.get_or_404(user_id)
    data = request.json
    user.username = data.get('username', user.username)
    user.email = data.get('email', user.email)
    db.session.commit()
    return jsonify(user.to_dict())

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

    snapshot = (profile.raw_ai_analysis or {}).get('runway_snapshot') if profile.raw_ai_analysis else None
    return jsonify({
        'financial_readiness_score': profile.financial_readiness_score,
        'financial_readiness_level': profile.financial_readiness_level,
        'runway_months': snapshot.get('runway_months') if snapshot else None,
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
    try:
        savings = float(data.get('current_savings', 0) or 0)
        expenses = float(data.get('monthly_expenses', 0) or 0)
        has_income = bool(data.get('has_income', False))
    except (TypeError, ValueError):
        return jsonify({'error': 'current_savings, monthly_expenses must be numbers'}), 422

    if expenses <= 0:
        return jsonify({'error': 'monthly_expenses must be > 0'}), 422

    runway_months = round(savings / expenses, 1)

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

    profile.financial_readiness_score = dim.score
    profile.financial_readiness_level = dim.level
    existing_raw = profile.raw_ai_analysis or {}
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
