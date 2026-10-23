"""Approved-only owned HTTP operation and retained private disclosure authority.

Not an outer listener/pool or a preview/cache-only success implementation. No
public field/configuration can install the private invocation or disclose guard.
"""
from contextlib import contextmanager
import hashlib
import json
import re
from time import monotonic, time
from uuid import UUID

from flask import g, jsonify, request
from itsdangerous import BadSignature

from src.models.ai_execution import AIExecution
from src.models.assessment import db, lock_user_erasure_fences
from src.models.credits import AI_INSIGHTS_ATTEMPT_PREFIX, AI_INSIGHTS_CREDIT_DESCRIPTION, CATEGORY_AI_REASONING
from src.services import credit_service
from src.services.ai_execution_errors import AIExecutionUncertain
from src.services.insights_transaction_guard import _RetainedTransaction
from src.services.personal_cache_service import PersonalCacheState

_HEX = re.compile('[0-9a-f]{32}')
_KEY = '_changepreneurship_owned_invocation'


def _wire_digest(status, headers, body, nonce, incarnation):
    value = [status, headers, body, nonce, incarnation]
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, allow_nan=False,
        separators=(',', ':')).encode('ascii')).hexdigest()


class _Invocation:
    __slots__ = ('deadline', 'incarnation', 'request', 'guard', 'outer_binding', 'authenticate', 'authentication', 'registry_channel')

    def __init__(self, deadline, incarnation):
        self.deadline, self.incarnation = deadline, incarnation
        self.request, self.guard = request._get_current_object(), None
        self.outer_binding = self.authenticate = self.authentication = None
        self.registry_channel = None


@contextmanager
def _owned_invocation(deadline, incarnation, *, outer_binding=None, authenticate=None, registry_channel=None):
    from src.services.insights_preparation_runtime import _valid_deadline
    if not _valid_deadline(deadline) or not isinstance(incarnation, str) or not _HEX.fullmatch(incarnation):
        raise AIExecutionUncertain('Owned invocation is unavailable')
    previous = getattr(g, _KEY, None)
    if previous is not None:
        raise AIExecutionUncertain('Owned invocation cannot be nested')
    invocation = _Invocation(deadline, incarnation)
    if outer_binding is not None:
        from src.services.owner_http_operation_service import _binding
        _binding(outer_binding)
        if outer_binding.request_incarnation != incarnation or not callable(authenticate):
            raise AIExecutionUncertain('Owned authentication binding changed')
        invocation.outer_binding, invocation.authenticate = outer_binding, authenticate
    invocation.registry_channel = registry_channel
    setattr(g, _KEY, invocation)
    try:
        yield invocation
    finally:
        try:
            if invocation.guard is not None:
                invocation.guard.close()
        finally:
            delattr(g, _KEY)


def _invocation():
    invocation = getattr(g, _KEY, None)
    if (type(invocation) is not _Invocation
            or invocation.request is not request._get_current_object()
            or monotonic() >= invocation.deadline):
        raise AIExecutionUncertain('Owned invocation is unavailable')
    return invocation


def _disclosure_for(response):
    invocation = getattr(g, _KEY, None)
    if invocation is None or invocation.guard is None:
        return None
    _invocation()
    if response is not invocation.guard.response:
        raise AIExecutionUncertain('Owned response identity changed')
    return invocation.guard


class _Disclosure:
    """One original SQL transaction, exact claim and exact response through ACK."""
    __slots__ = ('invocation', 'service', 'owner', 'entry', 'attempt', 'digest',
        'claim', 'executor', 'retained', 'response', 'body', 'wire', 'committed')

    def __init__(self, invocation, service, owner, entry, attempt, digest, execution):
        self.invocation, self.service, self.owner = invocation, service, owner
        self.entry, self.attempt, self.digest = entry, attempt, digest
        self.claim, self.executor = execution.claim, execution.executor_incarnation
        self.retained = self.response = self.body = self.wire = None
        self.committed = False

    def enter(self):
        session = db.session()
        if session.in_transaction() or db.engine.url.drivername != 'postgresql+psycopg':
            raise AIExecutionUncertain('Disclosure transaction handoff is unavailable')
        lock_user_erasure_fences([self.owner])
        self.retained = _RetainedTransaction(session)
        if not credit_service._registered_publication_state(self.entry, self.owner,
                self.attempt, self.digest, self.claim):
            raise AIExecutionUncertain('Disclosure authority is unavailable')
        self.retained.require_original()
        self.check()

    def check(self):
        if self.committed or _invocation() is not self.invocation or self.retained is None:
            raise AIExecutionUncertain('Disclosure lifetime is unavailable')
        self.retained.require_original()
        if self.invocation.outer_binding is not None:
            from src.services.owner_http_operation_service import require_admission_for_locked_owner
            require_admission_for_locked_owner(self.owner, self.invocation.outer_binding)
        if (not isinstance(self.executor, str) or str(UUID(self.executor)) != self.executor
                or db.session.query(AIExecution.executor_incarnation).filter_by(
                    id=self.claim.execution_id, user_id=self.owner,
                    reservation_id=self.entry).scalar() != self.executor
                or not credit_service._registered_publication_state(self.entry, self.owner,
                    self.attempt, self.digest, self.claim)
                or self.service.probe_personal_cache_state(self.owner) is not PersonalCacheState.AVAILABLE):
            raise AIExecutionUncertain('Disclosure authority is unconfirmed')
        self.retained.require_original()

    def bind(self, response):
        self.response, self.body = response, bytes(response.get_data())

    def seal(self, response, frame):
        self.check()
        if response is not self.response or response.status_code != 200 or response.get_data() != self.body:
            raise AIExecutionUncertain('Disclosure response changed')
        self.wire = _wire_digest(frame['status_code'], frame['headers'], frame['body'],
            frame['nonce'], self.invocation.incarnation)
        return self.wire

    def accept(self, response, frame):
        from src.services.insights_http_runtime import _headers
        import base64
        self.check()
        current = _wire_digest(response.status_code,
            _headers(list(response.headers.items()), request=False),
            base64.b64encode(response.get_data()).decode('ascii'), frame['nonce'],
            self.invocation.incarnation)
        if response is not self.response or self.wire is None or current != self.wire:
            raise AIExecutionUncertain('Disclosure response changed')

    def finish(self, response, frame):
        # Called AFTER valid private ACK and response-close callbacks, while
        # the original locks remain held. Never call the committing legacy API.
        self.accept(response, frame)
        if not credit_service._resolve_attempt_in_current_transaction(self.entry,
                self.owner, self.attempt, AI_INSIGHTS_CREDIT_DESCRIPTION, self.digest,
                execution_claim=self.claim):
            raise AIExecutionUncertain('Disclosure resolution is unconfirmed')
        self.retained.require_original()
        db.session.commit()  # Missing commit ACK is uncertain, never refund/retry.
        self.committed = True
        if monotonic() >= self.invocation.deadline:
            raise AIExecutionUncertain('Disclosure completion exceeded its budget')

    def close(self):
        if not self.committed:
            try:
                db.session.rollback()
            except Exception:
                raise AIExecutionUncertain('Disclosure cleanup is unconfirmed') from None


def _unavailable():
    return jsonify(success=False, error='AI insights execution is not available through this transport yet.',
        error_code='AI_EXECUTION_CONTROL_UNAVAILABLE', retryable=False, credits_charged=False), 503


def run_owned_approved(owner, data):
    """Actual decorated-route branch. Caller already authenticated/locked consent."""
    from src.routes import ai_routes as routes
    from src.services.insights_report_service import InsightsReportService
    from src.services.token_pricing import configured, quote, cost_eur
    from src.utils.operator_safety_stop import AI_PROVIDER, is_capability_stopped
    reserved, lock = False, None
    try:
        invocation = _invocation()
        if invocation.outer_binding is not None:
            from src.services.insights_owned_auth import owned_identity
            identity = owned_identity(require_bound=True)
            if identity is None or identity[0] != owner:
                raise AIExecutionUncertain('Owned authenticated owner changed')
        if data.get('approved') is not True or not isinstance(data.get('approval_token'), str):
            return _unavailable()
        # Reject synthetic/foreign/expired signatures before private preparation.
        try:
            signed = routes._insights_approval_serializer().loads(data['approval_token'],
                max_age=routes.INSIGHTS_QUOTE_MAX_AGE_SECONDS)
        except BadSignature:
            return _unavailable()
        if (not isinstance(signed, dict) or signed.get('user_id') != owner or signed.get('version') != 2
                or not isinstance(signed.get('attempt_key'), str)
                or re.fullmatch(re.escape(AI_INSIGHTS_ATTEMPT_PREFIX) + r'[0-9a-f]{64}',
                    signed['attempt_key']) is None):
            return _unavailable()
        service = InsightsReportService()
        if not service.groq_key or not configured() or is_capability_stopped(AI_PROVIDER):
            return _unavailable()
        assessment = routes.collect_assessment_data(owner)
        prompt = service.build_prompt(owner, assessment)
        attempt = routes._insights_attempt_key(service, owner, prompt)
        usage = quote(prompt.quote_text, service.MAX_OUTPUT_TOKENS,
            framing_tokens=routes.INSIGHTS_REPORT_CHAT_FRAMING_TOKEN_BOUND)
        cost = routes._insights_cost_quote(owner, attempt, data.get('refresh', False), service, usage,
            issue_approval=False)
        if cost['blocked_by_per_action_cap'] or not routes._insights_approval_is_valid(
                data['approval_token'], user_id=owner, attempt_key=attempt,
                force_refresh=data.get('refresh', False), service=service, usage_quote=usage, cost_quote=cost):
            return _unavailable()
        approval_binding = routes._insights_approval_binding(data['approval_token'],
            user_id=owner, attempt_key=attempt, force_refresh=data.get('refresh', False),
            service=service, usage_quote=usage, cost_quote=cost)
        if approval_binding is None:
            return _unavailable()
        lock = service.generation_lock(owner, prompt)
        if lock is None or not lock.acquire(blocking=False):
            return _unavailable()
        available, cached = service.probe_cached_report(owner, prompt)
        if not available or cached is not None and not data.get('refresh', False):
            return _unavailable()  # Cache-only success has a separate authority contract.
        if monotonic() + 7 >= invocation.deadline:
            return _unavailable()
        if invocation.outer_binding is not None:
            from src.services.ai_execution_registry_channel import RegistryChannel
            if (type(invocation.registry_channel) is not RegistryChannel
                    or not invocation.registry_channel.is_warm(db.engine.url.render_as_string(hide_password=False))):
                return _unavailable()  # no charge, cold fallback or replacement
        db.session.rollback()  # explicit preparation/quote read handoff
        reserved = True  # A lost reservation COMMIT reply must not become "uncharged".
        allowed, info = credit_service.charge(user_id=owner, action_type='ai_insights_report',
            category=CATEGORY_AI_REASONING, actual_cost_eur=usage['actual_cost_eur'],
            description=AI_INSIGHTS_CREDIT_DESCRIPTION, input_tokens=usage['input_tokens'],
            output_tokens=usage['output_tokens'], provider='groq', model=service.groq_model,
            attempt_key=attempt, markup_multiplier=cost['markup_multiplier'],
            insights_approval=approval_binding,
            outer_binding=invocation.outer_binding)
        if not allowed:
            if info.get('error') in ('AI_APPROVAL_ALREADY_USED', 'AI_APPROVAL_INVALID'):
                return routes._insights_approval_rejected(info['error'])
            if info.get('error') in ('INSUFFICIENT_CREDITS', 'MONTHLY_CAP_REACHED'):
                return jsonify(success=False, error_code='AI_CREDIT_LIMIT', retryable=False,
                    credits_charged=False), 402
            return routes._insights_execution_unconfirmed()
        entry = info.get('entry', {}).get('id')
        if type(entry) is not int or entry <= 0 or info.get('attempt_key') != attempt:
            raise AIExecutionUncertain('Reservation is unconfirmed')
        db.session.rollback()  # explicit committed receipt-read handoff
        context = service.bind_registered_generation(owner, entry, prompt,
            deadline=invocation.deadline - 4, outer_binding=invocation.outer_binding)
        result = service.generate_registered_report(context, assessment, prompt=prompt,
            **({'registry_channel': invocation.registry_channel} if invocation.registry_channel is not None else {}))
        if result.status != 'usable':
            if not routes._refund_reserved_charge(entry, owner, execution_claim=result.execution_claim):
                raise AIExecutionUncertain('Known execution refund is unconfirmed')
            return jsonify(success=False, error_code='PROVIDER_RESULT_UNUSABLE', retryable=False,
                credits_charged=False), 503
        report = dict(result.report)
        metering = report.pop('_metering', None)
        if not routes._metering_is_verifiable(metering):
            raise AIExecutionUncertain('Usage is unconfirmed')
        digest = routes._insights_report_digest(report)
        receipt = credit_service.settle_quote(entry, owner,
            cost_eur(metering['input_tokens'], metering['output_tokens']),
            metering['input_tokens'], metering['output_tokens'],
            metering.get('provider'), metering.get('model'),
            reconciliation_attempt_key=attempt, reconciliation_result_digest=digest,
            reconciliation_publication_lease_expires_at=int(time()) + 180,
            execution_claim=result.execution_claim)
        if not receipt:
            raise AIExecutionUncertain('Settlement is unconfirmed')
        receipt = dict(receipt, description=AI_INSIGHTS_CREDIT_DESCRIPTION)
        response = routes._insights_success_response(report,
            governance=routes._insights_governance_metadata(prompt),
            ai_confidence=routes._insights_confidence(assessment), usage_receipt=receipt, from_cache=False)
        db.session.rollback()  # explicit committed settlement-read handoff
        publication = service.publish_registered_cached_report(owner, prompt, report,
            reservation_id=entry, execution_claim=result.execution_claim)
        if publication.status != 'confirmed':
            raise AIExecutionUncertain('Publication is unconfirmed')
        guard = _Disclosure(invocation, service, owner, entry, attempt, digest, result.execution)
        invocation.guard = guard  # cleanup owns even partially acquired authority
        guard.enter()
        guard.bind(response)
        return response, 200
    except Exception:
        # No claim reconstruction, direct SDK fallback, speculative compensation
        # or "credits_charged:false" after an ambiguous reservation/commit.
        try:
            db.session.rollback()
        except Exception:
            raise AIExecutionUncertain('Owned operation cleanup is unconfirmed') from None
        return routes._insights_execution_unconfirmed() if reserved else _unavailable()
    finally:
        if lock is not None:
            try:
                lock.release()
            except Exception:
                pass  # Redis lease loss alone never discards valid native output.
