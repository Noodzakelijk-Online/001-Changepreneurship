"""Authentication for the internal sandbox webhook."""
import hashlib
import hmac
import os

SECRET_ENV = "SANDBOX_WEBHOOK_SECRET"
SIGNATURE_HEADER = "X-Sandbox-Signature"
_MIN_SECRET_BYTES = 32


class SandboxSigningConfigurationError(RuntimeError):
    """Raised when sandbox execution has no dedicated signing secret."""


def sandbox_signing_secret() -> bytes:
    value = os.environ.get(SECRET_ENV, "")
    secret = value.encode("utf-8")
    if len(secret) < _MIN_SECRET_BYTES:
        raise SandboxSigningConfigurationError(
            f"{SECRET_ENV} must contain at least {_MIN_SECRET_BYTES} bytes "
            "when sandbox execution is enabled"
        )
    return secret


def sign_sandbox_body(body: bytes) -> str:
    digest = hmac.new(sandbox_signing_secret(), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_sandbox_signature(body: bytes, supplied_signature: str | None) -> bool:
    if not isinstance(supplied_signature, str):
        return False
    return hmac.compare_digest(sign_sandbox_body(body), supplied_signature)
