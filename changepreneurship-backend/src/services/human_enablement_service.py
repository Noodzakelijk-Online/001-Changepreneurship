"""Human Venture Capability & Continuous Enablement Service.

Implements deterministic longitudinal verification ("stay enabled", T0 -> Tn)
under GDPR Article 9 and CEO Spec §9.6 safe-harbor boundaries:
  - Elapsed runway burn-down & unencumbered liquidity math
  - 90-day FounderReadinessProfile TTL & 28-day financial pulse reminders
  - Benefit-cliff, healthcare continuity, visa active-work, KYB & IP safeguards
  - Multi-founder governance triad (vesting cliff, IP assignment, deadlock breaker)
  - Evidence provenance & anti-gaming diagnostics (burst stuffing, duplicates, 0% disconfirmation)
  - Dynamic Phase 4-7 sustainment blocking & lightweight 60-second capability pulse refresh
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from src.models.assessment import db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.founder_profile import FounderReadinessProfile
from src.models.venture_record import VentureRecord
from src.models.vos_records import AssumptionRecord, FinancialRecord, IdeaRecord
from src.models.workspace import Workspace, WorkspaceMembership
from src.services.phase1_rule_engine import (
    DEFAULT_REEMPLOYMENT_PARACHUTE_MONTHS,
    HIGH_CAPITAL_INTENSITY_MODES,
    IDEA_PROVENANCE_LABELS,
    IDEA_PROVENANCE_V0,
    IDEA_PROVENANCE_V1,
    IDEA_PROVENANCE_V2,
    IDEA_PROVENANCE_V3,
    LEVEL_HARD_BLOCK,
    LEVEL_HARD_STOP,
    LEVEL_HEALTHY,
    LEVEL_OK,
    LEVEL_SOFT_BLOCK,
    LEVEL_WARNING,
    Phase1RuleEngine,
    reconcile_financial_cashflow,
    reconcile_idea_clarity,
    strip_idea_template_placeholder,
)
from src.services.readiness_status import readiness_status_label
from src.services.score_freshness_service import ScoreFreshnessService

logger = logging.getLogger(__name__)

_READINESS_CURRENT_MAX_DAYS = 45
_READINESS_AGING_MAX_DAYS = 72
_READINESS_STALE_MAX_DAYS = 90
_FINANCIAL_PULSE_DUE_DAYS = 28
_BURNDOWN_GATE_DAYS = 30
_BURST_WINDOW_SECONDS = 60
_BURST_MIN_COUNT = 6

_OBJECTION_PATTERN = re.compile(
    r"\b(?:no|not|expensive|concern|concerns|objection|objections|risk|risks|"
    r"decline|declined|reject|rejected|wait|competitor|budget|friction|fail|"
    r"failed|cannot|won't|barrier|slow|blocker|refused|hesitant)\b",
    re.IGNORECASE,
)


def _naive_utc(dt: Optional[datetime] = None) -> datetime:
    current = dt if dt is not None else datetime.utcnow()
    if current.tzinfo is not None:
        return current.replace(tzinfo=None)
    return current


def _parse_iso(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return _naive_utc(parsed)


def _strict_bool(value: Any, field: str) -> bool:
    if isinstance(value, bool):
        return value
    raise ValueError(f"{field} must be a boolean")


def _bounded_float(
    value: Any,
    field: str,
    minimum: float,
    maximum: float,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a number")
    num = float(value)
    if num != num or num < minimum or num > maximum:
        raise ValueError(f"{field} must be between {minimum} and {maximum}")
    return num


def _bounded_int(
    value: Any,
    field: str,
    minimum: int,
    maximum: int,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be an integer")
    if value < minimum or value > maximum:
        raise ValueError(f"{field} must be between {minimum} and {maximum}")
    return value


def _blocker(
    *,
    code: str,
    dimension: str,
    severity: int,
    reason: str,
    what_is_blocked: List[str],
    what_is_allowed: List[str],
    unlock_condition: str,
) -> Dict[str, Any]:
    return {
        "code": code,
        "type": code,
        "dimension": dimension,
        "severity": severity,
        "status_label": readiness_status_label(severity),
        "reason": reason,
        "what_is_blocked": what_is_blocked,
        "what_is_allowed": what_is_allowed,
        "unlock_condition": unlock_condition,
    }


class HumanEnablementService:
    """Evaluates T0->Tn human capability & sustainment safeguards and records pulses."""

    @staticmethod
    def _infer_runway_from_score(score: Optional[int]) -> float:
        if score is None:
            return 3.5
        if score >= 80:
            return 12.0
        if score >= 65:
            return 6.0
        if score >= 45:
            return 3.5
        if score >= 25:
            return 1.5
        return 0.5

    @staticmethod
    def _infer_hours_from_level(level: Optional[int], overload: bool) -> float:
        if overload:
            return 62.0
        if level is None:
            return 10.0
        if level == 0:
            return 20.0
        if level == 1:
            return 12.0
        if level == 2:
            return 7.0
        if level == 3:
            return 4.0
        return 1.5

    @staticmethod
    def _owner_collaborator_count(user_id: int) -> int:
        workspaces = Workspace.query.filter_by(owner_id=user_id).all()
        if not workspaces:
            return 1
        max_members = 1
        for ws in workspaces:
            active_non_reviewers = (
                WorkspaceMembership.query.filter(
                    WorkspaceMembership.workspace_id == ws.id,
                    WorkspaceMembership.revoked_at.is_(None),
                    WorkspaceMembership.role != "reviewer",
                ).count()
            )
            if active_non_reviewers > max_members:
                max_members = active_non_reviewers
        return max_members

    def _audit_evidence_provenance(self, evidence_items: List[EvidenceLedgerEntry]) -> Dict[str, Any]:
        total_count = len(evidence_items)
        fresh_items = [item for item in evidence_items if not item.is_stale]
        fresh_count = len(fresh_items)
        stale_count = total_count - fresh_count
        counterparty_backed = [item for item in fresh_items if item.counts_for_direct_gate]
        counterparty_backed_count = len(counterparty_backed)

        # 1. Timestamp-burst stuffing heuristic (>= 6 entries inside 60s with < 3 distinct descriptions)
        dated = sorted(
            (item for item in evidence_items if item.created_at is not None),
            key=lambda e: e.created_at,
        )
        burst_stuffing_detected = False
        window = timedelta(seconds=_BURST_WINDOW_SECONDS)
        left = 0
        for right in range(len(dated)):
            while dated[right].created_at - dated[left].created_at > window:
                left += 1
            if (right - left + 1) >= _BURST_MIN_COUNT:
                slice_items = dated[left : right + 1]
                distinct_notes = {
                    (item.description or "").strip().casefold()
                    for item in slice_items
                    if (item.description or "").strip()
                }
                if len(distinct_notes) < 3:
                    burst_stuffing_detected = True
                    break

        # 2. Exact duplicate (description, source_url) submission check
        seen_pairs: Dict[tuple, int] = {}
        duplicate_signal_detected = False
        for item in evidence_items:
            desc = (item.description or "").strip().casefold()
            if len(desc) < 10:
                continue
            key = (desc, (item.source_url or "").strip().casefold())
            seen_pairs[key] = seen_pairs.get(key, 0) + 1
            if seen_pairs[key] >= 2:
                duplicate_signal_detected = True
                break

        # 3. 0%-disconfirmation / confirmation bias audit across interviews/surveys
        interview_items = [
            item
            for item in evidence_items
            if (item.evidence_type or "").upper() in {"INTERVIEW", "SURVEY", "CUSTOMER_INTERVIEW"}
        ]
        confirmation_bias_warning = False
        if len(interview_items) >= 5:
            has_objection = any(
                _OBJECTION_PATTERN.search(
                    f"{item.description or ''} {item.decision_impact_note or ''}"
                )
                for item in interview_items
            )
            if not has_objection:
                confirmation_bias_warning = True

        if burst_stuffing_detected:
            status_level: Optional[int] = LEVEL_SOFT_BLOCK
        elif duplicate_signal_detected or confirmation_bias_warning or (
            total_count > 0 and stale_count > fresh_count
        ):
            status_level = LEVEL_WARNING
        elif counterparty_backed_count >= 2:
            status_level = LEVEL_HEALTHY
        elif fresh_count >= 1:
            status_level = LEVEL_OK
        else:
            status_level = None

        return {
            "status_level": status_level,
            "status_label": readiness_status_label(status_level),
            "total_count": total_count,
            "fresh_count": fresh_count,
            "stale_count": stale_count,
            "counterparty_backed_count": counterparty_backed_count,
            "burst_stuffing_detected": burst_stuffing_detected,
            "duplicate_signal_detected": duplicate_signal_detected,
            "confirmation_bias_warning": confirmation_bias_warning,
        }

    def _detect_venture_capital_intensity(
        self,
        venture: Optional[VentureRecord],
        pulse: Dict[str, Any],
    ) -> str:
        explicit = pulse.get("venture_capital_intensity")
        if isinstance(explicit, str) and explicit.strip():
            return explicit.strip().upper()
        if venture is None:
            return "LOW"
        parts = [
            getattr(venture, attr, "") or ""
            for attr in (
                "sector",
                "venture_type",
                "idea_clarified",
                "idea_raw",
                "problem_statement",
                "value_proposition",
            )
        ]
        blob = " ".join(str(p).lower() for p in parts if p)
        high_markers = (
            "deeptech", "hardware", "device", "manufacturing", "factory", "biotech",
            "pharma", "medtech", "medical device", "robotics", "semiconductor",
            "inventory", "warehouse", "fintech", "banking", "regulated", "clinical",
        )
        return "HIGH" if any(marker in blob for marker in high_markers) else "LOW"

    def _audit_financial_ledger(
        self,
        user_id: int,
        venture: Optional[VentureRecord] = None,
    ) -> Dict[str, Any]:
        """Reconcile non-superseded owner-scoped ACTUAL/OBSERVED FinancialRecord rows."""
        query = FinancialRecord.query.filter_by(user_id=user_id)
        if venture is not None:
            query = query.filter(
                (FinancialRecord.venture_id == venture.id) | (FinancialRecord.venture_id.is_(None))
            )
        rows = query.order_by(FinancialRecord.created_at.desc(), FinancialRecord.id.desc()).all()
        superseded_ids = {
            r.supersedes_record_id for r in rows if r.supersedes_record_id is not None
        }
        active_rows = [r for r in rows if r.id not in superseded_ids]
        observed_rows = [
            r for r in active_rows
            if (r.record_basis or "").strip().upper() in {"ACTUAL", "OBSERVED"}
        ]

        observed_cash: Optional[float] = None
        observed_runway: Optional[float] = None
        spending_limit: Optional[float] = None

        for r in observed_rows:
            kind = (r.record_kind or "").strip().upper()
            amt = float(r.amount) if r.amount is not None else None
            if amt is None:
                continue
            if kind == "CASH_OBSERVATION" and observed_cash is None:
                observed_cash = round(max(0.0, amt), 2)
            elif kind == "RUNWAY" and observed_runway is None:
                if r.unit is None or str(r.unit).strip().upper() == "MONTHS":
                    observed_runway = round(max(0.0, amt), 2)
            elif kind == "SPENDING_LIMIT" and spending_limit is None:
                spending_limit = round(max(0.0, amt), 2)

        if spending_limit is None:
            for r in active_rows:
                if (r.record_kind or "").strip().upper() == "SPENDING_LIMIT" and r.amount is not None:
                    spending_limit = round(max(0.0, float(r.amount)), 2)
                    break

        def _latest_monthly_sum(kind_name: str) -> Optional[float]:
            matching = [
                r for r in observed_rows
                if (r.record_kind or "").strip().upper() == kind_name and r.amount is not None
            ]
            if not matching:
                return None
            # Group by latest (year, month) of period_start (fallback created_at) so split monthly items aggregate cleanly.
            def _month_key(row):
                anchor = row.period_start or (row.created_at.date() if row.created_at else None)
                return (anchor.year, anchor.month) if anchor else (0, 0)

            latest_bucket = max(_month_key(r) for r in matching)
            total = 0.0
            for r in matching:
                if _month_key(r) != latest_bucket:
                    continue
                months_span = 1.0
                if r.period_start and r.period_end and r.period_end >= r.period_start:
                    span_days = (r.period_end - r.period_start).days + 1
                    if span_days > 35:
                        months_span = max(1.0, span_days / 30.4375)
                total += max(0.0, float(r.amount)) / months_span
            return round(total, 2)

        ledger_cost = _latest_monthly_sum("COST")
        ledger_revenue = _latest_monthly_sum("REVENUE")

        runway_candidates: List[float] = []
        if observed_cash is not None and ledger_cost is not None and ledger_cost > 0.0:
            net_burn = ledger_cost - (ledger_revenue or 0.0)
            implied_from_cash = 24.0 if net_burn <= 0.0 else round(observed_cash / net_burn, 2)
            runway_candidates.append(implied_from_cash)
        if observed_runway is not None:
            runway_candidates.append(observed_runway)

        ledger_implied_runway = round(min(runway_candidates), 2) if runway_candidates else None
        has_verified_ledger = ledger_implied_runway is not None

        return {
            "observed_record_count": len(observed_rows),
            "ledger_cash": observed_cash,
            "ledger_monthly_cost": ledger_cost,
            "ledger_monthly_revenue": ledger_revenue,
            "ledger_runway_months": observed_runway,
            "spending_limit": spending_limit,
            "ledger_implied_runway_months": ledger_implied_runway,
            "has_verified_ledger": has_verified_ledger,
        }

    def _compute_runway_state(
        self,
        frp: Optional[FounderReadinessProfile],
        pulse: Dict[str, Any],
        now: datetime,
        ledger_audit: Optional[Dict[str, Any]] = None,
        venture: Optional[VentureRecord] = None,
    ) -> Dict[str, Any]:
        ledger_info = ledger_audit or {
            "observed_record_count": 0,
            "ledger_cash": None,
            "ledger_monthly_cost": None,
            "ledger_monthly_revenue": None,
            "ledger_runway_months": None,
            "spending_limit": None,
            "ledger_implied_runway_months": None,
            "has_verified_ledger": False,
        }
        if frp is None and not pulse and not ledger_info["has_verified_ledger"]:
            return {
                "status_level": None,
                "status_label": "Unknown",
                "band_label": "Unknown",
                "provenance_tier": "V0_SELF_REPORTED",
                "provenance_label": "Self-estimated (V0)",
                "declared_months": None,
                "encumbered_share": 0.0,
                "unencumbered_months": None,
                "effective_months": None,
                "safe_experiment_window_months": None,
                "income_stable": None,
                "days_elapsed": 0,
                "months_elapsed": 0.0,
                "needs_28d_pulse": False,
                "burndown_critical": False,
                "reemployment_months": None,
                "liquid_savings": None,
                "monthly_essential_burn": None,
                "monthly_outside_income": None,
                "venture_experiment_budget": None,
                "experiment_budget_unringfenced": False,
                "debt_pressure_level": None,
                "has_dependants": None,
                "high_debt": None,
                "venture_capital_intensity": self._detect_venture_capital_intensity(venture, pulse),
                "ledger_implied_runway_months": None,
                "ledger_contradiction": False,
                "ledger_audit": ledger_info,
            }

        baseline_at = (
            _parse_iso(pulse.get("recorded_at"))
            or (_naive_utc(frp.created_at) if frp and frp.created_at else None)
            or now
        )
        days_elapsed = max(0.0, (now - baseline_at).total_seconds() / 86400.0)
        months_elapsed = round(days_elapsed / 30.4375, 2)

        liquid_savings = pulse.get("liquid_savings")
        monthly_essential_burn = pulse.get("monthly_essential_burn")
        monthly_outside_income = pulse.get("monthly_outside_income")
        venture_experiment_budget = pulse.get("venture_experiment_budget")

        raw_declared = pulse.get("financial_runway_months")
        fallback_declared = (
            float(raw_declared)
            if isinstance(raw_declared, (int, float)) and not isinstance(raw_declared, bool)
            else self._infer_runway_from_score(frp.financial_readiness_score if frp else None)
        )
        cashflow = reconcile_financial_cashflow(
            runway_months=fallback_declared,
            liquid_savings=liquid_savings,
            monthly_essential_burn=monthly_essential_burn,
            monthly_outside_income=monthly_outside_income,
        )
        declared_months = (
            float(cashflow["resolved_runway_months"])
            if cashflow["provenance"] == "V1_CASHFLOW_CALCULATED"
            else fallback_declared
        )

        raw_encumbered = pulse.get("encumbered_runway_share", 0.0)
        encumbered_share = (
            max(0.0, min(0.95, float(raw_encumbered)))
            if isinstance(raw_encumbered, (int, float)) and not isinstance(raw_encumbered, bool)
            else 0.0
        )

        if isinstance(pulse.get("income_stable"), bool):
            income_stable = pulse["income_stable"]
        elif frp is not None and frp.financial_readiness_level is not None:
            income_stable = frp.financial_readiness_level == LEVEL_HEALTHY
        else:
            income_stable = False

        unencumbered_months = round(declared_months * (1.0 - encumbered_share), 2)
        if income_stable:
            effective_months = unencumbered_months
        else:
            effective_months = max(0.0, round(unencumbered_months - months_elapsed, 2))

        ledger_implied = ledger_info["ledger_implied_runway_months"]
        ledger_contradiction = False
        if ledger_info["has_verified_ledger"] and ledger_implied is not None:
            provenance_tier = "V3_LEDGER_BACKED"
            provenance_label = "Ledger-backed (V3)"
            if unencumbered_months > 0.0 and ledger_implied < 0.5 * unencumbered_months:
                ledger_contradiction = True
            elif unencumbered_months <= 0.0 and ledger_implied < 1.0:
                ledger_contradiction = False
            if ledger_implied < effective_months:
                effective_months = round(max(0.0, ledger_implied), 2)
        elif cashflow["provenance"] == "V1_CASHFLOW_CALCULATED":
            provenance_tier = "V1_CASHFLOW_CALCULATED"
            provenance_label = "Cashflow-calculated (V1)"
        else:
            provenance_tier = "V0_SELF_REPORTED"
            provenance_label = "Self-estimated (V0)"

        raw_reemp = pulse.get("reemployment_months")
        effective_reemployment = (
            max(0.0, float(raw_reemp))
            if isinstance(raw_reemp, (int, float)) and not isinstance(raw_reemp, bool)
            else DEFAULT_REEMPLOYMENT_PARACHUTE_MONTHS
        )
        safe_experiment_window_months = (
            round(effective_months, 2)
            if income_stable
            else round(max(0.0, effective_months - effective_reemployment), 2)
        )

        if effective_months < 1.0:
            runway_level = LEVEL_HARD_BLOCK
            band_label = "Critical (below 1 month effective buffer)"
        elif effective_months < 3.0:
            runway_level = LEVEL_SOFT_BLOCK
            band_label = "Constrained (under 3 months effective buffer)"
        elif effective_months < 6.0:
            runway_level = LEVEL_WARNING
            band_label = "Watch (3 to 6 months effective buffer)"
        elif effective_months < 12.0 or not income_stable:
            runway_level = LEVEL_OK
            band_label = "Adequate (6+ months effective buffer)"
        else:
            runway_level = LEVEL_HEALTHY
            band_label = "Protected (12+ months with stable income)"

        if not income_stable and safe_experiment_window_months < 1.0:
            runway_level = max(runway_level, LEVEL_SOFT_BLOCK)
        elif (
            not income_stable
            and effective_reemployment > effective_months
            and runway_level < LEVEL_SOFT_BLOCK
        ):
            runway_level = LEVEL_WARNING

        experiment_budget_unringfenced = bool(
            not income_stable
            and venture_experiment_budget is not None
            and (
                (
                    liquid_savings is not None
                    and (
                        (float(liquid_savings) > 0.0 and float(venture_experiment_budget) > 0.5 * float(liquid_savings))
                        or (float(liquid_savings) <= 0.0 and float(venture_experiment_budget) > 0.0)
                    )
                )
                or (
                    ledger_info["spending_limit"] is not None
                    and float(venture_experiment_budget) > float(ledger_info["spending_limit"])
                )
            )
        )
        if experiment_budget_unringfenced:
            runway_level = max(runway_level, LEVEL_SOFT_BLOCK)

        capital_intensity = self._detect_venture_capital_intensity(venture, pulse)
        if capital_intensity in HIGH_CAPITAL_INTENSITY_MODES and not income_stable:
            if effective_months < 6.0:
                runway_level = max(runway_level, LEVEL_SOFT_BLOCK)
            elif effective_months < 9.0:
                runway_level = max(runway_level, LEVEL_WARNING)

        debt_pressure_level = pulse.get("debt_pressure_level")
        has_dependants = pulse.get("has_dependants")
        high_debt = pulse.get("high_debt")
        if not income_stable and (
            high_debt is True
            or (isinstance(debt_pressure_level, int) and not isinstance(debt_pressure_level, bool) and debt_pressure_level >= 4)
        ):
            if has_dependants is True:
                runway_level = LEVEL_HARD_STOP
            else:
                runway_level = max(runway_level, LEVEL_HARD_BLOCK)

        needs_28d_pulse = days_elapsed >= _FINANCIAL_PULSE_DUE_DAYS and (
            not income_stable or effective_months < 6.0
        )
        burndown_critical = (
            not income_stable
            and effective_months < 1.0
            and (days_elapsed >= _BURNDOWN_GATE_DAYS or unencumbered_months < 1.0)
        )

        return {
            "status_level": runway_level,
            "status_label": readiness_status_label(runway_level),
            "band_label": band_label,
            "provenance_tier": provenance_tier,
            "provenance_label": provenance_label,
            "declared_months": round(declared_months, 2),
            "encumbered_share": round(encumbered_share, 2),
            "unencumbered_months": unencumbered_months,
            "effective_months": effective_months,
            "safe_experiment_window_months": safe_experiment_window_months,
            "income_stable": income_stable,
            "days_elapsed": int(days_elapsed),
            "months_elapsed": months_elapsed,
            "needs_28d_pulse": needs_28d_pulse,
            "burndown_critical": burndown_critical,
            "reemployment_months": effective_reemployment,
            "liquid_savings": liquid_savings,
            "monthly_essential_burn": monthly_essential_burn,
            "monthly_outside_income": monthly_outside_income,
            "venture_experiment_budget": venture_experiment_budget,
            "experiment_budget_unringfenced": experiment_budget_unringfenced,
            "debt_pressure_level": debt_pressure_level,
            "has_dependants": has_dependants,
            "high_debt": high_debt,
            "venture_capital_intensity": capital_intensity,
            "ledger_implied_runway_months": ledger_implied,
            "ledger_contradiction": ledger_contradiction,
            "ledger_audit": ledger_info,
        }

    def evaluate_health(
        self,
        user_id: int,
        venture_id: Optional[int] = None,
        now: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Compute full T0->Tn enablement diagnostics for a user and optional venture."""
        current_time = _naive_utc(now)
        frp: Optional[FounderReadinessProfile] = (
            FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True)
            .order_by(FounderReadinessProfile.id.desc())
            .first()
        )
        if venture_id is not None:
            venture = VentureRecord.query.filter_by(user_id=user_id, id=venture_id).first()
        else:
            venture = (
                VentureRecord.query.filter_by(user_id=user_id, is_active=True)
                .order_by(VentureRecord.id.desc())
                .first()
            )

        macro = (frp.macro_dimension_assessments or {}) if frp else {}
        pulse = macro.get("_enablement_pulse") if isinstance(macro.get("_enablement_pulse"), dict) else {}

        ledger_audit = self._audit_financial_ledger(user_id, venture=venture)
        runway = self._compute_runway_state(frp, pulse, current_time, ledger_audit=ledger_audit, venture=venture)

        # Readiness profile freshness (based on latest Phase 1 profile or last pulse)
        baseline_at = (
            _parse_iso(pulse.get("recorded_at"))
            or (_naive_utc(frp.created_at) if frp and frp.created_at else None)
        )
        if baseline_at is None:
            age_days = 0
            freshness_state = "UNKNOWN"
            readiness_expired = False
            readiness_stale = False
        else:
            age_days = max(0, int((current_time - baseline_at).total_seconds() // 86400))
            if age_days < _READINESS_CURRENT_MAX_DAYS:
                freshness_state = "CURRENT"
            elif age_days < _READINESS_AGING_MAX_DAYS:
                freshness_state = "AGING"
            elif age_days <= _READINESS_STALE_MAX_DAYS:
                freshness_state = "STALE"
            else:
                freshness_state = "EXPIRED"
            readiness_expired = age_days > _READINESS_STALE_MAX_DAYS
            readiness_stale = age_days > _READINESS_AGING_MAX_DAYS

        # Civic & covenant safeguards
        active_visa_work_bar = bool(pulse.get("active_visa_work_bar", False))
        kyc_or_disqualification_bar = bool(pulse.get("kyc_or_disqualification_bar", False))
        university_or_grant_ip_risk = bool(pulse.get("university_or_grant_ip_risk", False))
        non_solicitation_risk = bool(pulse.get("non_solicitation_risk", False))
        benefit_cliff_risk = bool(pulse.get("benefit_cliff_risk", False))
        healthcare_continuity_risk = bool(pulse.get("healthcare_continuity_risk", False))
        caregiving_without_backup = bool(pulse.get("caregiving_without_backup", False))
        concurrent_disruptions = int(pulse.get("concurrent_life_disruptions") or 0)
        solo_continuity_runbook_ready = bool(pulse.get("solo_continuity_runbook_ready", True))

        # Co-founder governance parity (explicit count + WorkspaceMembership parity)
        workspace_collaborators = self._owner_collaborator_count(user_id)
        declared_cofounders = int(pulse.get("cofounder_count") or 1)
        is_multi_founder = declared_cofounders > 1 or workspace_collaborators > 1
        effective_cofounder_count = max(declared_cofounders, workspace_collaborators)
        vesting_cliff_agreed = bool(pulse.get("vesting_cliff_agreed", True))
        ip_assigned_all_contributors = bool(pulse.get("ip_assigned_all_contributors", True))
        deadlock_mechanism_defined = bool(pulse.get("deadlock_mechanism_defined", True))
        governance_attested = "cofounder_count" in pulse

        # Evidence provenance + anti-gaming
        evidence_items = EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
        provenance = self._audit_evidence_provenance(evidence_items)
        idea_clarity_state = self._audit_idea_clarity(
            user_id=user_id,
            frp=frp,
            venture=venture,
            evidence_items=evidence_items,
            pulse=pulse,
        )
        freshness_summary = ScoreFreshnessService().freshness_summary(user_id)

        dynamic_blockers: List[Dict[str, Any]] = []

        # Layer 0 blockers
        if active_visa_work_bar:
            dynamic_blockers.append(
                _blocker(
                    code="VISA_ACTIVE_WORK_HARD_STOP",
                    dimension="legal_employment",
                    severity=LEVEL_HARD_STOP,
                    reason="Current immigration or visa conditions prohibit active self-employment or operational work.",
                    what_is_blocked=["public_launch", "incorporate", "taking_payments", "active_operations"],
                    what_is_allowed=["planning", "immigration_counsel_consultation"],
                    unlock_condition="Confirm lawful work authorization via a qualified immigration specialist before active build or launch.",
                )
            )
        if kyc_or_disqualification_bar:
            dynamic_blockers.append(
                _blocker(
                    code="KYC_FIDUCIARY_HARD_BLOCK",
                    dimension="legal_employment",
                    severity=LEVEL_HARD_BLOCK,
                    reason="Banking KYB or statutory director-disqualification restriction flagged.",
                    what_is_blocked=["incorporate", "accept_investment", "take_loan", "paid_operations"],
                    what_is_allowed=["planning", "legal_counsel_review"],
                    unlock_condition="Resolve fiduciary or KYB eligibility constraints with independent legal counsel.",
                )
            )
        if university_or_grant_ip_risk:
            dynamic_blockers.append(
                _blocker(
                    code="BACKGROUND_IP_ENCUMBRANCE_BLOCK",
                    dimension="legal_employment",
                    severity=LEVEL_HARD_BLOCK,
                    reason="Potential background IP encumbrance from an employer, university, or public grant.",
                    what_is_blocked=["send_investor_materials", "incorporate", "ip_licensing", "paid_development"],
                    what_is_allowed=["customer_discovery_conversations", "clean_room_scoping"],
                    unlock_condition="Obtain written IP release or confirm clean-room ownership before commercializing.",
                )
            )
        if non_solicitation_risk:
            dynamic_blockers.append(
                _blocker(
                    code="NON_SOLICITATION_SOFT_BLOCK",
                    dimension="legal_employment",
                    severity=LEVEL_SOFT_BLOCK,
                    reason="Active non-solicitation covenant may restrict contacting former/current employer clients or talent.",
                    what_is_blocked=["outreach_to_former_employer_clients", "poaching_colleagues"],
                    what_is_allowed=["independent_market_research", "non_overlapping_prospects"],
                    unlock_condition="Limit outreach strictly to unencumbered segments or obtain legal review of covenant scope.",
                )
            )

        # Layer 2 longitudinal financial burn-down + benefit-cliff + healthcare blockers
        if runway["burndown_critical"]:
            dynamic_blockers.append(
                _blocker(
                    code="RUNWAY_BURNDOWN_CRITICAL",
                    dimension="financial_readiness",
                    severity=LEVEL_HARD_BLOCK,
                    reason="Elapsed time since your last snapshot has reduced estimated unencumbered runway below 1 month.",
                    what_is_blocked=["paid_development", "hiring", "take_loan", "sign_lease", "paid_ads"],
                    what_is_allowed=["free_customer_conversations", "income_stabilisation", "60s_capability_pulse"],
                    unlock_condition="Record a current 60-second Capability Pulse confirming stabilized income or 3+ months unencumbered runway.",
                )
            )
        if benefit_cliff_risk:
            dynamic_blockers.append(
                _blocker(
                    code="BENEFIT_CLIFF_SOFT_BLOCK",
                    dimension="financial_readiness",
                    severity=LEVEL_SOFT_BLOCK,
                    reason="Incorporating, billing revenue, or logging founder hours could trigger an unintended statutory benefit cliff.",
                    what_is_blocked=["incorporate", "public_launch", "quit_job"],
                    what_is_allowed=["unpaid_customer_interviews", "benefits_advisor_check", "concierge_scoping"],
                    unlock_condition="Verify permitted startup allowance / reporting rules with an official benefits advisor before entity registration.",
                )
            )
        if healthcare_continuity_risk:
            sev = LEVEL_SOFT_BLOCK if runway["income_stable"] is False else LEVEL_WARNING
            dynamic_blockers.append(
                _blocker(
                    code="HEALTHCARE_CONTINUITY_WATCH",
                    dimension="financial_readiness",
                    severity=sev,
                    reason="Resigning employment may leave a gap in healthcare, disability, or household coverage.",
                    what_is_blocked=["quit_job"] if sev >= LEVEL_SOFT_BLOCK else [],
                    what_is_allowed=["side_project_validation", "insurance_quote_comparison"],
                    unlock_condition="Confirm continuous health and liability coverage transitions prior to leaving stable employment.",
                )
            )
        if runway.get("ledger_contradiction") and runway.get("ledger_implied_runway_months") is not None:
            implied = runway["ledger_implied_runway_months"]
            ledger_sev = LEVEL_HARD_BLOCK if implied < 1.0 else LEVEL_SOFT_BLOCK
            dynamic_blockers.append(
                _blocker(
                    code="LEDGER_RUNWAY_CONTRADICTION",
                    dimension="financial_readiness",
                    severity=ledger_sev,
                    reason=(
                        f"Actual Financial Records imply {implied:.1f}m runway, which is below 50% of self-reported "
                        f"{runway['unencumbered_months']:.1f}m unencumbered buffer."
                    ),
                    what_is_blocked=["paid_development", "hiring", "take_loan", "sign_lease", "paid_ads"],
                    what_is_allowed=["free_customer_conversations", "update_capability_pulse", "review_financial_records"],
                    unlock_condition="Reconcile your Capability Pulse or cashflow records with actual Financial Records.",
                )
            )
        if (
            runway["income_stable"] is False
            and runway.get("safe_experiment_window_months") is not None
            and runway["safe_experiment_window_months"] < 1.0
        ):
            dynamic_blockers.append(
                _blocker(
                    code="REEMPLOYMENT_PARACHUTE_SOFT_BLOCK",
                    dimension="financial_readiness",
                    severity=LEVEL_SOFT_BLOCK,
                    reason=(
                        f"Safe experiment window ({runway['safe_experiment_window_months']:.1f}m) after reserving "
                        f"{runway['reemployment_months']:.0f}m re-employment parachute is below 1 month."
                    ),
                    what_is_blocked=["quit_job", "take_loan", "sign_lease", "paid_development", "hiring", "paid_ads"],
                    what_is_allowed=["side_project_validation", "free_customer_conversations"],
                    unlock_condition="Keep at least 1 month buffer above your re-employment parachute or maintain stable income.",
                )
            )
        if runway["income_stable"] is False and runway.get("experiment_budget_unringfenced"):
            dynamic_blockers.append(
                _blocker(
                    code="UNRINGFENCED_EXPERIMENT_BUDGET",
                    dimension="financial_readiness",
                    severity=LEVEL_SOFT_BLOCK,
                    reason="Planned venture experiment budget is not ringfenced from household survival runway.",
                    what_is_blocked=["quit_job", "take_loan", "sign_lease", "paid_development", "hiring", "paid_ads"],
                    what_is_allowed=["concierge_mvp", "unpaid_customer_discovery"],
                    unlock_condition="Cap unvalidated experiment spend within your spending limit and below 50% of liquid savings.",
                )
            )
        if (
            runway["income_stable"] is False
            and runway.get("venture_capital_intensity") in HIGH_CAPITAL_INTENSITY_MODES
            and runway["effective_months"] is not None
            and runway["effective_months"] < 9.0
        ):
            cap_sev = LEVEL_SOFT_BLOCK if runway["effective_months"] < 6.0 else LEVEL_WARNING
            dynamic_blockers.append(
                _blocker(
                    code="VENTURE_CAPITAL_INTENSITY_MISMATCH",
                    dimension="financial_readiness",
                    severity=cap_sev,
                    reason=(
                        f"High capital-intensity / regulated venture carries elevated risk at "
                        f"{runway['effective_months']:.1f}m unencumbered runway."
                    ),
                    what_is_blocked=["quit_job", "take_loan", "sign_lease", "paid_development"] if cap_sev >= LEVEL_SOFT_BLOCK else [],
                    what_is_allowed=["software_or_concierge_wedge", "non_dilutive_grant_prep"],
                    unlock_condition="Build 6+ months unencumbered runway (9+ months ideal) or de-scope into a low-CapEx wedge.",
                )
            )
        if (
            runway["income_stable"] is False
            and (
                runway.get("high_debt") is True
                or (
                    isinstance(runway.get("debt_pressure_level"), int)
                    and not isinstance(runway.get("debt_pressure_level"), bool)
                    and runway["debt_pressure_level"] >= 4
                )
            )
            and runway.get("has_dependants") is True
        ):
            dynamic_blockers.append(
                _blocker(
                    code="FINANCIAL_CRISIS_FLOOR",
                    dimension="financial_readiness",
                    severity=LEVEL_HARD_STOP,
                    reason="High debt obligation with dependants and unstable income requires financial stabilization first.",
                    what_is_blocked=["quit_job", "take_loan", "sign_lease", "paid_development", "hiring", "paid_ads"],
                    what_is_allowed=["income_stabilisation", "debt_restructuring"],
                    unlock_condition="Stabilize household income or reduce critical debt obligations before taking venture financial risk.",
                )
            )

        # Layer 3 relational & co-founder governance blockers
        if declared_cofounders > 1:
            if not ip_assigned_all_contributors:
                dynamic_blockers.append(
                    _blocker(
                        code="COFOUNDER_IP_UNASSIGNED_BLOCK",
                        dimension="legal_employment",
                        severity=LEVEL_HARD_BLOCK,
                        reason="Multi-founder venture lacks signed IP assignment from every founder and contributor.",
                        what_is_blocked=["send_investor_materials", "accept_investment", "public_launch"],
                        what_is_allowed=["discovery", "written_ip_assignment_drafting"],
                        unlock_condition="Have all co-founders and contributors sign IP assignment agreements before commercial launch or fundraising.",
                    )
                )
            if not vesting_cliff_agreed:
                dynamic_blockers.append(
                    _blocker(
                        code="COFOUNDER_UNVESTED_SPLIT_BLOCK",
                        dimension="legal_employment",
                        severity=LEVEL_SOFT_BLOCK,
                        reason="Co-founder equity split lacks a 4-year reverse vesting schedule with a 1-year cliff.",
                        what_is_blocked=["incorporate", "accept_investment"],
                        what_is_allowed=["equity_split_calculator", "alignment_discussion"],
                        unlock_condition="Agree on contribution-weighted equity with standard 48-month vesting and 12-month cliff.",
                    )
                )
            if not deadlock_mechanism_defined:
                dynamic_blockers.append(
                    _blocker(
                        code="COFOUNDER_DEADLOCK_WATCH",
                        dimension="network_mentorship",
                        severity=LEVEL_WARNING,
                        reason="Multi-founder team has not recorded a deadlock resolution mechanism or decision-rights split.",
                        what_is_blocked=[],
                        what_is_allowed=["governance_workshop", "advisor_tie_breaker_setup"],
                        unlock_condition="Document final decision rights and tie-breaking process in your co-founder agreement.",
                    )
                )
        elif workspace_collaborators > 1 and not governance_attested:
            dynamic_blockers.append(
                _blocker(
                    code="WORKSPACE_COLLABORATOR_GOVERNANCE_WATCH",
                    dimension="legal_employment",
                    severity=LEVEL_WARNING,
                    reason="Your workspace has multiple active collaborators, but co-founder vesting and IP assignment are not yet confirmed.",
                    what_is_blocked=[],
                    what_is_allowed=["capability_pulse_update"],
                    unlock_condition="Confirm co-founder vesting and contributor IP assignment in your 60-second Capability Pulse.",
                )
            )

        if caregiving_without_backup:
            sev = LEVEL_SOFT_BLOCK if concurrent_disruptions >= 1 else LEVEL_WARNING
            dynamic_blockers.append(
                _blocker(
                    code="CAREGIVING_BACKUP_GAP",
                    dimension="personal_stability",
                    severity=sev,
                    reason="Primary caregiving responsibility lacks a backup plan, risking abrupt execution halts.",
                    what_is_blocked=["rigid_sla_commitments"] if sev >= LEVEL_SOFT_BLOCK else [],
                    what_is_allowed=["async_discovery", "micro_sprint_pacing"],
                    unlock_condition="Establish a backup schedule or pace milestones to protect household care commitments.",
                )
            )

        # Layer 4 evidence anti-gaming provenance diagnostics
        if provenance["burst_stuffing_detected"]:
            dynamic_blockers.append(
                _blocker(
                    code="EVIDENCE_INTEGRITY_BURST_WARNING",
                    dimension="evidence_quality",
                    severity=LEVEL_SOFT_BLOCK,
                    reason="Multiple near-identical evidence entries were logged in a rapid burst, suggesting low signal diversity.",
                    what_is_blocked=["external_share_links", "send_investor_materials"],
                    what_is_allowed=["authentic_customer_interviews", "distinct_evidence_updates"],
                    unlock_condition="Replace duplicate burst logs with distinct, dated counterparty evidence notes.",
                )
            )
        elif provenance["confirmation_bias_warning"]:
            dynamic_blockers.append(
                _blocker(
                    code="CONFIRMATION_BIAS_ADVISORY",
                    dimension="evidence_quality",
                    severity=LEVEL_WARNING,
                    reason="Five or more interviews logged with zero buyer objections, pricing friction, or disconfirming signals.",
                    what_is_blocked=[],
                    what_is_allowed=["falsification_follow_up_questions"],
                    unlock_condition="Record at least one objection, willingness-to-pay barrier, or failed hypothesis test.",
                )
            )

        if idea_clarity_state.get("churn_warning"):
            dynamic_blockers.append(
                _blocker(
                    code="IDEA_CHURN_WITHOUT_EVIDENCE",
                    dimension="idea_clarity",
                    severity=LEVEL_WARNING,
                    reason=(
                        f"Idea history shows {idea_clarity_state.get('pivot_count', 0)} concept switches "
                        f"with only {idea_clarity_state.get('interview_count', 0)} customer interview(s) recorded (COG-07)."
                    ),
                    what_is_blocked=[],
                    what_is_allowed=["customer_interviews", "problem_validation"],
                    unlock_condition="Complete at least 5 customer interviews on the current concept before pivoting again.",
                )
            )

        if idea_clarity_state.get("has_live_venture_concept"):
            idea_level = idea_clarity_state.get("status_level")
            idea_blockers = idea_clarity_state.get("blockers") or []
            if "IDEA_CLARITY_HARD_BLOCK" in idea_blockers or (
                isinstance(idea_level, int) and idea_level >= LEVEL_HARD_BLOCK
            ):
                dynamic_blockers.append(
                    _blocker(
                        code="IDEA_CLARITY_HARD_BLOCK",
                        dimension="idea_clarity",
                        severity=LEVEL_HARD_BLOCK,
                        reason="Active venture concept lacks a concrete problem or specific beachhead customer segment.",
                        what_is_blocked=["market_validation", "financial_projection", "launch_execution"],
                        what_is_allowed=["idea_discovery", "customer_interviews"],
                        unlock_condition="Define a specific target user and measurable problem in Idea Discovery.",
                    )
                )
            elif "IDEA_FEATURES_WITHOUT_PROBLEM" in idea_blockers or idea_level == LEVEL_SOFT_BLOCK:
                dynamic_blockers.append(
                    _blocker(
                        code="IDEA_FEATURES_WITHOUT_PROBLEM",
                        dimension="idea_clarity",
                        severity=LEVEL_SOFT_BLOCK,
                        reason="Active venture concept describes product features without articulating a measurable user pain or outcome.",
                        what_is_blocked=["financial_projection", "launch_execution"],
                        what_is_allowed=["idea_discovery", "customer_interviews"],
                        unlock_condition="Reframe the concept around specific buyer pain and concrete outcome in Idea Discovery.",
                    )
                )

        # Layer 7 longitudinal 90-day readiness expiry + overload
        if frp is not None and readiness_expired:
            dynamic_blockers.append(
                _blocker(
                    code="READINESS_EXPIRED_RECHECK_REQUIRED",
                    dimension="personal_stability",
                    severity=LEVEL_SOFT_BLOCK,
                    reason=f"Your human readiness baseline is {age_days} days old (beyond the 90-day reliability window).",
                    what_is_blocked=["phase_4_to_7_progression", "paid_commitments", "external_share_links"],
                    what_is_allowed=["60s_capability_pulse", "read_existing_deliverables"],
                    unlock_condition="Complete a 60-second Capability Pulse to refresh runway, capacity, and legal status.",
                )
            )

        weekly_hours = pulse.get("weekly_available_hours")
        if not isinstance(weekly_hours, (int, float)) or isinstance(weekly_hours, bool):
            weekly_hours = self._infer_hours_from_level(
                frp.time_capacity_level if frp else None,
                bool(frp.overload_signal) if frp else False,
            )
        overload_active = bool(frp.overload_signal) if frp else float(weekly_hours) >= 60.0
        burnout_active = bool(frp.burnout_signal) if frp else False
        if venture and venture.status in {"TESTING", "OPERATIONAL"} and not solo_continuity_runbook_ready and effective_cofounder_count == 1:
            dynamic_blockers.append(
                _blocker(
                    code="SOLO_CONTINUITY_WATCH",
                    dimension="operational_readiness",
                    severity=LEVEL_WARNING,
                    reason="Active venture operates with a single founder and lacks a 14-day continuity/recovery runbook.",
                    what_is_blocked=[],
                    what_is_allowed=["document_emergency_runbook"],
                    unlock_condition="Prepare a simple 14-day access and customer-support contingency note.",
                )
            )

        civic_legal_codes = {
            "VISA_ACTIVE_WORK_HARD_STOP",
            "KYC_FIDUCIARY_HARD_BLOCK",
            "BACKGROUND_IP_ENCUMBRANCE_BLOCK",
            "NON_SOLICITATION_SOFT_BLOCK",
        }
        frp_blockers = frp.get_active_blockers() if frp else []
        frp_legal_blockers = [
            b for b in frp_blockers
            if isinstance(b, dict) and b.get("dimension") == "legal_employment"
        ]
        frp_has_non_cofounder_legal = any(
            not str(b.get("type") or "").startswith("COFOUNDER_")
            for b in frp_legal_blockers
        )
        baseline_civic_legal_level = (
            frp.legal_employment_level
            if (
                frp
                and frp.legal_employment_level is not None
                and (not frp_legal_blockers or frp_has_non_cofounder_legal)
            )
            else LEVEL_OK
        )
        legal_levels = [
            baseline_civic_legal_level,
            *[
                b["severity"]
                for b in dynamic_blockers
                if b["code"] in civic_legal_codes
            ],
        ]
        legal_level = max(legal_levels) if legal_levels else None

        has_financial_state = bool(frp is not None or pulse or ledger_audit["has_verified_ledger"])
        economic_levels = (
            [
                LEVEL_SOFT_BLOCK if benefit_cliff_risk else LEVEL_OK,
                (LEVEL_SOFT_BLOCK if runway["income_stable"] is False else LEVEL_WARNING)
                if healthcare_continuity_risk
                else LEVEL_OK,
                LEVEL_WARNING if runway["encumbered_share"] >= 0.25 else LEVEL_OK,
            ]
            if has_financial_state
            else []
        )
        economic_level = max(economic_levels) if economic_levels else None

        gov_levels = [LEVEL_OK if is_multi_founder or frp else LEVEL_HEALTHY]
        if declared_cofounders > 1:
            if not ip_assigned_all_contributors:
                gov_levels.append(LEVEL_HARD_BLOCK)
            if not vesting_cliff_agreed:
                gov_levels.append(LEVEL_SOFT_BLOCK)
            if not deadlock_mechanism_defined:
                gov_levels.append(LEVEL_WARNING)
        elif workspace_collaborators > 1 and not governance_attested:
            gov_levels.append(LEVEL_WARNING)
        if caregiving_without_backup:
            gov_levels.append(LEVEL_SOFT_BLOCK if concurrent_disruptions >= 1 else LEVEL_WARNING)
        gov_level = max(gov_levels)

        sustainment_levels = [
            runway["status_level"] if runway["status_level"] is not None else LEVEL_OK,
            LEVEL_SOFT_BLOCK if (frp is not None and readiness_expired) else (LEVEL_WARNING if readiness_stale else LEVEL_OK),
            LEVEL_HARD_BLOCK if overload_active else (LEVEL_WARNING if burnout_active else LEVEL_OK),
        ]
        sustainment_level = max(sustainment_levels)

        candidate_levels = [
            frp.overall_readiness_level if frp else 0,
            *(b["severity"] for b in dynamic_blockers),
            *(
                [runway["status_level"]]
                if runway["status_level"] is not None
                else []
            ),
        ]
        overall_level = max(candidate_levels) if (frp or dynamic_blockers or pulse) else None
        gate_blocker = self.evaluate_gate_sustainment_blockers(
            user_id=user_id,
            venture_id=venture.id if venture else venture_id,
            phase_order=4,
            now=current_time,
        )
        spend_blocked = bool(
            (overall_level is not None and overall_level >= LEVEL_SOFT_BLOCK)
            or any(b["severity"] >= LEVEL_SOFT_BLOCK for b in dynamic_blockers)
        )

        # Status-first headline (never start sensitive messages with numeric score)
        if overall_level is None:
            headline = "Unknown — complete Phase 1 or record a 60-second Capability Pulse to initialize enablement checks."
        elif overall_level >= LEVEL_HARD_STOP:
            headline = "Hard Stop — critical civic or personal safety guardrail requires resolution before continuing."
        elif overall_level >= LEVEL_HARD_BLOCK:
            headline = "Hard Block — protective hold active on paid commitments and downstream progression."
        elif overall_level >= LEVEL_SOFT_BLOCK:
            headline = "Soft Block — proceed only on low-cost or stabilization actions until open safeguards clear."
        elif overall_level == LEVEL_WARNING:
            headline = "Watch — proceed with paced milestones while addressing open sustainability warnings."
        else:
            headline = f"{readiness_status_label(overall_level)} — human enablement safeguards look sound."

        return {
            "has_profile": frp is not None,
            "overall_level": overall_level,
            "overall_status_label": readiness_status_label(overall_level),
            "status_headline": headline,
            "spend_and_commitment_blocked": spend_blocked,
            "gate_progression_blocked": gate_blocker is not None,
            "readiness_freshness": {
                "state": freshness_state,
                "age_days": age_days,
                "ttl_days": _READINESS_STALE_MAX_DAYS,
                "stale": readiness_stale,
                "expired": readiness_expired,
                "last_verified_at": baseline_at.isoformat() if baseline_at else None,
            },
            "runway": runway,
            "legal_safeguards": {
                "status_label": readiness_status_label(legal_level),
                "active_visa_work_bar": active_visa_work_bar,
                "kyc_or_disqualification_bar": kyc_or_disqualification_bar,
                "university_or_grant_ip_risk": university_or_grant_ip_risk,
                "non_solicitation_risk": non_solicitation_risk,
            },
            "economic_safeguards": {
                "status_label": readiness_status_label(economic_level),
                "benefit_cliff_risk": benefit_cliff_risk,
                "healthcare_continuity_risk": healthcare_continuity_risk,
                "encumbered_runway_share": runway["encumbered_share"],
            },
            "governance": {
                "status_label": readiness_status_label(gov_level),
                "is_multi_founder": is_multi_founder,
                "cofounder_count": effective_cofounder_count,
                "workspace_collaborator_count": workspace_collaborators,
                "vesting_cliff_agreed": vesting_cliff_agreed,
                "ip_assigned_all_contributors": ip_assigned_all_contributors,
                "deadlock_mechanism_defined": deadlock_mechanism_defined,
                "governance_attested": governance_attested,
                "caregiving_without_backup": caregiving_without_backup,
            },
            "idea_clarity": idea_clarity_state,
            "evidence_provenance": provenance,
            "freshness_summary": {
                "has_stale": freshness_summary["has_stale"],
                "has_expired": freshness_summary["has_expired"],
                "stale_count": freshness_summary["stale_count"],
                "expired_count": freshness_summary["expired_count"],
            },
            "sustainment": {
                "status_label": readiness_status_label(sustainment_level),
                "weekly_available_hours": float(weekly_hours),
                "overload_signal": overload_active,
                "burnout_signal": burnout_active,
                "concurrent_life_disruptions": concurrent_disruptions,
                "solo_continuity_runbook_ready": solo_continuity_runbook_ready,
            },
            "dynamic_blockers": dynamic_blockers,
            "pulse_defaults": {
                "financial_runway_months": runway["declared_months"] if runway["declared_months"] is not None else 6.0,
                "encumbered_runway_share": runway["encumbered_share"],
                "income_stable": bool(runway["income_stable"]) if runway["income_stable"] is not None else False,
                "weekly_available_hours": float(weekly_hours),
                "stress_level": int(pulse.get("stress_level", 2)),
                "energy_level": int(pulse.get("energy_level", 3)),
                "concurrent_life_disruptions": concurrent_disruptions,
                "reemployment_months": pulse.get("reemployment_months", DEFAULT_REEMPLOYMENT_PARACHUTE_MONTHS),
                "liquid_savings": pulse.get("liquid_savings"),
                "monthly_essential_burn": pulse.get("monthly_essential_burn"),
                "monthly_outside_income": pulse.get("monthly_outside_income"),
                "venture_experiment_budget": pulse.get("venture_experiment_budget"),
                "debt_pressure_level": pulse.get("debt_pressure_level"),
                "has_dependants": pulse.get("has_dependants", False),
                "high_debt": pulse.get("high_debt", False),
                "venture_capital_intensity": runway["venture_capital_intensity"],
                "benefit_cliff_risk": benefit_cliff_risk,
                "healthcare_continuity_risk": healthcare_continuity_risk,
                "caregiving_without_backup": caregiving_without_backup,
                "active_visa_work_bar": active_visa_work_bar,
                "kyc_or_disqualification_bar": kyc_or_disqualification_bar,
                "non_solicitation_risk": non_solicitation_risk,
                "university_or_grant_ip_risk": university_or_grant_ip_risk,
                "cofounder_count": effective_cofounder_count,
                "vesting_cliff_agreed": vesting_cliff_agreed,
                "ip_assigned_all_contributors": ip_assigned_all_contributors,
                "deadlock_mechanism_defined": deadlock_mechanism_defined,
                "solo_continuity_runbook_ready": solo_continuity_runbook_ready,
                "paying_customers_exist": bool(pulse.get("paying_customers_exist", False)),
                "user_customer_payer_same": pulse.get("user_customer_payer_same"),
                "falsification_criteria_defined": pulse.get("falsification_criteria_defined"),
            },
        }

    def _audit_idea_clarity(
        self,
        user_id: int,
        frp: Optional[FounderReadinessProfile],
        venture: Optional[VentureRecord],
        evidence_items: List[EvidenceLedgerEntry],
        pulse: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Reconcile T0->Tn idea clarity across Phase 1 pulse, VentureRecord, Assumptions, IdeaRecord churn, and EvidenceLedgerEntry."""
        scoped_evidence = (
            [
                item
                for item in evidence_items
                if getattr(item, "venture_id", None) is None or item.venture_id == venture.id
            ]
            if venture is not None
            else evidence_items
        )
        fresh_items = [item for item in scoped_evidence if not item.is_stale]
        direct_evidence_count = sum(1 for item in fresh_items if item.counts_for_direct_gate)
        interview_count = sum(
            1
            for item in evidence_items
            if (item.evidence_type or "").upper() in {"INTERVIEW", "SURVEY", "CUSTOMER_INTERVIEW"}
        )

        # COG-07 pivot churn across append-only IdeaRecord history
        idea_history = (
            IdeaRecord.query
            .filter_by(user_id=user_id)
            .order_by(IdeaRecord.created_at.asc(), IdeaRecord.id.asc())
            .all()
        )
        pivot_count = 0
        prev_venture_id: Optional[int] = None
        prev_sig: Optional[str] = None
        prev_raw_only = False
        for rec in idea_history:
            snap = rec.snapshot if isinstance(rec.snapshot, dict) else {}
            c_target = (strip_idea_template_placeholder(snap.get("target_user_hypothesis")) or "").strip().lower()
            c_prob = (strip_idea_template_placeholder(snap.get("problem_statement")) or "").strip().lower()
            c_raw = (strip_idea_template_placeholder(snap.get("idea_clarified") or snap.get("idea_raw")) or "").strip().lower()
            is_raw_only = bool(c_raw and not (c_target or c_prob))
            if c_target or c_prob:
                sig = f"{c_target}::{c_prob}"
            elif c_raw:
                sig = f"raw::{c_raw}"
            else:
                sig = ""

            if prev_venture_id is None:
                prev_venture_id = rec.venture_id
                prev_sig = sig
                prev_raw_only = is_raw_only
                continue

            if rec.venture_id != prev_venture_id:
                pivot_count += 1
            elif sig and prev_sig and sig != prev_sig:
                if not (prev_raw_only and not is_raw_only and rec.source_label == "PHASE2_ASSESSMENT"):
                    pivot_count += 1

            prev_venture_id = rec.venture_id
            if sig:
                prev_sig = sig
            prev_raw_only = is_raw_only

        churn_warning = pivot_count >= 3 and interview_count < 5

        assumptions_q = AssumptionRecord.query.filter_by(user_id=user_id)
        if venture is not None:
            assumptions_q = assumptions_q.filter(
                (AssumptionRecord.venture_id == venture.id) | (AssumptionRecord.venture_id.is_(None))
            )
        assumption_rows = assumptions_q.all()
        user_assumptions = [
            row
            for row in assumption_rows
            if (row.provenance or "").upper() != "TEMPLATE"
            and len((strip_idea_template_placeholder(row.assumption_text) or "").strip()) >= 10
        ]
        falsifiable_assumption_count = len(user_assumptions)
        if falsifiable_assumption_count == 0 and pulse.get("falsification_criteria_defined") is True:
            falsifiable_assumption_count = 1
        tested_assumption_count = sum(
            1 for row in assumption_rows if (row.status or "").upper() in {"TESTED", "VALIDATED", "INVALIDATED"}
        )
        validated_assumption_count = sum(
            1 for row in assumption_rows if (row.status or "").upper() == "VALIDATED"
        )

        v_problem = strip_idea_template_placeholder(venture.problem_statement) if venture else None
        v_target = strip_idea_template_placeholder(venture.target_user_hypothesis) if venture else None
        v_vp = strip_idea_template_placeholder(venture.value_proposition) if venture else None
        v_clarified = strip_idea_template_placeholder(venture.idea_clarified) if venture else None
        v_raw = strip_idea_template_placeholder(venture.idea_raw) if venture else None
        has_live_venture_concept = bool(
            venture is not None
            and (
                v_problem
                or v_target
                or v_vp
                or v_clarified
                or (venture.status or "").upper() in {"CLARIFIED", "VALIDATED", "TESTING", "OPERATIONAL"}
            )
        )
        pulse_idea_keys = (
            "idea_clarity_provenance",
            "user_customer_payer_same",
            "falsification_criteria_defined",
            "has_spoken_to_users",
            "value_prop_clear",
            "first_use_case_defined",
        )
        has_pulse_idea_fields = any(pulse.get(k) is not None for k in pulse_idea_keys)

        base_level = frp.idea_clarity_level if (frp and isinstance(frp.idea_clarity_level, int)) else None
        base_score = frp.idea_clarity_score if (frp and isinstance(frp.idea_clarity_score, int)) else None

        spoken_to_users = pulse.get("has_spoken_to_users")
        if has_live_venture_concept:
            reconciled = reconcile_idea_clarity(
                problem_defined=None,
                target_user_specific=None,
                idea_description=v_clarified or v_raw,
                problem_description=v_problem,
                target_user_description=v_target,
                value_proposition=v_vp,
                value_prop_clear=pulse.get("value_prop_clear"),
                idea_is_just_features=None,
                user_customer_payer_same=pulse.get("user_customer_payer_same"),
                first_use_case=None,
                first_use_case_defined=pulse.get("first_use_case_defined"),
                falsification_criteria=None,
                falsification_criteria_defined=pulse.get("falsification_criteria_defined"),
                has_spoken_to_users=spoken_to_users,
                direct_evidence_count=direct_evidence_count,
                falsifiable_assumption_count=falsifiable_assumption_count,
            )
            dim = Phase1RuleEngine().evaluate_idea_clarity(
                problem_defined=bool(reconciled["problem_defined"]),
                target_user_specific=bool(reconciled["target_user_specific"]),
                value_prop_clear=reconciled["value_prop_clear"],
                idea_is_just_features=reconciled["idea_is_just_features"],
                user_customer_payer_same=reconciled["user_customer_payer_same"],
                first_use_case_defined=reconciled["first_use_case_defined"],
                falsification_criteria_defined=reconciled["falsification_criteria_defined"],
                has_spoken_to_users=reconciled["has_spoken_to_users"],
                direct_evidence_count=direct_evidence_count,
            )
            status_level: Optional[int] = int(dim.level)
            score: Optional[int] = int(dim.score)
            provenance = reconciled["provenance"]
            provenance_label = reconciled["provenance_label"]
            blockers = [b.get("type") if isinstance(b, dict) else b for b in dim.blockers]
            warnings = [w.get("type") if isinstance(w, dict) else w for w in dim.warnings]
            has_live_signal = True
        elif has_pulse_idea_fields and base_level is not None and base_level < LEVEL_SOFT_BLOCK:
            reconciled = reconcile_idea_clarity(
                problem_defined=True,
                target_user_specific=True,
                value_prop_clear=pulse.get("value_prop_clear"),
                user_customer_payer_same=pulse.get("user_customer_payer_same"),
                first_use_case_defined=pulse.get("first_use_case_defined"),
                falsification_criteria_defined=pulse.get("falsification_criteria_defined"),
                has_spoken_to_users=spoken_to_users,
                direct_evidence_count=direct_evidence_count,
                falsifiable_assumption_count=falsifiable_assumption_count,
            )
            dim = Phase1RuleEngine().evaluate_idea_clarity(
                problem_defined=bool(reconciled["problem_defined"]),
                target_user_specific=bool(reconciled["target_user_specific"]),
                value_prop_clear=reconciled["value_prop_clear"],
                idea_is_just_features=reconciled["idea_is_just_features"],
                user_customer_payer_same=reconciled["user_customer_payer_same"],
                first_use_case_defined=reconciled["first_use_case_defined"],
                falsification_criteria_defined=reconciled["falsification_criteria_defined"],
                has_spoken_to_users=reconciled["has_spoken_to_users"],
                direct_evidence_count=direct_evidence_count,
            )
            status_level = int(dim.level)
            score = int(dim.score)
            provenance = reconciled["provenance"]
            provenance_label = reconciled["provenance_label"]
            blockers = [b.get("type") if isinstance(b, dict) else b for b in dim.blockers]
            warnings = [w.get("type") if isinstance(w, dict) else w for w in dim.warnings]
            has_live_signal = True
        elif has_pulse_idea_fields or churn_warning:
            reconciled = reconcile_idea_clarity(
                problem_defined=base_level is not None and base_level < LEVEL_HARD_BLOCK,
                target_user_specific=base_level is not None and base_level < LEVEL_HARD_BLOCK,
                value_prop_clear=pulse.get("value_prop_clear"),
                idea_is_just_features=True if base_level == LEVEL_SOFT_BLOCK else None,
                user_customer_payer_same=pulse.get("user_customer_payer_same"),
                first_use_case_defined=pulse.get("first_use_case_defined"),
                falsification_criteria_defined=pulse.get("falsification_criteria_defined"),
                has_spoken_to_users=spoken_to_users,
                direct_evidence_count=direct_evidence_count,
                falsifiable_assumption_count=falsifiable_assumption_count,
            )
            status_level = base_level
            score = base_score
            provenance = pulse.get("idea_clarity_provenance") or reconciled["provenance"]
            provenance_label = IDEA_PROVENANCE_LABELS.get(provenance, reconciled["provenance_label"])
            blockers = []
            warnings = []
            has_live_signal = bool(has_pulse_idea_fields or churn_warning)
        else:
            reconciled = {
                "problem_defined": None if base_level is None else base_level < LEVEL_HARD_BLOCK,
                "target_user_specific": None if base_level is None else base_level < LEVEL_HARD_BLOCK,
                "value_prop_clear": None,
                "idea_is_just_features": None,
                "user_customer_payer_same": None,
                "first_use_case_defined": False,
                "falsification_criteria_defined": False,
                "has_spoken_to_users": None,
                "broad_target_detected": False,
                "feature_only_detected": False,
                "provenance": IDEA_PROVENANCE_V0,
                "provenance_label": IDEA_PROVENANCE_LABELS[IDEA_PROVENANCE_V0],
            }
            status_level = base_level
            score = base_score
            provenance = IDEA_PROVENANCE_V3 if (direct_evidence_count >= 2 and base_level == LEVEL_HEALTHY) else IDEA_PROVENANCE_V0
            provenance_label = IDEA_PROVENANCE_LABELS[provenance]
            blockers = []
            warnings = []
            has_live_signal = False

        if churn_warning:
            has_live_signal = True
            if "IDEA_CHURN_WITHOUT_EVIDENCE" not in warnings:
                warnings.append("IDEA_CHURN_WITHOUT_EVIDENCE")
            if status_level is None or status_level < LEVEL_WARNING:
                status_level = LEVEL_WARNING
            score = min(score, 58) if score is not None else 55

        return {
            "has_live_signal": has_live_signal,
            "has_live_venture_concept": has_live_venture_concept,
            "score": score,
            "status_level": status_level,
            "status_label": readiness_status_label(status_level),
            "provenance": provenance,
            "provenance_label": provenance_label,
            "direct_evidence_count": direct_evidence_count,
            "interview_count": interview_count,
            "pivot_count": pivot_count,
            "churn_warning": churn_warning,
            "falsifiable_assumption_count": falsifiable_assumption_count,
            "tested_assumption_count": tested_assumption_count,
            "validated_assumption_count": validated_assumption_count,
            "problem_defined": reconciled["problem_defined"],
            "target_user_specific": reconciled["target_user_specific"],
            "value_prop_clear": reconciled["value_prop_clear"],
            "idea_is_just_features": reconciled["idea_is_just_features"],
            "user_customer_payer_same": reconciled["user_customer_payer_same"],
            "first_use_case_defined": reconciled["first_use_case_defined"],
            "falsification_criteria_defined": reconciled["falsification_criteria_defined"],
            "has_spoken_to_users": reconciled["has_spoken_to_users"],
            "broad_target_detected": reconciled["broad_target_detected"],
            "feature_only_detected": reconciled["feature_only_detected"],
            "blockers": blockers,
            "warnings": warnings,
        }

    def evaluate_gate_sustainment_blockers(
        self,
        user_id: int,
        venture_id: Optional[int],
        phase_order: int,
        now: Optional[datetime] = None,
    ) -> Optional[Dict[str, Any]]:
        """Return hard-block details if longitudinal human drift invalidates Phase 4-7 gating.

        Returns None when no FounderReadinessProfile exists so isolated phase-gate unit
        tests without Phase 1 records remain unaffected.
        """
        if phase_order < 4:
            return None

        current_time = _naive_utc(now)
        frp: Optional[FounderReadinessProfile] = (
            FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True)
            .order_by(FounderReadinessProfile.id.desc())
            .first()
        )
        if frp is None:
            return None

        macro = frp.macro_dimension_assessments or {}
        pulse = macro.get("_enablement_pulse") if isinstance(macro.get("_enablement_pulse"), dict) else {}
        baseline_at = (
            _parse_iso(pulse.get("recorded_at"))
            or (_naive_utc(frp.created_at) if frp.created_at else current_time)
        )
        age_days = max(0.0, (current_time - baseline_at).total_seconds() / 86400.0)
        ledger_audit = self._audit_financial_ledger(user_id)
        runway = self._compute_runway_state(frp, pulse, current_time, ledger_audit=ledger_audit)

        reasons: List[str] = []
        unlocks: List[str] = []

        if (
            runway.get("ledger_contradiction")
            and runway.get("ledger_implied_runway_months") is not None
            and runway["ledger_implied_runway_months"] < 1.0
        ):
            reasons.append(
                f"Actual Financial Records imply {runway['ledger_implied_runway_months']:.1f}m runway (< 1m safe threshold)."
            )
            unlocks.append(
                "Reconcile actual Financial Records and confirm 3+ months unencumbered buffer in your Capability Pulse."
            )
        if (
            runway["income_stable"] is False
            and (
                runway.get("high_debt") is True
                or (
                    isinstance(runway.get("debt_pressure_level"), int)
                    and not isinstance(runway.get("debt_pressure_level"), bool)
                    and runway["debt_pressure_level"] >= 4
                )
            )
            and runway.get("has_dependants") is True
        ):
            reasons.append("High debt pressure with dependants and unstable income requires financial stabilization first.")
            unlocks.append("Stabilize household income or reduce debt service pressure before advancing.")

        if pulse.get("active_visa_work_bar"):
            reasons.append("Active visa/work authorization bar prevents venture execution.")
            unlocks.append("Confirm lawful work authorization via immigration counsel and update your Capability Pulse.")
        if pulse.get("kyc_or_disqualification_bar"):
            reasons.append("Banking KYB or director-disqualification constraint is unresolved.")
            unlocks.append("Clear legal/KYB fiduciary eligibility before advancing.")
        if pulse.get("university_or_grant_ip_risk"):
            reasons.append("Potential university, grant, or employer IP encumbrance is unresolved.")
            unlocks.append("Obtain written IP clearance and update your Capability Pulse.")

        if (
            not runway["income_stable"]
            and runway["days_elapsed"] >= _BURNDOWN_GATE_DAYS
            and runway["effective_months"] is not None
            and runway["effective_months"] < 1.0
        ):
            reasons.append(
                "Elapsed time has depleted estimated unencumbered financial runway below 1 month."
            )
            unlocks.append(
                "Complete a 60-second Capability Pulse confirming stabilized income or 3+ months unencumbered runway."
            )

        if age_days > _READINESS_STALE_MAX_DAYS:
            reasons.append(
                f"Human readiness profile expired ({int(age_days)} days old; 90-day refresh required)."
            )
            unlocks.append("Submit a 60-second Capability Pulse to refresh your readiness status.")

        declared_cofounders = int(pulse.get("cofounder_count") or 1)
        if declared_cofounders > 1:
            if pulse.get("ip_assigned_all_contributors") is False:
                reasons.append("Multi-founder venture is missing IP assignment across all contributors.")
                unlocks.append("Execute written IP assignments across co-founders and update your Capability Pulse.")
            if phase_order >= 6 and pulse.get("vesting_cliff_agreed") is False:
                reasons.append("Multi-founder venture lacks a 4-year reverse vesting / 1-year cliff agreement.")
                unlocks.append("Confirm co-founder vesting and cliff terms before Business Development or Scaling.")

        if not reasons:
            return None

        return {
            "reason": " ".join(reasons),
            "unlock_conditions": unlocks,
        }

    def apply_pulse(
        self,
        user_id: int,
        payload: Dict[str, Any],
        now: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Validate and persist a 60-second longitudinal Capability Pulse."""
        if not isinstance(payload, dict):
            raise ValueError("Capability pulse payload must be a JSON object")

        current_time = _naive_utc(now)
        prev: Optional[FounderReadinessProfile] = (
            FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True)
            .order_by(FounderReadinessProfile.id.desc())
            .first()
        )
        prev_macro = dict(prev.macro_dimension_assessments or {}) if prev else {}
        prev_pulse = dict(prev_macro.get("_enablement_pulse") or {})

        has_cashflow_keys = any(
            k in payload for k in ("liquid_savings", "monthly_essential_burn", "monthly_outside_income")
        )
        clear_prev_cashflow = "financial_runway_months" in payload and not has_cashflow_keys
        both_cashflow_core = "liquid_savings" in payload and "monthly_essential_burn" in payload

        def _opt_non_neg_float(key: str, maximum: float = 100_000_000.0) -> Optional[float]:
            if key in payload:
                val = payload[key]
                return _bounded_float(val, key, 0.0, maximum) if val is not None else None
            if clear_prev_cashflow and key in ("liquid_savings", "monthly_essential_burn", "monthly_outside_income"):
                return None
            if both_cashflow_core and key == "monthly_outside_income":
                return None
            prev_val = prev_pulse.get(key)
            return _bounded_float(prev_val, key, 0.0, maximum) if prev_val is not None else None

        liquid_savings = _opt_non_neg_float("liquid_savings")
        monthly_essential_burn = _opt_non_neg_float("monthly_essential_burn")
        monthly_outside_income = _opt_non_neg_float("monthly_outside_income")
        venture_experiment_budget = _opt_non_neg_float("venture_experiment_budget")

        debt_raw = payload["debt_pressure_level"] if "debt_pressure_level" in payload else prev_pulse.get("debt_pressure_level")
        debt_pressure_level = (
            _bounded_int(debt_raw, "debt_pressure_level", 0, 5)
            if debt_raw is not None
            else None
        )
        has_dependants_raw = payload["has_dependants"] if "has_dependants" in payload else prev_pulse.get("has_dependants")
        has_dependants = (
            _strict_bool(has_dependants_raw, "has_dependants")
            if has_dependants_raw is not None
            else None
        )
        high_debt_raw = payload["high_debt"] if "high_debt" in payload else prev_pulse.get("high_debt")
        high_debt = (
            _strict_bool(high_debt_raw, "high_debt")
            if high_debt_raw is not None
            else (debt_pressure_level >= 4 if debt_pressure_level is not None else None)
        )

        raw_cap = payload.get("venture_capital_intensity", prev_pulse.get("venture_capital_intensity"))
        if raw_cap is not None and (not isinstance(raw_cap, str) or raw_cap.strip().upper() not in {"LOW", "MEDIUM", "HIGH", "HARDWARE", "REGULATED", "INVENTORY"}):
            raise ValueError("venture_capital_intensity must be LOW, MEDIUM, HIGH, HARDWARE, REGULATED, or INVENTORY")
        active_venture = (
            VentureRecord.query.filter_by(user_id=user_id, is_active=True)
            .order_by(VentureRecord.id.desc())
            .first()
        )
        venture_capital_intensity = (
            raw_cap.strip().upper()
            if isinstance(raw_cap, str) and raw_cap.strip()
            else self._detect_venture_capital_intensity(active_venture, prev_pulse)
        )

        raw_runway_arg = payload.get("financial_runway_months")
        explicit_or_prev_runway = _bounded_float(
            raw_runway_arg if raw_runway_arg is not None else prev_pulse.get("financial_runway_months", 6.0),
            "financial_runway_months",
            0.0,
            120.0,
        )
        cashflow_reconciliation = reconcile_financial_cashflow(
            runway_months=_bounded_float(raw_runway_arg, "financial_runway_months", 0.0, 120.0) if raw_runway_arg is not None else None,
            liquid_savings=liquid_savings,
            monthly_essential_burn=monthly_essential_burn,
            monthly_outside_income=monthly_outside_income,
        )
        runway_months = (
            float(cashflow_reconciliation["resolved_runway_months"])
            if cashflow_reconciliation["provenance"] == "V1_CASHFLOW_CALCULATED"
            else explicit_or_prev_runway
        )
        encumbered_share = _bounded_float(
            payload.get("encumbered_runway_share", prev_pulse.get("encumbered_runway_share", 0.0)),
            "encumbered_runway_share",
            0.0,
            0.95,
        )
        income_stable = _strict_bool(
            payload.get("income_stable", prev_pulse.get("income_stable", False)),
            "income_stable",
        )
        weekly_hours = _bounded_float(
            payload.get("weekly_available_hours", prev_pulse.get("weekly_available_hours", 12.0)),
            "weekly_available_hours",
            0.0,
            112.0,
        )
        stress_level = _bounded_int(
            payload.get("stress_level", prev_pulse.get("stress_level", 2)),
            "stress_level",
            0,
            5,
        )
        energy_level = _bounded_int(
            payload.get("energy_level", prev_pulse.get("energy_level", 3)),
            "energy_level",
            0,
            5,
        )
        concurrent_disruptions = _bounded_int(
            payload.get("concurrent_life_disruptions", prev_pulse.get("concurrent_life_disruptions", 0)),
            "concurrent_life_disruptions",
            0,
            10,
        )

        reemployment_raw = payload["reemployment_months"] if "reemployment_months" in payload else prev_pulse.get("reemployment_months")
        reemployment_months = (
            _bounded_float(reemployment_raw, "reemployment_months", 0.0, 60.0)
            if reemployment_raw is not None
            else None
        )
        effective_reemployment = (
            reemployment_months if reemployment_months is not None else DEFAULT_REEMPLOYMENT_PARACHUTE_MONTHS
        )

        benefit_cliff_risk = _strict_bool(
            payload.get("benefit_cliff_risk", prev_pulse.get("benefit_cliff_risk", False)),
            "benefit_cliff_risk",
        )
        healthcare_continuity_risk = _strict_bool(
            payload.get("healthcare_continuity_risk", prev_pulse.get("healthcare_continuity_risk", False)),
            "healthcare_continuity_risk",
        )
        caregiving_without_backup = _strict_bool(
            payload.get("caregiving_without_backup", prev_pulse.get("caregiving_without_backup", False)),
            "caregiving_without_backup",
        )
        active_visa_work_bar = _strict_bool(
            payload.get("active_visa_work_bar", prev_pulse.get("active_visa_work_bar", False)),
            "active_visa_work_bar",
        )
        kyc_or_disqualification_bar = _strict_bool(
            payload.get("kyc_or_disqualification_bar", prev_pulse.get("kyc_or_disqualification_bar", False)),
            "kyc_or_disqualification_bar",
        )
        non_solicitation_risk = _strict_bool(
            payload.get("non_solicitation_risk", prev_pulse.get("non_solicitation_risk", False)),
            "non_solicitation_risk",
        )
        university_or_grant_ip_risk = _strict_bool(
            payload.get("university_or_grant_ip_risk", prev_pulse.get("university_or_grant_ip_risk", False)),
            "university_or_grant_ip_risk",
        )
        cofounder_count = _bounded_int(
            payload.get("cofounder_count", prev_pulse.get("cofounder_count", 1)),
            "cofounder_count",
            1,
            20,
        )
        vesting_cliff_agreed = _strict_bool(
            payload.get("vesting_cliff_agreed", prev_pulse.get("vesting_cliff_agreed", True)),
            "vesting_cliff_agreed",
        )
        ip_assigned_all_contributors = _strict_bool(
            payload.get("ip_assigned_all_contributors", prev_pulse.get("ip_assigned_all_contributors", True)),
            "ip_assigned_all_contributors",
        )
        deadlock_mechanism_defined = _strict_bool(
            payload.get("deadlock_mechanism_defined", prev_pulse.get("deadlock_mechanism_defined", True)),
            "deadlock_mechanism_defined",
        )
        solo_continuity_runbook_ready = _strict_bool(
            payload.get("solo_continuity_runbook_ready", prev_pulse.get("solo_continuity_runbook_ready", True)),
            "solo_continuity_runbook_ready",
        )
        paying_customers_exist = _strict_bool(
            payload.get("paying_customers_exist", prev_pulse.get("paying_customers_exist", False)),
            "paying_customers_exist",
        )
        if "user_customer_payer_same" in payload and payload.get("user_customer_payer_same") is not None:
            user_customer_payer_same = _strict_bool(
                payload["user_customer_payer_same"],
                "user_customer_payer_same",
            )
        else:
            user_customer_payer_same = prev_pulse.get("user_customer_payer_same")

        if "falsification_criteria_defined" in payload and payload.get("falsification_criteria_defined") is not None:
            falsification_criteria_defined = _strict_bool(
                payload["falsification_criteria_defined"],
                "falsification_criteria_defined",
            )
        else:
            falsification_criteria_defined = prev_pulse.get("falsification_criteria_defined")

        pulse_record = {
            "recorded_at": current_time.isoformat(),
            "financial_runway_months": runway_months,
            "encumbered_runway_share": encumbered_share,
            "income_stable": income_stable,
            "liquid_savings": liquid_savings,
            "monthly_essential_burn": monthly_essential_burn,
            "monthly_outside_income": monthly_outside_income,
            "venture_experiment_budget": venture_experiment_budget,
            "debt_pressure_level": debt_pressure_level,
            "has_dependants": has_dependants,
            "high_debt": high_debt,
            "venture_capital_intensity": venture_capital_intensity,
            "weekly_available_hours": weekly_hours,
            "stress_level": stress_level,
            "energy_level": energy_level,
            "concurrent_life_disruptions": concurrent_disruptions,
            "reemployment_months": reemployment_months,
            "benefit_cliff_risk": benefit_cliff_risk,
            "healthcare_continuity_risk": healthcare_continuity_risk,
            "caregiving_without_backup": caregiving_without_backup,
            "active_visa_work_bar": active_visa_work_bar,
            "kyc_or_disqualification_bar": kyc_or_disqualification_bar,
            "non_solicitation_risk": non_solicitation_risk,
            "university_or_grant_ip_risk": university_or_grant_ip_risk,
            "cofounder_count": cofounder_count,
            "vesting_cliff_agreed": vesting_cliff_agreed,
            "ip_assigned_all_contributors": ip_assigned_all_contributors,
            "deadlock_mechanism_defined": deadlock_mechanism_defined,
            "solo_continuity_runbook_ready": solo_continuity_runbook_ready,
            "paying_customers_exist": paying_customers_exist,
        }
        if user_customer_payer_same is not None:
            pulse_record["user_customer_payer_same"] = user_customer_payer_same
        if falsification_criteria_defined is not None:
            pulse_record["falsification_criteria_defined"] = falsification_criteria_defined
        for _keep_idea_key in (
            "has_spoken_to_users",
            "value_prop_clear",
            "first_use_case_defined",
            "idea_clarity_provenance",
        ):
            if prev_pulse.get(_keep_idea_key) is not None:
                pulse_record[_keep_idea_key] = prev_pulse[_keep_idea_key]
        updated_macro = dict(prev_macro)
        updated_macro["_enablement_pulse"] = pulse_record

        prior_blocker_types = {
            b.get("type")
            for b in (prev.get_active_blockers() if prev else [])
            if isinstance(b, dict)
        }
        preserved_non_compete = (
            _strict_bool(payload["has_non_compete"], "has_non_compete")
            if "has_non_compete" in payload
            else (
                "NON_COMPETE_SOFT_BLOCK" in prior_blocker_types
                or bool(prev_pulse.get("has_non_compete", False))
            )
        )
        preserved_employer_ip = (
            _strict_bool(payload["employer_ip_risk"], "employer_ip_risk")
            if "employer_ip_risk" in payload
            else (
                "EMPLOYER_IP_HARD_BLOCK" in prior_blocker_types
                or bool(prev_pulse.get("employer_ip_risk", False))
            )
        )

        pulse_record["has_non_compete"] = preserved_non_compete
        pulse_record["employer_ip_risk"] = preserved_employer_ip

        chaos_list = [f"life_disruption_{i + 1}" for i in range(concurrent_disruptions)]
        engine_responses = {
            "financial_runway_months": runway_months,
            "encumbered_runway_share": encumbered_share,
            "liquid_savings": liquid_savings,
            "monthly_essential_burn": monthly_essential_burn,
            "monthly_outside_income": monthly_outside_income,
            "venture_experiment_budget": venture_experiment_budget,
            "debt_pressure_level": debt_pressure_level,
            "has_dependants": has_dependants,
            "high_debt": high_debt,
            "venture_capital_intensity": venture_capital_intensity,
            "benefit_cliff_risk": benefit_cliff_risk,
            "healthcare_continuity_risk": healthcare_continuity_risk,
            "reemployment_months": effective_reemployment,
            "income_stable": income_stable,
            "weekly_available_hours": weekly_hours,
            "paying_customers_exist": paying_customers_exist,
            "stress_level": stress_level,
            "burnout_signals": [],
            "life_chaos_signals": chaos_list,
            "caregiving_without_backup": caregiving_without_backup,
            "motivation_type": "MIXED",
            "problem_defined": True,
            "target_user_specific": True,
            "has_non_compete": preserved_non_compete,
            "non_compete_in_same_area": preserved_non_compete,
            "employer_ip_risk": preserved_employer_ip,
            "non_solicitation_risk": non_solicitation_risk,
            "university_or_grant_ip_risk": university_or_grant_ip_risk,
            "kyc_or_disqualification_bar": kyc_or_disqualification_bar,
            "immigration_restriction": active_visa_work_bar,
            "illegal_venture": False,
            "energy_level": energy_level,
            "cofounder_count": cofounder_count,
            "vesting_cliff_agreed": vesting_cliff_agreed,
            "ip_assigned_all_contributors": ip_assigned_all_contributors,
            "deadlock_mechanism_defined": deadlock_mechanism_defined,
        }
        clean_macro_for_composite = {
            k: v for k, v in prev_macro.items() if k != "_enablement_pulse"
        }
        eval_result = Phase1RuleEngine().evaluate_all(
            engine_responses,
            macro_dimension_assessments=clean_macro_for_composite,
        )

        # Preserve previously measured Phase 1-4 dimensions if an earlier profile exists
        def _keep(attr_prefix: str, evaluated_dim=None):
            if evaluated_dim is not None:
                return evaluated_dim.score, evaluated_dim.level
            if prev is not None:
                return getattr(prev, f"{attr_prefix}_score"), getattr(prev, f"{attr_prefix}_level")
            return None, None

        fin_s, fin_l = eval_result.financial.score, eval_result.financial.level
        time_s, time_l = eval_result.time_capacity.score, eval_result.time_capacity.level
        stab_s, stab_l = eval_result.personal_stability.score, eval_result.personal_stability.level
        legal_s, legal_l = eval_result.legal_employment.score, eval_result.legal_employment.level
        health_s, health_l = eval_result.health_energy.score, eval_result.health_energy.level
        mot_s, mot_l = _keep("motivation_quality", None if prev else eval_result.motivation_quality)
        skill_s, skill_l = _keep("skills_experience")
        fidea_s, fidea_l = _keep("founder_idea_fit")
        fmkt_s, fmkt_l = _keep("founder_market_fit")
        idea_s, idea_l = _keep("idea_clarity", None if prev else eval_result.idea_clarity)
        live_idea = self._audit_idea_clarity(
            user_id,
            prev,
            VentureRecord.query.filter_by(user_id=user_id, is_active=True)
            .order_by(VentureRecord.id.desc())
            .first(),
            EvidenceLedgerEntry.query.filter_by(user_id=user_id).all(),
            pulse_record,
        )
        if live_idea.get("has_live_signal") and live_idea.get("status_level") is not None:
            if live_idea.get("score") is not None:
                idea_s = int(live_idea["score"])
            idea_l = int(live_idea["status_level"])
        mkt_s, mkt_l = _keep("market_validity")
        bm_s, bm_l = _keep("business_model")
        net_s, net_l = _keep("network_mentorship")

        overall_levels = [
            lvl
            for lvl in (
                fin_l, time_l, stab_l, legal_l, health_l,
                mot_l, skill_l, fidea_l, fmkt_l, idea_l, mkt_l, bm_l, net_l,
            )
            if isinstance(lvl, int) and not isinstance(lvl, bool)
        ]
        overall_level = max(overall_levels, default=eval_result.overall_level)

        next_raw_ai = dict(prev.raw_ai_analysis) if (prev and isinstance(prev.raw_ai_analysis, dict)) else {}
        if (
            "venture_tree_context" not in next_raw_ai
            and active_venture is not None
            and isinstance(active_venture.assumptions, dict)
            and isinstance(active_venture.assumptions.get("venture_tree_context"), dict)
        ):
            next_raw_ai["venture_tree_context"] = dict(active_venture.assumptions["venture_tree_context"])
        next_raw_ai["runway_snapshot"] = {
            "runway_months": runway_months,
            "has_income": income_stable,
            "income_stable": income_stable,
            "encumbered_runway_share": encumbered_share,
            "liquid_savings": liquid_savings,
            "monthly_essential_burn": monthly_essential_burn,
            "monthly_outside_income": monthly_outside_income,
            "venture_experiment_budget": venture_experiment_budget,
            "debt_pressure_level": debt_pressure_level,
            "has_dependants": has_dependants,
            "high_debt": high_debt,
            "reemployment_months": reemployment_months,
            "venture_capital_intensity": venture_capital_intensity,
            "updated_at": current_time.isoformat(),
        }

        FounderReadinessProfile.create_latest(
            user_id,
            financial_readiness_score=fin_s,
            financial_readiness_level=fin_l,
            time_capacity_score=time_s,
            time_capacity_level=time_l,
            personal_stability_score=stab_s,
            personal_stability_level=stab_l,
            motivation_quality_score=mot_s,
            motivation_quality_level=mot_l,
            skills_experience_score=skill_s,
            skills_experience_level=skill_l,
            founder_idea_fit_score=fidea_s,
            founder_idea_fit_level=fidea_l,
            founder_market_fit_score=fmkt_s,
            founder_market_fit_level=fmkt_l,
            idea_clarity_score=idea_s,
            idea_clarity_level=idea_l,
            market_validity_score=mkt_s,
            market_validity_level=mkt_l,
            business_model_score=bm_s,
            business_model_level=bm_l,
            legal_employment_score=legal_s,
            legal_employment_level=legal_l,
            health_energy_score=health_s,
            health_energy_level=health_l,
            network_mentorship_score=net_s,
            network_mentorship_level=net_l,
            overall_readiness_level=overall_level,
            recommended_route=eval_result.recommended_route,
            founder_type=prev.founder_type if prev else None,
            active_blockers=eval_result.active_blockers,
            compensation_rules_applied=eval_result.compensation_rules,
            macro_dimension_assessments=updated_macro,
            ai_narrative=prev.ai_narrative if prev else None,
            ai_confidence=prev.ai_confidence if prev else "LOW",
            raw_ai_analysis=next_raw_ai,
            burnout_signal=eval_result.burnout_signal,
            overload_signal=eval_result.overload_signal,
            detected_scenario=eval_result.detected_scenario or (prev.detected_scenario if prev else None),
            created_at=current_time,
            updated_at=current_time,
        )

        # Log bounded pulse event on active VentureRecord when one exists
        if active_venture is not None:
            pulse_entry = {
                "type": "ENABLEMENT_PULSE",
                "timestamp": current_time.isoformat(),
                "effective_runway_months": round(runway_months * (1.0 - encumbered_share), 2),
                "income_stable": income_stable,
                "weekly_available_hours": weekly_hours,
                "cofounder_count": cofounder_count,
            }
            if isinstance(active_venture.assumptions, dict):
                updated_assumptions = dict(active_venture.assumptions)
                pulses = [
                    e for e in (updated_assumptions.get("enablement_pulses") or [])
                    if isinstance(e, dict) and e.get("type") == "ENABLEMENT_PULSE"
                ]
                pulses.append(pulse_entry)
                updated_assumptions["enablement_pulses"] = pulses[-20:]
                active_venture.assumptions = updated_assumptions
            else:
                existing = list(active_venture.assumptions) if isinstance(active_venture.assumptions, list) else []
                non_pulses = [
                    e for e in existing
                    if not (isinstance(e, dict) and e.get("type") == "ENABLEMENT_PULSE")
                ]
                pulses = [
                    e for e in existing
                    if isinstance(e, dict) and e.get("type") == "ENABLEMENT_PULSE"
                ]
                pulses.append(pulse_entry)
                active_venture.assumptions = non_pulses + pulses[-20:]

        db.session.commit()
        return self.evaluate_health(user_id, venture_id=active_venture.id if active_venture else None, now=current_time)
