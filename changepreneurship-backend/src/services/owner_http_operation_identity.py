"""Payload-free private identity values; no ORM, founder models or SQL policy.

These values do not authenticate users or establish execution/exit evidence.
The database service alone validates and mutates durable operation records.
"""
import hmac
import re
import secrets
from uuid import UUID, uuid4


class OuterOperationUnavailable(RuntimeError):
    """Missing, stale, stopped and wrong-role claims are indistinguishable."""


class _PrivateValue:
    __slots__ = ()

    def __setattr__(self, _name, _value):
        raise AttributeError('Private operation claims are immutable')

    def __delattr__(self, _name):
        raise AttributeError('Private operation claims are immutable')

    def __repr__(self):
        return 'PrivateOuterOperationClaim()'

    def __bool__(self):
        raise TypeError('Inspect the explicit operation disposition')


class OwnerHTTPBinding(_PrivateValue):
    __slots__ = ('operation_id', 'request_incarnation', 'supervisor_incarnation', 'worker_incarnation', 'token')

    def __init__(self, operation_id, request_incarnation, supervisor_incarnation, worker_incarnation, token):
        for field, value in zip(self.__slots__, (operation_id, request_incarnation,
                supervisor_incarnation, worker_incarnation, token), strict=True):
            object.__setattr__(self, field, value)


class OwnerHTTPAuthority(_PrivateValue):
    __slots__ = ('binding', 'exit_capability')

    def __init__(self, binding, exit_capability):
        object.__setattr__(self, 'binding', binding)
        object.__setattr__(self, 'exit_capability', exit_capability)


def new_operation_authority():
    """Generate identity before mutation, so a lost prepare ACK remains known."""
    return OwnerHTTPAuthority(OwnerHTTPBinding(str(uuid4()), secrets.token_hex(16),
        str(uuid4()), str(uuid4()), secrets.token_urlsafe(32)), secrets.token_urlsafe(32))


def _binding(claim):
    if type(claim) is not OwnerHTTPBinding:
        raise OuterOperationUnavailable('Outer operation unavailable')
    try:
        if (any(str(UUID(value)) != value for value in
                (claim.operation_id, claim.supervisor_incarnation, claim.worker_incarnation))
                or not isinstance(claim.request_incarnation, str)
                or re.fullmatch('[0-9a-f]{32}', claim.request_incarnation) is None
                or not isinstance(claim.token, str) or re.fullmatch('[A-Za-z0-9_-]{32,128}', claim.token) is None):
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise OuterOperationUnavailable('Outer operation unavailable') from None
    return claim


def _authority(authority):
    if (type(authority) is not OwnerHTTPAuthority or not isinstance(authority.exit_capability, str)
            or re.fullmatch('[A-Za-z0-9_-]{32,128}', authority.exit_capability) is None):
        raise OuterOperationUnavailable('Outer operation unavailable')
    binding = _binding(authority.binding)
    if hmac.compare_digest(binding.token, authority.exit_capability):
        raise OuterOperationUnavailable('Outer operation unavailable')
    return binding
