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
import time
from datetime import UTC, datetime, timedelta
from typing import Optional

from sqlalchemy import and_, or_

from src.models.assessment import User, db, lock_user_rows_for_update
from src.models.mvp_logic import UserFitAssessment
from src.models.user_action import (
    AUTO_APPROVE,
    EMAIL_EXECUTION_TYPES,
    UserAction,
)
from src.services.audit_log_service import AuditLogService
from src.services.commitment_gate_service import CommitmentGateService
from src.services.notification_service import NotificationService
from src.services.action_venture_binding import ActionVentureBinding, ActionVentureBindingError

logger = logging.getLogger(__name__)

_audit = AuditLogService()

# Default expiry for pending actions (72h)
ACTION_DEFAULT_EXPIRY_HOURS = 72
ACTION_IDEMPOTENCY_WINDOW_HOURS = 24
OPEN_RETRY_ACTION_STATUSES = (
    'PROPOSED', 'REVIEWED', 'APPROVED', 'QUEUED', 'EXECUTING',
    'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'DRAFT_ONLY',
)


class ActionPayloadAcknowledgementError(ValueError):
    """The exact external email payload was not reviewed and acknowledged."""


class UserFitActionBlocked(ValueError):
    """A persisted user-fit restriction prevents this venture action."""

    def __init__(self):
        super().__init__('This action is not available under the current venture guidance')


class UserActionService:
    """
    Core business logic for UserAction state machine.
    All methods write to DB and append audit trail.
    """

    @staticmethod
    def pending_review_deadline(now: Optional[datetime] = None) -> datetime:
        """Existing 72-hour review window for fresh canonical proposals only."""
        origin = now if now is not None else datetime.now(UTC)
        if origin.tzinfo is not None:
            origin = origin.astimezone(UTC).replace(tzinfo=None)
        return origin + timedelta(hours=ACTION_DEFAULT_EXPIRY_HOURS)

    @staticmethod
    def pending_proposal_needs_refresh(action: UserAction, *, now: Optional[datetime] = None) -> bool:
        """Read-only approval gate; a proposal deadline is not an execution TTL.

        Historical rows without a recorded deadline keep their existing behavior.
        Database-naive timestamps represent UTC; aware inputs retain their offset.
        """
        if action.approval_status not in {'PROPOSED', 'REVIEWED'}:
            return False
        if action.is_stale:
            return True
        expires_at = action.expires_at
        if expires_at is None:
            return False
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        observed_at = now if now is not None else datetime.now(UTC)
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=UTC)
        return expires_at <= observed_at

    @staticmethod
    def acknowledge_email_payload(
        action: UserAction,
        acknowledged_content_hash: Optional[str],
    ) -> Optional[str]:
        """Validate the exact recipient, subject, and body shown for review."""
        if action.action_type not in EMAIL_EXECUTION_TYPES:
            return None
        data = action.action_data if isinstance(action.action_data, dict) else {}
        required = (
            data.get('recipient_email'),
            data.get('subject'),
            data.get('message_body'),
        )
        if not all(isinstance(value, str) and value.strip() for value in required):
            raise ActionPayloadAcknowledgementError(
                'Email recipient, subject, and message body must be complete before approval'
            )
        current_hash = UserAction.compute_content_hash(
            action.action_type,
            action.action_data,
        )
        if acknowledged_content_hash != current_hash:
            raise ActionPayloadAcknowledgementError(
                'The current email payload must be reviewed and acknowledged'
            )
        return current_hash

    @classmethod
    def require_approved_email_payload(
        cls,
        action: UserAction,
        acknowledged_content_hash: Optional[str] = None,
        *,
        require_request_acknowledgement: bool = False,
    ) -> Optional[str]:
        """Prove the current email payload is the one in approval evidence."""
        if action.action_type not in EMAIL_EXECUTION_TYPES:
            return None
        current_hash = UserAction.compute_content_hash(
            action.action_type,
            action.action_data if isinstance(action.action_data, dict) else {},
        )
        if (
            require_request_acknowledgement
            and acknowledged_content_hash != current_hash
        ):
            raise ActionPayloadAcknowledgementError(
                'The current email payload must be reviewed before execution'
            )
        if action.content_hash != current_hash or not any(
            entry.get('event') == 'APPROVED'
            and (entry.get('data') or {}).get('acknowledged_content_hash') == current_hash
            for entry in (action.audit_trail or [])
            if isinstance(entry, dict)
        ):
            raise ActionPayloadAcknowledgementError(
                'Email approval does not match the current payload'
            )
        return current_hash

    @staticmethod
    def _current_user_fit(user_id: int, action_data: dict):
        """Resolve venture-specific fit, falling back to the latest user-level fit."""
        data = action_data if isinstance(action_data, dict) else {}
        query = UserFitAssessment.query.filter_by(user_id=user_id)
        try:
            binding = ActionVentureBinding.from_data(user_id, data)
        except ActionVentureBindingError:
            # A malformed reference cannot opt out of a stored restriction.
            # Fresh mutation/dispatch validates binding separately; receipt
            # reconciliation must remain reachable from worker claim paths.
            binding = ActionVentureBinding()
        if binding.mvp_venture_id is not None:
            query = query.filter_by(venture_id=binding.mvp_venture_id)
        elif binding.venture_id is not None:
            from src.models.venture import Venture
            query = query.join(Venture, Venture.id == UserFitAssessment.venture_id).filter(
                Venture.user_id == user_id,
                Venture.venture_record_id == binding.venture_id,
            )
        else:
            query = query.filter_by(venture_id=None)
        assessment = query.order_by(
            UserFitAssessment.created_at.desc(), UserFitAssessment.id.desc(),
        ).first()
        if assessment is not None:
            return assessment
        # Missing or stale venture references cannot safely opt out of the
        # owner's latest recorded restriction.
        return (
            UserFitAssessment.query
            .filter_by(user_id=user_id)
            .order_by(UserFitAssessment.created_at.desc(), UserFitAssessment.id.desc())
            .first()
        )

    @classmethod
    def _require_user_fit_allows(cls, user_id: int, action) -> None:
        """Enforce stored fit restrictions at proposal, approval, and execution."""
        from src.services.commitment_gate_service import CommitmentGateService

        action_data = getattr(action, 'action_data', None)
        if not isinstance(action_data, dict):
            action_data = {}
        assessment = cls._current_user_fit(user_id, action_data)
        if assessment is None:
            return

        blocked_actions = set(assessment.get_blocked_actions())
        category = assessment.fit_category
        action_type = getattr(action, 'action_type', '')
        commitment_type = CommitmentGateService.commitment_type_for_action(action)
        text_parts = [action_type, getattr(action, 'title', None), getattr(action, 'rationale', None)]
        text_parts.extend(CommitmentGateService._string_values(action_data))
        searchable = ' '.join(value for value in text_parts if isinstance(value, str)).casefold()

        is_fundraising = (
            commitment_type in {'ACCEPT_INVESTMENT', 'SEND_INVESTOR_MATERIALS'}
            or any(term in searchable for term in ('fundrais', 'investor pitch', 'pitch investors'))
        )
        is_high_commitment = commitment_type is not None
        cost_fields = ('mvp_estimated_cost', 'estimated_cost', 'cash_cost', 'spend_amount')
        has_cash_cost = any(
            isinstance(action_data.get(key), (int, float))
            and not isinstance(action_data.get(key), bool)
            and action_data[key] > 0
            for key in cost_fields
        ) or action_data.get('requires_spend') is True or action_data.get('paid_execution') is True

        is_blocked = (
            'all_build_actions' in blocked_actions
            or (
                category == 'permanent_non_fit'
                and 'normal_venture_progression' in blocked_actions
            )
            or ('high_commitment_actions' in blocked_actions and is_high_commitment)
            or ('fundraising' in blocked_actions and is_fundraising)
            or ('paid_execution' in blocked_actions and has_cash_cost)
        )
        if is_blocked:
            raise UserFitActionBlocked()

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

    @staticmethod
    def _retry_query(user_id: int, action_type: str, action_data: dict):
        """Shared owner/binding/hash identity for retries and sibling review."""
        bound_data = ActionVentureBinding.proposal_data(user_id, action_data)
        payloads = [action_data, bound_data]
        if bound_data.get('mvp_venture_id') is not None:
            # Preserve old legacy-only dedup/ambiguous-receipt safety across
            # the new proposal snapshot. A new hash must not authorize resend.
            payloads.append({key: value for key, value in bound_data.items() if key != 'venture_id'})
        content_hashes = {UserAction.compute_content_hash(action_type, data) for data in payloads}
        return (
            UserAction.query
            .filter(
                UserAction.user_id == user_id,
                UserAction.action_type == action_type,
                UserAction.content_hash.in_(content_hashes),
            )
            .order_by(UserAction.proposed_at.desc(), UserAction.id.desc())
        )

    @classmethod
    def pending_workspace_review_hold(cls, user_id: int, action_type: str, action_data: dict):
        return cls._retry_query(user_id, action_type, action_data).filter(
            UserAction.approval_status.in_(('PROPOSED', 'REVIEWED')),
            UserAction.workspace_id.is_not(None),
        ).first()

    @classmethod
    def find_retry_action(cls, user_id: int, action_type: str, action_data: dict) -> Optional[UserAction]:
        """Reuse execution holds, then workspace review, then current proposals."""
        query = cls._retry_query(user_id, action_type, action_data)
        action = query.filter(
            UserAction.approval_status.in_(OPEN_RETRY_ACTION_STATUSES),
            or_(
                UserAction.approval_status.not_in(('PROPOSED', 'REVIEWED')),
                # Renewal must not turn peer-reviewed work into self-approval.
                UserAction.workspace_id.is_not(None),
                and_(
                    UserAction.is_stale.is_(False),
                    or_(UserAction.expires_at.is_(None),
                        UserAction.expires_at > datetime.now(UTC).replace(tzinfo=None)),
                ),
            ),
        ).order_by(None).order_by(
            UserAction.approval_status.not_in(('PROPOSED', 'REVIEWED')).desc(),
            UserAction.workspace_id.is_not(None).desc(),
            UserAction.proposed_at.desc(), UserAction.id.desc(),
        ).first()
        if action:
            return action
        cutoff = datetime.utcnow() - timedelta(hours=ACTION_IDEMPOTENCY_WINDOW_HOURS)
        action = query.filter(
            UserAction.approval_status.in_(('EXECUTED', 'OUTCOME_RECORDED')),
            or_(
                UserAction.outcome_recorded_at >= cutoff,
                UserAction.executed_at >= cutoff,
                UserAction.execution_finished_at >= cutoff,
                UserAction.proposed_at >= cutoff,
            ),
        ).first()
        if action:
            return action
        return cls._find_ambiguous_failure(query)

    @staticmethod
    def _find_ambiguous_failure(query) -> Optional[UserAction]:
        # An unresolved ambiguous send is a permanent safety stop until its
        # owner records a resolution. Do not cap this scan: overlooking an
        # older ambiguous attempt could permit the same external send again.
        for action in query.filter_by(approval_status='FAILED').yield_per(100):
            result = action.result_data if isinstance(action.result_data, dict) else {}
            if (
                result.get('requires_manual_resolution') is True
                or result.get('delivery_status') == 'AMBIGUOUS'
            ):
                return action
        return None

    @classmethod
    def find_unresolved_delivery_retry(cls, user_id: int, action_type: str, action_data: dict) -> Optional[UserAction]:
        """Exact retry identity only; caller holds the stable owner lock."""
        query = cls._retry_query(user_id, action_type, action_data).populate_existing().with_for_update()
        action = cls._find_ambiguous_failure(query)
        if action is not None:
            ActionVentureBinding.from_data(user_id, action.action_data).check_approval(action)
        return action

    @staticmethod
    def find_sync_execution_hold(user_id: int, phase_id: Optional[str], action_type: str,
                                 venture_id: Optional[int]) -> Optional[UserAction]:
        """Protect requested/started work in this sync slot, not unrequested approval.

        Caller holds the stable owner lock. This method performs no transition
        or commit; it must not invent cancellation or abandon a manual handoff.
        """
        query = UserAction.query.filter(
            UserAction.user_id == user_id,
            UserAction.phase_id == phase_id,
            UserAction.action_type == action_type,
            or_(
                UserAction.approval_status.in_(('EXECUTING', 'MANUAL_SEND_REQUIRED', 'QUEUED')),
                and_(UserAction.approval_status == 'APPROVED', UserAction.queued_at.is_not(None)),
            ),
        ).order_by(UserAction.proposed_at.desc(), UserAction.id.desc()).populate_existing().with_for_update()
        for action in query.yield_per(100):
            # Validate recorded approval before using mutable payload scope to
            # skip another venture or report a hold for the requested venture.
            binding = ActionVentureBinding.from_data(user_id, action.action_data).check_approval(action)
            if binding.venture_id == venture_id:
                return action
        return None

    def propose_action(
        self,
        user_id: int,
        action_type: str,
        action_data: dict,
        rationale: str = '',
        external_platform: str = None,
        cost_credits: int = 0,
        title: Optional[str] = None,
        phase_id: Optional[str] = None,
        source: str = 'venture_state',
        source_version: Optional[str] = None,
    ) -> UserAction:
        """
        Create a new PROPOSED UserAction.
        Raises ValueError on a duplicate request while its matching action is open.
        AUTO_APPROVE types transition immediately to APPROVED.
        """
        # Duplicate guard
        # Serialize proposals for one owner on the stable user row. Without this
        # lock two identical concurrent requests can both pass the content-hash
        # check before either inserts its action.
        owner = User.query.filter_by(id=user_id).with_for_update().first()
        if owner is None:
            db.session.rollback()
            raise ValueError(f'User {user_id} not found')
        try:
            action_data = ActionVentureBinding.proposal_data(user_id, action_data)
            self._require_user_fit_allows(
                user_id,
                UserAction(
                    action_type=action_type,
                    action_data=action_data,
                    title=title,
                    rationale=rationale,
                ),
            )
        except Exception:
            db.session.rollback()
            raise
        # A retried request must return the already-open action, even after it
        # has been approved or handed to an executor.  Otherwise a transient
        # client retry can create a second approval path for the same work.
        existing = self.find_retry_action(user_id, action_type, action_data)
        if existing:
            existing_id = existing.id
            db.session.rollback()
            raise ValueError(
                f'Duplicate action: {action_type} already exists (id={existing_id})'
            )
        content_hash = UserAction.compute_content_hash(action_type, action_data)

        action = UserAction(
            user_id=user_id,
            action_type=action_type,
            action_data=action_data,
            rationale=rationale,
            external_platform=external_platform,
            content_hash=content_hash,
            title=title,
            phase_id=phase_id,
            source=source,
            source_version=source_version,
            approval_status='PROPOSED',
            cost_credits=cost_credits,
            expires_at=self.pending_review_deadline(),
            audit_trail=[],
        )
        db.session.add(action)
        db.session.flush()  # get action.id

        # Auto-approve if eligible (P0-1: no REVIEWED intermediate state)
        if action_type in AUTO_APPROVE:
            action.transition('APPROVED', actor='system', data={
                'reason': 'auto_approve',
                'venture_binding': ActionVentureBinding.from_data(user_id, action_data).evidence(),
            })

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
        acknowledged_content_hash: Optional[str] = None,
    ) -> UserAction:
        """
        User explicitly approves a PROPOSED action.
        P0-1: Goes directly PROPOSED → APPROVED (no REVIEWED intermediate state).
        Legacy compat: also accepts REVIEWED state (existing DB rows).
        """
        action = self._get_action_for_user(action_id, user_id, for_update=True)
        binding = ActionVentureBinding.from_data(user_id, action.action_data).check_projection_scope(action, user_id)
        self._require_user_fit_allows(user_id, action)
        CommitmentGateService().require_confirmation(user_id, action)

        # A workspace-scoped action is intentionally a peer-review gate, not
        # another way for its owner to self-approve it.
        if action.workspace_id is not None:
            raise ValueError('Action requires a workspace reviewer decision')
        if self.pending_workspace_review_hold(user_id, action.action_type, action.action_data):
            raise ValueError('Matching pending workspace work requires a reviewer decision')

        original_status = action.approval_status
        if action.approval_status == 'REVIEWED':
            reason = 'user_approved_legacy'
        elif action.approval_status == 'PROPOSED':
            reason = 'user_approved'
        else:
            raise ValueError(f'Cannot approve action in state {action.approval_status}')

        approved_content_hash = self.acknowledge_email_payload(
            action,
            acknowledged_content_hash,
        )

        approved_at = datetime.utcnow()
        if self.pending_proposal_needs_refresh(action, now=approved_at):
            raise ValueError('Action proposal requires refreshed review before approval')
        trail = list(action.audit_trail or [])
        audit_data = {'reason': reason, 'venture_binding': binding.evidence()}
        if approved_content_hash:
            audit_data['acknowledged_content_hash'] = approved_content_hash
        trail.append({
            'event': 'APPROVED',
            'at': approved_at.isoformat(),
            'by': actor,
            'data': audit_data,
        })
        approved = UserAction.query.filter_by(
            id=action_id,
            user_id=user_id,
            approval_status=original_status,
        ).update({
            'approval_status': 'APPROVED',
            'approved_at': approved_at,
            'audit_trail': trail,
            'content_hash': approved_content_hash or action.content_hash,
        }, synchronize_session=False)
        if approved != 1:
            db.session.rollback()
            current = self._get_action_for_user(action_id, user_id)
            raise ValueError(f'Cannot approve action in state {current.approval_status}')
        db.session.commit()
        db.session.expire_all()
        action = self._get_action_for_user(action_id, user_id)
        # The CAS above already persists the complete approval evidence
        # (actor, timestamp, reason, and state) in the same transaction as the
        # state change.  Do not append a second whole-JSON audit entry after
        # releasing the row locks: that stale read/append/write could overwrite
        # a cancellation, execute request, or worker claim committed in between.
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
        action = self._get_action_for_user(action_id, user_id, for_update=True)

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

    @staticmethod
    def apply_workspace_review_decision(
        action: UserAction,
        *,
        decision: str,
        reason: str,
        workspace_id: int,
        reviewer_role: str,
        actor: str,
        acknowledged_content_hash: Optional[str] = None,
    ) -> bool:
        """Apply a peer-review decision inside the caller's locked transaction."""
        if decision not in {'approve', 'reject'}:
            raise ValueError('decision must be approve or reject')
        if action.approval_status not in ('PROPOSED', 'REVIEWED'):
            return False

        approved_content_hash = None
        binding = None
        if decision == 'approve':
            binding = ActionVentureBinding.from_data(action.user_id, action.action_data).check_projection_scope(
                action, action.user_id,
            )
            approved_content_hash = UserActionService.acknowledge_email_payload(
                action,
                acknowledged_content_hash,
            )
            if UserActionService.pending_proposal_needs_refresh(action):
                return False

        audit_data = {
            'review_decision': decision,
            'reason': reason[:1000],
            'workspace_id': workspace_id,
            'reviewer_role': reviewer_role,
        }
        if binding is not None:
            audit_data['venture_binding'] = binding.evidence()
        if approved_content_hash:
            audit_data['acknowledged_content_hash'] = approved_content_hash
            action.content_hash = approved_content_hash
        target_status = 'APPROVED' if decision == 'approve' else 'CANCELLED'
        if not action.transition(target_status, actor=actor, data=audit_data):
            return False
        if decision == 'reject':
            action.rejection_reason = reason[:1000]
        return True

    @staticmethod
    def cancel_for_workspace_membership_revocation(
        action: UserAction,
        *,
        workspace_id: int,
        actor: str,
    ) -> bool:
        """Cancel and detach one open workspace action without committing."""
        if not action.can_transition_to('CANCELLED'):
            return False
        if not action.transition(
            'CANCELLED',
            actor=actor,
            data={
                'workspace_membership_revoked': True,
                'workspace_id': workspace_id,
            },
        ):
            return False
        action.rejection_reason = 'Workspace membership revoked'
        action.workspace_id = None
        return True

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
        outcome: object,
        outcome_data: dict = None,
        *,
        commit: bool = True,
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
        action.outcome_data = dict(outcome_data or {})
        action.result_data = {
            **(action.result_data if isinstance(action.result_data, dict) else {}),
            **action.outcome_data,
            'outcome': outcome,
        }
        if commit:
            db.session.commit()
            self._emit_lifecycle_notification(
                action,
                'OUTCOME_RECORDED',
                'Action outcome recorded',
                'The outcome for {action} has been recorded.',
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
        action = self._get_action_for_user(action_id, user_id, for_update=True)
        original_status = action.approval_status
        if not action.can_transition_to('CANCELLED'):
            raise ValueError(f'Cannot cancel action in state {action.approval_status}')

        cancelled_at = datetime.utcnow()
        trail = list(action.audit_trail or [])
        trail.append({
            'event': 'CANCELLED',
            'at': cancelled_at.isoformat(),
            'by': 'user',
            'data': {'reason': reason},
        })
        cancelled = UserAction.query.filter_by(
            id=action_id,
            user_id=user_id,
            approval_status=original_status,
        ).update({
            'approval_status': 'CANCELLED',
            'audit_trail': trail,
        }, synchronize_session=False)
        if cancelled != 1:
            db.session.rollback()
            current = self._get_action_for_user(action_id, user_id)
            raise ValueError(f'Cannot cancel action in state {current.approval_status}')
        db.session.commit()
        db.session.expire_all()
        return self._get_action_for_user(action_id, user_id)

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
    def _get_action_for_user(
        self,
        action_id: int,
        user_id: int,
        *,
        for_update: bool = False,
    ) -> UserAction:
        query = UserAction.query.filter_by(id=action_id, user_id=user_id)
        if for_update:
            lock_user_rows_for_update([user_id])
            query = query.populate_existing().with_for_update()
        action = query.first()
        if not action:
            raise ValueError(f'Action {action_id} not found or access denied')
        return action

    def _claim_approved_action(
        self,
        action_id: int,
        *,
        actor: str,
        data: dict,
        user_id: Optional[int] = None,
    ) -> Optional[UserAction]:
        """Atomically win APPROVED work against cancellation and other executors."""
        query = UserAction.query.filter(UserAction.id == action_id)
        if user_id is not None:
            query = query.filter(UserAction.user_id == user_id)
        action = query.first()
        if (
            action is None
            or action.approval_status != 'APPROVED'
            or action.queued_at is None
            or action.is_stale
        ):
            return None
        try:
            self._require_user_fit_allows(action.user_id, action)
        except UserFitActionBlocked:
            db.session.rollback()
            return None

        started_at = datetime.utcnow()
        trail = list(action.audit_trail or [])
        trail.append({
            'event': 'EXECUTING',
            'at': started_at.isoformat(),
            'by': actor,
            'data': data,
        })
        claimed = query.filter(
            UserAction.approval_status == 'APPROVED',
            UserAction.queued_at.is_not(None),
            UserAction.is_stale.is_(False),
        ).update({
            'approval_status': 'EXECUTING',
            'execution_started_at': started_at,
            'audit_trail': trail,
        }, synchronize_session=False)
        if claimed != 1:
            db.session.rollback()
            return None
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        db.session.expire_all()
        return query.first()

    def claim_for_worker(
        self,
        action_id: int,
        attempt: int,
        idempotency_key: str,
        claim_token: str,
    ) -> Optional[UserAction]:
        """Persist the exact worker/attempt allowed to contact a provider."""
        if not isinstance(claim_token, str) or not claim_token:
            raise ValueError('claim_token is required')
        action = UserAction.query.filter_by(id=action_id).first()
        if action is None or action.is_stale:
            return None
        claim_data = {
            'attempt': attempt,
            'idempotency_key': idempotency_key,
            'claim_token': claim_token,
        }
        if action.approval_status == 'APPROVED':
            return self._claim_approved_action(
                action_id,
                actor='action_queue_worker',
                data=claim_data,
            )
        if action.approval_status != 'EXECUTING':
            return None

        # Match the account-erasure User -> dependent-row lock order before
        # touching an EXECUTING retry. The initial read supplies the owner id;
        # the locked query below remains authoritative after any wait.
        if not lock_user_rows_for_update([action.user_id]):
            db.session.rollback()
            return None
        action = (
            UserAction.query
            .filter(
                UserAction.id == action_id,
                UserAction.approval_status == 'EXECUTING',
                UserAction.queued_at.is_not(None),
            )
            .populate_existing()
            .with_for_update()
            .first()
        )
        if action is None:
            db.session.rollback()
            return None
        try:
            self._require_user_fit_allows(action.user_id, action)
        except UserFitActionBlocked:
            db.session.rollback()
            return None
        retry = self._pending_worker_retry(action)
        if retry is None or retry[0] != attempt:
            db.session.rollback()
            return None
        due_at = retry[1]
        if due_at is not None and due_at > time.time():
            db.session.rollback()
            return None

        trail = list(action.audit_trail or [])
        trail.append({
            'event': 'EXECUTION_CLAIMED',
            'at': datetime.utcnow().isoformat(),
            'by': 'action_queue_worker',
            'data': claim_data,
        })
        action.audit_trail = trail
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        db.session.expire_all()
        return UserAction.query.filter_by(id=action_id).first()

    @staticmethod
    def _pending_worker_retry(
        action: UserAction,
    ) -> Optional[tuple[int, Optional[float]]]:
        trail = list(action.audit_trail or [])
        for index in range(len(trail) - 1, -1, -1):
            entry = trail[index]
            if not isinstance(entry, dict) or entry.get('event') != 'RETRY_SCHEDULED':
                continue
            data = entry.get('data') or {}
            try:
                attempt = int(data['attempt'])
            except (KeyError, TypeError, ValueError):
                return None
            for later in trail[index + 1:]:
                if (
                    isinstance(later, dict)
                    and later.get('event') in {'EXECUTING', 'EXECUTION_CLAIMED'}
                ):
                    return None
            try:
                due_at = float(data['due_at'])
            except (KeyError, TypeError, ValueError):
                due_at = None
            return attempt, due_at
        return None

    def verify_worker_claim(
        self,
        action_id: int,
        attempt: int,
        claim_token: str,
    ) -> Optional[UserAction]:
        """Reload and verify the current durable fence immediately before send."""
        db.session.expire_all()
        action = (
            UserAction.query
            .filter(
                UserAction.id == action_id,
                UserAction.approval_status == 'EXECUTING',
                UserAction.queued_at.is_not(None),
            )
            .populate_existing()
            .first()
        )
        if action is None:
            return None
        for entry in reversed(action.audit_trail or []):
            if not isinstance(entry, dict):
                continue
            if entry.get('event') == 'RETRY_SCHEDULED':
                return None
            if entry.get('event') not in {'EXECUTING', 'EXECUTION_CLAIMED'}:
                continue
            data = entry.get('data') or {}
            try:
                if (
                    int(data.get('attempt')) == attempt
                    and data.get('claim_token') == claim_token
                ):
                    return action
            except (TypeError, ValueError):
                pass
            return None
        return None

    # ==================================================================
    # P0-1: Execution lifecycle — owned entirely by service, not routes.
    # ==================================================================

    def prepare_execution(
        self,
        action_id: int,
        user_id: int,
        acknowledged_content_hash: Optional[str] = None,
    ) -> dict:
        """
        P0-1/P0-2/P2-1: Execute an APPROVED action.

        Decision tree:
          - LIVE_EXECUTABLE_TYPES  → keep APPROVED and notify the leased queue worker
          - MANUAL_EXECUTION_TYPES → APPROVED → MANUAL_SEND_REQUIRED (user must do it)
          - All others             → APPROVED → MANUAL_SEND_REQUIRED (safe default)

        P2-1: Runs ActionExecutionPolicyService to evaluate connection eligibility.
        Policy result is embedded in the artifact for honest UI feedback.

        Live requests return a pending artifact without contacting the provider.
        Repeated live requests reuse the current queued, executing, or terminal state.
        Returns { action: dict, artifact: dict, execution_policy: dict }.
        Raises ValueError on invalid transition.
        """
        from src.models.user_action import LIVE_EXECUTABLE_TYPES
        from src.services.action_execution_policy import ActionExecutionPolicyService

        action = self._get_action_for_user(action_id, user_id, for_update=True)
        self._require_user_fit_allows(user_id, action)
        CommitmentGateService().require_confirmation(user_id, action)

        if action.is_stale:
            raise ValueError(
                'Cannot execute a stale action — venture state has changed. Sync a new action first.'
            )
        self.require_approved_email_payload(
            action,
            acknowledged_content_hash,
            require_request_acknowledgement=True,
        )
        if (
            action.action_type in LIVE_EXECUTABLE_TYPES
            and action.approval_status in {'EXECUTING', 'EXECUTED', 'FAILED'}
        ):
            artifact = dict(action.result_data or {})
            artifact.setdefault('artifact_type', {
                'EXECUTING': 'ACTION_EXECUTION_IN_PROGRESS',
                'EXECUTED': 'ACTION_EXECUTION_RESULT',
                'FAILED': 'ACTION_EXECUTION_FAILED',
            }[action.approval_status])
            artifact.setdefault('execution_mode', 'LIVE_EXTERNAL_SEND')
            artifact.setdefault('manual_confirmation_required', False)
            artifact['execution_pending'] = action.approval_status == 'EXECUTING'
            if action.approval_status == 'FAILED':
                artifact.setdefault(
                    'reason',
                    action.failure_reason or 'External execution failed',
                )
            return {
                'action': action.to_dict(),
                'artifact': artifact,
                'execution_policy': {},
            }
        if action.approval_status != 'APPROVED':
            raise ValueError(
                f'Action must be APPROVED to execute (currently {action.approval_status})'
            )
        ActionVentureBinding.for_action(action, user_id, require_approval=True)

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
        can_go_live = (
            (
                action.action_type == 'SANDBOX_OUTREACH'
                and policy.get('blocked_reason') != 'operator_safety_stop'
            )
            or policy.get('can_execute_live', False)
        )
        operator_paused = policy.get('blocked_reason') == 'operator_safety_stop'
        if (
            action.action_type in LIVE_EXECUTABLE_TYPES
            and (can_go_live or operator_paused)
        ):
            if action.queued_at is None:
                requested_at = datetime.utcnow()
                trail = list(action.audit_trail or [])
                trail.append({
                    'event': 'EXECUTION_REQUESTED',
                    'at': requested_at.isoformat(),
                    'by': f'user:{user_id}',
                    'data': {
                        'action_type': action.action_type,
                        **(
                            {'acknowledged_content_hash': action.content_hash}
                            if action.action_type in EMAIL_EXECUTION_TYPES
                            else {}
                        ),
                    },
                })
                action.queued_at = requested_at
                action.audit_trail = trail
            db.session.commit()
            queue_notified = self._enqueue_live_action(action.id)
            if operator_paused:
                message = (
                    'External execution is paused by the operator safety stop. '
                    'The approved action will resume through the queue after the stop clears.'
                )
            elif queue_notified:
                message = 'Action accepted for background execution.'
            else:
                message = (
                    'The action remains approved and will be recovered from durable state '
                    'when the execution queue is available.'
                )
            artifact = {
                'artifact_type': (
                    'ACTION_EXECUTION_PAUSED'
                    if operator_paused
                    else 'ACTION_EXECUTION_QUEUED'
                ),
                'execution_mode': 'LIVE_EXTERNAL_QUEUED',
                'execution_pending': True,
                'queue_notification_accepted': queue_notified,
                'recovery_pending': not queue_notified,
                'provider_contacted': False,
                'manual_confirmation_required': False,
                'retryable': True,
                'message': message,
                'result_summary': message,
            }
            if operator_paused:
                artifact['blocked_reason'] = 'operator_safety_stop'
            return {'action': action.to_dict(), 'artifact': artifact, 'execution_policy': policy}

        else:
            # ── P0-2: Manual execution required — generate draft/instructions ──
            # SEND_VALIDATION_OUTREACH, VALIDATE_PHASE, VALIDATION_OUTREACH, etc.
            artifact = self._generate_manual_artifact(action, user_id)

            # P2-1: Embed policy into artifact for honest UI feedback
            if policy:
                artifact['execution_policy'] = policy
            if policy.get('blocked_reason') == 'operator_safety_stop':
                artifact.update({
                    'blocked_reason': 'operator_safety_stop',
                    'message': policy['operator_guidance'],
                    'retryable': True,
                })

            action.result_data = artifact
            action.executor_type = 'MANUAL'
            action.execution_is_mock = False
            if not action.transition('MANUAL_SEND_REQUIRED', actor='system', data={
                'reason': policy.get('blocked_reason', 'no_live_executor'),
                'action_type': action.action_type,
            }):
                raise ValueError(f'Cannot transition to MANUAL_SEND_REQUIRED from {action.approval_status}')
            db.session.commit()
            return {'action': action.to_dict(), 'artifact': artifact, 'execution_policy': policy}

    @staticmethod
    def _enqueue_live_action(action_id: int) -> bool:
        """Create or preserve one Redis notice; the APPROVED row remains durable."""
        try:
            from src.services.action_queue_worker import ActionQueueWorker
            from src.utils.redis_client import get_redis_client

            return ActionQueueWorker(get_redis_client()).ensure_enqueued(action_id)
        except Exception as exc:
            logger.error(
                '[UserActionService] live action enqueue failed action_id=%s '
                'error_code=QUEUE_ENQUEUE_FAILED (error_type=%s)',
                action_id,
                type(exc).__name__,
            )
            return False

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
        self.require_approved_email_payload(action)
        reconciled = self._reconcile_live_execution(action, user_id)
        if (
            reconciled is not None
            and not reconciled.get('retryable_pre_contact')
        ):
            return reconciled

        venture_id = ActionVentureBinding.for_action(
            action, user_id, require_approval=True,
        ).venture_id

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
                from src.services.sandbox_webhook_executor import (
                    PRE_CONTACT_RETRYABLE,
                )

                definitely_unsent = SandboxExecutionLog.query.filter_by(
                    action_id=action.id,
                    user_id=user_id,
                    status='FAILED',
                    result_summary=PRE_CONTACT_RETRYABLE,
                ).first()
                if definitely_unsent:
                    return {
                        'artifact_type': 'SANDBOX_WEBHOOK_DELIVERY',
                        'execution_mode': definitely_unsent.execution_mode,
                        'executor_type': definitely_unsent.executor_type,
                        'connection_id': definitely_unsent.connection_id,
                        'external_request_id': definitely_unsent.external_request_id,
                        'content_hash': definitely_unsent.content_hash,
                        'execution_started_at': (
                            definitely_unsent.execution_started_at.isoformat()
                        ),
                        'approval_id': definitely_unsent.approval_id,
                        'approval_status_at_execution': (
                            definitely_unsent.approval_status
                        ),
                        'sandbox_log_id': definitely_unsent.id,
                        'delivery_status': 'FAILED_PRE_CONTACT',
                        'provider_contacted': False,
                        'requires_manual_resolution': False,
                        'manual_confirmation_required': False,
                        'retryable': True,
                        'retryable_pre_contact': True,
                        'reason': PRE_CONTACT_RETRYABLE,
                    }

                from src.models.sandbox_receipt import SandboxReceipt

                pending = SandboxExecutionLog.query.filter_by(
                    action_id=action.id, user_id=user_id, status='PENDING',
                ).first()
                receipt = pending and SandboxReceipt.query.filter_by(
                    request_id=pending.external_request_id,
                    action_id=action.id,
                    user_id=user_id,
                ).first()
                if receipt and (
                    receipt.action_type != action.action_type
                    or receipt.payload != pending.outbound_payload
                ):
                    receipt = None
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
                elif pending:
                    return {
                        'artifact_type': 'SANDBOX_WEBHOOK_DELIVERY',
                        'execution_mode': pending.execution_mode,
                        'executor_type': pending.executor_type,
                        'connection_id': pending.connection_id,
                        'external_request_id': pending.external_request_id,
                        'content_hash': pending.content_hash,
                        'execution_started_at': pending.execution_started_at.isoformat(),
                        'approval_id': pending.approval_id,
                        'approval_status_at_execution': pending.approval_status,
                        'sandbox_log_id': pending.id,
                        'delivery_status': 'AMBIGUOUS',
                        'requires_manual_resolution': True,
                        'manual_confirmation_required': False,
                        'reason': (
                            'Sandbox delivery is ambiguous after an interrupted attempt. '
                            'It will not be dispatched automatically again; verify the '
                            'provider receipt before retrying.'
                        ),
                    }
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
                    'artifact_type': 'EMAIL_SMTP_DELIVERY',
                    'execution_mode': 'LIVE_EXTERNAL_SEND',
                    'executor_type': 'EMAIL_SMTP',
                    'connection_id': pending.connection_id,
                    'recipient_email': pending.recipient_email,
                    'subject': pending.subject,
                    'email_log_id': pending.id,
                    'delivery_status': 'AMBIGUOUS',
                    'requires_manual_resolution': True,
                    'manual_confirmation_required': False,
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

        if confirmation is not True:
            raise ValueError('confirmation must be true to confirm manual execution')

        action = self._get_action_for_user(action_id, user_id, for_update=True)

        existing_result = (
            action.result_data
            if isinstance(action.result_data, dict)
            else {}
        )
        if (
            existing_result.get('delivery_status') == 'AMBIGUOUS'
            or existing_result.get('requires_manual_resolution') is True
        ):
            raise ValueError(
                'Ambiguous delivery must use the verified delivery resolution flow'
            )

        idempotent_retry = (
            action.approval_status in {'EXECUTED', 'OUTCOME_RECORDED'}
            and existing_result.get('artifact_type') == 'MANUAL_CONFIRMATION'
        )

        # P0-4: only MANUAL_SEND_REQUIRED is valid here.
        # Caller must call /execute first to generate the manual handoff artifact.
        # Allowing APPROVED → skip is architecturally wrong and removed.
        if action.approval_status != 'MANUAL_SEND_REQUIRED' and not idempotent_retry:
            raise ValueError(
                f'Action must be MANUAL_SEND_REQUIRED to confirm manual execution '
                f'(currently {action.approval_status})'
            )
        venture_id = ActionVentureBinding.for_action(
            action, user_id, require_approval=not idempotent_retry, require_legacy_evidence=True,
        ).venture_id

        artifact = existing_result if idempotent_retry else {
            'artifact_type': 'MANUAL_CONFIRMATION',
            'execution_mode': 'MANUAL_SEND_REQUIRED',
            'message': result_summary or 'Manually executed by user.',
            'manual_confirmation_required': False,
            'confirmed_at': (sent_at or datetime.utcnow().isoformat()),
            'notes': notes or '',
        }
        if not idempotent_retry:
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

        try:
            from src.services.vos_record_service import VentureOperatingRecordService
            VentureOperatingRecordService().record_manual_execution_confirmed(
                user_id,
                venture_id,
                action,
                result_summary,
                commit=False,
            )
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            raise RuntimeError('Manual execution projection failed') from exc

        if not idempotent_retry:
            _audit.log_action_state_change(
                action,
                'MANUAL_SEND_REQUIRED',
                'EXECUTED',
                f'user:{user_id}',
            )
            self._emit_lifecycle_notification(
                action,
                'RESULT',
                'Action completed',
                '{action} is complete. Record the outcome when you are ready.',
            )
        return {'action': action.to_dict(), 'artifact': artifact}

    def resolve_ambiguous_delivery(
        self,
        action_id: int,
        user_id: int,
        resolution: str,
        note: str = '',
    ) -> tuple[UserAction, bool]:
        """Record an owner's explicit verification of an ambiguous delivery."""
        if not isinstance(resolution, str):
            raise ValueError('resolution must be DELIVERED or NOT_DELIVERED')
        if not isinstance(note, str):
            raise ValueError('note must be a string')
        resolution = resolution.strip().upper()
        if resolution not in {'DELIVERED', 'NOT_DELIVERED'}:
            raise ValueError('resolution must be DELIVERED or NOT_DELIVERED')

        action = self._get_action_for_user(
            action_id,
            user_id,
            for_update=True,
        )

        result = dict(action.result_data or {})
        prior = result.get('manual_resolution')
        if isinstance(prior, dict):
            if prior.get('resolution') == resolution:
                db.session.commit()
                return action, False
            db.session.rollback()
            raise ValueError('Ambiguous delivery was already resolved with a different result')
        is_legacy_manual_ambiguity = (
            action.approval_status == 'MANUAL_SEND_REQUIRED'
            and result.get('delivery_status') == 'AMBIGUOUS'
        )
        if (
            action.approval_status not in {'FAILED', 'MANUAL_SEND_REQUIRED'}
            or result.get('delivery_status') != 'AMBIGUOUS'
        ):
            db.session.rollback()
            raise ValueError('Action does not have an unresolved ambiguous delivery')
        if is_legacy_manual_ambiguity:
            action.approval_status = 'FAILED'
            action.failure_reason = (
                action.failure_reason
                or result.get('reason')
                or 'Delivery outcome is unknown'
            )

        resolved_at = datetime.utcnow()
        result.update({
            'delivery_status': (
                'CONFIRMED_DELIVERED'
                if resolution == 'DELIVERED'
                else 'CONFIRMED_NOT_DELIVERED'
            ),
            'requires_manual_resolution': False,
            'manual_resolution': {
                'resolution': resolution,
                'resolved_at': resolved_at.isoformat(),
                'resolved_by': f'user:{user_id}',
                'note': (note or '').strip()[:1000],
            },
            'result_summary': (
                'Delivery was confirmed by the action owner.'
                if resolution == 'DELIVERED'
                else 'The action owner confirmed that delivery did not occur.'
            ),
        })
        action.result_data = result
        trail = list(action.audit_trail or [])
        trail.append({
            'event': 'EXECUTED' if resolution == 'DELIVERED' else 'DELIVERY_RESOLVED',
            'at': resolved_at.isoformat(),
            'by': f'user:{user_id}',
            'data': {
                'resolution': resolution,
                'reason': 'ambiguous_delivery_verified_by_owner',
                'legacy_state_normalized': is_legacy_manual_ambiguity,
            },
        })
        action.audit_trail = trail
        if resolution == 'DELIVERED':
            # This is an owner-attested reconciliation, not a provider receipt;
            # keep the PENDING provider log unchanged while reflecting the
            # externally verified outcome on the action.
            action.approval_status = 'EXECUTED'
            action.executed_at = resolved_at
            action.execution_finished_at = resolved_at
            action.failure_reason = None
        db.session.commit()
        self._emit_lifecycle_notification(
            action,
            'DELIVERY_RESOLVED',
            'Delivery verification recorded',
            'The delivery verification for {action} was recorded.',
        )
        return action, True

    def fail_action(self, action: UserAction, reason: str) -> UserAction:
        """P0-1: Transition action to FAILED state. Called from routes on exception."""
        try:
            action.failure_reason = reason
            action.transition('FAILED', actor='system', data={'reason': reason})
            db.session.commit()
        except Exception:
            logger.warning('[UserActionService] fail_action failed for action_id=%s', action.id)
        return action
