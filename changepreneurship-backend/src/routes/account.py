"""Account management routes ΓÇö change password, update username."""
from flask import Blueprint, request, jsonify, current_app
from sqlalchemy import select
from werkzeug.security import check_password_hash, generate_password_hash

from src.models.assessment import User, UserSession, db
from src.services.auth_service import AuthService
from src.services.owner_audit_service import record_owner_event
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.redis_client import delete_session_cache

account_bp = Blueprint('account', __name__)
auth_service = AuthService()


@account_bp.route('/auth/change-password', methods=['POST'])
@limiter.limit('5 per minute; 20 per hour')
def change_password():
    """Change authenticated user's password. Requires current password for verification."""
    user, _, error, status = verify_session_token()
    if error:
        return jsonify(error), status

    data = request.get_json()
    if not data:
        return jsonify({'error': 'Request body required'}), 400

    current_password = data.get('current_password', '')
    new_password = data.get('new_password', '')

    if not current_password or not new_password:
        return jsonify({'error': 'current_password and new_password are required'}), 400

    if not check_password_hash(user.password_hash, current_password):
        return jsonify({'error': 'Current password is incorrect'}), 401

    valid, msg = auth_service.validate_password(new_password)
    if not valid:
        return jsonify({'error': msg}), 422

    if current_password == new_password:
        return jsonify({'error': 'New password must differ from the current password'}), 422

    try:
        locked_user = db.session.scalar(
            select(User)
            .where(User.id == user.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if (
            not locked_user
            or locked_user.password_hash == 'DELETED'
            or not check_password_hash(
                locked_user.password_hash,
                current_password,
            )
        ):
            db.session.rollback()
            return jsonify({'error': 'Current password is incorrect'}), 401

        sessions = UserSession.query.filter_by(user_id=user.id).all()
        session_tokens = [session.session_token for session in sessions]
        revoked_session_count = 0
        for session in sessions:
            if session.is_active:
                session.is_active = False
                revoked_session_count += 1
        locked_user.password_hash = generate_password_hash(new_password)
        record_owner_event(
            user_id=locked_user.id,
            event_type='account.password_changed',
            resource_type='user',
            resource_id=locked_user.id,
            metadata={
                'changed_fields': ['password_hash'],
                'revoked_session_count': revoked_session_count,
            },
        )
        db.session.commit()
        for token in session_tokens:
            delete_session_cache(token)
        current_app.logger.info('[Account] Password changed for user %s', user.id)
        return jsonify({
            'success': True,
            'message': 'Password changed successfully. Sign in again.',
            'reauthentication_required': True,
        })
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(
            '[Account] change_password error user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to update password'}), 500


@account_bp.route('/users/me', methods=['PATCH'])
@limiter.limit('10 per minute')
def update_me():
    """Update authenticated user's own username."""
    user, _, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json()
    if not data:
        return jsonify({'error': 'Request body required'}), 400

    new_username = data.get('username', '').strip()
    if not new_username:
        return jsonify({'error': 'username is required'}), 400

    if len(new_username) < AuthService.MIN_USERNAME_LENGTH:
        return jsonify({'error': f'Username must be at least {AuthService.MIN_USERNAME_LENGTH} characters'}), 422

    if len(new_username) > 64:
        return jsonify({'error': 'Username must be 64 characters or fewer'}), 422

    if new_username == user.username:
        return jsonify({'success': True, 'user': user.to_dict()})

    conflict = User.query.filter(User.username == new_username, User.id != user.id).first()
    if conflict:
        return jsonify({'error': 'Username is already taken'}), 409

    try:
        user.username = new_username
        record_owner_event(
            user_id=user.id,
            event_type='account.profile_updated',
            resource_type='user',
            resource_id=user.id,
            metadata={'changed_fields': ['username']},
        )
        db.session.commit()
        return jsonify({'success': True, 'user': user.to_dict()})
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(
            '[Account] update_me error user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Failed to update profile'}), 500
