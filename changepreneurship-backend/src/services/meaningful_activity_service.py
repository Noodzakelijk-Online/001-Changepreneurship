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
METRIC_WEDGE_TIME_TO_CREDIBLE_ROUTE = 'WEDGE_TIME_TO_CREDIBLE_ROUTE'
METRIC_WEDGE_FIRST_VALUE_CLARITY = 'WEDGE_FIRST_VALUE_CLARITY'

_WEDGE_TARGET_ROUTE_SECONDS = 900.0
_WEDGE_TARGET_CLARITY_PERCENT = 80.0
_MAX_WEDGE_SECONDS = 86400.0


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

    @staticmethod
    def _anonymized_wedge_cohort_key(
        *,
        entity_track: Optional[str] = None,
        sector_family: Optional[str] = None,
        pacing_mode: Optional[str] = None,
    ) -> str:
        """Build a bounded, PII-free categorical cohort tag for MetricRecord."""
        def _slug(val: Optional[str], fallback: str) -> str:
            if not isinstance(val, str):
                return fallback
            cleaned = ''.join(ch for ch in val.strip().lower() if ch.isalnum() or ch in ('_', '-'))
            return cleaned[:30] or fallback

        tag = f"wedge:{_slug(entity_track, 'commercial')}:{_slug(sector_family, 'unknown')}:{_slug(pacing_mode, 'standard')}"
        return tag[:100]

    def record_wedge_telemetry(
        self,
        user_id: int,
        *,
        venture_id: Optional[int] = None,
        time_to_credible_route_seconds: Optional[float] = None,
        first_value_clarity_percent: Optional[float] = None,
        entity_track: Optional[str] = None,
        sector_family: Optional[str] = None,
        pacing_mode: Optional[str] = None,
        source_version: Optional[str] = None,
    ) -> dict:
        """Record anonymized Phase 081 onboarding wedge timing & clarity metrics."""
        cohort_key = self._anonymized_wedge_cohort_key(
            entity_track=entity_track,
            sector_family=sector_family,
            pacing_mode=pacing_mode,
        )
        recorded = []
        if time_to_credible_route_seconds is not None and not isinstance(time_to_credible_route_seconds, bool):
            bounded_seconds = max(0.0, min(float(time_to_credible_route_seconds), _MAX_WEDGE_SECONDS))
            self.record_event(
                user_id=user_id,
                event_type=METRIC_WEDGE_TIME_TO_CREDIBLE_ROUTE,
                venture_id=venture_id,
                phase=1,
                metric_value=round(bounded_seconds, 2),
                cohort_key=cohort_key,
                source_version=source_version,
            )
            recorded.append(METRIC_WEDGE_TIME_TO_CREDIBLE_ROUTE)

        if first_value_clarity_percent is not None and not isinstance(first_value_clarity_percent, bool):
            bounded_clarity = max(0.0, min(float(first_value_clarity_percent), 100.0))
            self.record_event(
                user_id=user_id,
                event_type=METRIC_WEDGE_FIRST_VALUE_CLARITY,
                venture_id=venture_id,
                phase=1,
                metric_value=round(bounded_clarity, 1),
                cohort_key=cohort_key,
                source_version=source_version,
            )
            recorded.append(METRIC_WEDGE_FIRST_VALUE_CLARITY)

        return {
            'recorded_metrics': recorded,
            'cohort_key': cohort_key,
            'anonymized': True,
        }

    def get_wedge_telemetry_summary(self, user_id: Optional[int] = None) -> dict:
        """Return privacy-safe Phase 081 wedge timing & clarity summary."""
        try:
            from src.models.vos_records import MetricRecord

            if user_id is not None:
                timing_row = (
                    MetricRecord.query
                    .filter_by(user_id=user_id, metric_type=METRIC_WEDGE_TIME_TO_CREDIBLE_ROUTE)
                    .order_by(MetricRecord.recorded_at.desc(), MetricRecord.id.desc())
                    .first()
                )
                clarity_row = (
                    MetricRecord.query
                    .filter_by(user_id=user_id, metric_type=METRIC_WEDGE_FIRST_VALUE_CLARITY)
                    .order_by(MetricRecord.recorded_at.desc(), MetricRecord.id.desc())
                    .first()
                )
                seconds = timing_row.metric_value if timing_row else None
                clarity = clarity_row.metric_value if clarity_row else None
                return {
                    'time_to_credible_route_seconds': seconds,
                    'within_15_min_target': (seconds <= _WEDGE_TARGET_ROUTE_SECONDS) if seconds is not None else None,
                    'first_value_clarity_percent': clarity,
                    'meets_80_pct_clarity_target': (clarity >= _WEDGE_TARGET_CLARITY_PERCENT) if clarity is not None else None,
                    'computed_at': datetime.now(timezone.utc).isoformat(),
                }

            timing_rows = MetricRecord.query.filter_by(metric_type=METRIC_WEDGE_TIME_TO_CREDIBLE_ROUTE).all()
            clarity_rows = MetricRecord.query.filter_by(metric_type=METRIC_WEDGE_FIRST_VALUE_CLARITY).all()
            distinct_users = {r.user_id for r in timing_rows} | {r.user_id for r in clarity_rows}
            if len(distinct_users) < _BENCHMARK_MIN_SAMPLE:
                return {
                    'available': False,
                    'reason': f'Benchmark requires >={_BENCHMARK_MIN_SAMPLE} users',
                    'min_sample': _BENCHMARK_MIN_SAMPLE,
                    'computed_at': datetime.now(timezone.utc).isoformat(),
                }
            avg_seconds = round(sum(r.metric_value for r in timing_rows) / len(timing_rows), 1) if timing_rows else None
            avg_clarity = round(sum(r.metric_value for r in clarity_rows) / len(clarity_rows), 1) if clarity_rows else None
            return {
                'available': True,
                'contributing_users': len(distinct_users),
                'avg_time_to_credible_route_seconds': avg_seconds,
                'avg_first_value_clarity_percent': avg_clarity,
                'target_route_seconds': _WEDGE_TARGET_ROUTE_SECONDS,
                'target_clarity_percent': _WEDGE_TARGET_CLARITY_PERCENT,
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:
            logger.error(
                '[MeaningfulActivity] get_wedge_telemetry_summary failed error_type=%s',
                type(exc).__name__,
            )
            return {
                'available': False,
                'error': 'wedge telemetry computation failed',
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }


# Module-level singleton
meaningful_activity_service = MeaningfulActivityService()
