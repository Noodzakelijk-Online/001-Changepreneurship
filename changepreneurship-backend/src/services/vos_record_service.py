"""
VentureOperatingRecordService — Sprint S4-2
============================================
Answers the key operating questions a founder needs:

  - What assumptions are untested?
  - What evidence supports the idea?
  - What contacts/outreach are active?
  - What decisions are open?
  - What risks are unresolved?
  - What changed recently?

Produces a compact, serialisable operating summary that is consumed by:
  - GET /api/v1/vos/summary
  - Mind Map (future: nodes from VOS)
  - Action Center (future: task/outreach context)
  - Dashboard operating panel

No heavy computation here — the source of truth is the DB records.
VentureState remains the phase-gate authority.
"""
import logging
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

_RECENT_DAYS = 7   # "recent" window for change summary


class VentureOperatingRecordService:
    """
    Queries VOS records for a user and produces a compact operating summary.
    All methods return plain dicts — no ORM objects escape this service.
    """

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def get_summary(self, user_id: int, venture_id: int | None = None) -> dict:
        """
        Return the full VOS operating summary for a user.

        Shape:
          {
            assumptions: { untested, validated, invalidated, total },
            contacts:    { active, total },
            outreach:    { sent, awaiting_reply, positive, negative, total },
            risks:       { open_critical, open, mitigated, total },
            decisions:   { open, made, total },
            recent_changes: [...],
            generated_at: ISO,
          }
        """
        try:
            assumptions = self._summarise_assumptions(user_id, venture_id)
            contacts    = self._summarise_contacts(user_id, venture_id)
            outreach    = self._summarise_outreach(user_id, venture_id)
            risks       = self._summarise_risks(user_id, venture_id)
            decisions   = self._summarise_decisions(user_id, venture_id)
            recent      = self._recent_changes(user_id, venture_id)
        except Exception:
            logger.exception('[VOS] error building summary for user_id=%d', user_id)
            assumptions = contacts = outreach = risks = decisions = {}
            recent = []

        try:
            relationships  = self._summarise_relationships(user_id, venture_id)
            tasks          = self._summarise_tasks(user_id, venture_id)
            documents      = self._summarise_documents(user_id, venture_id)
            metrics        = self._summarise_metrics(user_id, venture_id)
            integrations   = self._summarise_integrations(user_id, venture_id)
            approvals      = self._summarise_approvals(user_id, venture_id)
            versions       = self._summarise_versions(user_id, venture_id)
        except Exception:
            logger.exception('[VOS] error building extended summary for user_id=%d', user_id)
            relationships = tasks = documents = metrics = integrations = approvals = versions = {}

        return {
            'assumptions':    assumptions,
            'contacts':       contacts,
            'outreach':       outreach,
            'risks':          risks,
            'decisions':      decisions,
            'relationships':  relationships,
            'tasks':          tasks,
            'documents':      documents,
            'metrics':        metrics,
            'integrations':   integrations,
            'approvals':      approvals,
            'versions':       versions,
            'recent_changes': recent,
            'generated_at': datetime.now(timezone.utc).isoformat(),
        }

    # ------------------------------------------------------------------
    # Create helpers (called from S4-3 action outcome hook)
    # ------------------------------------------------------------------

    def _safe_phase_int(self, action) -> int | None:
        """Return the integer phase id from an action, or None if not available/convertible."""
        val = getattr(action, 'phase_id', None)
        if val is None:
            return None
        try:
            return int(val)
        except (ValueError, TypeError):
            return None

    def record_assumption_from_outcome(
        self,
        user_id: int,
        venture_id: int | None,
        action,
        outcome_type: str,
        evidence_id: int | None = None,
        source_version: str | None = None,
    ) -> None:
        """
        Create or update an AssumptionRecord from an action outcome.
        Called when outcome_type is VALIDATED_ASSUMPTION or INVALIDATED_ASSUMPTION.
        """
        try:
            from src.models.vos_records import AssumptionRecord
            from src.models.assessment import db

            status_map = {
                'VALIDATED_ASSUMPTION': 'VALIDATED',
                'INVALIDATED_ASSUMPTION': 'INVALIDATED',
            }
            new_status = status_map.get(outcome_type, 'TESTED')

            # Try to find an existing UNTESTED assumption from this action's phase
            existing = AssumptionRecord.query.filter_by(
                user_id=user_id,
                source_action_id=action.id,
            ).first()

            assumption_text = (
                getattr(action, 'rationale', None)
                or getattr(action, 'description', None)
                or f'Assumption from action {action.id}'
            )

            if existing:
                existing.status = new_status
                if evidence_id and evidence_id not in (existing.evidence_ids or []):
                    existing.evidence_ids = (existing.evidence_ids or []) + [evidence_id]
                existing.updated_at = datetime.utcnow()
            else:
                phase = self._safe_phase_int(action)
                rec = AssumptionRecord(
                    user_id=user_id,
                    venture_id=venture_id,
                    phase=phase,
                    assumption_text=assumption_text[:500],
                    assumption_type='HYPOTHESIS',
                    status=new_status,
                    evidence_ids=[evidence_id] if evidence_id else [],
                    source_action_id=action.id,
                    source_version=source_version,
                )
                db.session.add(rec)

            db.session.commit()
            logger.info(
                '[VOS] assumption %s for user=%d action=%d',
                new_status, user_id, action.id,
            )
        except Exception:
            logger.exception('[VOS] could not record assumption for user_id=%d', user_id)

    def record_outreach_from_outcome(
        self,
        user_id: int,
        venture_id: int | None,
        action,
        outcome_type: str,
        evidence_id: int | None = None,
        source_version: str | None = None,
    ) -> None:
        """
        Create/update OutreachRecord + ContactRecord from a VALIDATION_OUTREACH action outcome.
        """
        try:
            from src.models.vos_records import OutreachRecord, ContactRecord
            from src.models.assessment import db
            from datetime import datetime

            _OUTREACH_STATUS_MAP = {
                'SENT':              'SENT',
                'REPLIED_POSITIVE':  'REPLIED_POSITIVE',
                'REPLIED_NEGATIVE':  'REPLIED_NEGATIVE',
                'NO_RESPONSE':       'NO_RESPONSE',
                'MEETING_BOOKED':    'MEETING_BOOKED',
            }
            outreach_status = _OUTREACH_STATUS_MAP.get(outcome_type, 'SENT')

            # Try to find outreach linked to this action
            existing_outreach = OutreachRecord.query.filter_by(
                user_id=user_id,
                source_action_id=action.id,
            ).first()

            phase = self._safe_phase_int(action)

            if existing_outreach:
                existing_outreach.status = outreach_status
                existing_outreach.outcome_type = outcome_type
                if outcome_type in ('SENT',):
                    existing_outreach.sent_at = datetime.utcnow()
                elif outcome_type in (
                    'REPLIED_POSITIVE', 'REPLIED_NEGATIVE',
                    'NO_RESPONSE', 'MEETING_BOOKED',
                ):
                    existing_outreach.replied_at = datetime.utcnow()
                if evidence_id:
                    existing_outreach.evidence_id = evidence_id
                existing_outreach.updated_at = datetime.utcnow()
            else:
                action_type = getattr(action, 'action_type', '')
                rec = OutreachRecord(
                    user_id=user_id,
                    venture_id=venture_id,
                    phase=phase,
                    channel='EMAIL',   # default; can be enriched later
                    message_type='VALIDATION_INTERVIEW' if 'outreach' in action_type.lower() else 'COLD_OUTREACH',
                    status=outreach_status,
                    outcome_type=outcome_type,
                    sent_at=datetime.utcnow() if outcome_type == 'SENT' else None,
                    replied_at=datetime.utcnow() if outcome_type not in ('SENT', 'DRAFTED') else None,
                    source_action_id=action.id,
                    evidence_id=evidence_id,
                    source_version=source_version,
                )
                db.session.add(rec)

            db.session.commit()
            logger.info(
                '[VOS] outreach %s for user=%d action=%d',
                outreach_status, user_id, action.id,
            )
        except Exception:
            logger.exception('[VOS] could not record outreach for user_id=%d', user_id)

    def record_decision_from_outcome(
        self,
        user_id: int,
        venture_id: int | None,
        action,
        outcome_type: str,
        evidence_id: int | None = None,
        source_version: str | None = None,
    ) -> None:
        """
        Create a DecisionRecord when an assumption is VALIDATED or INVALIDATED.
        This is a hard product event — the founder made a knowledge decision.
        """
        try:
            from src.models.vos_records import DecisionRecord
            from src.models.assessment import db
            from datetime import datetime

            _DECISION_TYPE_MAP = {
                'VALIDATED_ASSUMPTION':   ('VALIDATE',   'MADE'),
                'INVALIDATED_ASSUMPTION': ('INVALIDATE', 'MADE'),
            }
            entry = _DECISION_TYPE_MAP.get(outcome_type)
            if not entry:
                return

            decision_type, status = entry
            assumption_text = (
                getattr(action, 'rationale', None)
                or f'Decision from action {action.id}'
            )
            rec = DecisionRecord(
                user_id=user_id,
                venture_id=venture_id,
                phase=self._safe_phase_int(action),
                decision_text=f'{decision_type}: {assumption_text}'[:500],
                decision_type=decision_type,
                status=status,
                rationale=f'Recorded from action outcome: {outcome_type}',
                evidence_ids=[evidence_id] if evidence_id else [],
                source_action_id=action.id,
                source_version=source_version,
                decided_at=datetime.utcnow(),
            )
            db.session.add(rec)
            db.session.commit()
            logger.info(
                '[VOS] decision %s for user=%d action=%d',
                decision_type, user_id, action.id,
            )
        except Exception:
            logger.exception('[VOS] could not record decision for user_id=%d', user_id)

    # ------------------------------------------------------------------
    # Private summarisers
    # ------------------------------------------------------------------

    def _summarise_assumptions(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import AssumptionRecord
        q = AssumptionRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        return {
            'total':       len(all_recs),
            'untested':    sum(1 for r in all_recs if r.status == 'UNTESTED'),
            'tested':      sum(1 for r in all_recs if r.status == 'TESTED'),
            'validated':   sum(1 for r in all_recs if r.status == 'VALIDATED'),
            'invalidated': sum(1 for r in all_recs if r.status == 'INVALIDATED'),
            'items': [r.to_dict() for r in all_recs],
        }

    def _summarise_contacts(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import ContactRecord
        q = ContactRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        return {
            'total':  len(all_recs),
            'active': sum(1 for r in all_recs if r.status == 'ACTIVE'),
            'items':  [r.to_dict() for r in all_recs],
        }

    def _summarise_outreach(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import OutreachRecord
        q = OutreachRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        return {
            'total':           len(all_recs),
            'drafted':         sum(1 for r in all_recs if r.status == 'DRAFTED'),
            'sent':            sum(1 for r in all_recs if r.status == 'SENT'),
            'awaiting_reply':  sum(1 for r in all_recs if r.status in ('SENT',)),
            'replied_positive': sum(1 for r in all_recs if r.status == 'REPLIED_POSITIVE'),
            'replied_negative': sum(1 for r in all_recs if r.status == 'REPLIED_NEGATIVE'),
            'no_response':     sum(1 for r in all_recs if r.status == 'NO_RESPONSE'),
            'meeting_booked':  sum(1 for r in all_recs if r.status == 'MEETING_BOOKED'),
            'items':           [r.to_dict() for r in all_recs],
        }

    def _summarise_risks(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import RiskRecord
        q = RiskRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        open_recs = [r for r in all_recs if r.status == 'OPEN']
        return {
            'total':          len(all_recs),
            'open':           len(open_recs),
            'open_critical':  sum(1 for r in open_recs if r.severity >= 4),
            'mitigated':      sum(1 for r in all_recs if r.status == 'MITIGATED'),
            'resolved':       sum(1 for r in all_recs if r.status == 'RESOLVED'),
            'accepted':       sum(1 for r in all_recs if r.status == 'ACCEPTED'),
            'items':          [r.to_dict() for r in all_recs],
        }

    def _summarise_decisions(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import DecisionRecord
        q = DecisionRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        return {
            'total':    len(all_recs),
            'open':     sum(1 for r in all_recs if r.status == 'OPEN'),
            'made':     sum(1 for r in all_recs if r.status == 'MADE'),
            'deferred': sum(1 for r in all_recs if r.status == 'DEFERRED'),
            'reversed': sum(1 for r in all_recs if r.status == 'REVERSED'),
            'items':    [r.to_dict() for r in all_recs],
        }

    def _recent_changes(self, user_id: int, venture_id) -> list:
        """Return a flat list of record changes in the last _RECENT_DAYS days, newest first."""
        from src.models.vos_records import (
            AssumptionRecord, ContactRecord, OutreachRecord,
            RiskRecord, DecisionRecord,
            RelationshipRecord, TaskRecord, DocumentRecord,
            MetricRecord, IntegrationRecord, ApprovalRecord, VersionRecord,
        )

        cutoff = datetime.utcnow() - timedelta(days=_RECENT_DAYS)

        changes = []

        def _collect(model_class, label):
            q = model_class.query.filter_by(user_id=user_id).filter(
                model_class.updated_at >= cutoff
            ).order_by(model_class.updated_at.desc()).limit(20)
            for rec in q.all():
                changes.append({
                    'type':       label,
                    'id':         rec.id,
                    'status':     getattr(rec, 'status', None),
                    'updated_at': rec.updated_at.isoformat() if rec.updated_at else None,
                    'summary':    _record_summary(rec, label),
                })

        def _record_summary(rec, label):
            if label == 'assumption':
                return (getattr(rec, 'assumption_text', '') or '')[:80]
            if label == 'risk':
                return (getattr(rec, 'risk_text', '') or '')[:80]
            if label == 'decision':
                return (getattr(rec, 'decision_text', '') or '')[:80]
            if label == 'contact':
                return getattr(rec, 'name', '') or ''
            if label == 'outreach':
                return f'{getattr(rec, "channel", "")} / {getattr(rec, "outcome_type", "")}'
            if label == 'relationship':
                return f'{getattr(rec, "relationship_type", "")} strength={getattr(rec, "strength", "")}'
            if label == 'task':
                return (getattr(rec, 'title', '') or '')[:80]
            if label == 'document':
                return (getattr(rec, 'title', '') or '')[:80]
            if label == 'metric':
                return f'{getattr(rec, "metric_type", "")}={getattr(rec, "metric_value", "")}'
            if label == 'integration':
                return f'{getattr(rec, "platform", "")} {getattr(rec, "connection_status", "")}'
            if label == 'approval':
                return f'{getattr(rec, "approval_type", "")} -> {getattr(rec, "target_type", "")}:{getattr(rec, "target_id", "")}'
            if label == 'version':
                return f'{getattr(rec, "target_type", "")} {getattr(rec, "source_version", "")}'
            return ''

        _collect(AssumptionRecord,    'assumption')
        _collect(ContactRecord,       'contact')
        _collect(OutreachRecord,      'outreach')
        _collect(RiskRecord,          'risk')
        _collect(DecisionRecord,      'decision')
        _collect(RelationshipRecord,  'relationship')
        _collect(TaskRecord,          'task')
        _collect(DocumentRecord,      'document')
        _collect(MetricRecord,        'metric')
        _collect(IntegrationRecord,   'integration')
        _collect(ApprovalRecord,      'approval')
        _collect(VersionRecord,       'version')

        changes.sort(key=lambda c: c.get('updated_at') or '', reverse=True)
        return changes[:30]

    # ------------------------------------------------------------------
    # Extended summarisers (P1-1)
    # ------------------------------------------------------------------

    def _summarise_relationships(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import RelationshipRecord
        q = RelationshipRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        return {
            'total':   len(all_recs),
            'active':  sum(1 for r in all_recs if r.status == 'ACTIVE'),
            'cold':    sum(1 for r in all_recs if r.status == 'COLD'),
            'dormant': sum(1 for r in all_recs if r.status == 'DORMANT'),
            'items':   [r.to_dict() for r in all_recs],
        }

    def _summarise_tasks(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import TaskRecord
        q = TaskRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        return {
            'total':       len(all_recs),
            'proposed':    sum(1 for r in all_recs if r.status == 'PROPOSED'),
            'approved':    sum(1 for r in all_recs if r.status == 'APPROVED'),
            'in_progress': sum(1 for r in all_recs if r.status == 'IN_PROGRESS'),
            'completed':   sum(1 for r in all_recs if r.status == 'COMPLETED'),
            'blocked':     sum(1 for r in all_recs if r.status == 'BLOCKED'),
            'items':       [r.to_dict() for r in all_recs],
        }

    def _summarise_documents(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import DocumentRecord
        q = DocumentRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        return {
            'total':          len(all_recs),
            'draft':          sum(1 for r in all_recs if r.status == 'DRAFT'),
            'generated':      sum(1 for r in all_recs if r.status == 'GENERATED'),
            'approved':       sum(1 for r in all_recs if r.status == 'APPROVED'),
            'stale':          sum(1 for r in all_recs if r.status == 'STALE'),
            'external_ready': sum(1 for r in all_recs if r.external_ready),
            'items':          [r.to_dict() for r in all_recs],
        }

    def _summarise_metrics(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import MetricRecord
        q = MetricRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        # Group by metric_type for a quick summary
        by_type: dict = {}
        for r in all_recs:
            by_type.setdefault(r.metric_type, []).append(r.metric_value)
        type_summary = {mt: {'count': len(vals), 'latest': vals[-1]} for mt, vals in by_type.items()}
        return {
            'total':        len(all_recs),
            'metric_types': type_summary,
            'items':        [r.to_dict() for r in all_recs],
        }

    def _summarise_integrations(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import IntegrationRecord
        q = IntegrationRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        return {
            'total':    len(all_recs),
            'active':   sum(1 for r in all_recs if r.status == 'ACTIVE'),
            'inactive': sum(1 for r in all_recs if r.status == 'INACTIVE'),
            'revoked':  sum(1 for r in all_recs if r.status == 'REVOKED'),
            'items':    [r.to_dict() for r in all_recs],
        }

    def _summarise_approvals(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import ApprovalRecord
        q = ApprovalRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.all()
        return {
            'total':    len(all_recs),
            'pending':  sum(1 for r in all_recs if r.status == 'PENDING'),
            'approved': sum(1 for r in all_recs if r.status == 'APPROVED'),
            'rejected': sum(1 for r in all_recs if r.status == 'REJECTED'),
            'revoked':  sum(1 for r in all_recs if r.status == 'REVOKED'),
            'items':    [r.to_dict() for r in all_recs],
        }

    def _summarise_versions(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import VersionRecord
        q = VersionRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        all_recs = q.order_by(VersionRecord.created_at.desc()).all()
        return {
            'total':        len(all_recs),
            'recorded':     sum(1 for r in all_recs if r.status == 'RECORDED'),
            'acknowledged': sum(1 for r in all_recs if r.status == 'ACKNOWLEDGED'),
            'latest':       all_recs[0].to_dict() if all_recs else None,
            'items':        [r.to_dict() for r in all_recs],
        }

    # ------------------------------------------------------------------
    # P1-2: Product event write helpers
    # All helpers are non-blocking — they log and swallow exceptions so
    # they never break the calling route.
    # ------------------------------------------------------------------

    def record_action_proposed(
        self,
        user_id: int,
        venture_id: int | None,
        action,
    ) -> None:
        """Create a TaskRecord PROPOSED when an action is first proposed."""
        try:
            from src.models.vos_records import TaskRecord
            from src.models.assessment import db

            phase = self._safe_phase_int(action)
            title = (
                getattr(action, 'action_type', None)
                or f'Action {action.id}'
            )
            rec = TaskRecord(
                user_id=user_id,
                venture_id=venture_id,
                phase=phase,
                task_type='ACTION',
                title=title[:300],
                description=(getattr(action, 'rationale', None) or '')[:500] or None,
                priority=3,
                status='PROPOSED',
                source_action_id=action.id,
                source_version=getattr(action, 'source_version', None),
            )
            db.session.add(rec)
            db.session.commit()
            logger.info('[VOS] TaskRecord PROPOSED for user=%d action=%d', user_id, action.id)
        except Exception:
            logger.exception('[VOS] could not create TaskRecord PROPOSED user_id=%d', user_id)

    def record_action_approved(
        self,
        user_id: int,
        venture_id: int | None,
        action,
    ) -> None:
        """Update TaskRecord to APPROVED and create an ApprovalRecord."""
        try:
            from src.models.vos_records import TaskRecord, ApprovalRecord
            from src.models.assessment import db

            # Update existing TaskRecord if present
            task = TaskRecord.query.filter_by(
                user_id=user_id, source_action_id=action.id
            ).first()
            if task:
                task.status = 'APPROVED'
                task.updated_at = datetime.utcnow()

            # Always create an ApprovalRecord for audit trail
            phase = self._safe_phase_int(action)
            approval = ApprovalRecord(
                user_id=user_id,
                venture_id=venture_id,
                phase=phase,
                approval_type='ACTION',
                target_type='user_action',
                target_id=action.id,
                approved_by_user_id=user_id,
                status='APPROVED',
                approved_at=datetime.utcnow(),
                source_action_id=action.id,
                source_version=getattr(action, 'source_version', None),
            )
            db.session.add(approval)
            db.session.commit()
            logger.info('[VOS] ApprovalRecord ACTION for user=%d action=%d', user_id, action.id)
        except Exception:
            logger.exception('[VOS] could not record action approval user_id=%d', user_id)

    def record_manual_execution_started(
        self,
        user_id: int,
        venture_id: int | None,
        action,
    ) -> None:
        """Update TaskRecord to IN_PROGRESS when action transitions to MANUAL_SEND_REQUIRED."""
        try:
            from src.models.vos_records import TaskRecord
            from src.models.assessment import db

            task = TaskRecord.query.filter_by(
                user_id=user_id, source_action_id=action.id
            ).first()
            if task:
                task.status = 'IN_PROGRESS'
                task.updated_at = datetime.utcnow()
                db.session.commit()
                logger.info('[VOS] TaskRecord IN_PROGRESS for user=%d action=%d', user_id, action.id)
        except Exception:
            logger.exception('[VOS] could not update TaskRecord IN_PROGRESS user_id=%d', user_id)

    def record_manual_execution_confirmed(
        self,
        user_id: int,
        venture_id: int | None,
        action,
        result_summary: str = '',
    ) -> None:
        """Update TaskRecord to COMPLETED and create a MetricRecord for the manual execution."""
        try:
            from src.models.vos_records import TaskRecord, MetricRecord
            from src.models.assessment import db

            task = TaskRecord.query.filter_by(
                user_id=user_id, source_action_id=action.id
            ).first()
            if task:
                task.status = 'COMPLETED'
                task.completed_at = datetime.utcnow()
                task.updated_at = datetime.utcnow()

            # Record metric: manual action completed
            metric = MetricRecord(
                user_id=user_id,
                venture_id=venture_id,
                phase=self._safe_phase_int(action),
                metric_type='MANUAL_EXECUTION_COMPLETED',
                metric_value=1.0,
                event_source=getattr(action, 'action_type', 'unknown'),
                recorded_at=datetime.utcnow(),
                source_action_id=action.id,
            )
            db.session.add(metric)
            db.session.commit()
            logger.info('[VOS] TaskRecord COMPLETED + MetricRecord for user=%d action=%d', user_id, action.id)
        except Exception:
            logger.exception('[VOS] could not record manual execution confirmed user_id=%d', user_id)

    def record_deliverable_approved(
        self,
        user_id: int,
        venture_id: int | None,
        phase_key: str,
        deliverable_id: int | None,
        approval_note: str = '',
        evidence_count: int = 0,
        phase: int | None = None,
    ) -> None:
        """
        P1-2/P4-1: Create ApprovalRecord + upsert DocumentRecord when a deliverable is approved.

        P4-1: DocumentRecord is upserted by (user_id, phase, document_type='DELIVERABLE')
        so _get_vos_links() can reliably find it by phase.
        """
        try:
            from src.models.vos_records import ApprovalRecord, DocumentRecord
            from src.models.assessment import db

            approval = ApprovalRecord(
                user_id=user_id,
                venture_id=venture_id,
                phase=phase,
                approval_type='DELIVERABLE',
                target_type='deliverable',
                target_id=deliverable_id,
                approved_by_user_id=user_id,
                status='APPROVED',
                approval_note=(approval_note or '')[:500] or None,
                approved_at=datetime.utcnow(),
            )
            db.session.add(approval)

            # P4-1: Upsert DocumentRecord by (user_id, phase, document_type='DELIVERABLE')
            # so _get_vos_links() can find it reliably
            doc = None
            if phase is not None:
                doc = DocumentRecord.query.filter_by(
                    user_id=user_id,
                    phase=phase,
                    document_type='DELIVERABLE',
                ).first()

            # Fallback: title-like match (legacy)
            if doc is None:
                doc = DocumentRecord.query.filter_by(
                    user_id=user_id, document_type='DELIVERABLE',
                ).filter(
                    DocumentRecord.title.like(f'%{phase_key}%')
                ).first()

            if doc:
                doc.status = 'APPROVED'
                doc.approved_at = datetime.utcnow()
                doc.updated_at = datetime.utcnow()
                if phase is not None:
                    doc.phase = phase
            else:
                # P4-1: Create DocumentRecord if none exists
                doc = DocumentRecord(
                    user_id=user_id,
                    venture_id=venture_id,
                    phase=phase,
                    document_type='DELIVERABLE',
                    title=f'{phase_key.replace("_", " ").title()} Deliverable',
                    status='APPROVED',
                    source_ids=[deliverable_id] if deliverable_id else [],
                    evidence_ids=[],
                    external_ready=False,
                    approved_at=datetime.utcnow(),
                )
                db.session.add(doc)

            db.session.commit()
            logger.info('[VOS] ApprovalRecord DELIVERABLE for user=%d phase=%s', user_id, phase_key)
        except Exception:
            logger.exception('[VOS] could not record deliverable approval user_id=%d', user_id)

    def record_deliverable_exported(
        self,
        user_id: int,
        venture_id: int | None,
        phase_key: str,
        label: str,
        phase: int | None = None,
    ) -> None:
        """Create or update a DocumentRecord when a deliverable is exported."""
        try:
            from src.models.vos_records import DocumentRecord
            from src.models.assessment import db

            # Upsert: one DocumentRecord per phase_key per user
            existing = DocumentRecord.query.filter_by(
                user_id=user_id,
                document_type='DELIVERABLE',
            ).filter(
                DocumentRecord.title.like(f'%{phase_key}%')
            ).first()

            if existing:
                existing.status = 'GENERATED'
                existing.updated_at = datetime.utcnow()
            else:
                doc = DocumentRecord(
                    user_id=user_id,
                    venture_id=venture_id,
                    phase=phase,
                    document_type='DELIVERABLE',
                    title=f'{label} ({phase_key})',
                    status='GENERATED',
                    source_ids=[],
                    evidence_ids=[],
                    external_ready=False,
                )
                db.session.add(doc)

            db.session.commit()
            logger.info('[VOS] DocumentRecord GENERATED for user=%d phase=%s', user_id, phase_key)
        except Exception:
            logger.exception('[VOS] could not record deliverable export user_id=%d', user_id)

    def record_metric_event(
        self,
        user_id: int,
        venture_id: int | None,
        metric_type: str,
        metric_value: float = 1.0,
        event_source: str | None = None,
        source_action_id: int | None = None,
        source_evidence_id: int | None = None,
        phase: int | None = None,
    ) -> None:
        """Record a MetricRecord for any meaningful product event."""
        try:
            from src.models.vos_records import MetricRecord
            from src.models.assessment import db

            # Defensive phase conversion — phase_id can be a string slug in some action types
            safe_phase = None
            if phase is not None:
                try:
                    safe_phase = int(phase)
                except (ValueError, TypeError):
                    safe_phase = None

            metric = MetricRecord(
                user_id=user_id,
                venture_id=venture_id,
                phase=safe_phase,
                metric_type=metric_type,
                metric_value=metric_value,
                event_source=event_source,
                recorded_at=datetime.utcnow(),
                source_action_id=source_action_id,
                source_evidence_id=source_evidence_id,
            )
            db.session.add(metric)
            db.session.commit()
            logger.info('[VOS] MetricRecord %s for user=%d', metric_type, user_id)
        except Exception:
            logger.exception('[VOS] could not record metric %s user_id=%d', metric_type, user_id)
