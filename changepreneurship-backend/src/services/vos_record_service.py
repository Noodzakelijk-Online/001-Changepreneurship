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

        return {
            'assumptions': assumptions,
            'contacts':    contacts,
            'outreach':    outreach,
            'risks':       risks,
            'decisions':   decisions,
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
            return ''

        _collect(AssumptionRecord, 'assumption')
        _collect(ContactRecord,    'contact')
        _collect(OutreachRecord,   'outreach')
        _collect(RiskRecord,       'risk')
        _collect(DecisionRecord,   'decision')

        changes.sort(key=lambda c: c.get('updated_at') or '', reverse=True)
        return changes[:30]
