"""
UserActionService — Sprint 4 (S4-01) / P0-1 lifecycle cleanup
========================================
CEO (Section 13.2): Trusted Action System.
"No action is taken without the user understanding what is being done."

MVP state machine (P0-1: no REVIEWED or QUEUED in new code):
  PROPOSED → APPROVED → EXECUTING        → EXECUTED → OUTCOME_RECORDED
  PROPOSED → APPROVED → MANUAL_SEND_REQUIRED → EXECUTED
  PROPOSED → APPROVED → CONNECTION_REQUIRED
  PROPOSED → APPROVED → DRAFT_ONLY
  Any open state → CANCELLED / STALE / FAILED

Rules:
  - Duplicate detection (content hash). Cannot propose same action twice.
  - REQUIRES_APPROVAL actions need explicit user approve before executing.
  - AUTO_APPROVE actions skip manual approval.
  - EXECUTED without APPROVED is architecturally impossible (guarded in service).
"""
import logging
from datetime import datetime, timedelta
from typing import Optional

from src.models.assessment import db
from src.models.user_action import (
    UserAction, BlockerEvent,
    VALID_TRANSITIONS, REQUIRES_APPROVAL, AUTO_APPROVE,
)
from src.services.audit_log_service import AuditLogService
from src.services.notification_service import NotificationService

logger = logging.getLogger(__name__)

_audit = AuditLogService()

# Default expiry for pending actions (72h)
ACTION_DEFAULT_EXPIRY_HOURS = 72


class UserActionService:
    """
    Core business logic for UserAction state machine.
    All methods write to DB and append audit trail.
    """

    @staticmethod
    def _emit_lifecycle_notification(action: UserAction, event: str, title: str, body: str) -> None:
        """Persist an idempotent post-commit inbox event without risking the action."""
        action_label = action.title or action.action_type.replace('_', ' ').title()
        NotificationService.emit_safely(
            action.user_id,
            kind=f'ACTION_{event}',
            title=title,
            body=body.format(action=action_label),
            data={
                'action_id': action.id,
                'action_type': action.action_type,
                'approval_status': action.approval_status,
            },
            dedupe_key=f'user_action:{action.id}:{event}',
        )

    def propose_action(
        self,
        user_id: int,
        action_type: str,
        action_data: dict,
        rationale: str = '',
        external_platform: str = None,
        cost_credits: int = 0,
    ) -> UserAction:
        """
        Create a new PROPOSED UserAction.
        Raises ValueError on duplicate (same content hash, pending).
        AUTO_APPROVE types transition immediately to APPROVED.
        """
        # Duplicate guard
        content_hash = UserAction.compute_content_hash(action_type, action_data)
        existing = UserAction.query.filter_by(
            user_id=user_id,
            content_hash=content_hash,
            approval_status='PROPOSED',
        ).first()
        if existing:
            raise ValueError(
                f'Duplicate action: {action_type} already proposed (id={existing.id})'
            )

        action = UserAction(
            user_id=user_id,
            action_type=action_type,
            action_data=action_data,
            rationale=rationale,
            external_platform=external_platform,
            content_hash=content_hash,
            approval_status='PROPOSED',
            cost_credits=cost_credits,
            expires_at=datetime.utcnow() + timedelta(hours=ACTION_DEFAULT_EXPIRY_HOURS),
            audit_trail=[],
        )
        db.session.add(action)
        db.session.flush()  # get action.id

        # Auto-approve if eligible (P0-1: no REVIEWED intermediate state)
        if action_type in AUTO_APPROVE:
            action.transition('APPROVED', actor='system', data={'reason': 'auto_approve'})

        _audit.log_action_state_change(action, 'NEW', 'PROPOSED', 'system')
        db.session.commit()
        if action.approval_status == 'APPROVED':
            self._emit_lifecycle_notification(
                action, 'PROPOSED', 'Action created', '{action} was created.',
            )
            self._emit_lifecycle_notification(
                action, 'APPROVED', 'Action approved', '{action} is ready for the next step.',
            )
        else:
            self._emit_lifecycle_notification(
                action, 'PROPOSED', 'Action ready for review', 'Review {action} before it runs.',
            )
        return action

    def approve_action(
        self,
        action_id: int,
        user_id: int,
        actor: str = 'user',
    ) -> UserAction:
        """
        User explicitly approves a PROPOSED action.
        P0-1: Goes directly PROPOSED → APPROVED (no REVIEWED intermediate state).
        Legacy compat: also accepts REVIEWED state (existing DB rows).
        """
        action = self._get_action_for_user(action_id, user_id)

        if action.approval_status == 'REVIEWED':
            # P0-1: Legacy compat — REVIEWED rows can still be approved
            if not action.transition('APPROVED', actor=actor, data={'reason': 'user_approved_legacy'}):
                raise ValueError(f'Cannot approve action in state {action.approval_status}')
        elif action.approval_status == 'PROPOSED':
            # P0-1: MVP path: PROPOSED → APPROVED directly (skip REVIEWED)
            if not action.transition('APPROVED', actor=actor, data={'reason': 'user_approved'}):
                raise ValueError(f'Cannot approve action in state {action.approval_status}')
        else:
            raise ValueError(f'Cannot approve action in state {action.approval_status}')

        _audit.log_approval(action, actor)
        db.session.commit()
        self._emit_lifecycle_notification(
            action, 'APPROVED', 'Action approved', '{action} is ready for the next step.',
        )
        return action

    def reject_action(
        self,
        action_id: int,
        user_id: int,
        reason: str,
        actor: str = 'user',
    ) -> UserAction:
        """Reject a PROPOSED action (or legacy REVIEWED action)."""
        action = self._get_action_for_user(action_id, user_id)

        if action.approval_status not in ('PROPOSED', 'REVIEWED'):
            raise ValueError(f'Cannot reject action in state {action.approval_status}')

        if not action.transition('CANCELLED', actor=actor, data={'reason': reason}):
            raise ValueError(f'Cannot cancel/reject action in state {action.approval_status}')

        action.rejection_reason = reason
        _audit.log_rejection(action, actor, reason)
        db.session.commit()
        self._emit_lifecycle_notification(
            action, 'REJECTED', 'Action rejected', '{action} was not approved.',
        )
        return action

    def queue_action(self, action_id: int) -> UserAction:
        """
        P0-1 DEPRECATED: QUEUED is no longer part of the MVP lifecycle.
        Kept as no-op stub so existing callers don't crash during the migration period.
        Returns the action in its current state.
        """
        action = db.session.get(UserAction, action_id)
        if not action:
            raise ValueError(f'Action {action_id} not found')
        # P0-1: Do NOT transition to QUEUED — just return the action as-is.
        # Callers should use execute_action route directly.
        logger.warning(
            '[UserActionService] queue_action called on action_id=%s — QUEUED is deprecated, ignoring.',
            action_id,
        )
        return action

    def mark_executed(
        self,
        action_id: int,
        result_data: dict,
        platform: str = None,
        content_preview: str = '',
    ) -> UserAction:
        """Record execution result and transition to EXECUTED.
        P0-1: Accepts EXECUTING state (not QUEUED).
        """
        action = db.session.get(UserAction, action_id)
        if not action:
            raise ValueError(f'Action {action_id} not found')
        if action.approval_status not in ('EXECUTING', 'QUEUED'):  # QUEUED = legacy compat
            raise ValueError(
                f'Cannot mark executed: action is in {action.approval_status}, must be EXECUTING'
            )
        action.transition('EXECUTED', actor='system', data={'result_summary': str(result_data)[:200]})
        action.result_data = result_data

        if platform and content_preview:
            _audit.log_external_action(
                action,
                platform=platform,
                content_preview=content_preview,
                outcome=result_data.get('outcome', 'UNKNOWN'),
            )

        db.session.commit()
        self._emit_lifecycle_notification(
            action, 'RESULT', 'Action completed', '{action} is complete. Record the outcome when you are ready.',
        )
        return action

    def record_outcome(
        self,
        action_id: int,
        outcome: str,
        outcome_data: dict = None,
    ) -> UserAction:
        """
        User or system records what actually happened (last state).
        Required for learning loop (CEO: track action effectiveness).
        """
        action = db.session.get(UserAction, action_id)
        if not action:
            raise ValueError(f'Action {action_id} not found')
        if action.approval_status != 'EXECUTED':
            raise ValueError(
                f'Cannot record outcome for action in state {action.approval_status}'
            )
        action.transition(
            'OUTCOME_RECORDED',
            actor='user',
            data={'outcome': outcome, 'outcome_data': outcome_data or {}},
        )
        action.result_data = {**(action.result_data or {}), 'outcome': outcome, **(outcome_data or {})}
        db.session.commit()
        self._emit_lifecycle_notification(
            action, 'OUTCOME_RECORDED', 'Action outcome recorded', 'The outcome for {action} has been recorded.',
        )
        return action

    def mark_failed(self, action_id: int, reason: str) -> UserAction:
        """Mark action as FAILED (from QUEUED or EXECUTED)."""
        action = db.session.get(UserAction, action_id)
        if not action:
            raise ValueError(f'Action {action_id} not found')
        action.transition('FAILED', actor='system', data={'reason': reason})
        action.failure_reason = reason
        db.session.commit()
        return action

    def cancel_action(self, action_id: int, user_id: int, reason: str = '') -> UserAction:
        """User cancels a pending action (PROPOSED or APPROVED only)."""
        action = self._get_action_for_user(action_id, user_id)
        if not action.transition('CANCELLED', actor='user', data={'reason': reason}):
            raise ValueError(f'Cannot cancel action in state {action.approval_status}')
        db.session.commit()
        return action

    def expire_stale_actions(self) -> int:
        """
        Background: expire PROPOSED actions past expires_at.
        P0-1: Only PROPOSED — no longer targets REVIEWED.
        Returns count cancelled.
        """
        stale = UserAction.query.filter(
            UserAction.approval_status.in_(['PROPOSED']),
            UserAction.expires_at < datetime.utcnow(),
        ).all()
        for action in stale:
            action.transition('STALE', actor='system', data={'reason': 'ttl_exceeded'})
        db.session.commit()
        return len(stale)

    def get_pending_actions(self, user_id: int) -> list:
        """Return actions awaiting user approval.
        Any PROPOSED action is pending — AUTO_APPROVE types already transitioned away.
        """
        actions = UserAction.query.filter(
            UserAction.user_id == user_id,
            UserAction.approval_status.in_(['PROPOSED']),
        ).order_by(UserAction.proposed_at.desc(), UserAction.id.desc()).all()
        return [a.to_dict() for a in actions]

    def get_action_history(
        self,
        user_id: int,
        page: int = 1,
        per_page: int = 20,
        status: str | None = None,
        search: str | None = None,
        include_pending: bool = True,
        sort: str = 'newest',
    ) -> dict:
        """Return a bounded, owner-scoped action-history page."""
        query = UserAction.query.filter_by(user_id=user_id)
        if not include_pending:
            query = query.filter(~UserAction.approval_status.in_(['PROPOSED', 'REVIEWED']))
        if status:
            query = query.filter_by(approval_status=status)
        if search:
            pattern = f'%{search[:200]}%'
            query = query.filter(
                UserAction.action_type.ilike(pattern)
                | UserAction.title.ilike(pattern)
                | UserAction.rationale.ilike(pattern)
            )

        orderings = {
            'newest': (UserAction.proposed_at.desc(), UserAction.id.desc()),
            'oldest': (UserAction.proposed_at.asc(), UserAction.id.asc()),
            'type': (UserAction.action_type.asc(), UserAction.proposed_at.desc(), UserAction.id.desc()),
        }
        if sort not in orderings:
            sort = 'newest'

        total = query.count()
        pages = (total + per_page - 1) // per_page
        # History changes as actions are approved, completed, or removed. Keep
        # a refresh on the nearest valid page instead of returning an empty
        # page after the filtered result set shrinks.
        page = min(page, pages) if pages else 1
        actions = (
            query.order_by(*orderings[sort])
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        return {
            'history': [a.to_dict() for a in actions],
            'total': total,
            'page': page,
            'per_page': per_page,
            'pages': pages,
            'has_next': page < pages,
            'has_previous': page > 1,
            'sort': sort,
        }

    # ------------------------------------------------------------------
    def _get_action_for_user(self, action_id: int, user_id: int) -> UserAction:
        action = UserAction.query.filter_by(id=action_id, user_id=user_id).first()
        if not action:
            raise ValueError(f'Action {action_id} not found or access denied')
        return action

    # ==================================================================
    # P0-1: Execution lifecycle — owned entirely by service, not routes.
    # ==================================================================

    def prepare_execution(self, action_id: int, user_id: int) -> dict:
        """
        P0-1/P0-2/P2-1: Execute an APPROVED action.

        Decision tree:
          - LIVE_EXECUTABLE_TYPES  → APPROVED → EXECUTING → EXECUTED (real integration)
          - MANUAL_EXECUTION_TYPES → APPROVED → MANUAL_SEND_REQUIRED (user must do it)
          - All others             → APPROVED → MANUAL_SEND_REQUIRED (safe default)

        P2-1: Runs ActionExecutionPolicyService to evaluate connection eligibility.
        Policy result is embedded in the artifact for honest UI feedback.

        Returns { action: dict, artifact: dict, execution_policy: dict }.
        Raises ValueError on invalid transition.
        """
        from src.models.user_action import LIVE_EXECUTABLE_TYPES, MANUAL_EXECUTION_TYPES
        from src.services.action_execution_policy import ActionExecutionPolicyService
        from datetime import datetime

        action = self._get_action_for_user(action_id, user_id)

        if action.approval_status != 'APPROVED':
            raise ValueError(
                f'Action must be APPROVED to execute (currently {action.approval_status})'
            )
        if action.is_stale:
            raise ValueError(
                'Cannot execute a stale action — venture state has changed. Sync a new action first.'
            )

        # P2-1: Evaluate connection policy (non-blocking — never raises)
        policy = {}
        try:
            policy = ActionExecutionPolicyService().evaluate(action, user_id)
        except Exception:
            logger.warning(
                '[UserActionService] execution policy evaluation failed action_id=%s', action_id
            )

        # Sprint 3: membership in LIVE_EXECUTABLE_TYPES alone is not enough for
        # connection-gated types (e.g. real email outreach) — the policy must
        # also confirm THIS user has a healthy, permitted connection. SANDBOX_OUTREACH
        # has no connection requirement, so it keeps the pre-Sprint-3 behavior of
        # going live purely on type membership even if policy evaluation failed.
        can_go_live = action.action_type == 'SANDBOX_OUTREACH' or policy.get('can_execute_live', False)
        if action.action_type in LIVE_EXECUTABLE_TYPES and can_go_live:
            # ── Real external integration path ──
            if not action.transition('EXECUTING', actor='user', data={'service': 'prepare_execution'}):
                raise ValueError(f'Cannot transition to EXECUTING from {action.approval_status}')
            db.session.commit()

            # Dispatch to real executor (none exist yet in MVP)
            artifact = self._run_live_executor(action, user_id)
            if artifact.get('requires_manual_resolution'):
                action.failure_reason = artifact['reason']
                action.execution_finished_at = datetime.utcnow()
                action.transition('FAILED', actor='system', data={'reason': artifact['reason']})
                db.session.commit()
                raise ValueError(artifact['reason'])

            action.result_data = artifact
            action.execution_finished_at = datetime.utcnow()
            if not action.transition('EXECUTED', actor='system', data={'executor': 'live'}):
                raise ValueError(f'Cannot transition to EXECUTED from {action.approval_status}')
            db.session.commit()
            self._emit_lifecycle_notification(
                action, 'RESULT', 'Action completed', '{action} is complete. Record the outcome when you are ready.',
            )

            # P2-4: Record VOS TaskRecord COMPLETED + MetricRecord after live execution (non-blocking)
            try:
                from src.services.vos_record_service import VentureOperatingRecordService
                from src.models.venture_record import VentureRecord
                _vos = VentureOperatingRecordService()
                _v = VentureRecord.query.filter_by(user_id=user_id).order_by(VentureRecord.id.desc()).first()
                _vos.record_manual_execution_confirmed(
                    user_id,
                    _v.id if _v else None,
                    action,
                    result_summary=artifact.get('result_summary', 'Live execution completed'),
                )
            except Exception:
                logger.warning('[UserActionService] VOS live execution wiring failed action_id=%s', action.id)

            return {'action': action.to_dict(), 'artifact': artifact, 'execution_policy': policy}

        else:
            # ── P0-2: Manual execution required — generate draft/instructions ──
            # SEND_VALIDATION_OUTREACH, VALIDATE_PHASE, VALIDATION_OUTREACH, etc.
            artifact = self._generate_manual_artifact(action, user_id)

            # P2-1: Embed policy into artifact for honest UI feedback
            if policy:
                artifact['execution_policy'] = policy

            action.result_data = artifact
            action.executor_type = 'MANUAL'
            action.execution_is_mock = False
            if not action.transition('MANUAL_SEND_REQUIRED', actor='system', data={
                'reason': 'no_live_executor',
                'action_type': action.action_type,
            }):
                raise ValueError(f'Cannot transition to MANUAL_SEND_REQUIRED from {action.approval_status}')
            db.session.commit()
            return {'action': action.to_dict(), 'artifact': artifact, 'execution_policy': policy}

    def _generate_manual_artifact(self, action: UserAction, user_id: int) -> dict:
        """
        P0-2: Generate draft/instructions for manual action types.
        Uses ValidationInterviewExecutor for outreach types (produces draft, not real send).
        Returns MANUAL_EXECUTION_REQUIRED artifact — never marks as EXECUTED.
        """
        def _text(value):
            if value is None:
                return ''
            if isinstance(value, str):
                return value.strip()
            if isinstance(value, dict):
                return (
                    value.get('title')
                    or value.get('summary')
                    or value.get('description')
                    or value.get('success_metric')
                    or str(value)
                )
            return str(value)

        def _roadmap_items(items):
            result = []
            for item in items or []:
                if isinstance(item, dict):
                    result.append({
                        'title': _text(item.get('title')),
                        'why': _text(item.get('why')),
                        'strategic_objective': _text(item.get('strategic_objective')),
                        'concrete_output': _text(item.get('concrete_output')),
                        'success_metric': _text(item.get('success_metric')),
                        'decision_gate': _text(item.get('decision_gate')),
                        'owner': _text(item.get('owner')),
                        'cadence': _text(item.get('cadence')),
                        'action_steps': [_text(step) for step in (item.get('action_steps') or []) if _text(step)],
                        'inputs_needed': [_text(step) for step in (item.get('inputs_needed') or []) if _text(step)],
                        'do_not_do': [_text(step) for step in (item.get('do_not_do') or []) if _text(step)],
                        'evidence_to_collect': [_text(step) for step in (item.get('evidence_to_collect') or []) if _text(step)],
                        'risk_reduced': _text(item.get('risk_reduced')),
                    })
                else:
                    result.append({'title': _text(item)})
            return [item for item in result if item.get('title')]

        post_journey_action_types = {
            'CREATE_90_DAY_OPERATING_PLAN',
            'APPROVE_OPERATING_MODE',
            'DOCUMENT_OPERATING_PROCEDURES',
            'REVIEW_FUNDING_READINESS',
            'DEFINE_PIVOT_HYPOTHESIS',
            'REVIEW_CLOSURE_OR_PIVOT',
            'SCHEDULE_ACCOUNTABILITY_CHECKIN',
            'REGENERATE_PHASE7_REPORT',
            'GENERATE_EXPORT_PACKAGE',
            'PREPARE_MENTOR_OUTREACH',
        }

        artifact = None
        if action.action_type in ('SEND_VALIDATION_OUTREACH', 'VALIDATE_PHASE', 'VALIDATION_OUTREACH'):
            try:
                from src.services.validation_interview_executor import ValidationInterviewExecutor
                from src.services.venture_state_service import VentureStateService
                vs_state = None
                try:
                    vs_state = VentureStateService().get_or_compute(user_id)
                except Exception:
                    pass
                executor = ValidationInterviewExecutor()
                # P0-2: Executor generates DRAFT only — result is instructions/templates,
                # NOT real execution. execution_is_mock must never become EXECUTED.
                draft_result = executor.execute(action, venture_state=vs_state)
                artifact = {
                    'artifact_type': 'MANUAL_EXECUTION_REQUIRED',
                    'execution_mode': 'MANUAL_SEND_REQUIRED',
                    'manual_confirmation_required': True,
                    'action_type': action.action_type,
                    'draft': draft_result,
                    'instructions': [
                        'Review the generated draft above.',
                        'Send or execute the outreach manually.',
                        'Return here and click "Confirm Sent" when done.',
                    ],
                    'message': (
                        f'Draft generated for {action.action_type}. '
                        'Complete the action manually and confirm when done.'
                    ),
                }
            except Exception:
                logger.warning(
                    '[UserActionService] draft generation failed for action_id=%s', action.id
                )

        if artifact is None and action.action_type in post_journey_action_types:
            data = action.action_data or {}
            nra = data.get('nra') or {}
            roadmap = data.get('next_30_60_90') or {}
            operating_plan = {
                'days_0_30': _roadmap_items(roadmap.get('days_0_30')),
                'days_31_60': _roadmap_items(roadmap.get('days_31_60')),
                'days_61_90': _roadmap_items(roadmap.get('days_61_90')),
            }
            title = (
                _text(action.title)
                or _text(data.get('title'))
                or _text(nra.get('title'))
                or 'Complete the next operating action'
            )
            message = (
                _text(data.get('description'))
                or _text(nra.get('description'))
                or _text(nra.get('message'))
                or _text(action.rationale)
            )
            why_now = (
                _text(data.get('why_now'))
                or _text(nra.get('why_now'))
                or _text(nra.get('reason'))
                or _text(action.rationale)
            )
            expected_effect = (
                _text(data.get('expected_effect'))
                or _text(nra.get('expected_effect'))
                or _text(nra.get('expected_outcome'))
            )
            evidence_basis = [_text(item) for item in (data.get('evidence_basis') or [])]
            risk_basis = [_text(item) for item in (data.get('risk_basis') or [])]

            artifact = {
                'artifact_type': 'OPERATING_ACTION_HANDOFF',
                'execution_mode': 'MANUAL_SEND_REQUIRED',
                'manual_confirmation_required': True,
                'action_type': action.action_type,
                'title': title,
                'message': message,
                'why_now': why_now,
                'expected_effect': expected_effect,
                'recommended_mode': data.get('recommended_mode'),
                'mode_label': data.get('mode_label'),
                'graduation_status': data.get('graduation_status'),
                'phase7_decision': data.get('phase7_decision'),
                'operating_plan': operating_plan,
                'evidence_basis': [item for item in evidence_basis if item][:5],
                'risk_basis': [item for item in risk_basis if item][:5],
                'instructions': [
                    'Review the action, operating plan, evidence basis, and risk basis.',
                    'Complete the work manually or approve the internal operating decision.',
                    'Return here and click "Confirm Completed" when the action is done.',
                    'Record the outcome so the venture state can learn from the result.',
                ],
                'next_step': 'After completion, record the outcome in Action Center.',
                'content_preview': f'{title}. {why_now or message}',
            }

        if artifact is None:
            artifact = {
                'artifact_type': 'MANUAL_EXECUTION_REQUIRED',
                'execution_mode': 'MANUAL_SEND_REQUIRED',
                'manual_confirmation_required': True,
                'action_type': action.action_type,
                'message': (
                    f'Action {action.action_type} requires manual execution. '
                    'Complete the action yourself and click "Confirm Sent" when done.'
                ),
            }
        return artifact

    def _run_live_executor(self, action: UserAction, user_id: int) -> dict:
        """
        P0-2/P2-2/Sprint 3: Dispatch to a real external integration.

        Routes SANDBOX_OUTREACH → SandboxWebhookExecutor,
        real outreach types → EmailSmtpExecutor (Sprint 3).
        All other types raise — add to LIVE_EXECUTABLE_TYPES only when wired.
        """
        reconciled = self._reconcile_live_execution(action, user_id)
        if reconciled is not None:
            return reconciled

        from src.models.venture_record import VentureRecord
        venture = VentureRecord.query.filter_by(user_id=user_id).order_by(VentureRecord.id.desc()).first()
        venture_id = venture.id if venture else None

        # Re-evaluate immediately before provider dispatch. The worker also checks
        # this policy before claiming execution, but a connection can be revoked
        # while a job waits in Redis.
        from src.services.action_execution_policy import ActionExecutionPolicyService
        policy = ActionExecutionPolicyService().evaluate(action, user_id)
        if not policy.get('can_execute_live', False):
            raise RuntimeError(
                f'Live execution is not permitted: {policy.get("blocked_reason", "policy_denied")}'
            )
        connection_id = policy.get('connection_id')

        if action.action_type == 'SANDBOX_OUTREACH':
            from src.services.sandbox_webhook_executor import SandboxWebhookExecutor
            return SandboxWebhookExecutor().execute(
                action=action, user_id=user_id, venture_id=venture_id, connection_id=connection_id,
            )

        if action.action_type in ('SEND_VALIDATION_OUTREACH', 'VALIDATION_OUTREACH', 'SEND_MESSAGE', 'SEND_OUTREACH'):
            from src.services.email_smtp_executor import EmailSmtpExecutor
            return EmailSmtpExecutor().execute(
                action=action, user_id=user_id, venture_id=venture_id, connection_id=connection_id,
            )

        raise ValueError(
            f'No live executor registered for {action.action_type}. '
            'Add to LIVE_EXECUTABLE_TYPES only when a real integration is wired.'
        )

    @staticmethod
    def _reconcile_live_execution(action: UserAction, user_id: int) -> Optional[dict]:
        """Return a durable provider receipt before retrying an external send."""
        if action.action_type == 'SANDBOX_OUTREACH':
            from src.models.sandbox_execution_log import SandboxExecutionLog

            log = SandboxExecutionLog.query.filter_by(
                action_id=action.id, user_id=user_id, status='DELIVERED',
            ).first()
            if log is None:
                from src.models.sandbox_receipt import SandboxReceipt

                pending = SandboxExecutionLog.query.filter_by(
                    action_id=action.id, user_id=user_id, status='PENDING',
                ).first()
                receipt = pending and SandboxReceipt.query.filter_by(
                    request_id=pending.external_request_id,
                    action_id=action.id,
                    user_id=user_id,
                ).first()
                if receipt:
                    pending.external_receipt_id = receipt.receipt_id
                    pending.execution_finished_at = receipt.received_at
                    pending.status = 'DELIVERED'
                    pending.result_summary = (
                        f'Sandbox delivery reconciled. request_id={pending.external_request_id} '
                        f'receipt_id={receipt.receipt_id}'
                    )
                    db.session.commit()
                    log = pending
            if log:
                return {
                    'artifact_type': 'SANDBOX_WEBHOOK_DELIVERY',
                    'execution_mode': log.execution_mode,
                    'executor_type': log.executor_type,
                    'connection_id': log.connection_id,
                    'external_request_id': log.external_request_id,
                    'external_receipt_id': log.external_receipt_id,
                    'content_hash': log.content_hash,
                    'execution_started_at': log.execution_started_at.isoformat(),
                    'execution_finished_at': (log.execution_finished_at or log.execution_started_at).isoformat(),
                    'approval_id': log.approval_id,
                    'approval_status_at_execution': log.approval_status,
                    'result_summary': log.result_summary,
                    'sandbox_log_id': log.id,
                    'manual_confirmation_required': False,
                    'reconciled_delivery': True,
                }

        if action.action_type in ('SEND_VALIDATION_OUTREACH', 'VALIDATION_OUTREACH', 'SEND_MESSAGE', 'SEND_OUTREACH'):
            from src.models.email_send_log import EmailSendLog

            log = EmailSendLog.query.filter_by(
                action_id=action.id, user_id=user_id, status='SENT',
            ).first()
            if log:
                return {
                    'artifact_type': 'EMAIL_SMTP_DELIVERY',
                    'execution_mode': 'LIVE_EXTERNAL_SEND',
                    'executor_type': 'EMAIL_SMTP',
                    'connection_id': log.connection_id,
                    'recipient_email': log.recipient_email,
                    'subject': log.subject,
                    'content_hash': log.content_hash,
                    'execution_started_at': log.created_at.isoformat(),
                    'execution_finished_at': (log.sent_at or log.created_at).isoformat(),
                    'result_summary': f'Email delivery previously recorded for {log.recipient_email}.',
                    'email_log_id': log.id,
                    'manual_confirmation_required': False,
                    'reconciled_delivery': True,
                }
            pending = EmailSendLog.query.filter_by(
                action_id=action.id, user_id=user_id, status='PENDING',
            ).first()
            if pending:
                return {
                    'requires_manual_resolution': True,
                    'reason': (
                        'Email delivery is ambiguous after an interrupted attempt. '
                        'It will not be sent automatically again; verify with the recipient before retrying.'
                    ),
                }

        return None

    def confirm_manual_execution(
        self,
        action_id: int,
        user_id: int,
        confirmation: bool,
        result_summary: str,
        sent_at: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> dict:
        """
        P0-1/P0-2: User explicitly confirms they completed a manual action.

        Only valid from MANUAL_SEND_REQUIRED state.
        Requires confirmation=True — reject if missing or False.
        Returns { action: dict, artifact: dict }.
        """
        from datetime import datetime

        if not confirmation:
            raise ValueError('confirmation must be true to confirm manual execution')

        action = self._get_action_for_user(action_id, user_id)

        # P0-4: only MANUAL_SEND_REQUIRED is valid here.
        # Caller must call /execute first to generate the manual handoff artifact.
        # Allowing APPROVED → skip is architecturally wrong and removed.
        if action.approval_status != 'MANUAL_SEND_REQUIRED':
            raise ValueError(
                f'Action must be MANUAL_SEND_REQUIRED to confirm manual execution '
                f'(currently {action.approval_status})'
            )

        artifact = {
            'artifact_type': 'MANUAL_CONFIRMATION',
            'execution_mode': 'MANUAL_SEND_REQUIRED',
            'message': result_summary or 'Manually executed by user.',
            'manual_confirmation_required': False,
            'confirmed_at': (sent_at or datetime.utcnow().isoformat()),
            'notes': notes or '',
        }
        action.result_data = artifact
        action.executor_type = 'MANUAL'
        action.execution_is_mock = False
        action.execution_finished_at = datetime.utcnow()

        if not action.transition('EXECUTED', actor='user', data={
            'executor_type': 'MANUAL',
            'result_summary': result_summary,
            'confirmed_at': sent_at or datetime.utcnow().isoformat(),
        }):
            raise ValueError(f'Cannot transition to EXECUTED from {action.approval_status}')

        _audit.log_action_state_change(action, 'MANUAL_SEND_REQUIRED', 'EXECUTED', f'user:{user_id}')
        db.session.commit()
        self._emit_lifecycle_notification(
            action, 'RESULT', 'Action completed', '{action} is complete. Record the outcome when you are ready.',
        )
        return {'action': action.to_dict(), 'artifact': artifact}

    def fail_action(self, action: UserAction, reason: str) -> UserAction:
        """P0-1: Transition action to FAILED state. Called from routes on exception."""
        try:
            action.failure_reason = reason
            action.transition('FAILED', actor='system', data={'reason': reason})
            db.session.commit()
        except Exception:
            logger.warning('[UserActionService] fail_action failed for action_id=%s', action.id)
        return action
