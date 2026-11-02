"""Bind actual native SDK evidence to a durable owner/reservation claim.

Not activated by ai_routes yet. This controller never charges, refunds, settles,
publishes a report or interprets unknown ACKs as permission to retry.
"""
from dataclasses import dataclass, field
import math
from time import monotonic

from src.services.ai_execution_errors import AIExecutionUncertain
from src.services.ai_execution_registry_channel import RegistryChannel, RegistryUnavailable
from src.services.ai_native_runtime import NativeOutcome, run_groq_worker
from src.utils.operator_safety_stop import AI_PROVIDER, is_capability_stopped


@dataclass(frozen=True)
class RegisteredOutcome:
    native: NativeOutcome = field(repr=False)
    claim: object = field(repr=False)
    registry_confirmed: bool
    registry_cleanup_confirmed: bool
    durable_status: dict | None = field(default=None, repr=False)
    executor_incarnation: str | None = field(default=None, repr=False)

    @property
    def completed_provider_response(self):
        if (self.registry_confirmed and self.registry_cleanup_confirmed
                and self.native.provider_outcome == 'SUCCEEDED'
                and self.native.local_exit_confirmed and self.native.cleanup_confirmed
                and self.durable_status is not None
                and self.durable_status.get('local_state') == 'EXIT_CONFIRMED'
                and self.durable_status.get('provider_outcome') == 'SUCCEEDED'):
            return self.native.response
        return None


def run_registered_groq(database_url, user_id, reservation_id, attempt_key,
        request, api_key, *, deadline, outer_binding=None, registry_channel=None):
    """Use a committed raw reservation; caller must release old owner locks.

    The SDK phase reserves a separate tail for durable exit ACK and registry
    process cleanup. The absolute deadline is server-owned, never input to the
    canonical request identity. OS process creation retains platform limits.
    """
    if (type(deadline) not in (int, float) or not math.isfinite(deadline)
            or not 3 < deadline - monotonic() <= 120):
        raise ValueError('Invalid registered execution budget')
    channel = None
    native = NativeOutcome('UNKNOWN', 'CONTROL_UNAVAILABLE', False, False, False)
    status, confirmed = None, False
    try:
        if registry_channel is not None:
            if type(registry_channel) is not RegistryChannel or outer_binding is None:
                raise RegistryUnavailable('Invalid prewarmed execution registry')
            channel = registry_channel
            channel.prepare(database_url, user_id, reservation_id, attempt_key,
                deadline=deadline, outer_binding=outer_binding)
        else:
            if outer_binding is not None:
                raise RegistryUnavailable('Prewarmed execution registry required')
            channel = RegistryChannel(database_url, user_id, reservation_id, attempt_key, deadline=deadline)

        def stop_requested(work_deadline):
            if channel is None:
                raise RegistryUnavailable('Execution registry is not prepared')
            return is_capability_stopped(AI_PROVIDER) or channel.stop_requested(work_deadline)

        native = run_groq_worker(request, api_key, deadline=deadline - 2,
            admit=channel.admit, stop_requested=stop_requested, cleanup_seconds=1)
        try:
            status = channel.finish(native, deadline - 0.5)
            exited = native.local_exit_confirmed and native.cleanup_confirmed
            # A committed UNKNOWN-local ACK is distinct from remote outcome.
            # Before admission, no input was authorized, yet an ambiguous
            # Popen result still cannot prove that local execution has exited.
            provider = status.get('provider_outcome') if isinstance(status, dict) else None
            provider_matches = (provider == native.provider_outcome if exited else
                provider in ('UNKNOWN', 'NOT_DISPATCHED')
                and (not native.input_attempted or provider == 'UNKNOWN'))
            confirmed = (isinstance(status, dict)
                and status.get('local_state') == ('EXIT_CONFIRMED' if exited else 'UNKNOWN')
                and provider_matches)
        except RegistryUnavailable:
            pass  # never retry a lost mutation ACK or replace the raw fence
    except Exception:
        # Includes validation/budget expiry after PREPARED committed. Until the
        # route adopts this typed outcome, no generic error path may refund it.
        raise AIExecutionUncertain('Execution admission or control is unconfirmed') from None
    finally:
        if channel is not None:
            channel.close()
    return RegisteredOutcome(native, channel.claim, confirmed, channel.cleanup_confirmed,
        status, channel.incarnation)
