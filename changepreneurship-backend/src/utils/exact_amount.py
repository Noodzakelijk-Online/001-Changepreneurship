"""Bounded, exact finite-decimal amounts; never quantize monetary state.

Fractions keep arithmetic independent of a process-wide Decimal context.
PostgreSQL uses unconstrained NUMERIC; SQLite tests store canonical decimal
text because SQLite NUMERIC affinity would silently convert to binary floats.
"""
from decimal import Decimal
from fractions import Fraction
import re

from sqlalchemy.types import Numeric, Text, TypeDecorator

_DECIMAL_RE = re.compile(r'^\s*([+-]?)(?:([0-9]+)(?:\.([0-9]*))?|\.([0-9]+))(?:[eE]([+-]?[0-9]+))?\s*$')


def _digits_to_int(digits: str) -> int:
    """Parse base-10 digits in bounded chunks without raising the global digit limit."""
    if not digits:
        return 0
    result = 0
    chunk_size = 1000
    chunk_base = 10 ** chunk_size
    for start in range(0, len(digits), chunk_size):
        chunk = digits[start:start + chunk_size]
        scale = chunk_base if len(chunk) == chunk_size else 10 ** len(chunk)
        result = result * scale + int(chunk)
    return result


def exact_amount(value) -> Fraction:
    if isinstance(value, bool) or value is None:
        raise ValueError('Amount must be a bounded finite decimal')
    if isinstance(value, Fraction):
        result = value
    elif isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError('Amount must be a bounded finite decimal')
        sign, digits, exponent = value.as_tuple()
        if abs(exponent) > 10000 or len(digits) > 12000:
            raise ValueError('Amount must be a bounded finite decimal')
        num = _digits_to_int(''.join(str(d) for d in digits))
        if sign:
            num = -num
        result = Fraction(num * (10 ** exponent)) if exponent >= 0 else Fraction(num, 10 ** (-exponent))
    else:
        text = str(value)
        # An accepted Fraction can expand to ~10,660 decimal characters.
        # The parser must accept every canonical value the writer can emit
        # without calling Decimal(text) (which fails under _pydecimal when >4300 digits).
        if len(text) > 12000:
            raise ValueError('Amount must be a bounded finite decimal')
        match = _DECIMAL_RE.fullmatch(text)
        if match is None:
            raise ValueError('Amount must be a bounded finite decimal')
        sign_str, int_a, frac_a, frac_b, exp_str = match.groups()
        int_part = int_a or ''
        frac_part = frac_a if frac_a is not None else (frac_b or '')
        all_digits = int_part + frac_part
        try:
            exp_val = int(exp_str) if exp_str is not None else 0
        except ValueError as exc:
            raise ValueError('Amount must be a bounded finite decimal') from exc
        exponent = exp_val - len(frac_part)
        if abs(exponent) > 10000 or len(all_digits) > 12000:
            raise ValueError('Amount must be a bounded finite decimal')
        num = _digits_to_int(all_digits)
        if sign_str == '-':
            num = -num
        result = Fraction(num * (10 ** exponent)) if exponent >= 0 else Fraction(num, 10 ** (-exponent))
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
