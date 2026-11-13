"""Authentication routes - user registration, login, session management"""
import os
from flask import Blueprint, request, jsonify, current_app, make_response

from src.models.assessment import User, EntrepreneurProfile, db
from src.services.auth_service import AuthService
from src.utils.redis_client import get_session_user
from src.utils.auth import get_session_token, verify_session_token
from src.utils.limiter import limiter
from src.utils.production_config import is_production_environment

auth_bp = Blueprint('auth', __name__)
auth_service = AuthService()

_IS_PROD = is_production_environment()


def _set_session_cookie(response, token, max_age):
    """Attach an HttpOnly session cookie to a response."""
    response.set_cookie(
        'session_token',
        token,
        max_age=max_age,
        httponly=True,
        secure=_IS_PROD,
        samesite='Strict',
        path='/'
    )
    return response


@auth_bp.route('/register', methods=['POST'])
@limiter.limit("30 per minute; 200 per hour")
def register():
    """Register new user"""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    username = data.get('username', '')
    email = data.get('email', '')
    password = data.get('password', '')
    accept_terms = data.get('accept_terms', None)

    if not all([username, email, password]):
        return jsonify({'error': 'Username, email, and password are required'}), 400

    user, session, error = auth_service.register(
        username,
        email,
        password,
        accept_terms=accept_terms,
    )
    if error:
        status = 409 if 'already' in error else 400
        return jsonify({'error': error}), status

    response = make_response(jsonify({
        'message': 'User registered successfully',
        'user': user.to_dict(),
        'session_token': session.session_token,
        'expires_at': session.expires_at.isoformat()
    }), 201)
    _set_session_cookie(response, session.session_token, max_age=7 * 24 * 3600)
    return response


@auth_bp.route('/forgot-password', methods=['POST'])
@limiter.limit("5 per minute; 20 per hour")
def forgot_password():
    """Accept a password reset request without enumerating existing accounts."""
    data = request.get_json(silent=True) or {}
    email = data.get('email', '')
    if not isinstance(email, str) or not email.strip():
        return jsonify({'error': 'Email is required'}), 400

    auth_service.request_password_reset(email)
    return jsonify({
        'message': 'If an account exists for that email, a password reset link has been sent.'
    }), 200


@auth_bp.route('/reset-password', methods=['POST'])
@limiter.limit("10 per minute; 30 per hour")
def reset_password():
    """Complete password recovery with a valid single-use reset token."""
    data = request.get_json(silent=True) or {}
    token = data.get('token', '')
    password = data.get('password', '')
    if not isinstance(token, str) or not token.strip() or not isinstance(password, str) or not password.strip():
        return jsonify({'error': 'Token and new password are required'}), 400

    ok, error = auth_service.reset_password_with_token(token, password)
    if not ok:
        return jsonify({'error': error or 'Reset link is invalid or has expired'}), 400

    response = make_response(jsonify({'message': 'Password reset successfully. Please sign in again.'}), 200)
    response.delete_cookie('session_token', path='/')
    return response


@auth_bp.route('/verify-email', methods=['POST'])
@limiter.limit("20 per minute; 60 per hour")
def verify_email():
    """Verify founder email and grant one-time starter Venture Credits."""
    data = request.get_json(silent=True) or {}
    token = data.get('token', '')
    if not isinstance(token, str) or not token.strip():
        return jsonify({'error': 'Verification token is required'}), 400

    ok, user, granted, error = auth_service.verify_email_with_token(token)
    if not ok:
        return jsonify({'error': error or 'Verification link is invalid or has expired'}), 400

    return jsonify({
        'message': 'Email verified successfully',
        'email_verified': True,
        'starter_credits_granted': granted,
        'user': user.to_dict(),
    }), 200


@auth_bp.route('/resend-verification', methods=['POST'])
@limiter.limit("5 per hour")
def resend_verification():
    """Send a fresh email verification link to the signed-in founder."""
    user, _, error, status = verify_session_token()
    if error:
        return jsonify(error), status

    if user.email_verified:
        return jsonify({
            'message': 'Email is already verified',
            'email_verified': True,
            'sent': False,
        }), 200

    sent, message = auth_service.resend_verification_email(user)
    if not sent:
        return jsonify({'error': message}), 500
    return jsonify({
        'message': message,
        'email_verified': False,
        'sent': True,
    }), 200


@auth_bp.route('/login', methods=['POST'])
@limiter.limit("10 per minute; 50 per hour")
def login():
    """Authenticate user and create session"""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    username_or_email = data.get('username') or data.get('email') or ''
    password = data.get('password', '')

    if not username_or_email or not password:
        return jsonify({'error': 'Username/email and password are required'}), 400

    authenticated = auth_service.authenticate(username_or_email, password)
    if not authenticated:
        return jsonify({'error': 'Invalid credentials'}), 401

    user, session = authenticated

    response = make_response(jsonify({
        'message': 'Login successful',
        'user': user.to_dict(),
        'session_token': session.session_token,
        'expires_at': session.expires_at.isoformat()
    }))
    _set_session_cookie(response, session.session_token, max_age=7 * 24 * 3600)
    return response


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """Invalidate user session"""
    user, session, error, status = verify_session_token()
    if error:
        return jsonify(error), status

    if session:
        auth_service.invalidate_session(session)

    response = make_response(jsonify({'message': 'Logout successful'}))
    response.delete_cookie('session_token', path='/')
    return response


@auth_bp.route('/verify', methods=['GET'])
@limiter.limit("1000 per hour")
def verify_session():
    """Verify session token validity"""
    user, session, error, status = verify_session_token()
    if error:
        return jsonify(error), status

    # Redis is a response hint only. SQL remains authoritative for the exact
    # token's active state, expiry, and owner.
    cached_user_id = get_session_user(get_session_token())
    session_data = session.to_dict()
    session_data.pop('session_token', None)
    session_data['from_cache'] = cached_user_id == user.id
    return jsonify({
        'valid': True,
        'user': user.to_dict(),
        'session': session_data
    })


@auth_bp.route('/profile', methods=['GET'])
def get_profile():
    """Get user profile"""
    user, _, error, status = verify_session_token()
    if error:
        return jsonify(error), status

    profile = EntrepreneurProfile.query.filter_by(user_id=user.id).first()
    if not profile:
        return jsonify({'error': 'Profile not found'}), 404

    return jsonify({
        'user': user.to_dict(),
        'profile': profile.to_dict()
    })
