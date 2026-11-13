"""Bounded, exact finite-decimal amounts; never quantize monetary state.

Fractions keep arithmetic independent of a process-wide Decimal context.
PostgreSQL uses unconstrained NUMERIC; SQLite tests store canonical decimal
text because SQLite NUMERIC affinity would silently convert to binary floats.
"""
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from sqlalchemy.types import Numeric, Text, TypeDecorator


def exact_amount(value) -> Fraction:
    if isinstance(value, bool) or value is None:
        raise ValueError('Amount must be a bounded finite decimal')
    if isinstance(value, Fraction):
        result = value
    else:
        text = str(value)
        # An accepted Fraction can expand to ~10,660 decimal characters.
        # The parser must accept every canonical value the writer can emit.
        if len(text) > 12000:
            raise ValueError('Amount must be a bounded finite decimal')
        try:
            parsed = Decimal(text)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError('Amount must be a bounded finite decimal') from exc
        if (not parsed.is_finite() or abs(parsed.as_tuple().exponent) > 10000
                or len(parsed.as_tuple().digits) > 12000):
            raise ValueError('Amount must be a bounded finite decimal')
        result = Fraction(parsed)
    if result.numerator.bit_length() > 8192 or result.denominator.bit_length() > 8192:
        raise ValueError('Amount must be a bounded finite decimal')
    denominator = result.denominator
    for factor in (2, 5):
        while denominator % factor == 0:
            denominator //= factor
    if denominator != 1:
        raise ValueError('Amount must have a terminating decimal representation')
    return result


def _int_to_digits(n: int) -> str:
    """Render a non-negative integer to base-10 digits without raising the global digit limit."""
    if n == 0:
        return '0'
    chunk_base = 10 ** 1000
    parts: list[str] = []
    while n:
        n, rem = divmod(n, chunk_base)
        parts.append(str(rem).zfill(1000) if n else str(rem))
    return ''.join(reversed(parts))


def decimal_amount(value) -> str:
    amount = exact_amount(value)
    denominator = amount.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    scale = max(twos, fives)
    integer = abs(amount.numerator) * 2 ** (scale - twos) * 5 ** (scale - fives)
    # Chunked divmod rendering avoids Python's int-to-string digit ceiling
    # without weakening that process-wide safety setting. Input size is bounded above.
    digits = _int_to_digits(integer).zfill(scale + 1)
    text = digits if not scale else (digits[:-scale] + '.' + digits[-scale:]).rstrip('0').rstrip('.')
    return ('-' if amount < 0 else '') + text


def public_amount(value):
    """Keep historical whole-credit JSON numbers; fractions are exact strings."""
    if value is None:
        return None
    amount = exact_amount(value)
    return amount.numerator if amount.denominator == 1 else decimal_amount(amount)


class ExactAmount(TypeDecorator):
    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == 'postgresql':
            return dialect.type_descriptor(Numeric(asdecimal=True))
        if dialect.name == 'sqlite':
            return dialect.type_descriptor(Text())
        raise ValueError('Exact amounts require PostgreSQL or SQLite')

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        text = decimal_amount(value)
        return Decimal(text) if dialect.name == 'postgresql' else text

    def process_result_value(self, value, dialect):
        return None if value is None else exact_amount(value)
