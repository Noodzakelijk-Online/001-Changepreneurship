"""Authenticated, payload-free runtime status; never erasure or refund authority.

The caller releases its authentication read transaction first. This module
owns a fresh bounded-SQL transaction and returns only after releasing its locks.
SQL wait budgets are not a claim that every DB driver/OS call is interruptible.
"""
from datetime import UTC, datetime
from time import monotonic

from sqlalchemy import text

from src.models.ai_execution import AIExecution
from src.models.assessment import User, UserSession, db, lock_user_erasure_fences
from src.models.data_consent_log import get_user_consent_status
from src.models.owner_http_operation import OwnerHTTPOperation
from src.services.ai_execution_service import unresolved_execution_query


class PrivacyStatusUnavailable(RuntimeError):
    pass


class PrivacyStatusUnauthorized(PrivacyStatusUnavailable):
    pass


def read_privacy_state(user_id, session_id, token, *, include_consent=False):
    """Recheck exact session/owner; aggregate durable evidence without mutation.

    No execution blocker is NOT deletion completion, account-deletion
    eligibility, provider cancellation, or permission to retry paid work.
    """
    if (any(type(value) is not int or value <= 0 for value in (user_id, session_id))
            or not isinstance(token, str) or not 1 <= len(token) <= 8192
            or type(include_consent) is not bool):
        raise PrivacyStatusUnauthorized('Privacy status authentication unavailable')
    session = db.session()
    if session.in_transaction():
        raise PrivacyStatusUnavailable('Explicit authentication transaction handoff required')
    deadline = monotonic() + 2

    def query(call):
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise PrivacyStatusUnavailable('Privacy status budget expired')
        if session.get_bind().dialect.name == 'postgresql':
            milliseconds = max(1, min(750, int(remaining * 1000)))
            session.execute(text("SELECT set_config('statement_timeout', :statement, true), "
                "set_config('lock_timeout', :lock, true)"),
                {'statement': str(milliseconds), 'lock': str(min(300, milliseconds))})
        elif session.get_bind().dialect.name != 'sqlite':
            raise PrivacyStatusUnavailable('Unsupported privacy status database')
        if monotonic() >= deadline:
            raise PrivacyStatusUnavailable('Privacy status budget expired')
        result = call()
        if monotonic() >= deadline:
            raise PrivacyStatusUnavailable('Privacy status budget expired')
        return result

    def exists(statement):
        value = query(lambda: session.query(statement.exists()).scalar())
        if type(value) is not bool:
            raise PrivacyStatusUnavailable('Privacy status query unconfirmed')
        return value

    def expired(selected):
        return (selected is None or selected.is_active is not True or selected.expires_at is None
            or datetime.now(UTC).replace(tzinfo=None) >= selected.expires_at)

    try:
        query(lambda: lock_user_erasure_fences([user_id], session=session))
        owner = query(lambda: session.query(User.id,
            (User.password_hash == 'DELETED').label('is_deleted')).filter_by(id=user_id).with_for_update().first())
        selected = query(lambda: session.query(UserSession.is_active, UserSession.expires_at).filter_by(
            id=session_id, user_id=user_id, session_token=token).with_for_update().first())
        if owner is None or owner.is_deleted or expired(selected):
            raise PrivacyStatusUnauthorized('Privacy status authentication unavailable')
        consent = query(lambda: get_user_consent_status(user_id)) if include_consent else None
        outer = OwnerHTTPOperation.query.filter_by(user_id=user_id, exit_confirmed_at=None)
        sdk = unresolved_execution_query(user_id)
        local = exists(outer) or exists(sdk.filter(AIExecution.local_exit_confirmed_at.is_(None)))
        unresolved = exists(sdk)
        stopping = (exists(outer.filter(OwnerHTTPOperation.stop_requested_at.is_not(None)))
            or exists(sdk.filter(AIExecution.local_exit_confirmed_at.is_(None), AIExecution.stop_requested_at.is_not(None))))
        if expired(selected):  # query/lock waits must not hide expiry
            raise PrivacyStatusUnauthorized('Privacy status authentication unavailable')
        result = {'execution': {
            'version': 1,
            'state': 'confirmation_pending' if local else 'outcome_pending' if unresolved else 'no_execution_blocker',
            'local_execution_pending': local,
            'local_stop_pending': stopping,
            'reconciliation_pending': unresolved,
            'remote_cancellation_confirmed': False,
        }}
        if include_consent:
            result['consent'] = consent
        session.rollback()
        if monotonic() >= deadline:
            raise PrivacyStatusUnavailable('Privacy status budget expired')
        return result
    except Exception as error:
        try:
            session.rollback()
        except Exception:
            raise PrivacyStatusUnavailable('Privacy status cleanup unconfirmed') from None
        if isinstance(error, PrivacyStatusUnauthorized):
            raise PrivacyStatusUnauthorized('Privacy status authentication unavailable') from None
        raise PrivacyStatusUnavailable('Privacy status unavailable') from None
