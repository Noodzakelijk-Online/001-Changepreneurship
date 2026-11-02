"""Private scalar authentication before quota, founder hydration or collection.

Only the fixed marked worker installs an invocation/callback. A public header,
configuration switch or ordinary factory request cannot create this authority.
"""
from datetime import datetime

from flask import current_app, jsonify, request

from src.models.assessment import User, UserSession, db, lock_user_erasure_fences
from src.services.ai_execution_errors import AIExecutionUncertain


def _owned():
    from src.services.insights_http_runtime import _is_pending_transport
    return _is_pending_transport(current_app)


def install_owned_authentication(app):
    def authenticate():
        if not _owned() or request.method == 'OPTIONS':
            return
        from src.services.insights_owned_operation import _invocation
        from src.services.owner_http_registry_runtime import _valid_authentication
        from src.utils.auth import get_session_credential
        invocation = _invocation()
        if invocation.outer_binding is None or invocation.authenticate is None or invocation.authentication is not None:
            raise AIExecutionUncertain('Owned authentication is unavailable')
        token, source = get_session_credential()
        if not token:
            return jsonify(error='No session token provided'), 401
        value = invocation.authenticate(token, source)
        if not _valid_authentication(value):
            raise AIExecutionUncertain('Owned authentication is unconfirmed')
        invocation.authentication = (value['owner_id'], value['session_id'], value['status_code'], token, source)
        # Preserve the original invalid-token IP quota. The actual view's
        # scalar-only early response rejects it; no full entity is loaded.
    app.before_request(authenticate)


def owned_identity(*, require_bound=False):
    """Fresh pinned scalar identity; None only for unmarked/invalid requests.

    A positive session result is not a binding permit. Canonical User then
    Session locks serialize erasure and invalidate/remap races. No full entity
    is hydrated by this hook, including the method/consent denial path.
    """
    if not _owned():
        return None
    from src.services.insights_owned_operation import _invocation
    from src.services.owner_http_operation_service import require_admission_for_locked_owner
    from src.utils.auth import get_session_credential
    invocation = _invocation()
    identity = invocation.authentication
    if identity is None:
        raise AIExecutionUncertain('Owned authentication is unavailable')
    owner_id, session_id, status, token, source = identity
    if status == 401 or (token, source) != get_session_credential():
        return None
    if require_bound and (status != 200 or request.method != 'POST'):
        return None
    lock_user_erasure_fences([owner_id])
    owner = db.session.query(User.id, (User.password_hash == 'DELETED').label('deleted')).filter_by(
        id=owner_id).with_for_update().first()
    session = db.session.query(UserSession.id, UserSession.expires_at).filter_by(
        id=session_id, user_id=owner_id, session_token=token, is_active=True).with_for_update().first()
    if owner is None or owner.deleted or session is None or datetime.utcnow() > session.expires_at:
        return None
    if require_bound:
        require_admission_for_locked_owner(owner_id, invocation.outer_binding)
    return owner_id, session_id


def owned_early_response():
    """Method/consent denials retain quota parity, without full User hydration."""
    if not _owned():
        return None
    identity = owned_identity()
    if identity is None:
        return jsonify(error='Invalid or expired session'), 401
    if request.method != 'POST':
        response = jsonify(success=False, error='Use POST to generate AI insights')
        response.headers['Allow'] = 'POST'
        return response, 405
    from src.services.insights_owned_operation import _invocation, _unavailable
    if _invocation().authentication[2] == 403:
        from src.models.data_consent_log import CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE, get_user_consent_status
        status = get_user_consent_status(identity[0])
        category = next((key for key in (CATEGORY_AI_PROCESSING, CATEGORY_SENSITIVE) if not status.get(key)), None)
        if category is None:
            return _unavailable()  # A later regrant cannot manufacture a binding ACK.
        code = 'AI_PROCESSING_CONSENT_REQUIRED' if category == CATEGORY_AI_PROCESSING else 'SENSITIVE_DATA_CONSENT_REQUIRED'
        return jsonify(success=False, error=f'{category} consent is required before generating AI insights',
            error_code=code, consent_required=[category], retryable=False, credits_charged=False), 403
    return None
