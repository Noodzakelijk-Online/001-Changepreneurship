"""Authentication service - handles user auth logic"""
from datetime import datetime, timedelta
import hashlib
from typing import Optional, Tuple
import logging
import secrets
import re

from flask import current_app, has_app_context
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import select
from src.models.assessment import db, User, UserSession, EntrepreneurProfile
from src.models.credits import INTRODUCTORY_CREDITS
from src.models.startup_growth import UserAuthToken
from src.services import credit_service
from src.services.owner_audit_service import record_owner_event
from src.services.platform_email_service import PlatformEmailService
from src.utils.redis_client import cache_session, delete_session_cache

logger = logging.getLogger(__name__)


class AuthService:
    """Handles authentication business logic"""
    
    EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    MIN_PASSWORD_LENGTH = 12
    MIN_USERNAME_LENGTH = 3
    SESSION_EXPIRY_DAYS = 7
    PASSWORD_SPECIAL_CHARS = re.compile(r'[!@#$%^&*()_+\-=\[\]{};:\'"\\|,.<>/?`~]')

    @staticmethod
    def validate_email(email: str) -> bool:
        """Validate email format"""
        return bool(AuthService.EMAIL_PATTERN.match(email))

    @staticmethod
    def validate_password(password: str) -> Tuple[bool, str]:
        """Validate password strength"""
        if len(password) < AuthService.MIN_PASSWORD_LENGTH:
            return False, f"Password must be at least {AuthService.MIN_PASSWORD_LENGTH} characters"
        if not re.search(r'[A-Za-z]', password):
            return False, "Password must contain at least one letter"
        if not re.search(r'[0-9]', password):
            return False, "Password must contain at least one number"
        if not re.search(r'[A-Z]', password):
            return False, "Password must contain at least one uppercase letter"
        if not AuthService.PASSWORD_SPECIAL_CHARS.search(password):
            return False, "Password must contain at least one special character (!@#$%^&* etc.)"
        return True, ""

    @staticmethod
    def _gate_starter_credits_until_verified() -> bool:
        if not has_app_context():
            return True
        if current_app.config.get("REQUIRE_EMAIL_VERIFICATION_FOR_STARTER_CREDITS"):
            return True
        return not bool(current_app.testing)

    @staticmethod
    def _hash_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @staticmethod
    def create_user(
        username: str,
        email: str,
        password: str,
        *,
        commit: bool = True,
        accept_terms: Optional[bool] = None,
    ) -> Tuple[Optional[User], Optional[str]]:
        """Create new user with profile. Returns (user, error_message)"""
        username = username.strip()
        email = email.strip().lower()
        password = password.strip()

        # Validation
        if len(username) < AuthService.MIN_USERNAME_LENGTH:
            return None, f"Username must be at least {AuthService.MIN_USERNAME_LENGTH} characters"
        
        if not AuthService.validate_email(email):
            return None, "Invalid email format"
        
        valid, msg = AuthService.validate_password(password)
        if not valid:
            return None, msg

        if accept_terms is False:
            return None, "You must accept the Terms of Service and Privacy Notice"

        # Check duplicates — use generic message to prevent user enumeration
        existing = User.query.filter((User.username == username) | (User.email == email)).first()
        if existing:
            return None, "An account with this username or email already exists"

        # Create user and profile
        try:
            now = datetime.utcnow()
            pre_verified = not AuthService._gate_starter_credits_until_verified()
            user = User(
                username=username,
                email=email,
                password_hash=generate_password_hash(password),
                email_verified=pre_verified,
                email_verified_at=now if pre_verified else None,
                terms_accepted_at=now if accept_terms else None,
            )
            db.session.add(user)
            db.session.flush()
            
            profile = EntrepreneurProfile(user_id=user.id)
            db.session.add(profile)
            record_owner_event(
                user_id=user.id,
                event_type="account.created",
                resource_type="user",
                resource_id=user.id,
                metadata={"status": "ACTIVE"},
            )
            if commit:
                db.session.commit()
            
            return user, None
        except Exception as exc:
            db.session.rollback()
            logger.error(
                "[AuthService] create_user failed (error_type=%s)",
                type(exc).__name__,
            )
            return None, "An error occurred while creating your account. Please try again."

    @staticmethod
    def _issue_auth_token(user_id: int, *, purpose: str, ttl_hours: int) -> str:
        now = datetime.utcnow()
        existing_tokens = (
            UserAuthToken.query
            .filter_by(user_id=user_id, purpose=purpose)
            .filter(UserAuthToken.consumed_at.is_(None))
            .all()
        )
        for existing in existing_tokens:
            existing.consumed_at = now
        raw_token = secrets.token_urlsafe(32)
        db.session.add(UserAuthToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=AuthService._hash_token(raw_token),
            expires_at=now + timedelta(hours=ttl_hours),
            created_at=now,
        ))
        return raw_token

    @staticmethod
    def _send_verification_email(user: User, raw_token: str) -> None:
        verify_url = f"{PlatformEmailService.public_base_url()}/verify-email?token={raw_token}"
        PlatformEmailService.send_email(
            to_email=user.email,
            subject="Verify your email to unlock your 15 starter Venture Credits",
            text_body=(
                f"Hi {user.username},\n\n"
                "Please confirm your email address for Changepreneurship by opening the link below:\n"
                f"{verify_url}\n\n"
                f"Once verified, {INTRODUCTORY_CREDITS} starter Venture Credits (€1.50 value) "
                "will be added to your account immediately. This link expires in 48 hours.\n"
            ),
            category="email_verification",
        )

    @staticmethod
    def register(
        username: str,
        email: str,
        password: str,
        *,
        accept_terms: Optional[bool] = None,
    ) -> Tuple[Optional[User], Optional[UserSession], Optional[str]]:
        """Create an account, profile, initial session, and audits atomically."""
        user, error = AuthService.create_user(
            username,
            email,
            password,
            commit=False,
            accept_terms=accept_terms,
        )
        if error:
            return None, None, error

        verification_token = None
        try:
            if not user.email_verified:
                verification_token = AuthService._issue_auth_token(
                    user.id,
                    purpose="email_verification",
                    ttl_hours=48,
                )
            session = AuthService.create_session(user.id, commit=False)
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            logger.error(
                "[AuthService] registration failed (error_type=%s)",
                type(exc).__name__,
            )
            return None, None, (
                "An error occurred while creating your account. Please try again."
            )

        cache_session(
            session.session_token,
            user.id,
            ttl_seconds=AuthService.SESSION_EXPIRY_DAYS * 86400,
        )
        if verification_token is not None:
            AuthService._send_verification_email(user, verification_token)
        return user, session, None

    @staticmethod
    def request_password_reset(email: str) -> None:
        """Issue a password reset token when an active matching user exists."""
        normalized_email = (email or "").strip().lower()
        if not AuthService.validate_email(normalized_email):
            return
        user = User.query.filter_by(email=normalized_email).first()
        if not user or user.password_hash == "DELETED":
            return
        try:
            raw_token = AuthService._issue_auth_token(
                user.id,
                purpose="password_reset",
                ttl_hours=1,
            )
            record_owner_event(
                user_id=user.id,
                event_type="account.password_reset_requested",
                resource_type="user",
                resource_id=user.id,
                metadata={"status": "ACTIVE"},
            )
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            logger.error(
                "[AuthService] request_password_reset failed (error_type=%s)",
                type(exc).__name__,
            )
            return

        reset_url = f"{PlatformEmailService.public_base_url()}/reset-password?token={raw_token}"
        PlatformEmailService.send_email(
            to_email=user.email,
            subject="Reset your Changepreneurship password",
            text_body=(
                f"Hi {user.username},\n\n"
                "We received a request to reset your Changepreneurship password. "
                "Use the single-use link below within 1 hour:\n"
                f"{reset_url}\n\n"
                "If you did not request this, you can safely ignore this message.\n"
            ),
            category="password_reset",
        )

    @staticmethod
    def reset_password_with_token(raw_token: str, new_password: str) -> Tuple[bool, Optional[str]]:
        """Verify a single-use password reset token, update password, and revoke sessions."""
        token_value = (raw_token or "").strip()
        if not token_value:
            return False, "Reset token is required"
        password_clean = (new_password or "").strip()
        valid, msg = AuthService.validate_password(password_clean)
        if not valid:
            return False, msg

        now = datetime.utcnow()
        token_hash = AuthService._hash_token(token_value)
        try:
            token_row = db.session.scalar(
                select(UserAuthToken)
                .where(
                    UserAuthToken.token_hash == token_hash,
                    UserAuthToken.purpose == "password_reset",
                )
                .with_for_update()
            )
            if (
                token_row is None
                or token_row.consumed_at is not None
                or token_row.expires_at <= now
            ):
                db.session.rollback()
                return False, "Reset link is invalid or has expired"

            user = db.session.scalar(
                select(User)
                .where(User.id == token_row.user_id)
                .with_for_update()
            )
            if not user or user.password_hash == "DELETED":
                db.session.rollback()
                return False, "Reset link is invalid or has expired"

            user.password_hash = generate_password_hash(password_clean)
            token_row.consumed_at = now
            active_sessions = UserSession.query.filter_by(user_id=user.id, is_active=True).all()
            revoked_tokens = []
            for active in active_sessions:
                active.is_active = False
                revoked_tokens.append(active.session_token)
            record_owner_event(
                user_id=user.id,
                event_type="account.password_reset_completed",
                resource_type="user",
                resource_id=user.id,
                metadata={"revoked_session_count": len(revoked_tokens), "changed_fields": ["password_hash"]},
            )
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            logger.error(
                "[AuthService] reset_password_with_token failed (error_type=%s)",
                type(exc).__name__,
            )
            return False, "Could not reset password. Please try again."

        for session_token in revoked_tokens:
            delete_session_cache(session_token)
        return True, None

    @staticmethod
    def verify_email_with_token(raw_token: str) -> Tuple[bool, Optional[User], int, Optional[str]]:
        """Verify email address via single-use token and grant starter Venture Credits once."""
        token_value = (raw_token or "").strip()
        if not token_value:
            return False, None, 0, "Verification token is required"

        now = datetime.utcnow()
        token_hash = AuthService._hash_token(token_value)
        try:
            token_row = db.session.scalar(
                select(UserAuthToken)
                .where(
                    UserAuthToken.token_hash == token_hash,
                    UserAuthToken.purpose == "email_verification",
                )
                .with_for_update()
            )
            if (
                token_row is None
                or token_row.consumed_at is not None
                or token_row.expires_at <= now
            ):
                db.session.rollback()
                return False, None, 0, "Verification link is invalid or has expired"

            user = db.session.scalar(
                select(User)
                .where(User.id == token_row.user_id)
                .with_for_update()
            )
            if not user or user.password_hash == "DELETED":
                db.session.rollback()
                return False, None, 0, "Verification link is invalid or has expired"

            account = credit_service.get_or_create_account(user.id, for_update=True)
            was_granted = bool(account.starter_credits_granted)
            user.email_verified = True
            if user.email_verified_at is None:
                user.email_verified_at = now
            token_row.consumed_at = now
            if not was_granted:
                credit_service.grant_starter_credits_if_eligible(user.id)
                granted = INTRODUCTORY_CREDITS
            else:
                granted = 0
            record_owner_event(
                user_id=user.id,
                event_type="account.email_verified",
                resource_type="user",
                resource_id=user.id,
                metadata={"starter_credits_granted": granted},
            )
            db.session.commit()
            return True, user, granted, None
        except Exception as exc:
            db.session.rollback()
            logger.error(
                "[AuthService] verify_email_with_token failed (error_type=%s)",
                type(exc).__name__,
            )
            return False, None, 0, "Could not verify email. Please try again."

    @staticmethod
    def resend_verification_email(user: User) -> Tuple[bool, str]:
        """Issue and dispatch a fresh verification email if not yet verified."""
        if user.email_verified:
            return False, "Email is already verified"
        try:
            raw_token = AuthService._issue_auth_token(
                user.id,
                purpose="email_verification",
                ttl_hours=48,
            )
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            logger.error(
                "[AuthService] resend_verification_email failed (error_type=%s)",
                type(exc).__name__,
            )
            return False, "Could not send verification email right now"
        AuthService._send_verification_email(user, raw_token)
        return True, "Verification email sent"

    @staticmethod
    def authenticate(
        username_or_email: str,
        password: str,
    ) -> Optional[Tuple[User, UserSession]]:
        """Authenticate and create the session in one user-locked transaction."""
        identifier = username_or_email.strip().lower()

        try:
            user = db.session.scalar(
                select(User)
                .where((User.username == identifier) | (User.email == identifier))
                .with_for_update()
            )

            if (
                not user
                or user.password_hash == 'DELETED'
                or not check_password_hash(user.password_hash, password)
            ):
                db.session.rollback()
                return None

            user.last_login = datetime.utcnow()
            session = AuthService._build_session(user.id)
            db.session.add(session)
            db.session.flush()
            record_owner_event(
                user_id=user.id,
                event_type="account.session_created",
                resource_type="user_session",
                resource_id=session.id,
                metadata={"status": "ACTIVE"},
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        cache_session(
            session.session_token,
            user.id,
            ttl_seconds=AuthService.SESSION_EXPIRY_DAYS * 86400,
        )
        return user, session

    @staticmethod
    def _build_session(user_id: int) -> UserSession:
        token = secrets.token_urlsafe(32)
        expires_at = datetime.utcnow() + timedelta(days=AuthService.SESSION_EXPIRY_DAYS)
        return UserSession(
            user_id=user_id,
            session_token=token,
            expires_at=expires_at,
        )

    @staticmethod
    def create_session(user_id: int, *, commit: bool = True) -> UserSession:
        """Create new user session with Redis caching"""
        try:
            session = AuthService._build_session(user_id)
            db.session.add(session)
            db.session.flush()
            record_owner_event(
                user_id=user_id,
                event_type="account.session_created",
                resource_type="user_session",
                resource_id=session.id,
                metadata={"status": "ACTIVE"},
            )
            if commit:
                db.session.commit()
        except Exception:
            if commit:
                db.session.rollback()
            raise

        if commit:
            # Cache in Redis (best-effort)
            cache_session(
                session.session_token,
                user_id,
                ttl_seconds=AuthService.SESSION_EXPIRY_DAYS * 86400,
            )
        
        return session

    @staticmethod
    def invalidate_session(session: UserSession) -> None:
        """Invalidate user session"""
        if session.is_active is False:
            delete_session_cache(session.session_token)
            return
        try:
            session.is_active = False
            record_owner_event(
                user_id=session.user_id,
                event_type="account.session_revoked",
                resource_type="user_session",
                resource_id=session.id,
                metadata={"status": "INACTIVE"},
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        delete_session_cache(session.session_token)
