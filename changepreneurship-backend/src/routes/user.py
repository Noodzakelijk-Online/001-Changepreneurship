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
    raw_malformed = raw is not None and not isinstance(raw, dict)
    snapshot = raw.get('runway_snapshot') if isinstance(raw, dict) else None
    if not isinstance(snapshot, dict):
        snapshot = None

    macro = profile.macro_dimension_assessments
    pulse = (
        macro.get('_enablement_pulse')
        if (not raw_malformed and isinstance(macro, dict) and isinstance(macro.get('_enablement_pulse'), dict))
        else None
    )
    source = snapshot or pulse

    savings = None
    burn = None
    outside_income = None
    if source:
        savings = source.get('current_savings') if source.get('current_savings') is not None else source.get('liquid_savings')
        burn = source.get('monthly_expenses') if source.get('monthly_expenses') is not None else source.get('monthly_essential_burn')
        outside_income = source.get('monthly_outside_income')

    runway_months = None
    has_income = None
    updated_at = None
    if source:
        runway_months = source.get('runway_months') if source.get('runway_months') is not None else source.get('financial_runway_months')
        has_income = source.get('has_income') if source.get('has_income') is not None else source.get('income_stable')
        updated_at = source.get('updated_at') or source.get('recorded_at')

    provenance_tier = 'V0_SELF_REPORTED'
    if savings is not None and burn is not None and isinstance(burn, (int, float)) and not isinstance(burn, bool) and burn > 0:
        provenance_tier = 'V1_CASHFLOW_CALCULATED'

    return jsonify({
        'financial_readiness_score': profile.financial_readiness_score,
        'financial_readiness_level': profile.financial_readiness_level,
        'runway_months': runway_months,
        'current_savings': savings,
        'monthly_expenses': burn,
        'liquid_savings': savings,
        'monthly_essential_burn': burn,
        'monthly_outside_income': outside_income,
        'venture_experiment_budget': source.get('venture_experiment_budget') if source else None,
        'encumbered_runway_share': source.get('encumbered_runway_share', 0.0) if source else 0.0,
        'debt_pressure_level': source.get('debt_pressure_level') if source else None,
        'has_dependants': source.get('has_dependants') if source else None,
        'reemployment_months': source.get('reemployment_months') if source else None,
        'has_income': has_income,
        'updated_at': updated_at,
        'provenance_tier': provenance_tier,
        'stale': _is_runway_stale({'updated_at': updated_at} if updated_at else snapshot),
    }), 200


# ---------------------------------------------------------------------------
# PATCH /api/v1/user/runway  — update financial runway without re-doing Phase 1
# ---------------------------------------------------------------------------
@user_bp.route('/user/runway', methods=['PATCH'])
def update_runway():
    """
    Update financial runway from current savings + expenses (or explicit runway_months).
    Recalculates financial_readiness_score/level and syncs _enablement_pulse in place.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    raw_body = request.get_json(silent=True)
    if raw_body is None:
        raw_body = {}
    if not isinstance(raw_body, dict):
        return jsonify({'error': 'Expected a JSON object'}), 422
    data = raw_body

    has_savings_arg = 'current_savings' in data or 'liquid_savings' in data
    has_expenses_arg = 'monthly_expenses' in data or 'monthly_essential_burn' in data
    has_runway_arg = 'runway_months' in data

    income_val = data['has_income'] if 'has_income' in data else data.get('income_stable', False)
    if not isinstance(income_val, bool):
        return jsonify({'error': 'has_income must be a boolean'}), 422
    has_income = income_val

    def _opt_float(key: str, minimum: float = 0.0, maximum: float = 100_000_000.0):
        if key not in data or data[key] is None:
            return None, None
        val = data[key]
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            return None, f'{key} must be a number'
        num = float(val)
        if not math.isfinite(num) or num < minimum or num > maximum:
            return None, f'{key} must be finite and between {minimum} and {maximum}'
        return num, None

    outside_income, err = _opt_float('monthly_outside_income', 0.0, 100_000_000.0)
    if err:
        return jsonify({'error': err}), 422
    experiment_budget, err = _opt_float('venture_experiment_budget', 0.0, 100_000_000.0)
    if err:
        return jsonify({'error': err}), 422
    encumbered_share, err = _opt_float('encumbered_runway_share', 0.0, 0.95)
    if err:
        return jsonify({'error': err}), 422
    reemployment_months, err = _opt_float('reemployment_months', 0.0, 60.0)
    if err:
        return jsonify({'error': err}), 422

    debt_pressure_level = None
    if 'debt_pressure_level' in data and data['debt_pressure_level'] is not None:
        dp = data['debt_pressure_level']
        if isinstance(dp, bool) or not isinstance(dp, int) or dp < 0 or dp > 5:
            return jsonify({'error': 'debt_pressure_level must be an integer from 0 to 5'}), 422
        debt_pressure_level = dp
    has_dependants = None
    if 'has_dependants' in data and data['has_dependants'] is not None:
        if not isinstance(data['has_dependants'], bool):
            return jsonify({'error': 'has_dependants must be a boolean'}), 422
        has_dependants = data['has_dependants']
    high_debt = None
    if 'high_debt' in data and data['high_debt'] is not None:
        if not isinstance(data['high_debt'], bool):
            return jsonify({'error': 'high_debt must be a boolean'}), 422
        high_debt = data['high_debt']
    cap_intensity = None
    if 'venture_capital_intensity' in data and data['venture_capital_intensity'] is not None:
        raw_cap = data['venture_capital_intensity']
        if not isinstance(raw_cap, str) or raw_cap.strip().upper() not in {'LOW', 'MEDIUM', 'HIGH', 'HARDWARE', 'REGULATED', 'INVENTORY'}:
            return jsonify({'error': 'venture_capital_intensity must be a valid intensity mode'}), 422
        cap_intensity = raw_cap.strip().upper()

    savings = None
    expenses = None
    if has_runway_arg and not has_savings_arg and not has_expenses_arg:
        raw_rm = data['runway_months']
        if isinstance(raw_rm, bool) or not isinstance(raw_rm, (int, float)):
            return jsonify({'error': 'runway_months must be a number'}), 422
        runway_months = round(float(raw_rm), 1)
        if not math.isfinite(runway_months) or runway_months < 0 or runway_months > 120:
            return jsonify({'error': 'runway_months must be finite and between 0 and 120'}), 422
    else:
        raw_sav = data['current_savings'] if 'current_savings' in data else data.get('liquid_savings')
        raw_exp = data['monthly_expenses'] if 'monthly_expenses' in data else data.get('monthly_essential_burn')
        if isinstance(raw_sav, bool) or isinstance(raw_exp, bool):
            return jsonify({'error': 'current_savings, monthly_expenses must be numbers'}), 422
        try:
            savings = float(raw_sav)
            expenses = float(raw_exp)
        except (TypeError, ValueError, OverflowError):
            return jsonify({'error': 'current_savings, monthly_expenses must be numbers'}), 422
        if not math.isfinite(savings) or savings < 0:
            return jsonify({'error': 'current_savings must be finite and >= 0'}), 422
        if not math.isfinite(expenses) or expenses <= 0:
            return jsonify({'error': 'monthly_expenses must be > 0'}), 422
        net_burn = expenses - float(outside_income or 0.0)
        runway_months = 24.0 if net_burn <= 0.0 else round(savings / net_burn, 1)
        if not math.isfinite(runway_months):
            return jsonify({'error': 'Calculated runway must be finite'}), 422

    from src.models.founder_profile import FounderReadinessProfile
    from src.services.phase1_rule_engine import (
        DEFAULT_REEMPLOYMENT_PARACHUTE_MONTHS,
        Phase1RuleEngine,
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

    macro = profile.macro_dimension_assessments
    prev_pulse = (
        dict(macro.get('_enablement_pulse') or {})
        if isinstance(macro, dict) and isinstance(macro.get('_enablement_pulse'), dict)
        else {}
    )
    effective_encumbered = (
        encumbered_share
        if encumbered_share is not None
        else float(prev_pulse.get('encumbered_runway_share') or 0.0)
    )
    effective_debt = (
        debt_pressure_level
        if debt_pressure_level is not None
        else (prev_pulse.get('debt_pressure_level') if prev_pulse.get('debt_pressure_level') is not None else 0)
    )
    effective_dependants = (
        has_dependants
        if has_dependants is not None
        else bool(prev_pulse.get('has_dependants', False))
    )
    effective_high_debt = (
        high_debt
        if high_debt is not None
        else (
            bool(prev_pulse['high_debt'])
            if prev_pulse.get('high_debt') is not None
            else (effective_debt >= 4 if debt_pressure_level is not None else False)
        )
    )
    effective_reemployment = (
        reemployment_months
        if reemployment_months is not None
        else prev_pulse.get('reemployment_months')
    )
    parachute_for_eval = (
        effective_reemployment
        if effective_reemployment is not None
        else (DEFAULT_REEMPLOYMENT_PARACHUTE_MONTHS if savings is not None and expenses is not None else None)
    )

    engine = Phase1RuleEngine()
    dim = engine.evaluate_financial_readiness(
        runway_months=runway_months,
        income_stable=has_income,
        debt_pressure_level=effective_debt,
        has_dependants=effective_dependants,
        high_debt=effective_high_debt,
        encumbered_runway_share=effective_encumbered,
        reemployment_months=parachute_for_eval,
        liquid_savings=savings,
        monthly_essential_burn=expenses,
        monthly_outside_income=outside_income,
        venture_experiment_budget=experiment_budget,
        venture_capital_intensity=cap_intensity or prev_pulse.get('venture_capital_intensity'),
    )

    now_iso = datetime.utcnow().isoformat()
    profile.financial_readiness_score = dim.score
    profile.financial_readiness_level = dim.level

    # Fresh dict assignments required: plain SQLAlchemy JSON columns, not MutableDict.
    existing_raw = dict(profile.raw_ai_analysis or {})
    existing_raw['runway_snapshot'] = {
        'current_savings': savings,
        'monthly_expenses': expenses,
        'liquid_savings': savings,
        'monthly_essential_burn': expenses,
        'monthly_outside_income': outside_income,
        'venture_experiment_budget': experiment_budget,
        'encumbered_runway_share': effective_encumbered,
        'debt_pressure_level': effective_debt,
        'has_dependants': effective_dependants,
        'high_debt': effective_high_debt,
        'reemployment_months': effective_reemployment,
        'venture_capital_intensity': cap_intensity or prev_pulse.get('venture_capital_intensity'),
        'has_income': has_income,
        'income_stable': has_income,
        'runway_months': runway_months,
        'updated_at': now_iso,
    }
    profile.raw_ai_analysis = existing_raw

    if macro is None or isinstance(macro, dict):
        updated_macro = dict(macro or {})
        updated_pulse = dict(prev_pulse)
        updated_pulse.update({
            'recorded_at': now_iso,
            'financial_runway_months': runway_months,
            'encumbered_runway_share': effective_encumbered,
            'income_stable': has_income,
            'debt_pressure_level': effective_debt,
            'has_dependants': effective_dependants,
            'high_debt': effective_high_debt,
            'reemployment_months': effective_reemployment,
        })
        if savings is not None and expenses is not None:
            updated_pulse['liquid_savings'] = savings
            updated_pulse['monthly_essential_burn'] = expenses
            updated_pulse['monthly_outside_income'] = outside_income
        else:
            updated_pulse['liquid_savings'] = None
            updated_pulse['monthly_essential_burn'] = None
            updated_pulse['monthly_outside_income'] = None
        if 'venture_experiment_budget' in data:
            updated_pulse['venture_experiment_budget'] = experiment_budget
        if cap_intensity is not None:
            updated_pulse['venture_capital_intensity'] = cap_intensity
        updated_macro['_enablement_pulse'] = updated_pulse
        profile.macro_dimension_assessments = updated_macro

    db.session.commit()

    return jsonify({
        'runway_months': runway_months,
        'financial_readiness_score': dim.score,
        'financial_readiness_level': dim.level,
        'provenance_tier': 'V1_CASHFLOW_CALCULATED' if (savings is not None and expenses is not None) else 'V0_SELF_REPORTED',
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
