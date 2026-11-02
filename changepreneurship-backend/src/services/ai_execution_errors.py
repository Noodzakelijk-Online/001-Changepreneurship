"""Shared control exceptions, separate from provider-controlled report data."""


class AIExecutionUncertain(RuntimeError):
    """Retain committed reservations/evidence; no fallback, refund or retry.

    This is an internal execution disposition, not a provider outage, proof of
    local exit, remote cancellation or authority to reconcile a reservation.
    Responses/logs must not expose an exception's arbitrary payload.
    """
