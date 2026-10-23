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

from sqlalchemy import func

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
            opportunities = self._summarise_opportunities(user_id, venture_id)
            financial_records = self._summarise_financial_records(user_id, venture_id)
            idea_records = self._summarise_idea_records(user_id, venture_id)
            automation_jobs = self._summarise_automation_jobs(user_id)
            recent      = self._recent_changes(user_id, venture_id)
        except Exception as exc:
            logger.error(
                '[VOS] error building summary user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            assumptions = contacts = outreach = risks = decisions = opportunities = financial_records = idea_records = automation_jobs = {}
            recent = []

        try:
            relationships  = self._summarise_relationships(user_id, venture_id)
            tasks          = self._summarise_tasks(user_id, venture_id)
            documents      = self._summarise_documents(user_id, venture_id)
            metrics        = self._summarise_metrics(user_id, venture_id)
            integrations   = self._summarise_integrations(user_id, venture_id)
            approvals      = self._summarise_approvals(user_id, venture_id)
            versions       = self._summarise_versions(user_id, venture_id)
        except Exception as exc:
            logger.error(
                '[VOS] error building extended summary '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            relationships = tasks = documents = metrics = integrations = approvals = versions = {}

        return {
            'assumptions':    assumptions,
            'contacts':       contacts,
            'outreach':       outreach,
            'risks':          risks,
            'decisions':      decisions,
            'opportunities':  opportunities,
            'financial_records': financial_records,
            'idea_records':    idea_records,
            'automation_jobs': automation_jobs,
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

    @staticmethod
    def _action_task(user_id, venture_id, action):
        """Resolve action work without treating operating-plan items as it.

        One old standalone manual task remains supported for non-plan actions.
        Multiple manual tasks are not guessed to be the parent projection.
        Existing duplicate ACTION history is retained, never merged/deleted.
        """
        from src.models.vos_records import TaskRecord
        query = TaskRecord.query.filter_by(
            user_id=user_id, venture_id=venture_id, source_action_id=action.id,
        )
        canonical = query.filter_by(task_type='ACTION').order_by(TaskRecord.id).first()
        if canonical is not None:
            return canonical
        if action.action_type in {'APPROVE_OPERATING_MODE', 'CREATE_90_DAY_OPERATING_PLAN'}:
            return None
        legacy = query.filter_by(task_type='MANUAL_EXECUTION').order_by(TaskRecord.id).limit(2).all()
        return legacy[0] if len(legacy) == 1 else None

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
        *,
        commit: bool = True,
    ):
        """
        Create or update an AssumptionRecord from an action outcome.
        Called when outcome_type is VALIDATED_ASSUMPTION or INVALIDATED_ASSUMPTION.
        """
        try:
            from src.models.ecosystem import EvidenceLedgerEntry
            from src.models.vos_records import AssumptionRecord
            from src.models.assessment import db
            from src.services.assumption_tracker import (
                ASSUMPTION_TYPE_HYPOTHESIS,
                PROVENANCE_ACTION_OUTCOME,
                PROVENANCE_EVIDENCE,
                evidence_supports_validation,
                strongest_assumption_type_from_evidence,
            )

            status_map = {
                'VALIDATED_ASSUMPTION': 'VALIDATED',
                'INVALIDATED_ASSUMPTION': 'INVALIDATED',
                'VALIDATION_SIGNAL_POSITIVE': 'VALIDATED',
                'VALIDATION_SIGNAL_NEGATIVE': 'INVALIDATED',
            }
            new_status = status_map.get(outcome_type, 'TESTED')

            evidence_entries = []
            if (
                isinstance(evidence_id, int)
                and not isinstance(evidence_id, bool)
                and evidence_id > 0
            ):
                entry = EvidenceLedgerEntry.query.filter_by(
                    id=evidence_id,
                    user_id=user_id,
                ).first()
                if entry is not None and entry.venture_id in (None, venture_id):
                    evidence_entries = [entry]
                else:
                    logger.warning(
                        '[VOS] ignored invalid assumption evidence link '
                        'user_id=%d evidence_id=%s',
                        user_id,
                        evidence_id,
                    )

            if (
                new_status == 'VALIDATED'
                and not evidence_supports_validation(evidence_entries)
            ):
                # An action outcome alone is not durable proof. Keep the claim
                # tested until fresh qualifying evidence is linked.
                new_status = 'TESTED'

            assumption_type = (
                strongest_assumption_type_from_evidence(evidence_entries)
                if evidence_entries
                else ASSUMPTION_TYPE_HYPOTHESIS
            )
            provenance = (
                PROVENANCE_EVIDENCE
                if evidence_entries
                else PROVENANCE_ACTION_OUTCOME
            )
            linked_evidence_id = (
                evidence_entries[0].id if evidence_entries else None
            )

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
                existing.assumption_type = assumption_type
                existing.provenance = provenance
                existing.evidence_ids = (
                    [linked_evidence_id] if linked_evidence_id else []
                )
                existing.updated_at = datetime.utcnow()
                record = existing
            else:
                phase = self._safe_phase_int(action)
                rec = AssumptionRecord(
                    user_id=user_id,
                    venture_id=venture_id,
                    phase=phase,
                    assumption_text=assumption_text[:500],
                    assumption_type=assumption_type,
                    status=new_status,
                    evidence_ids=(
                        [linked_evidence_id] if linked_evidence_id else []
                    ),
                    provenance=provenance,
                    source_action_id=action.id,
                    source_version=source_version,
                )
                db.session.add(rec)
                record = rec

            if commit:
                db.session.commit()
            else:
                db.session.flush()
            logger.info(
                '[VOS] assumption %s for user=%d action=%d',
                new_status, user_id, action.id,
            )
            return record
        except Exception as exc:
            logger.error(
                '[VOS] could not record assumption '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            if not commit:
                raise
            try:
                from src.models.assessment import db
                db.session.rollback()
            except Exception as rollback_exc:
                logger.error(
                    '[VOS] assumption rollback failed error_type=%s',
                    type(rollback_exc).__name__,
                )

    def record_outreach_from_outcome(
        self,
        user_id: int,
        venture_id: int | None,
        action,
        outcome_type: str,
        evidence_id: int | None = None,
        source_version: str | None = None,
        *,
        commit: bool = True,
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
                'REPLIED':           'REPLIED_POSITIVE',
                'REPLIED_NEGATIVE':  'REPLIED_NEGATIVE',
                'NO_RESPONSE':       'NO_RESPONSE',
                'MEETING_BOOKED':    'MEETING_BOOKED',
                'BOOKED_MEETING':    'MEETING_BOOKED',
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
                    'REPLIED_POSITIVE', 'REPLIED', 'REPLIED_NEGATIVE',
                    'NO_RESPONSE', 'MEETING_BOOKED', 'BOOKED_MEETING',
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

            if commit:
                db.session.commit()
            else:
                db.session.flush()
            logger.info(
                '[VOS] outreach %s for user=%d action=%d',
                outreach_status, user_id, action.id,
            )

            # P1-5: Also wire ContactRecord + RelationshipRecord best-effort
            phase = self._safe_phase_int(action)
            contact_id = self.record_contact_from_outreach(
                user_id,
                venture_id,
                action,
                contact_type='CUSTOMER',
                phase=phase,
                commit=commit,
            )
            if outcome_type in (
                'REPLIED_POSITIVE', 'REPLIED', 'MEETING_BOOKED',
                'BOOKED_MEETING', 'REPLIED_NEGATIVE',
            ):
                self.record_relationship_from_reply(
                    user_id,
                    venture_id,
                    action,
                    contact_id,
                    outcome_type,
                    phase=phase,
                    commit=commit,
                )
        except Exception as exc:
            logger.error(
                '[VOS] could not record outreach user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            if not commit:
                raise
            try:
                from src.models.assessment import db
                db.session.rollback()
            except Exception as rollback_exc:
                logger.error(
                    '[VOS] outreach rollback failed error_type=%s',
                    type(rollback_exc).__name__,
                )

    def record_decision_from_outcome(
        self,
        user_id: int,
        venture_id: int | None,
        action,
        outcome_type: str,
        evidence_id: int | None = None,
        source_version: str | None = None,
        *,
        finalized_assumption=None,
        commit: bool = True,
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
                'VALIDATION_SIGNAL_POSITIVE': ('VALIDATE', 'MADE'),
                'VALIDATION_SIGNAL_NEGATIVE': ('INVALIDATE', 'MADE'),
            }
            entry = _DECISION_TYPE_MAP.get(outcome_type)
            if not entry:
                return

            expected_assumption_status = (
                'VALIDATED'
                if entry[0] == 'VALIDATE'
                else 'INVALIDATED'
            )
            if (
                finalized_assumption is None
                or finalized_assumption.status != expected_assumption_status
            ):
                logger.info(
                    '[VOS] skipped decision for non-final assumption '
                    'user_id=%d action=%d outcome=%s status=%s',
                    user_id,
                    action.id,
                    outcome_type,
                    getattr(finalized_assumption, 'status', None),
                )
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
                evidence_ids=list(finalized_assumption.evidence_ids or []),
                source_action_id=action.id,
                source_version=source_version,
                decided_at=datetime.utcnow(),
            )
            db.session.add(rec)
            if commit:
                db.session.commit()
            else:
                db.session.flush()
            logger.info(
                '[VOS] decision %s for user=%d action=%d',
                decision_type, user_id, action.id,
            )
        except Exception as exc:
            logger.error(
                '[VOS] could not record decision user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            if not commit:
                raise
            try:
                from src.models.assessment import db
                db.session.rollback()
            except Exception as rollback_exc:
                logger.error(
                    '[VOS] decision rollback failed error_type=%s',
                    type(rollback_exc).__name__,
                )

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

    def _summarise_opportunities(self, user_id: int, venture_id) -> dict:
        from src.models.vos_records import OpportunityRecord
        q = OpportunityRecord.query.filter_by(user_id=user_id)
        if venture_id:
            q = q.filter_by(venture_id=venture_id)
        total = q.count()
        stage_counts = dict(
            q.with_entities(OpportunityRecord.stage, func.count(OpportunityRecord.id))
            .group_by(OpportunityRecord.stage)
            .all()
        )
        all_recs = q.order_by(OpportunityRecord.updated_at.desc()).limit(100).all()
        by_stage = {stage: int(stage_counts.get(stage, 0)) for stage in (
            'DISCOVERED', 'QUALIFIED', 'ENGAGED', 'COMMITTED', 'WON', 'LOST', 'PAUSED'
        )}
        return {
            'total': total,
            'open': total - by_stage['WON'] - by_stage['LOST'],
            'by_stage': by_stage,
            'items': [record.to_dict() for record in all_recs],
        }

    def _summarise_financial_records(self, user_id: int, venture_id) -> dict:
        """Summarize counts without adding unlike currencies or bases."""
        from src.models.vos_records import FinancialRecord
        query = FinancialRecord.query.filter_by(user_id=user_id)
        if venture_id:
            query = query.filter_by(venture_id=venture_id)
        rows = query.with_entities(
            FinancialRecord.record_kind,
            FinancialRecord.record_basis,
            func.count(FinancialRecord.id),
        ).group_by(
            FinancialRecord.record_kind,
            FinancialRecord.record_basis,
        ).all()
        by_kind = {}
        by_basis = {}
        total = 0
        for kind, basis, count in rows:
            by_kind[kind] = by_kind.get(kind, 0) + count
            by_basis[basis] = by_basis.get(basis, 0) + count
            total += count
        return {'total': total, 'by_kind': by_kind, 'by_basis': by_basis}

    def _summarise_idea_records(self, user_id: int, venture_id) -> dict:
        """Summarize internal idea history without exposing it in founder-facing views."""
        from src.models.vos_records import IdeaRecord
        query = IdeaRecord.query.filter_by(user_id=user_id)
        if venture_id:
            query = query.filter_by(venture_id=venture_id)
        total = query.count()
        latest = query.order_by(IdeaRecord.version.desc(), IdeaRecord.id.desc()).first()
        return {
            'total': total,
            'latest_version': latest.version if latest else None,
            'latest_created_at': latest.created_at.isoformat() if latest and latest.created_at else None,
        }

    def _summarise_automation_jobs(self, user_id: int) -> dict:
        """Summarize append-only job lifecycle events without copying action payloads."""
        from src.models.vos_records import AutomationJobRecord
        query = AutomationJobRecord.query.filter_by(user_id=user_id)
        total = query.count()
        by_status = dict(
            query.with_entities(
                AutomationJobRecord.event_status,
                func.count(AutomationJobRecord.id),
            ).group_by(AutomationJobRecord.event_status).all()
        )
        latest = query.order_by(
            AutomationJobRecord.occurred_at.desc(), AutomationJobRecord.id.desc(),
        ).first()
        return {
            'total': total,
            'by_status': {status: int(count) for status, count in by_status.items()},
            'latest_occurred_at': latest.occurred_at.isoformat() if latest else None,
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
    ) -> 'TaskRecord | None':
        """Idempotent post-commit projection, including repair on proposal retry.

        The caller must already have committed the UserAction. This helper owns
        its projection transaction; it is not an outer-transaction helper.
        Existing ACTION tasks are never reset, reassigned or deduplicated here.
        """
        from sqlalchemy import inspect as sa_inspect
        from src.models.assessment import db
        # Do not overwrite or roll back a caller's uncommitted action changes
        # when refreshing the locked source. The current route is post-commit.
        if (not sa_inspect(action).persistent or db.session.new
            or db.session.dirty or db.session.deleted):
            raise ValueError('Action projection requires a persisted, clean action')
        try:
            from src.models.vos_records import TaskRecord
            from src.services.action_venture_binding import ActionVentureBinding, ActionVentureBindingError
            from src.services.user_action_service import UserActionService

            # Match lifecycle/erasure lock ordering: stable owner, then action.
            # Reload after locking instead of trusting a stale ORM snapshot.
            with db.session.no_autoflush:
                action = UserActionService()._get_action_for_user(action.id, user_id, for_update=True)
                binding = ActionVentureBinding.for_action(
                    action, user_id,
                    require_legacy_evidence=action.approval_status not in {'PROPOSED', 'REVIEWED'},
                )
                if ((venture_id is not None and type(venture_id) is not int)
                    or binding.venture_id != venture_id):
                    raise ActionVentureBindingError()
                existing = self._action_task(user_id, venture_id, action)
            if existing is not None:
                db.session.commit()  # release locks without resetting history
                return existing

            status = {
                'PROPOSED': 'PROPOSED', 'REVIEWED': 'PROPOSED',
                'APPROVED': 'APPROVED', 'QUEUED': 'APPROVED',
                'EXECUTING': 'IN_PROGRESS', 'MANUAL_SEND_REQUIRED': 'IN_PROGRESS',
                'EXECUTED': 'COMPLETED', 'OUTCOME_RECORDED': 'COMPLETED',
                'CONNECTION_REQUIRED': 'BLOCKED', 'DRAFT_ONLY': 'BLOCKED',
                'FAILED': 'BLOCKED', 'STALE': 'BLOCKED',
                'CANCELLED': 'CANCELLED', 'EXPIRED': 'CANCELLED', 'REJECTED': 'CANCELLED',
            }.get(action.approval_status, 'BLOCKED')
            if UserActionService.pending_proposal_needs_refresh(action):
                status = 'BLOCKED'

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
                status=status,
                completed_at=(action.executed_at or action.execution_finished_at)
                    if status == 'COMPLETED' else None,
                source_action_id=action.id,
                source_version=getattr(action, 'source_version', None),
            )
            db.session.add(rec)
            db.session.commit()
            logger.info('[VOS] action task projection saved user_id=%d action_id=%d', user_id, action.id)
            return rec
        except Exception as exc:
            db.session.rollback()  # a failed flush must not poison the saved action response
            logger.error(
                '[VOS] could not project action task '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )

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
            task = self._action_task(user_id, venture_id, action)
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
        except Exception as exc:
            logger.error(
                '[VOS] could not record action approval '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )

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

            task = self._action_task(user_id, venture_id, action)
            if task:
                task.status = 'IN_PROGRESS'
                task.updated_at = datetime.utcnow()
                db.session.commit()
                logger.info('[VOS] TaskRecord IN_PROGRESS for user=%d action=%d', user_id, action.id)
        except Exception as exc:
            logger.error(
                '[VOS] could not update TaskRecord IN_PROGRESS '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )

    def record_manual_execution_confirmed(
        self,
        user_id: int,
        venture_id: int | None,
        action,
        result_summary: str = '',
        *,
        commit: bool = True,
    ) -> None:
        """Project a manual completion once, optionally within the caller transaction."""
        try:
            from src.models.vos_records import TaskRecord, MetricRecord
            from src.models.assessment import db

            task = self._action_task(user_id, venture_id, action)
            if task and task.status != 'COMPLETED':
                task.status = 'COMPLETED'
                task.completed_at = datetime.utcnow()
                task.updated_at = datetime.utcnow()

            metric = MetricRecord.query.filter_by(
                user_id=user_id,
                source_action_id=action.id,
                metric_type='MANUAL_EXECUTION_COMPLETED',
            ).first()
            if metric is None:
                db.session.add(MetricRecord(
                    user_id=user_id,
                    venture_id=venture_id,
                    phase=self._safe_phase_int(action),
                    metric_type='MANUAL_EXECUTION_COMPLETED',
                    metric_value=1.0,
                    event_source=getattr(action, 'action_type', 'unknown'),
                    recorded_at=datetime.utcnow(),
                    source_action_id=action.id,
                ))
            if commit:
                db.session.commit()
            else:
                db.session.flush()
            logger.info('[VOS] TaskRecord COMPLETED + MetricRecord for user=%d action=%d', user_id, action.id)
        except Exception as exc:
            logger.error(
                '[VOS] could not record manual execution confirmed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            if commit:
                db.session.rollback()
            else:
                raise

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
        Create approval history and update only a matching source document.

        Never retarget an older phase document to a replacement deliverable or
        another venture. Unproven legacy documents remain historical records.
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

            doc = None
            if phase is not None and deliverable_id is not None:
                doc = DocumentRecord.query.filter_by(
                    user_id=user_id,
                    venture_id=venture_id,
                    phase=phase,
                    document_type='DELIVERABLE',
                ).filter(
                    DocumentRecord.source_ids[0].as_integer() == deliverable_id,
                ).order_by(DocumentRecord.id.desc()).first()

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
        except Exception as exc:
            logger.error(
                '[VOS] could not record deliverable approval '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )

    def record_deliverable_exported(
        self,
        user_id: int,
        venture_id: int | None,
        phase_key: str,
        label: str,
        phase: int | None = None,
        deliverable_id: int | None = None,
        deliverable_status: str | None = None,
    ) -> None:
        """Record export of an exact source, preserving prior approval history."""
        try:
            from src.models.vos_records import DocumentRecord
            from src.models.assessment import db

            existing = None
            if phase is not None and deliverable_id is not None:
                existing = DocumentRecord.query.filter_by(
                    user_id=user_id, venture_id=venture_id, phase=phase,
                    document_type='DELIVERABLE',
                ).filter(
                    DocumentRecord.source_ids[0].as_integer() == deliverable_id,
                ).order_by(DocumentRecord.id.desc()).first()
            # Regeneration may reuse an ORM row. Do not downgrade its historical
            # approval document to GENERATED when the current source is a draft.
            if existing is not None and existing.status == 'APPROVED' and deliverable_status != 'APPROVED':
                existing = None

            if existing:
                if existing.status != 'APPROVED':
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
                    source_ids=[deliverable_id] if deliverable_id is not None else [],
                    evidence_ids=[],
                    external_ready=False,
                )
                db.session.add(doc)

            db.session.commit()
            logger.info('[VOS] DocumentRecord GENERATED for user=%d phase=%s', user_id, phase_key)
        except Exception as exc:
            logger.error(
                '[VOS] could not record deliverable export '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )

    def record_operating_plan_approved(
        self,
        user_id: int,
        venture_id: int | None,
        action,
        roadmap_items: list | None = None,
        mode_id: str | None = None,
    ) -> dict:
        """
        S5-2: Create DocumentRecord + TaskRecords + MetricRecords + DecisionRecord
        when an operating plan action (APPROVE_OPERATING_MODE / CREATE_90_DAY_OPERATING_PLAN)
        is approved.

        Returns summary dict with created record IDs for the frontend "Plan activated" view.
        """
        from src.models.vos_records import (
            DocumentRecord, TaskRecord, MetricRecord, DecisionRecord
        )
        from src.models.assessment import db

        created: dict = {
            'document_id': None,
            'task_ids': [],
            'metric_ids': [],
            'decision_id': None,
            'mode_id': mode_id,
            'items_activated': 0,
        }
        try:
            # 1. DocumentRecord for the operating plan
            plan_title = f'{(mode_id or "operating").replace("_", " ").title()} Operating Plan'
            doc = DocumentRecord.query.filter_by(
                user_id=user_id,
                venture_id=venture_id,
                document_type='OPERATING_PLAN',
            ).order_by(DocumentRecord.updated_at.desc(), DocumentRecord.id.desc()).first()
            if doc:
                doc.status = 'APPROVED'
                doc.approved_at = datetime.utcnow()
                doc.updated_at = datetime.utcnow()
                sources = list(doc.source_ids) if isinstance(doc.source_ids, list) else []
                if action.id not in sources:
                    doc.source_ids = [*sources, action.id]
            else:
                doc = DocumentRecord(
                    user_id=user_id,
                    venture_id=venture_id,
                    document_type='OPERATING_PLAN',
                    title=plan_title,
                    status='APPROVED',
                    source_ids=[action.id],
                    source_action_id=action.id,
                    evidence_ids=[],
                    external_ready=False,
                    approved_at=datetime.utcnow(),
                )
                db.session.add(doc)
            db.session.flush()
            created['document_id'] = doc.id

            # 2. TaskRecord for each roadmap item (period 0_30 = HIGH priority)
            for item in (roadmap_items or []):
                item_id = item.get('id', '')
                title_str = item.get('title', 'Operating plan task')
                period = item.get('period', '0_30')
                priority_int = 4 if period == '0_30' else (3 if period == '31_60' else 2)
                task = TaskRecord.query.filter_by(
                    user_id=user_id,
                    venture_id=venture_id,
                    title=title_str[:200],
                ).first()
                if not task:
                    task = TaskRecord(
                        user_id=user_id,
                        venture_id=venture_id,
                        title=title_str[:200],
                        task_type='MANUAL_EXECUTION',
                        status='APPROVED',
                        priority=priority_int,
                        source_action_id=action.id,
                        description=item.get('workstream', 'Operations'),
                    )
                    db.session.add(task)
                    db.session.flush()
                    created['task_ids'].append(task.id)
                created['items_activated'] += 1

            # 3. MetricRecord for KPI tracking
            kpi_metric = MetricRecord(
                user_id=user_id,
                venture_id=venture_id,
                metric_type='OPERATING_PLAN_TASKS_ACTIVATED',
                metric_value=float(len(roadmap_items or [])),
                phase=None,
                event_source='operating_plan_approval',
                source_action_id=action.id,
            )
            db.session.add(kpi_metric)
            db.session.flush()
            created['metric_ids'].append(kpi_metric.id)

            # 4. DecisionRecord for the operating mode choice
            decision = DecisionRecord(
                user_id=user_id,
                venture_id=venture_id,
                decision_type='OPERATING_MODE_SELECTED',
                decision_text=f'Operating mode approved: {mode_id or "unspecified"}. Plan activated.',
                rationale=f'Founder approved the {plan_title} after completing all 7 phases.',
                source_action_id=action.id,
                decided_at=datetime.utcnow(),
                status='MADE',
            )
            db.session.add(decision)
            db.session.flush()
            created['decision_id'] = decision.id

            db.session.commit()
            logger.info(
                '[VOS] operating plan activated user_id=%d doc=%d tasks=%d decision=%d',
                user_id, doc.id, len(created['task_ids']), decision.id
            )
        except Exception as exc:
            logger.error(
                '[VOS] could not record operating plan approval '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
        return created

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
        *,
        commit: bool = True,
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
            if commit:
                db.session.commit()
            else:
                db.session.flush()
            logger.info('[VOS] MetricRecord %s for user=%d', metric_type, user_id)
        except Exception as exc:
            logger.error(
                '[VOS] could not record metric %s '
                'user_id=%d error_type=%s',
                metric_type,
                user_id,
                type(exc).__name__,
            )
            if not commit:
                raise
            try:
                from src.models.assessment import db
                db.session.rollback()
            except Exception as rollback_exc:
                logger.error(
                    '[VOS] metric rollback failed error_type=%s',
                    type(rollback_exc).__name__,
                )

    # ------------------------------------------------------------------
    # P1-2: IntegrationRecord write paths (from connected accounts)
    # ------------------------------------------------------------------

    def record_integration_connected(
        self,
        user_id: int,
        venture_id: int | None,
        platform: str,
        connection_id: int | None = None,
        permission_level: str | None = None,
        has_token: bool = False,
        external_email: str | None = None,
    ) -> None:
        """
        Create or update IntegrationRecord when an ExternalConnection is created/activated.
        Called from safety.py create_connection after commit.
        Token values are never stored — only whether a token is present.
        """
        try:
            from src.models.vos_records import IntegrationRecord
            from src.models.assessment import db

            # Upsert: one IntegrationRecord per (user_id, platform, connection_id)
            existing = IntegrationRecord.query.filter_by(
                user_id=user_id,
                platform=platform.upper(),
                connection_id=connection_id,
            ).first()
            if existing:
                existing.connection_status = 'CONNECTED'
                existing.status = 'ACTIVE'
                existing.permission_level = permission_level or existing.permission_level
                existing.updated_at = datetime.utcnow()
            else:
                rec = IntegrationRecord(
                    user_id=user_id,
                    venture_id=venture_id,
                    platform=platform.upper(),
                    connection_id=connection_id,
                    capability=f'CONNECTED_ACCOUNT:{platform.upper()}',
                    permission_level=permission_level,
                    connection_status='CONNECTED',
                    status='ACTIVE',
                )
                db.session.add(rec)
            db.session.commit()
            logger.info('[VOS] IntegrationRecord CONNECTED user=%d platform=%s', user_id, platform)
        except Exception as exc:
            logger.error(
                '[VOS] could not record integration connected '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )

    def record_integration_revoked(
        self,
        user_id: int,
        venture_id: int | None,
        platform: str,
        connection_id: int | None = None,
        reason: str = 'REVOKED',
    ) -> None:
        """
        Update IntegrationRecord when an ExternalConnection is revoked or deleted.
        Called from safety.py revoke_connection and delete_connection after commit.
        """
        try:
            from src.models.vos_records import IntegrationRecord
            from src.models.assessment import db

            existing = IntegrationRecord.query.filter_by(
                user_id=user_id,
                platform=platform.upper(),
                connection_id=connection_id,
            ).first()
            if existing:
                existing.connection_status = reason
                existing.status = 'REVOKED'
                existing.updated_at = datetime.utcnow()
                db.session.commit()
            logger.info('[VOS] IntegrationRecord %s user=%d platform=%s', reason, user_id, platform)
        except Exception as exc:
            logger.error(
                '[VOS] could not record integration revoked '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )

    # ------------------------------------------------------------------
    # P1-3: VersionRecord write paths (from deliverable approve/export)
    # ------------------------------------------------------------------

    def record_version_created(
        self,
        user_id: int,
        venture_id: int | None,
        target_type: str,
        target_id: int | None,
        source_version: str,
        previous_source_version: str | None = None,
        change_reason: str | None = None,
        phase: int | None = None,
    ) -> None:
        """
        Create a VersionRecord when a deliverable is approved or exported.
        Called from deliverables.py approve_deliverable and export_deliverable.
        """
        try:
            from src.models.vos_records import VersionRecord
            from src.models.assessment import db

            rec = VersionRecord(
                user_id=user_id,
                venture_id=venture_id,
                phase=phase,
                target_type=target_type,
                target_id=target_id,
                source_version=source_version,
                previous_source_version=previous_source_version,
                change_reason=change_reason,
                stale_targets=[],
                status='RECORDED',
            )
            db.session.add(rec)
            db.session.commit()
            logger.info(
                '[VOS] VersionRecord %s for user=%d target=%s id=%s',
                change_reason, user_id, target_type, target_id,
            )
        except Exception as exc:
            logger.error(
                '[VOS] could not record version created '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )

    # ------------------------------------------------------------------
    # P1-5: ContactRecord + RelationshipRecord write paths from outreach
    # ------------------------------------------------------------------

    def record_contact_from_outreach(
        self,
        user_id: int,
        venture_id: int | None,
        action,
        contact_type: str = 'CUSTOMER',
        phase: int | None = None,
        *,
        commit: bool = True,
    ) -> 'int | None':
        """
        Create a ContactRecord from an outreach action if one does not already exist.
        Extracts name/email from action_data best-effort.
        Returns contact_record.id or None.
        """
        try:
            from src.models.vos_records import ContactRecord
            from src.models.assessment import db

            raw_action_data = getattr(action, 'action_data', None)
            ad = raw_action_data if isinstance(raw_action_data, dict) else {}
            name = next(
                (
                    value.strip()
                    for value in (
                        ad.get('recipient_name'),
                        ad.get('target_name'),
                        ad.get('contact_name'),
                        ad.get('name'),
                    )
                    if isinstance(value, str) and value.strip()
                ),
                '',
            )
            email = next(
                (
                    value.strip()
                    for value in (
                        ad.get('recipient_email'),
                        ad.get('target_email'),
                        ad.get('email'),
                    )
                    if isinstance(value, str) and value.strip()
                ),
                '',
            )

            # Skip if no identifying info at all
            if not name and not email:
                return None

            # Upsert by action — each action maps to one contact
            existing = ContactRecord.query.filter_by(
                user_id=user_id,
                source_action_id=action.id,
            ).first()
            if existing:
                return existing.id

            rec = ContactRecord(
                user_id=user_id,
                venture_id=venture_id,
                name=(name or email or f'Contact from {getattr(action, "action_type", "action")}')[:200],
                contact_type=contact_type,
                email=email[:200] if email else None,
                status='ACTIVE',
                source_action_id=action.id,
            )
            db.session.add(rec)
            db.session.flush()   # get id without full commit
            contact_id = rec.id
            if commit:
                db.session.commit()
            logger.info('[VOS] ContactRecord for user=%d action=%d', user_id, action.id)
            return contact_id
        except Exception as exc:
            logger.error(
                '[VOS] could not create ContactRecord '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            if not commit:
                raise
            return None

    def record_relationship_from_reply(
        self,
        user_id: int,
        venture_id: int | None,
        action,
        contact_record_id: int | None,
        outcome_type: str,
        phase: int | None = None,
        *,
        commit: bool = True,
    ) -> None:
        """
        Create or update a RelationshipRecord when an outreach reply is received.
        Called from record_outreach_from_outcome for REPLIED_POSITIVE or MEETING_BOOKED.
        """
        try:
            from src.models.vos_records import RelationshipRecord
            from src.models.assessment import db

            strength_map = {
                'REPLIED_POSITIVE': 3,
                'REPLIED':          3,
                'MEETING_BOOKED':   4,
                'BOOKED_MEETING':   4,
                'REPLIED_NEGATIVE': 2,
            }
            strength = strength_map.get(outcome_type, 2)
            rel_type = 'CUSTOMER'  # default for outreach-based relationships

            existing = RelationshipRecord.query.filter_by(
                user_id=user_id,
                source_action_id=action.id,
            ).first()

            if existing:
                existing.strength = max(existing.strength, strength)
                existing.last_interaction_at = datetime.utcnow()
                existing.status = 'ACTIVE'
                existing.updated_at = datetime.utcnow()
            else:
                rec = RelationshipRecord(
                    user_id=user_id,
                    venture_id=venture_id,
                    phase=phase,
                    contact_record_id=contact_record_id,
                    relationship_type=rel_type,
                    strength=strength,
                    status='ACTIVE',
                    last_interaction_at=datetime.utcnow(),
                    source_action_id=action.id,
                )
                db.session.add(rec)
            if commit:
                db.session.commit()
            else:
                db.session.flush()
            logger.info('[VOS] RelationshipRecord %s for user=%d action=%d', outcome_type, user_id, action.id)
        except Exception as exc:
            logger.error(
                '[VOS] could not record relationship '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            if not commit:
                raise

    # ------------------------------------------------------------------
    # P1-1: Operational status audit
    # ------------------------------------------------------------------

    # Map each record family to: write_path_exists, write_sources, missing_reason
    _WRITE_PATH_REGISTRY: dict = {
        'assumptions': (
            True,
            ['POST /api/v1/vos/assumptions', 'record_assumption_from_outcome (action outcome)'],
            None,
        ),
        'contacts': (
            True,
            ['record_contact_from_outreach (outreach action outcome)'],
            None,
        ),
        'outreach': (
            True,
            ['record_outreach_from_outcome (action outcome)'],
            None,
        ),
        'risks': (
            True,
            ['POST /api/v1/vos/risks'],
            None,
        ),
        'decisions': (
            True,
            ['POST /api/v1/vos/decisions', 'record_decision_from_outcome (action outcome)'],
            None,
        ),
        'relationships': (
            True,
            ['record_relationship_from_reply (outreach reply action outcome)'],
            None,
        ),
        'tasks': (
            True,
            ['record_action_proposed (action propose)', 'record_action_approved (action approve)'],
            None,
        ),
        'documents': (
            True,
            ['record_deliverable_approved (deliverable approve)', 'record_deliverable_exported (deliverable export)'],
            None,
        ),
        'metrics': (
            True,
            ['record_metric_event (action outcome, evidence)', 'record_manual_execution_confirmed'],
            None,
        ),
        'integrations': (
            True,
            ['record_integration_connected (connection create)', 'record_integration_revoked (connection revoke/delete)'],
            None,
        ),
        'approvals': (
            True,
            ['record_action_approved (action approve)', 'record_deliverable_approved (deliverable approve)'],
            None,
        ),
        'versions': (
            True,
            ['record_version_created (deliverable approve/export)'],
            None,
        ),
        'opportunities': (
            True,
            ['POST /api/v1/vos/opportunities', 'PATCH /api/v1/vos/opportunities/<id>/stage'],
            None,
        ),
        'financial_records': (
            True,
            ['POST /api/v1/vos/financial-records'],
            None,
        ),
        'idea_records': (
            True,
            [
                'append_idea_snapshot (new venture)',
                'append_idea_snapshot (Phase 2 assessment)',
                'append_idea_snapshot (founder idea edit)',
            ],
            None,
        ),
        'automation_jobs': (
            True,
            [
                'user_action insert lifecycle trigger',
                'user_action audit-trail append lifecycle trigger',
            ],
            None,
        ),
    }

    # Map record_type → model class (lazy import in method)
    _RECORD_TYPE_MODELS: dict = {
        'assumptions':   ('src.models.vos_records', 'AssumptionRecord'),
        'contacts':      ('src.models.vos_records', 'ContactRecord'),
        'outreach':      ('src.models.vos_records', 'OutreachRecord'),
        'risks':         ('src.models.vos_records', 'RiskRecord'),
        'decisions':     ('src.models.vos_records', 'DecisionRecord'),
        'relationships': ('src.models.vos_records', 'RelationshipRecord'),
        'tasks':         ('src.models.vos_records', 'TaskRecord'),
        'documents':     ('src.models.vos_records', 'DocumentRecord'),
        'metrics':       ('src.models.vos_records', 'MetricRecord'),
        'integrations':  ('src.models.vos_records', 'IntegrationRecord'),
        'approvals':     ('src.models.vos_records', 'ApprovalRecord'),
        'versions':      ('src.models.vos_records', 'VersionRecord'),
        'opportunities': ('src.models.vos_records', 'OpportunityRecord'),
        'financial_records': ('src.models.vos_records', 'FinancialRecord'),
        'idea_records': ('src.models.vos_records', 'IdeaRecord'),
        'automation_jobs': ('src.models.vos_records', 'AutomationJobRecord'),
    }

    def compute_operational_status(
        self, user_id: int, venture_id: int | None = None
    ) -> list:
        """
        P1-1: Return per-record-family operational status for the /vos/summary endpoint.

        Each entry: {
          record_type, model_exists, read_endpoint_exists,
          write_path_exists, last_written_at, write_sources, missing_reason
        }
        """
        import importlib
        result = []
        for record_type, (mod_path, cls_name) in self._RECORD_TYPE_MODELS.items():
            write_path_exists, write_sources, missing_reason = self._WRITE_PATH_REGISTRY.get(
                record_type, (False, [], f'Not registered in write path registry')
            )
            last_written_at = None
            model_exists = False
            try:
                mod = importlib.import_module(mod_path)
                model_cls = getattr(mod, cls_name)
                model_exists = True
                q = model_cls.query.filter_by(user_id=user_id)
                if venture_id:
                    q = q.filter_by(venture_id=venture_id)
                latest = q.order_by(model_cls.created_at.desc()).first()
                if latest:
                    last_written_at = latest.created_at.isoformat() if latest.created_at else None
            except Exception:
                pass

            result.append({
                'record_type':          record_type,
                'model_exists':         model_exists,
                'read_endpoint_exists': True,   # each registered type has an owner-scoped GET endpoint
                'write_path_exists':    write_path_exists,
                'last_written_at':      last_written_at,
                'write_sources':        write_sources,
                'missing_reason':       missing_reason,
            })
        return result
