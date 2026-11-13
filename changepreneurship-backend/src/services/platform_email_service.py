"""Transactional platform email service (verification, password reset, team invitations)."""
from __future__ import annotations

from collections import deque
from email.message import EmailMessage
import logging
import os
import smtplib
from urllib.parse import urlparse

from flask import current_app, has_app_context

logger = logging.getLogger(__name__)

_OUTBOX: deque[dict] = deque(maxlen=100)


class PlatformEmailService:
    """Delivers platform transactional emails via SMTP or test/dev outbox fallback."""

    @staticmethod
    def public_base_url() -> str:
        raw = ""
        if has_app_context():
            raw = str(current_app.config.get("PLATFORM_PUBLIC_BASE_URL") or "").strip()
        if not raw:
            raw = os.getenv("PLATFORM_PUBLIC_BASE_URL", "").strip()
        if not raw:
            raw = "http://localhost:5173"
        parsed = urlparse(raw)
        if parsed.scheme in {"http", "https"} and parsed.netloc:
            return raw.rstrip("/")
        return "http://localhost:5173"

    @staticmethod
    def get_outbox() -> list[dict]:
        """Return captured test/dev emails cleanly without mutating state."""
        return list(_OUTBOX)

    @staticmethod
    def clear_outbox() -> None:
        """Reset captured test/dev outbox entries."""
        _OUTBOX.clear()

    @classmethod
    def send_email(
        cls,
        *,
        to_email: str,
        subject: str,
        text_body: str,
        category: str = "transactional",
    ) -> dict:
        recipient = (to_email or "").strip()
        if not recipient or "@" not in recipient or "\n" in recipient or "\r" in recipient:
            return {"delivered": False, "mode": "invalid_recipient"}

        smtp_host = os.getenv("PLATFORM_SMTP_HOST", "").strip()
        is_testing = has_app_context() and bool(current_app.testing)
        if is_testing or not smtp_host:
            _OUTBOX.append({
                "to_email": recipient,
                "subject": subject,
                "text_body": text_body,
                "category": category,
            })
            logger.info(
                "[PlatformEmail] queued email category=%s mode=outbox",
                category,
            )
            return {"delivered": True, "mode": "outbox"}

        from_email = os.getenv(
            "PLATFORM_SMTP_FROM_EMAIL",
            "no-reply@changepreneurship.local",
        ).strip()
        username = os.getenv("PLATFORM_SMTP_USERNAME", "").strip()
        password = os.getenv("PLATFORM_SMTP_PASSWORD", "").strip()
        try:
            port = int(os.getenv("PLATFORM_SMTP_PORT", "587").strip() or "587")
        except ValueError:
            port = 587

        message = EmailMessage()
        message["From"] = from_email
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(text_body)

        try:
            with smtplib.SMTP(smtp_host, port, timeout=10) as client:
                client.ehlo()
                try:
                    client.starttls()
                    client.ehlo()
                except smtplib.SMTPException:
                    pass
                if username and password:
                    client.login(username, password)
                client.send_message(message)
            logger.info(
                "[PlatformEmail] sent email category=%s mode=smtp",
                category,
            )
            return {"delivered": True, "mode": "smtp"}
        except Exception as exc:
            logger.warning(
                "[PlatformEmail] smtp delivery failed category=%s error_type=%s",
                category,
                type(exc).__name__,
            )
            return {"delivered": False, "mode": "smtp_error"}
