"""
BenchmarkIntelligenceService ΓÇö Sprint 6 (S6-03)
=================================================
CEO (Section 13.1):
  "Platform can learn ΓÇö users in this stage usually need 3 mentor outreach
   attempts before a useful reply."

Design constraints:
  - User ID is NEVER stored in benchmark table (GDPR, CEO Section 7.2.N)
  - cohort_key = SHA-256 of "{sector}:{founder_type}:{venture_type}:{phase_id}"
  - Min sample size = 10 before benchmark message is shown
  - Every benchmark message includes "Based on X founders" for transparency
  - A founder contributes only while explicit BENCHMARK_SHARING consent is active
"""
import hashlib
import logging
from datetime import datetime
from typing import Any, Dict, Optional

from src.models.assessment import db
from src.models.benchmark_data import (
    BenchmarkData,
    BENCHMARK_MIN_SAMPLE,
    ALL_METRIC_TYPES,
    METRIC_PHASE_COMPLETION,
    METRIC_TIME_TO_COMPLETE,
    METRIC_MENTOR_RESPONSE,
    METRIC_BLOCKER_RESOLVED,
)

logger = logging.getLogger(__name__)


class BenchmarkIntelligenceService:
    """
    Records anonymised outcomes and queries cohort benchmarks.
    All writes are aggregate-only ΓÇö no user_id ever persisted in benchmark_data.
    """

    # ------------------------------------------------------------------
    # Cohort key helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_cohort_key(
        founder_type: str,
        venture_type: str,
        phase_id: str,
        sector: Optional[str] = None,
    ) -> str:
        """SHA-256 of canonical cohort string ΓÇö irreversible."""
        founder = (founder_type or 'UNKNOWN').strip().upper()
        venture = (venture_type or 'UNKNOWN').strip().upper()
        phase = (phase_id or 'UNKNOWN').strip().upper()
        if sector is None or not str(sector).strip():
            # Keep legacy cohort lookup/write compatibility where no sector is
            # known. Do not silently merge these rows into a specific sector.
            raw = f'{founder}:{venture}:{phase}'
        else:
            raw = f'{str(sector).strip().upper()}:{founder}:{venture}:{phase}'
        return hashlib.sha256(raw.encode()).hexdigest()

    @staticmethod
    def _build_cohort_label(
        founder_type: str,
        venture_type: str,
        phase_id: str,
        sector: Optional[str] = None,
    ) -> str:
        """Human-readable label (not a PK, not used for joins)."""
        founder = (founder_type or 'UNKNOWN').strip().upper()
        venture = (venture_type or 'UNKNOWN').strip().upper()
        phase = (phase_id or 'UNKNOWN').strip().upper()
        if sector is None or not str(sector).strip():
            return f'{founder}:{venture}:{phase}'
        return f'{str(sector).strip().upper()}:{founder}:{venture}:{phase}'

    @staticmethod
    def _confidence_label(sample_size: int, *, general_cohort: bool = False) -> str:
        """Describe benchmark maturity without weakening the privacy gate.

        The existing minimum sample size remains the visibility threshold. Once
        visible, labels progress through the CEO's data-maturity bands.
        """
        if sample_size < 20:
            return 'Insufficient'
        if general_cohort:
            return 'General'
        if sample_size < 100:
            return 'Directional'
        if sample_size < 500:
            return 'Moderate'
        return 'Strong'

    # ------------------------------------------------------------------
    # Write: record outcome (anonymised)
    # ------------------------------------------------------------------

    def record_outcome(
        self,
        user_id: int,
        metric_type: str,
        metric_value: Dict[str, Any],
        founder_type: str = 'UNKNOWN',
        venture_type: str = 'UNKNOWN',
        phase_id: str = 'UNKNOWN',
        sector: Optional[str] = None,
    ) -> bool:
        """
        Increment cohort benchmark aggregate.
        user_id is used ONLY to check opt-out preference ΓÇö never stored.
        Returns True if recorded, False if user opted out or metric_type invalid.
        """
        if metric_type not in ALL_METRIC_TYPES:
            logger.warning('[Benchmark] Unknown metric_type=%s ΓÇö ignored', metric_type)
            return False

        # Consent is explicit and fail-closed: missing or unreadable consent is
        # not permission to add the founder's outcome to an aggregate.
        if self._is_opted_out(user_id):
            logger.debug('[Benchmark] user_id=%d opted out ΓÇö not recording', user_id)
            return False

        cohort_key   = self._build_cohort_key(founder_type, venture_type, phase_id, sector)
        cohort_label = self._build_cohort_label(founder_type, venture_type, phase_id, sector)

        try:
            existing = BenchmarkData.query.filter_by(
                cohort_key=cohort_key,
                metric_type=metric_type,
            ).first()

            if existing:
                existing.metric_value = self._merge_metrics(
                    existing.metric_value,
                    metric_value,
                    existing.sample_size,
                )
                existing.sample_size  += 1
                existing.last_updated  = datetime.utcnow()
            else:
                row = BenchmarkData(
                    cohort_key   = cohort_key,
                    cohort_label = cohort_label,
                    metric_type  = metric_type,
                    metric_value = metric_value,
                    sample_size  = 1,
                    is_anonymized = True,
                )
                db.session.add(row)

            db.session.commit()
            logger.info(
                '[Benchmark] Recorded metric=%s cohort=%s', metric_type, cohort_label
            )
            return True

        except Exception as exc:
            db.session.rollback()
            logger.error(
                '[Benchmark] Failed to record outcome error_type=%s',
                type(exc).__name__,
            )
            return False

    # ------------------------------------------------------------------
    # Read: cohort benchmark
    # ------------------------------------------------------------------

    def get_cohort_benchmark(
        self,
        venture_type: str,
        phase_id: str,
        metric_type: str,
        founder_type: str = 'UNKNOWN',
        sector: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Returns aggregate benchmark for a cohort+metric, or None if
        sample_size < BENCHMARK_MIN_SAMPLE (10).
        """
        cohort_key = self._build_cohort_key(founder_type, venture_type, phase_id, sector)
        row = BenchmarkData.query.filter_by(
            cohort_key=cohort_key,
            metric_type=metric_type,
        ).first()

        if row is None or row.sample_size < BENCHMARK_MIN_SAMPLE:
            return None

        return {
            'cohort_label': row.cohort_label,
            'metric_type':  metric_type,
            # The binary privacy threshold remains 10, but the CEO's 0–20
            # data-maturity band does not permit a peer comparison yet.
            'metric_value': row.metric_value if row.sample_size >= 20 else None,
            'sample_size':  row.sample_size,
            'confidence_label': self._confidence_label(
                row.sample_size,
                general_cohort=(
                    (founder_type or 'UNKNOWN').upper() == 'UNKNOWN'
                    or (venture_type or 'UNKNOWN').upper() == 'UNKNOWN'
                ),
            ),
            'last_updated': row.last_updated.isoformat() if row.last_updated else None,
        }

    def get_personalized_benchmark_message(
        self,
        user_id: int,
        metric_type: str,
        founder_type: str = 'UNKNOWN',
        venture_type: str = 'UNKNOWN',
        phase_id: str = 'UNKNOWN',
        sector: Optional[str] = None,
    ) -> Optional[str]:
        """
        Returns a human-readable benchmark message, or None if no data yet.
        Always includes "Based on X founders" for transparency (CEO Section 7.2).
        """
        benchmark = self.get_cohort_benchmark(
            venture_type, phase_id, metric_type, founder_type, sector
        )
        if not benchmark:
            return None

        n = benchmark['sample_size']
        val = benchmark['metric_value']
        confidence = benchmark['confidence_label']
        confidence_note = f" Sample-size maturity: {confidence}."

        if confidence == 'Insufficient':
            return (
                f"There is not enough comparable benchmark data for a responsible "
                f"peer comparison yet ({n} founders). No peer result is shown."
            )

        if metric_type == METRIC_PHASE_COMPLETION:
            pct = val.get('completion_rate_pct', 0)
            return f"Based on {n} similar founders, {pct:.0f}% successfully completed this phase.{confidence_note}"

        if metric_type == METRIC_TIME_TO_COMPLETE:
            days = val.get('median_days', 0)
            return f"Based on {n} similar founders, this phase typically takes {days:.0f} days.{confidence_note}"

        if metric_type == METRIC_MENTOR_RESPONSE:
            attempts = val.get('mean_attempts', 0)
            return (
                f"Based on {n} similar founders, getting a useful mentor reply "
                f"typically takes {attempts:.1f} outreach attempts.{confidence_note}"
            )

        if metric_type == METRIC_BLOCKER_RESOLVED:
            days = val.get('median_resolution_days', 0)
            return (
                f"Based on {n} similar founders, this type of blocker "
                f"is typically resolved in {days:.0f} days.{confidence_note}"
            )

        # Generic fallback
        return f"Benchmark data available from {n} similar founders.{confidence_note}"

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _is_opted_out(user_id: int) -> bool:
        """
        Return True unless explicit benchmark-sharing consent is active.
        """
        try:
            from src.models.data_consent_log import CATEGORY_BENCHMARK, has_consent
            return not has_consent(user_id, CATEGORY_BENCHMARK)
        except Exception:
            logger.warning(
                '[Benchmark] Consent lookup failed; contribution denied',
            )
            return True

    @staticmethod
    def _merge_metrics(
        existing: Dict[str, Any],
        new_val: Dict[str, Any],
        old_sample: int,
    ) -> Dict[str, Any]:
        """
        Incrementally update running averages.
        Only updates numeric fields present in both dicts.
        """
        merged = dict(existing)
        for k, v in new_val.items():
            if k in existing and isinstance(v, (int, float)) and isinstance(existing[k], (int, float)):
                # Weighted running mean: (old_mean * n + new_val) / (n + 1)
                merged[k] = (existing[k] * old_sample + v) / (old_sample + 1)
        return merged
