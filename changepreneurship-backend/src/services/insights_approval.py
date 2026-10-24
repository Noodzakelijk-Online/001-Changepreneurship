"""Private verified approval binding; no token/prompt/report persistence."""
from dataclasses import dataclass
from datetime import UTC, datetime
from fractions import Fraction
import hashlib
from uuid import UUID

from src.utils.exact_amount import exact_amount


def approval_fingerprint(approval_id):
    if not isinstance(approval_id, str):
        raise ValueError('Approval identity is invalid')
    parsed = UUID(approval_id)
    if str(parsed) != approval_id or parsed.version != 4:
        raise ValueError('Approval identity is invalid')
    return hashlib.sha256(b'changepreneurship-insights-approval:v2\0' + parsed.bytes).hexdigest()


@dataclass(frozen=True, slots=True, repr=False)
class InsightsApprovalBinding:
    """Internal value created only after exact signed-quote validation."""
    user_id: int
    attempt_key: str
    fingerprint: str
    expires_at: datetime
    actual_cost_eur: Fraction
    billed_credits: Fraction
    input_tokens: int
    output_tokens: int
    provider: str
    model: str
    markup_multiplier: Fraction

    def matches(self, *, user_id, attempt_key, actual_cost_eur, billed_credits,
                input_tokens, output_tokens, provider, model, markup_multiplier):
        return (
            type(self.user_id) is int and self.user_id == user_id
            and self.attempt_key == attempt_key
            and isinstance(self.fingerprint, str) and len(self.fingerprint) == 64
            and all(char in '0123456789abcdef' for char in self.fingerprint)
            and self.expires_at.tzinfo is not None
            and datetime.now(UTC) <= self.expires_at
            and self.actual_cost_eur == exact_amount(actual_cost_eur)
            and self.billed_credits == exact_amount(billed_credits)
            and self.input_tokens == input_tokens and self.output_tokens == output_tokens
            and self.provider == provider and self.model == model
            and self.markup_multiplier == exact_amount(markup_multiplier)
        )
