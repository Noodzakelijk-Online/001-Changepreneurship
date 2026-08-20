"""
Meaningful Activity Metrics Service — P7-1
==========================================

Tracks and reports CEO-grade meaningful action events.

Event types tracked via MetricRecord:
  ONBOARDING_COMPLETED     — user finishes Phase 1 assessment
  VENTURE_STATE_GENERATED  — first VentureState computed
  ACTION_PROPOSED          — action moved to PROPOSED
  ACTION_APPROVED          — action moved to APPROVED
  MANUAL_ACTION_CONFIRMED  — manual execution confirmed
  LIVE_ACTION_EXECUTED     — action executed via live executor
  OUTCOME_RECORDED         — action outcome recorded
  EVIDENCE_FROM_OUTCOME    — evidence created as result of action outcome
  BLOCKER_RESOLVED         — a BlockerEvent resolved
  PHASE_VALIDATED          — phase gate reached VALIDATED_COMPLETE
  DELIVERABLE_APPROVED     — deliverable approved
  EXPORT_CREATED           — venture export created

Computes:
  - time_to_first_meaningful_action_ms
  - action_approval_rate
  - action_execution_rate
  - outcome_recorded_rate
  - evidence_from_outcome_rate

Privacy:
  - Benchmark aggregates require ≥5 users before showing a value
  - Individual user_ids are never exposed in benchmark output
"""
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

logger = logging.getLogger(__name__)

# Minimum users required to show a benchmark aggregate (privacy)
_BENCHMARK_MIN_SAMPLE = 5

# Metric event type constants
METRIC_ONBOARDING_COMPLETED = 'ONBOARDING_COMPLETED'
METRIC_VENTURE_STATE_GENERATED = 'VENTURE_STATE_GENERATED'
METRIC_ACTION_PROPOSED = 'ACTION_PROPOSED'
METRIC_ACTION_APPROVED = 'ACTION_APPROVED'
METRIC_MANUAL_ACTION_CONFIRMED = 'MANUAL_ACTION_CONFIRMED'
METRIC_LIVE_ACTION_EXECUTED = 'LIVE_ACTION_EXECUTED'
METRIC_OUTCOME_RECORDED = 'OUTCOME_RECORDED'
METRIC_EVIDENCE_FROM_OUTCOME = 'EVIDENCE_FROM_OUTCOME'
METRIC_BLOCKER_RESOLVED = 'BLOCKER_RESOLVED'
METRIC_PHASE_VALIDATED = 'PHASE_VALIDATED'
METRIC_DELIVERABLE_APPROVED = 'DELIVERABLE_APPROVED'
METRIC_EXPORT_CREATED = 'EXPORT_CREATED'


class MeaningfulActivityService:
    """
    P7-1: Compute and record CEO-grade meaningful action metrics.
    """

    # ------------------------------------------------------------------
    # Record events
    # ------------------------------------------------------------------

    def record_event(
        self,
        user_id: int,
        event_type: str,
        venture_id: Optional[int] = None,
        phase: Optional[int] = None,
        source_action_id: Optional[int] = None,
        source_evidence_id: Optional[int] = None,
        metric_value: float = 1.0,
        cohort_key: Optional[str] = None,
        source_version: Optional[str] = None,
    ) -> None:
        """
        Record a meaningful activity event into MetricRecord.
        Non-blocking — logs on failure but never raises.
        """
        try:
            from src.models.vos_records import MetricRecord
            from src.models.assessment import db
            record = MetricRecord(
                user_id=user_id,
                venture_id=venture_id,
                phase=phase,
                metric_type=event_type,
                metric_value=metric_value,
                event_source=event_type,
                cohort_key=cohort_key,
                source_action_id=source_action_id,
                source_evidence_id=source_evidence_id,
                source_version=source_version,
                status='RECORDED',
            )
            db.session.add(record)
            db.session.commit()
            logger.debug('[MeaningfulActivity] recorded event=%s user_id=%d', event_type, user_id)
        except Exception as exc:
            logger.error(
                '[MeaningfulActivity] failed to record event=%s '
                'user_id=%d error_type=%s',
                event_type,
                user_id,
                type(exc).__name__,
            )

    # ------------------------------------------------------------------
    # Compute user-level metrics
    # ------------------------------------------------------------------

    def get_user_metrics(self, user_id: int) -> dict:
        """
        Compute meaningful activity metrics for a single user.

        Returns:
          {
            user_id, venture_id,
            time_to_first_meaningful_action_ms,
            action_approval_rate, action_execution_rate,
            outcome_recorded_rate, evidence_from_outcome_rate,
            phase_validated_count, deliverable_approved_count,
            export_created_count, blocker_resolved_count,
            events_summary: { event_type: count, ... },
            computed_at,
          }
        """
        try:
            from src.models.vos_records import MetricRecord
            from src.models.user_action import UserAction
            from src.models.assessment import db

            records = (
                MetricRecord.query
                .filter_by(user_id=user_id)
                .order_by(MetricRecord.recorded_at.asc())
                .all()
            )

            # Event counts
            event_counts: dict = {}
            for r in records:
                event_counts[r.metric_type] = event_counts.get(r.metric_type, 0) + 1

            # Time-to-first-meaningful-action
            # = time from first MetricRecord ever to first ACTION_PROPOSED
            first_event = records[0].recorded_at if records else None
            first_action = next(
                (r.recorded_at for r in records if r.metric_type == METRIC_ACTION_PROPOSED),
                None,
            )
            time_to_first_ms = None
            if first_event and first_action:
                time_to_first_ms = int((first_action - first_event).total_seconds() * 1000)

            # Action rates from UserAction table (canonical source)
            proposed = UserAction.query.filter_by(user_id=user_id, approval_status='PROPOSED').count()
            approved = UserAction.query.filter_by(user_id=user_id, approval_status='APPROVED').count()
            executed = UserAction.query.filter(
                UserAction.user_id == user_id,
                UserAction.approval_status.in_(['EXECUTED', 'OUTCOME_RECORDED'])
            ).count()
            outcome_recorded = UserAction.query.filter_by(user_id=user_id, approval_status='OUTCOME_RECORDED').count()

            total_approved_plus_executed = approved + executed
            approval_rate = round(approved / (proposed + approved) * 100, 1) if (proposed + approved) > 0 else None
            execution_rate = round(executed / total_approved_plus_executed * 100, 1) if total_approved_plus_executed > 0 else None
            outcome_rate = round(outcome_recorded / executed * 100, 1) if executed > 0 else None
            evidence_from_outcome = event_counts.get(METRIC_EVIDENCE_FROM_OUTCOME, 0)
            evidence_rate = round(evidence_from_outcome / executed * 100, 1) if executed > 0 else None

            return {
                'user_id': user_id,
                'time_to_first_meaningful_action_ms': time_to_first_ms,
                'action_approval_rate': approval_rate,
                'action_execution_rate': execution_rate,
                'outcome_recorded_rate': outcome_rate,
                'evidence_from_outcome_rate': evidence_rate,
                'phase_validated_count': event_counts.get(METRIC_PHASE_VALIDATED, 0),
                'deliverable_approved_count': event_counts.get(METRIC_DELIVERABLE_APPROVED, 0),
                'export_created_count': event_counts.get(METRIC_EXPORT_CREATED, 0),
                'blocker_resolved_count': event_counts.get(METRIC_BLOCKER_RESOLVED, 0),
                'events_summary': event_counts,
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:
            logger.error(
                '[MeaningfulActivity] get_user_metrics failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {
                'user_id': user_id,
                'error': 'metrics computation failed',
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }

    # ------------------------------------------------------------------
    # Benchmark aggregates (privacy-safe)
    # ------------------------------------------------------------------

    def get_benchmark_summary(self) -> dict:
        """
        P7-1: Aggregate benchmark metrics across all users.
        Never exposes individual user_ids.
        Only returns values when ≥ _BENCHMARK_MIN_SAMPLE users contribute.
        """
        try:
            from src.models.user_action import UserAction
            from src.models.assessment import db
            from sqlalchemy import func

            # Count users with at least one action
            user_count_row = (
                db.session.query(func.count(func.distinct(UserAction.user_id)))
                .scalar()
            )
            user_count = user_count_row or 0

            if user_count < _BENCHMARK_MIN_SAMPLE:
                return {
                    'available': False,
                    'reason': f'Benchmark requires ≥{_BENCHMARK_MIN_SAMPLE} users (have {user_count})',
                    'min_sample': _BENCHMARK_MIN_SAMPLE,
                    'computed_at': datetime.now(timezone.utc).isoformat(),
                }

            # Aggregate rates
            total_proposed = UserAction.query.filter_by(approval_status='PROPOSED').count()
            total_approved = UserAction.query.filter_by(approval_status='APPROVED').count()
            total_executed = UserAction.query.filter(
                UserAction.approval_status.in_(['EXECUTED', 'OUTCOME_RECORDED'])
            ).count()

            agg_approval = round(total_approved / (total_proposed + total_approved) * 100, 1) if (total_proposed + total_approved) > 0 else None
            agg_execution = round(total_executed / (total_approved + total_executed) * 100, 1) if (total_approved + total_executed) > 0 else None

            return {
                'available': True,
                'contributing_users': user_count,
                'platform_action_approval_rate': agg_approval,
                'platform_action_execution_rate': agg_execution,
                'min_sample': _BENCHMARK_MIN_SAMPLE,
                'privacy_note': 'Individual user_ids are never included in benchmark output',
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:
            logger.error(
                '[MeaningfulActivity] get_benchmark_summary failed '
                'error_type=%s',
                type(exc).__name__,
            )
            return {
                'available': False,
                'error': 'benchmark computation failed',
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }


# Module-level singleton
meaningful_activity_service = MeaningfulActivityService()
