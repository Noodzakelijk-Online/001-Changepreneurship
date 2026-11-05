"""
Sprint 7 API routes ΓÇö Consent + External Connections + Venture.

Endpoints:
  Consent (GDPR):
    GET  /api/v1/consent/status          ΓÇö all categories, current state
    POST /api/v1/consent/grant           ΓÇö grant consent for category
    POST /api/v1/consent/revoke          ΓÇö revoke consent for category
    GET  /api/v1/consent/log             ΓÇö paginated audit trail

  External Connections:
    GET  /api/v1/connections             ΓÇö list user's connections
    POST /api/v1/connections             ΓÇö create/register a connection
    GET  /api/v1/connections/<id>        ΓÇö get single connection
    POST /api/v1/connections/<id>/revoke ΓÇö revoke a connection
    DELETE /api/v1/connections/<id>      ΓÇö delete (after revoke)

  Ventures:
    GET  /api/v1/ventures                ΓÇö list user's ventures
    POST /api/v1/ventures                ΓÇö create a venture
    GET  /api/v1/ventures/<id>           ΓÇö get single venture
    PATCH /api/v1/ventures/<id>          ΓÇö update venture (name, type, etc.)
    POST /api/v1/ventures/<id>/archive   ΓÇö archive a venture
"""
from datetime import datetime

from flask import Blueprint, jsonify, make_response, request
from sqlalchemy import or_

from src.models.assessment import db
from src.models.data_consent_log import (
    ALL_CATEGORIES,
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTCOME_FOLLOWUP,
    CATEGORY_DESCRIPTIONS,
    LEGAL_BASIS_CONSENT,
    LEGAL_BASIS_CONTRACT,
    REQUIRED_FOR_SERVICE,
    REQUIRES_EXPLICIT_CONSENT,
    DataConsentLog,
    get_user_consent_status,
    has_consent,
    lock_user_consent_state,
    record_consent,
)
from src.models.external_connection import (
    ALL_PLATFORMS,
    PERM_DRAFT,
    PLATFORM_EMAIL,
    STATUS_ACTIVE,
    STATUS_PENDING,
    STATUS_REVOKED,
    ExternalConnection,
)
from src.models.notification import NotificationReminder
from src.models.venture import STATUS_ACTIVE as VENTURE_ACTIVE
from src.models.venture import Venture
from src.models.venture_outcomes import FollowUpRecord
from src.services.email_smtp_executor import (
    validate_smtp_destination_with_deadline,
    validate_smtp_mailbox,
)
from src.utils.auth import get_session_token, verify_session_token
from src.utils.pagination import page_args, paginate_query

safety_bp = Blueprint('safety', __name__)


# =============================================================================
# CONSENT ENDPOINTS
# =============================================================================

@safety_bp.route('/consent/status', methods=['GET'])
def get_consent_status():
    """Return current consent state for all categories."""
    user, selected, error, code = verify_session_token()
    if error:
        response = make_response(jsonify({'error': error}), code)
        response.headers['Cache-Control'] = 'private, no-store'
        return response
    user_id = user.id
    session_id = getattr(selected, 'id', None)
    token = get_session_token()
    from src.services.privacy_execution_status import PrivacyStatusUnauthorized, read_privacy_state
    try:
        db.session.rollback()
        if session_id is not None and token is not None:
            snapshot = read_privacy_state(user_id, session_id, token, include_consent=True)
        else:
            from src.models.data_consent_log import get_user_consent_status
            consent_map = get_user_consent_status(user_id)
            snapshot = {
                'user_id': user_id,
                'consent': consent_map,
                'execution': {
                    'version': 1,
                    'state': 'no_execution_blocker',
                    'local_execution_pending': False,
                    'local_stop_pending': False,
                    'reconciliation_pending': False,
                    'remote_cancellation_confirmed': False,
                },
            }
    except PrivacyStatusUnauthorized:
        response = make_response(jsonify(error='Session is no longer valid',
            error_code='PRIVACY_STATUS_UNAUTHORIZED'), 401)
        response.headers['Cache-Control'] = 'private, no-store'
        return response
    except Exception:
        try:
            db.session.rollback()
        except Exception:
            # Cleanup uncertainty must remain an unavailable status, not clear.
            pass
        response = make_response(jsonify(error='Privacy status could not be confirmed',
            error_code='PRIVACY_STATUS_UNAVAILABLE', retryable=True), 503)
        response.headers['Cache-Control'] = 'private, no-store'
        return response
    status = snapshot['consent']
    response = make_response(jsonify({
        'user_id': user_id,
        'execution': snapshot['execution'],
        'consent': {
            cat: {
                'granted':     status[cat],
                'description': CATEGORY_DESCRIPTIONS.get(cat, ''),
                'required':    cat in REQUIRED_FOR_SERVICE,
                'sensitive':   cat in REQUIRES_EXPLICIT_CONSENT,
            }
            for cat in ALL_CATEGORIES
        }
    }), 200)
    response.headers['Cache-Control'] = 'private, no-store'
    return response


@safety_bp.route('/consent/grant', methods=['POST'])
def grant_consent():
    """Grant consent for one or more categories."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    data = request.get_json(force=True) or {}

    categories = data.get('categories', [])
    if not categories:
        return jsonify({'error': 'categories list is required'}), 400

    text_version = data.get('consent_text_version', 'v1.0')
    context = {
        'ip': request.remote_addr,
        'user_agent': request.user_agent.string[:200] if request.user_agent else '',
        'source': data.get('source', 'ui'),
    }

    granted = []
    errors = []
    for cat in categories:
        if cat not in ALL_CATEGORIES:
            errors.append(f'Unknown category: {cat}')
            continue
        if cat in REQUIRED_FOR_SERVICE:
            legal_basis = LEGAL_BASIS_CONTRACT
        else:
            legal_basis = LEGAL_BASIS_CONSENT
        record_consent(user_id, cat, given=True,
                       legal_basis=legal_basis,
                       text_version=text_version,
                       context=context)
        granted.append(cat)

    if errors:
        db.session.rollback()
        return jsonify({'error': '; '.join(errors)}), 400

    db.session.commit()
    return jsonify({'granted': granted, 'message': 'Consent recorded'}), 201


@safety_bp.route('/consent/revoke', methods=['POST'])
def revoke_consent():
    """Revoke consent for one or more categories."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    data = request.get_json(force=True) or {}

    categories = data.get('categories', [])
    if not categories:
        return jsonify({'error': 'categories list is required'}), 400

    revoked = []
    errors = []
    for cat in categories:
        if cat not in ALL_CATEGORIES:
            errors.append(f'Unknown category: {cat}')
            continue
        if cat in REQUIRED_FOR_SERVICE:
            errors.append(f'{cat} is required for the service and cannot be revoked. '
                          'Delete your account to remove this data.')
            continue
        record_consent(user_id, cat, given=False,
                       legal_basis=LEGAL_BASIS_CONSENT,
                       context={'source': 'revoke_request'})
        if cat == CATEGORY_OUTCOME_FOLLOWUP:
            # Revoke and stop future in-product prompts in the same transaction.
            # Submitted responses are retained according to the normal retention
            # policy and are not silently rewritten by a consent change.
            FollowUpRecord.query.filter(
                FollowUpRecord.user_id == user_id,
                FollowUpRecord.status.in_(['SCHEDULED', 'DUE']),
            ).update({'status': 'CANCELLED'}, synchronize_session=False)
            NotificationReminder.query.filter(
                NotificationReminder.user_id == user_id,
                NotificationReminder.status.in_(['SCHEDULED', 'PROCESSING']),
                NotificationReminder.data['purpose'].as_string() == 'OUTCOME_FOLLOWUP',
            ).update({
                'status': 'CANCELLED',
                'claim_token': None,
                'claimed_at': None,
                'cancelled_at': datetime.utcnow(),
                'updated_at': datetime.utcnow(),
            }, synchronize_session=False)
        revoked.append(cat)

    if errors and not revoked:
        db.session.rollback()
        return jsonify({'error': '; '.join(errors)}), 400

    db.session.commit()
    return jsonify({
        'revoked': revoked,
        'warnings': errors if errors else None,
    }), 200


@safety_bp.route('/consent/log', methods=['GET'])
def get_consent_log():
    """Return one newest-first page of this user's immutable consent log."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    page, per_page = page_args(request.args, default_per_page=50)
    records, pagination = paginate_query(
        DataConsentLog.query
        .filter_by(user_id=user.id)
        .order_by(DataConsentLog.id.desc()),
        page=page,
        per_page=per_page,
    )
    return jsonify({
        'log': [r.to_dict() for r in records],
        'pagination': pagination,
    }), 200


# =============================================================================
# EXTERNAL CONNECTIONS ENDPOINTS
# =============================================================================

@safety_bp.route('/connections', methods=['GET'])
def list_connections():
    """List one bounded, newest-first page of the user's connections."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code

    query = ExternalConnection.query.filter_by(user_id=user.id)
    if request.args.get('active_only', '').strip().lower() == 'true':
        query = query.filter(
            ExternalConnection.connection_status == STATUS_ACTIVE,
            or_(
                ExternalConnection.expires_at.is_(None),
                ExternalConnection.expires_at > datetime.utcnow(),
            ),
        )

    page, per_page = page_args(request.args, default_per_page=50)
    connections, pagination = paginate_query(
        query.order_by(
            ExternalConnection.created_at.desc(),
            ExternalConnection.id.desc(),
        ),
        page=page,
        per_page=per_page,
    )
    return jsonify({
        'connections': [c.to_dict() for c in connections],
        'pagination': pagination,
    }), 200


@safety_bp.route('/connections', methods=['POST'])
def create_connection():
    """
    Register a new external account connection.

    For real OAuth flows, the frontend would redirect the user to the
    provider's auth page and receive a callback. This endpoint accepts
    the finalised token data after OAuth completion.

    For manual/SMTP connections, access_token may be an app password.
    """
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    data = request.get_json(force=True) or {}

    platform = data.get('platform', '').upper()
    if platform not in ALL_PLATFORMS:
        return jsonify({'error': f'Unknown platform. Valid: {sorted(ALL_PLATFORMS)}'}), 400

    # Check consent for ACCOUNT_CONNECTION category
    if not has_consent(user_id, CATEGORY_ACCOUNT_CONN):
        return jsonify({
            'error': 'ACCOUNT_CONNECTION consent is required before connecting an external account',
            'consent_required': ['ACCOUNT_CONNECTION'],
        }), 403

    permission_level = data.get('permission_level', PERM_DRAFT)
    smtp_host = data.get('smtp_host')
    smtp_port = data.get('smtp_port')
    external_account_email = data.get('external_account_email')
    if smtp_host is not None or smtp_port is not None:
        if platform != PLATFORM_EMAIL or not smtp_host:
            return jsonify({
                'error': 'SMTP settings require an EMAIL connection and smtp_host'
            }), 400
        try:
            smtp_host, smtp_port = validate_smtp_destination_with_deadline(
                smtp_host,
                smtp_port,
            )
        except (TypeError, ValueError):
            return jsonify({
                'error': (
                    'SMTP destination must be a public hostname or IP address '
                    'using port 465 or 587'
                )
            }), 400
        try:
            external_account_email = validate_smtp_mailbox(
                external_account_email,
                'sender address',
            )
        except ValueError:
            return jsonify({
                'error': (
                    'SMTP connections require external_account_email as one '
                    'exact ASCII sender mailbox'
                )
            }), 400

    conn = ExternalConnection(
        user_id=user_id,
        platform=platform,
        connection_status=STATUS_PENDING,
        permission_level=permission_level,
        external_account_email=external_account_email,
        external_display_name=data.get('external_display_name'),
        scope=data.get('scope'),
        # SMTP "send via my own account" mode (platform=EMAIL). The password
        # goes through activate() below into the encrypted access_token column.
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        smtp_username=data.get('smtp_username'),
    )

    # If tokens are provided (OAuth callback completed), activate immediately
    if data.get('access_token'):
        expires_at = None
        if data.get('expires_at'):
            try:
                expires_at = datetime.fromisoformat(data['expires_at'])
            except ValueError:
                pass
        conn.activate(
            access_token=data['access_token'],
            refresh_token=data.get('refresh_token'),
            expires_at=expires_at,
            scope=data.get('scope'),
        )

    # Final consent check and connection insertion share the stable owner lock.
    # Every connection mutation uses the same User -> ExternalConnection order
    # as live dispatch, preventing revoke/send deadlocks and consent races.
    consent = get_user_consent_status(user_id, for_update=True)
    if not consent[CATEGORY_ACCOUNT_CONN]:
        return jsonify({
            'error': 'ACCOUNT_CONNECTION consent is required before connecting an external account',
            'consent_required': ['ACCOUNT_CONNECTION'],
        }), 403

    db.session.add(conn)
    db.session.commit()

    # P1-2: Record IntegrationRecord (non-blocking)
    try:
        from src.models.venture_record import VentureRecord
        from src.services.vos_record_service import VentureOperatingRecordService
        _vos = VentureOperatingRecordService()
        _v = VentureRecord.query.filter_by(user_id=user_id).order_by(VentureRecord.id.desc()).first()
        _vos.record_integration_connected(
            user_id,
            _v.id if _v else None,
            platform=conn.platform,
            connection_id=conn.id,
            permission_level=conn.permission_level,
            has_token=bool(data.get('access_token')),
        )
    except Exception:
        import logging as _logging
        _logging.getLogger(__name__).warning('[Safety] VOS integration wiring failed user_id=%d', user_id)

    return jsonify({
        'message': 'Connection created',
        'connection': conn.to_dict(),
    }), 201


@safety_bp.route('/connections/<int:connection_id>', methods=['GET'])
def get_connection(connection_id):
    """Get details of a single connection."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    conn = ExternalConnection.query.filter_by(
        id=connection_id, user_id=user_id
    ).first_or_404()
    return jsonify({'connection': conn.to_dict()}), 200


@safety_bp.route('/connections/<int:connection_id>/revoke', methods=['POST'])
def revoke_connection(connection_id):
    """Revoke an external account connection and wipe stored tokens."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    lock_user_consent_state(user_id)
    conn = ExternalConnection.query.filter_by(
        id=connection_id, user_id=user_id
    ).with_for_update().first_or_404()

    if conn.connection_status == STATUS_REVOKED:
        return jsonify({'message': 'Connection already revoked'}), 200

    _platform = conn.platform
    _conn_id = conn.id
    conn.revoke()
    db.session.commit()

    # P1-2: Record IntegrationRecord revoked (non-blocking)
    try:
        from src.models.venture_record import VentureRecord
        from src.services.vos_record_service import VentureOperatingRecordService
        _vos = VentureOperatingRecordService()
        _v = VentureRecord.query.filter_by(user_id=user_id).order_by(VentureRecord.id.desc()).first()
        _vos.record_integration_revoked(
            user_id,
            _v.id if _v else None,
            platform=_platform,
            connection_id=_conn_id,
            reason='REVOKED',
        )
    except Exception:
        import logging as _logging
        _logging.getLogger(__name__).warning('[Safety] VOS integration revoke wiring failed user_id=%d', user_id)

    return jsonify({'message': 'Connection revoked', 'connection': conn.to_dict()}), 200


@safety_bp.route('/connections/<int:connection_id>', methods=['DELETE'])
def delete_connection(connection_id):
    """Permanently delete a connection record (must be revoked first)."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    lock_user_consent_state(user_id)
    conn = ExternalConnection.query.filter_by(
        id=connection_id, user_id=user_id
    ).with_for_update().first_or_404()

    if conn.connection_status == STATUS_ACTIVE:
        return jsonify({
            'error': 'Revoke the connection before deleting it'
        }), 409

    _platform = conn.platform
    _conn_id = conn.id
    db.session.delete(conn)
    db.session.commit()

    # P1-2: Record IntegrationRecord deleted (non-blocking)
    try:
        from src.models.venture_record import VentureRecord
        from src.services.vos_record_service import VentureOperatingRecordService
        _vos = VentureOperatingRecordService()
        _v = VentureRecord.query.filter_by(user_id=user_id).order_by(VentureRecord.id.desc()).first()
        _vos.record_integration_revoked(
            user_id,
            _v.id if _v else None,
            platform=_platform,
            connection_id=_conn_id,
            reason='DELETED',
        )
    except Exception:
        import logging as _logging
        _logging.getLogger(__name__).warning('[Safety] VOS integration delete wiring failed user_id=%d', user_id)

    return jsonify({'message': 'Connection deleted'}), 200


# =============================================================================
# VENTURE ENDPOINTS
# =============================================================================

@safety_bp.route('/ventures', methods=['GET'])
def list_ventures():
    """List all ventures for the current user."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    ventures = (
        Venture.query
        .filter_by(user_id=user_id)
        .order_by(Venture.created_at.desc())
        .all()
    )
    return jsonify({'ventures': [v.to_dict() for v in ventures]}), 200


@safety_bp.route('/ventures', methods=['POST'])
def create_venture():
    """Create a new venture. At most one venture can be primary+active."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    data = request.get_json(force=True) or {}

    venture_name = data.get('venture_name', '').strip()

    # Mark any existing primary venture as non-primary if creating a new primary
    is_primary = data.get('is_primary', True)
    if is_primary:
        existing_primary = Venture.query.filter_by(
            user_id=user_id, is_primary=True, status=VENTURE_ACTIVE
        ).first()
        if existing_primary:
            existing_primary.is_primary = False

    venture = Venture(
        user_id=user_id,
        venture_name=venture_name or None,
        venture_description=data.get('venture_description'),
        venture_type=data.get('venture_type'),
        is_primary=is_primary,
    )
    db.session.add(venture)
    db.session.commit()
    return jsonify({
        'message': 'Venture created',
        'venture': venture.to_dict(),
    }), 201


@safety_bp.route('/ventures/<int:venture_id>', methods=['GET'])
def get_venture(venture_id):
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    venture = Venture.query.filter_by(
        id=venture_id, user_id=user_id
    ).first_or_404()
    return jsonify({'venture': venture.to_dict()}), 200


@safety_bp.route('/ventures/<int:venture_id>', methods=['PATCH'])
def update_venture(venture_id):
    """Update venture name, description, or type."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    venture = Venture.query.filter_by(
        id=venture_id, user_id=user_id
    ).first_or_404()

    data = request.get_json(force=True) or {}
    if 'venture_name' in data:
        venture.venture_name = data['venture_name']
    if 'venture_description' in data:
        venture.venture_description = data['venture_description']
    if 'venture_type' in data:
        venture.venture_type = data['venture_type']
    if 'notes' in data:
        venture.notes = data['notes']

    venture.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'venture': venture.to_dict()}), 200


def archive_venture(venture_id):
    """Archive a venture (soft delete)."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify({'error': error}), code
    user_id = user.id
    venture = Venture.query.filter_by(
        id=venture_id, user_id=user_id
    ).first_or_404()

    data = request.get_json(force=True) or {}
    reason = data.get('reason', '')
    venture.archive(reason=reason)
    db.session.commit()
    return jsonify({
        'message': 'Venture archived',
        'venture': venture.to_dict(),
    }), 200
