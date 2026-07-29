"""
EmailSmtpExecutor — Sprint 3

First real (non-sandbox) live executor: sends an outreach email via the
user's OWN connected SMTP account (CEO §11.1 — the platform acts through
the user's own account, it does not own a mailbox or relay on their behalf).

This does NOT fake execution. It opens a real SMTP connection using the
credentials stored on the user's ExternalConnection (platform=EMAIL) and
sends a real message. Idempotent via content_hash, like SandboxWebhookExecutor.

What this deliberately does NOT do yet (tracked in SPRINT_TASKS.md):
  - Resolve "who to send to" from a contact/CRM picker — the caller must
    supply an explicit, already-approved recipient_email in action.action_data.
  - OAuth (Gmail/Outlook) — this is app-password/SMTP-credential only.

Required action.action_data fields:
  recipient_email  (str, required)  — must already be user-approved
  subject          (str, optional)  — falls back to the drafted subject in action.result_data
  message_body     (str, optional) — falls back to the drafted body in action.result_data
"""
import logging
import smtplib
import ssl
from datetime import datetime
from email.mime.text import MIMEText
from typing import Optional

logger = logging.getLogger(__name__)

EXECUTOR_TYPE = 'EMAIL_SMTP'
EXECUTION_MODE = 'LIVE_EXTERNAL_SEND'


class EmailSmtpExecutor:
    """Sends a real email through the user's connected SMTP account."""

    def execute(self, action, user_id: int, venture_id: Optional[int] = None,
                connection_id: Optional[int] = None) -> dict:
        from src.models.assessment import db
        from src.models.email_send_log import EmailSendLog
        from src.models.external_connection import ExternalConnection, STATUS_ACTIVE
        from src.models.user_action import UserAction

        # Serialize sends of one approved action.  The lock spans the provider
        # call deliberately: a second web request must observe the completed
        # audit record instead of racing a duplicate external email.
        action = UserAction.query.filter_by(id=action.id, user_id=user_id).with_for_update().first()
        if not action:
            raise RuntimeError('Action no longer exists or does not belong to this user')

        if not connection_id:
            raise RuntimeError('EmailSmtpExecutor requires an active EMAIL connection_id')

        connection = ExternalConnection.query.filter_by(
            id=connection_id, user_id=user_id, platform='EMAIL',
        ).first()
        if not connection or connection.connection_status != STATUS_ACTIVE:
            raise RuntimeError('No active EMAIL connection found for this user')
        if not connection.smtp_host:
            raise RuntimeError('EMAIL connection is missing smtp_host — reconnect the account')
        from_address = connection.smtp_username or connection.external_account_email
        password = connection.access_token  # decrypted transparently by the property
        if not from_address or not password:
            raise RuntimeError('EMAIL connection is missing an authenticated sender address or credential')

        data = action.action_data or {}
        draft = (action.result_data or {}).get('draft') or action.result_data or {}
        recipient_email = data.get('recipient_email')
        subject = data.get('subject') or draft.get('subject') or f'Regarding {action.title or "your venture"}'
        body = data.get('message_body') or draft.get('message_body') or data.get('body')

        if not recipient_email:
            raise RuntimeError(
                'EmailSmtpExecutor requires action_data.recipient_email — '
                'no recipient has been approved for this action yet'
            )
        if not body:
            raise RuntimeError('EmailSmtpExecutor requires a message body (action_data.message_body)')

        content_hash = EmailSendLog.payload_hash(recipient_email, subject, body)

        existing = EmailSendLog.query.filter_by(
            action_id=action.id, content_hash=content_hash, status='SENT',
        ).first()
        if existing:
            raise RuntimeError(
                f'Action {action.id} already sent to {recipient_email} '
                f'(log_id={existing.id}). Cannot send twice.'
            )

        log = EmailSendLog(
            user_id=user_id,
            venture_id=venture_id,
            action_id=action.id,
            connection_id=connection.id,
            recipient_email=recipient_email,
            subject=subject,
            content_hash=content_hash,
            status='PENDING',
        )
        db.session.add(log)
        # Commit the attempt before SMTP accepts bytes. SMTP has no portable
        # idempotency primitive, so an interrupted PENDING attempt must be
        # resolved by a human rather than risking a duplicate email.
        db.session.commit()

        started_at = datetime.utcnow()
        try:
            msg = MIMEText(body, 'plain', 'utf-8')
            msg['Subject'] = subject
            msg['From'] = from_address
            msg['To'] = recipient_email

            port = connection.smtp_port or 587
            if port == 465:
                context = ssl.create_default_context()
                with smtplib.SMTP_SSL(connection.smtp_host, port, context=context, timeout=15) as server:
                    if from_address and password:
                        server.login(from_address, password)
                    response = server.sendmail(from_address, [recipient_email], msg.as_string())
            else:
                with smtplib.SMTP(connection.smtp_host, port, timeout=15) as server:
                    server.ehlo()
                    if not server.has_extn('STARTTLS'):
                        raise RuntimeError('SMTP server does not offer STARTTLS; refusing plaintext credential delivery')
                    server.starttls(context=ssl.create_default_context())
                    server.ehlo()
                    server.login(from_address, password)
                    response = server.sendmail(from_address, [recipient_email], msg.as_string())

            finished_at = datetime.utcnow()
            log.status = 'SENT'
            log.smtp_response = str(response) if response else 'OK (accepted by all recipients)'
            log.sent_at = finished_at
            connection.last_used_at = finished_at
            db.session.commit()

        except (smtplib.SMTPException, OSError, RuntimeError) as exc:
            log.smtp_response = str(exc)[:500]
            db.session.commit()
            logger.error('[EmailSmtpExecutor] send failed action_id=%s: %s', action.id, exc)
            raise RuntimeError(f'Email send failed: {exc}') from exc

        logger.info(
            '[EmailSmtpExecutor] action_id=%s sent to=%s connection_id=%s',
            action.id, recipient_email, connection.id,
        )

        return {
            'artifact_type':        'EMAIL_SMTP_DELIVERY',
            'execution_mode':       EXECUTION_MODE,
            'executor_type':        EXECUTOR_TYPE,
            'connection_id':        connection.id,
            'recipient_email':      recipient_email,
            'subject':              subject,
            'content_hash':         content_hash,
            'execution_started_at': started_at.isoformat(),
            'execution_finished_at': log.sent_at.isoformat(),
            'result_summary':       f'Email sent to {recipient_email} via {connection.smtp_host}.',
            'email_log_id':         log.id,
            'manual_confirmation_required': False,
        }
