from flask import request, current_app
from src.models.assessment import UserSession, User, db


def get_session_token():
    """Return the bearer token or HttpOnly session cookie for this request."""
    session_token = request.headers.get('Authorization', '')
    if session_token.startswith('Bearer '):
        session_token = session_token[7:].strip()
    return session_token or request.cookies.get('session_token', '')


def verify_session_token():
    """Verify session token from Authorization header or HttpOnly cookie."""
    try:
        session_token = get_session_token()

        if not session_token:
            return None, None, {'error': 'No session token provided'}, 401

        session = UserSession.query.filter_by(
            session_token=session_token,
            is_active=True
        ).first()

        if not session or session.is_expired():
            return None, None, {'error': 'Invalid or expired session'}, 401

        user = db.session.get(User, session.user_id)
        if not user:
            return None, None, {'error': 'User not found'}, 404
        if user.password_hash == 'DELETED':
            return None, None, {'error': 'Account has been deleted'}, 401

        return user, session, None, None
    except Exception as exc:
        current_app.logger.error(
            "Session verification failed (error_type=%s)",
            type(exc).__name__,
        )
        return None, None, {'error': 'Internal server error'}, 500
