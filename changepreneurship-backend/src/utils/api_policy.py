"""Shared API request policy, installed once before routes and the limiter.

This configures actual Flask hooks; pushing a request context alone does not
execute them. It does not authenticate a token, initialize storage or start an
executor. Main and owned-request factories must use the same implementation.
"""
from http import HTTPStatus
from urllib.parse import urlsplit

from flask import current_app, jsonify, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from src.utils.api_auth_contract import anonymous_access_reason
from src.utils.auth import get_session_credential, get_session_token
from src.utils.production_config import is_production_environment
from src.utils.readiness_payloads import ReadinessDataError

_EXTENSION_KEY = 'changepreneurship_api_policy'
_SENSITIVE_PATHS = ('/api/auth/', '/api/users')


def canonicalize_allowed_origin(value):
    """Match browser Origin serialization for an allowed root URL."""
    value = value.strip()
    return value[:-1] if value.endswith('/') else value


def configure_api_policy(app, *, allowed_origins):
    """Install one ordered policy set; caller still owns routes and limiter.

    Origins are copied into this application's configuration, not a module
    global shared with another Flask instance. Reconfigure by recreating the app
    so CORS and origin policy use the same startup snapshot.
    """
    if _EXTENSION_KEY in app.extensions:
        raise RuntimeError('API policy is already configured')
    if not isinstance(allowed_origins, (list, tuple)) or any(
            not isinstance(value, str) for value in allowed_origins):
        raise ValueError('Allowed origins must be an explicit sequence')
    origins = tuple(canonicalize_allowed_origin(value) for value in allowed_origins if value.strip())
    if is_production_environment():
        if not origins:
            raise ValueError('Production requires explicit HTTPS origins')
        for origin in origins:
            parsed = urlsplit(origin)
            if ('*' in origin or parsed.scheme != 'https' or not parsed.netloc
                    or parsed.path or parsed.query or parsed.fragment):
                raise ValueError('Production requires explicit HTTPS origins')
    app.config['API_ALLOWED_ORIGINS'] = origins
    CORS(app, resources={r'/api/*': {
        'origins': origins,
        'methods': ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
        'allow_headers': ['Content-Type', 'Authorization', 'Idempotency-Key'],
        'supports_credentials': True,
    }})
    # Preserve main's registration order. Flask runs after_request in reverse.
    app.after_request(set_security_headers)
    app.after_request(normalize_api_error_envelope)
    app.register_error_handler(HTTPException, handle_api_http_error)
    app.register_error_handler(ReadinessDataError, handle_readiness_data_error)
    app.register_error_handler(Exception, handle_unexpected_error)
    app.before_request(enforce_anonymous_api_boundary)
    app.before_request(audit_log)
    app.before_request(csrf_origin_check)
    app.extensions[_EXTENSION_KEY] = True


def set_security_headers(response):
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    if response.headers.get('Referrer-Policy') != 'no-referrer':
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Content-Security-Policy'] = (
        "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    )
    response.headers['Permissions-Policy'] = 'camera=(), geolocation=(), microphone=()'
    if is_production_environment():
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response


def _default_error_message(status_code):
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return 'Request failed'


def _is_api_path(path):
    return path == '/api' or path.startswith('/api/')


def normalize_api_error_envelope(response):
    """Preserve existing error fields and normalize bounded retry metadata."""
    if not _is_api_path(request.path) or response.status_code < 400 or not response.is_json:
        return response
    payload = response.get_json(silent=True)
    normalized = dict(payload) if isinstance(payload, dict) else {'data': payload}
    error = normalized.get('error')
    if not isinstance(error, str) or not error.strip():
        error = next((normalized[field] for field in ('message', 'detail')
            if isinstance(normalized.get(field), str) and normalized[field].strip()),
            _default_error_message(response.status_code))
    normalized['success'] = False
    normalized['error'] = error
    if response.status_code == 429:
        try:
            retry_after_seconds = int(response.headers.get('Retry-After'))
        except (TypeError, ValueError):
            retry_after_seconds = 60
        retry_after_seconds = max(1, min(retry_after_seconds, 86_400))
        normalized['code'] = 'RATE_LIMITED'
        normalized['retry_after_seconds'] = retry_after_seconds
        response.headers['Retry-After'] = str(retry_after_seconds)
    response.set_data(current_app.json.dumps(normalized) + '\n')
    return response


def handle_api_http_error(error):
    if not _is_api_path(request.path):
        return error
    return jsonify({'error': error.description or error.name}), error.code or 500


def handle_unexpected_error(error):
    current_app.logger.error('Unhandled exception for %s %s error_type=%s',
        request.method, request.path, type(error).__name__)
    return jsonify({'error': 'Internal server error'}), 500


def handle_readiness_data_error(error):
    # Import lazily: the shared policy also initializes owned-request apps.
    from src.models.assessment import db

    db.session.rollback()
    return jsonify({
        'success': False,
        'error': 'Your venture guidance needs review before you can continue.',
        'error_code': 'VENTURE_GUIDANCE_REVIEW_REQUIRED',
    }), 409


def enforce_anonymous_api_boundary():
    """Reject missing credentials before registered, non-allowlisted work."""
    if current_app.testing and not current_app.config.get(
            'ENFORCE_ANONYMOUS_API_BOUNDARY_IN_TESTS', False):
        return
    if (not _is_api_path(request.path) or request.endpoint is None
            or request.method == 'OPTIONS'
            or anonymous_access_reason(request.endpoint, testing=current_app.testing)):
        return
    if not get_session_token():
        return jsonify({'error': 'No session token provided'}), 401


def audit_log():
    if request.path.startswith(_SENSITIVE_PATHS):
        token_present = bool(request.headers.get('Authorization') or request.cookies.get('session_token'))
        current_app.logger.info('[AUDIT] %s %s ip=%s token=%s', request.method,
            request.path, request.remote_addr, 'present' if token_present else 'none')


def csrf_origin_check():
    """Preserve Cookie/Bearer distinction and exact production origin checks."""
    if not is_production_environment() or request.method in ('GET', 'HEAD', 'OPTIONS'):
        return
    allowed = set(current_app.config['API_ALLOWED_ORIGINS'])
    origin = request.headers.get('Origin')
    if not origin and (referer := request.headers.get('Referer')):
        parsed = urlsplit(referer)
        origin = f'{parsed.scheme}://{parsed.netloc}'
    using_cookie_auth = get_session_credential()[1] == 'cookie'
    if using_cookie_auth and not origin:
        current_app.logger.warning('[CSRF] Blocked cookie-authenticated request without Origin or Referer')
        return jsonify({'error': 'Forbidden'}), 403
    if origin and origin not in allowed:
        current_app.logger.warning('[CSRF] Blocked request from origin: %s', origin)
        return jsonify({'error': 'Forbidden'}), 403
