"""Unified Reality-Check Engine (`[FEAT-VB-04]` / `#228`, `#245`, `#246`).

Orchestrates:
  - `MathRealityCheckService` (pure Decimal unit economics, burn/runway, TAM/SAM/SOM,
    capacity, VAT, Stichting/ANBI, FinancialRecord consistency)
  - `DerivedFormulaEngine` (all 9 CKPG formulas + FX_TAM_SAM_SOM_REALITY + FX_STICHTING_ANBI_ALLOCATION)
  - `ContradictionDetector` (all 14 qualitative + quantitative contradiction rules)

Reads across all 44 `VentureComponentRecord` components, `FinancialRecord`,
`MarketContext`, `FounderReadinessProfile`, `VentureRecord`, and assessment stages.
Zero LLM calls, zero credit cost (`credit_cost: 0`).
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
import logging
from typing import Any, Dict, Iterable, List, Optional, Tuple

from src.data.venture_component_specs import VENTURE_COMPONENT_SPECS
from src.services.contradiction_detector import (
    CONTRADICTION_LEVEL_HARD,
    ContradictionDetector,
)
from src.services.derived_formula_engine import DerivedFormulaEngine
from src.services.math_reality_check import MathRealityCheckService

logger = logging.getLogger(__name__)

_CANONICAL_COMPONENT_IDS = tuple(spec[0] for spec in VENTURE_COMPONENT_SPECS)

_KNOWN_NUMERIC_OR_CONFIG_KEYS = frozenset({
    "arpu_eur", "arpu", "arpu_monthly_revenue_per_customer_eur",
    "price_per_unit", "variable_cost_per_unit", "monthly_fixed_cost",
    "monthly_fixed_costs_eur", "monthly_variable_costs_eur", "monthly_sales_units",
    "monthly_unit_volume", "monthly_revenue_eur", "monthly_cash_receipts",
    "monthly_cash_payments", "opening_cash", "cash_reserve_eur",
    "current_cash_reserve_eur", "liquid_savings", "starting_cash_available",
    "monthly_essential_burn", "monthly_outside_income", "income_stable",
    "declared_runway_months", "financial_runway_months", "runway_months",
    "cac_eur", "cac", "estimated_cac", "actual_cac", "cac_acquisition_cost_eur",
    "ltv_eur", "estimated_ltv", "actual_ltv",
    "gross_margin_pct", "gross_margin_percent", "gross_margin_ratio", "gross_margin",
    "monthly_churn_pct", "monthly_churn_rate_percent", "monthly_churn_ratio", "monthly_churn", "churn_rate", "churn", "churn_pct",
    "year_1_revenue", "year_1_costs",
    "tam_eur", "sam_eur", "som_eur", "stated_som_eur", "target_som_eur",
    "reachable_accounts", "reachable_customers",
    "conversion_rate", "conversion_rate_pct", "expected_conversion_rate", "expected_conversion_pct",
    "acv_eur", "acv", "annual_contract_value",
    "weekly_available_hours", "weekly_hours", "planned_weekly_outbound_count",
    "weekly_outbound_touches", "weekly_sales_calls", "hours_per_outbound_touch",
    "active_customers", "planned_active_customers", "delivery_hours_per_customer_week",
    "venture_goal_type",
    "price_excl_vat", "price_incl_vat", "vat_rate_pct", "btw_rate_pct",
    "revenue_includes_vat", "costs_include_vat",
    "entity_track", "legal_form", "venture_type",
    "public_benefit_spend_eur", "algemeen_nut_spend_eur",
    "admin_overhead_eur", "management_overhead_eur", "fundraising_cost_eur",
    "total_budget_eur", "annual_budget_eur",
    "dividend_distribution_eur", "profit_distribution_pct",
    "distributes_dividends", "has_equity_shareholders",
    "board_member_count", "bestuur_member_count",
    "risk_tolerance", "intend_to_quit_job", "intend_to_take_loan",
    "venture_risk_level", "intend_paid_development",
    "motivation_type", "funding_model_preference",
    "has_spoken_to_users", "has_validated", "domain_skill_level",
    "problem_real_for_others", "idea_based_on_own_frustration",
    "paying_customers_exist", "planning_major_pivot",
    "cofounder_count", "cofounder_vesting_agreed", "equal_equity_split",
    "intend_to_incorporate", "intend_to_accept_investment",
    "benefit_cliff_risk", "intend_public_launch", "status_avoidance",
    "reference_date",
})


def _extract_dict_fields(mapping: Any, target: Dict[str, Any]) -> None:
    if not isinstance(mapping, dict):
        return
    for key, val in mapping.items():
        if key in _KNOWN_NUMERIC_OR_CONFIG_KEYS and val not in (None, ""):
            if key not in target or target[key] in (None, ""):
                target[key] = val
        elif isinstance(val, dict):
            _extract_dict_fields(val, target)


def _extract_component_record_fields(record: Any) -> Tuple[Optional[str], Dict[str, Any]]:
    """Extract canonical inputs/financial_effects/metrics from a VentureComponentRecord or dict."""
    extracted: Dict[str, Any] = {}
    if isinstance(record, dict):
        comp_id = record.get("component_id")
        for sec in ("inputs", "outputs", "financial_effects"):
            _extract_dict_fields(record.get(sec), extracted)
        metrics = record.get("metrics") or []
    else:
        comp_id = getattr(record, "component_id", None)
        get_sec = getattr(record, "get_section", None)
        if callable(get_sec):
            for sec in ("inputs", "outputs", "financial_effects"):
                _extract_dict_fields(get_sec(sec, {}), extracted)
            metrics = get_sec("metrics", [])
        else:
            metrics = []

    if isinstance(metrics, list):
        for item in metrics:
            if isinstance(item, dict):
                m_key = item.get("key") or item.get("name") or item.get("id")
                m_val = item.get("value")
                if m_key in _KNOWN_NUMERIC_OR_CONFIG_KEYS and m_val not in (None, ""):
                    if m_key not in extracted:
                        extracted[m_key] = m_val
    return comp_id, extracted


def _aggregate_financial_records(records: Iterable[Any]) -> Dict[str, Any]:
    """Summarize FinancialRecord items using Decimal without mutating records."""
    observed_costs = Decimal("0")
    has_observed_cost = False
    observed_revenue = Decimal("0")
    has_observed_revenue = False
    latest_cash: Optional[Decimal] = None
    latest_runway: Optional[Decimal] = None

    for rec in records:
        if isinstance(rec, dict):
            kind = str(rec.get("record_kind") or "").upper()
            basis = str(rec.get("record_basis") or "").upper()
            raw_amt = rec.get("amount")
        else:
            kind = str(getattr(rec, "record_kind", "") or "").upper()
            basis = str(getattr(rec, "record_basis", "") or "").upper()
            raw_amt = getattr(rec, "amount", None)

        if raw_amt is None or isinstance(raw_amt, bool):
            continue
        try:
            amt = raw_amt if isinstance(raw_amt, Decimal) else Decimal(str(raw_amt))
        except (InvalidOperation, ValueError):
            continue
        if not amt.is_finite() or amt < 0:
            continue

        if kind == "COST" and basis in ("ACTUAL", "OBSERVED"):
            observed_costs += amt
            has_observed_cost = True
        elif kind == "REVENUE" and basis in ("ACTUAL", "OBSERVED"):
            observed_revenue += amt
            has_observed_revenue = True
        elif kind == "CASH_OBSERVATION":
            latest_cash = amt
        elif kind == "RUNWAY":
            latest_runway = amt

    summary: Dict[str, Any] = {}
    with localcontext() as ctx:
        ctx.prec = 28
        if has_observed_cost:
            summary["financial_records_observed_cost_eur"] = str(observed_costs)
        if has_observed_revenue:
            summary["financial_records_observed_revenue_eur"] = str(observed_revenue)
        if latest_cash is not None:
            summary["financial_records_cash_eur"] = str(latest_cash)
        if latest_runway is not None:
            summary["financial_records_runway_months"] = str(latest_runway)
    return summary


def _serialize_contradiction(c: Any) -> Dict[str, Any]:
    return {
        "type": c.type,
        "level": c.level,
        "blocking": c.level >= CONTRADICTION_LEVEL_HARD,
        "dimension_a": c.dimension_a,
        "dimension_b": c.dimension_b,
        "explanation": c.explanation,
        "recommendation": c.recommendation,
        "affected_actions": list(c.affected_actions or []),
    }


class RealityCheckEngine:
    """Orchestrates live deterministic reality checks across all venture records."""

    def __init__(self) -> None:
        self._math_svc = MathRealityCheckService()
        self._formula_engine = DerivedFormulaEngine()
        self._contradiction_detector = ContradictionDetector()

    def evaluate(
        self,
        user_id: int,
        venture_id: Optional[int] = None,
        *,
        preloaded_stages: Optional[Dict[str, Any]] = None,
        preloaded_tree: Optional[Dict[str, Any]] = None,
        preloaded_components: Optional[Iterable[Any]] = None,
        preloaded_financial_records: Optional[Iterable[Any]] = None,
        preloaded_market_context: Optional[Any] = None,
        preloaded_founder_profile: Optional[Any] = None,
        preloaded_venture: Optional[Any] = None,
        extra_inputs: Optional[Dict[str, Any]] = None,
        entity_track: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Evaluate all math checks, derived formulas, and contradictions for a user/venture."""
        stages = preloaded_stages if preloaded_stages is not None else self._load_stages_safe(user_id)
        tree = preloaded_tree if preloaded_tree is not None else self._load_tree_safe(user_id, venture_id)
        components = (
            list(preloaded_components)
            if preloaded_components is not None
            else self._load_components_safe(user_id, venture_id)
        )
        fin_records = (
            list(preloaded_financial_records)
            if preloaded_financial_records is not None
            else self._load_financial_records_safe(user_id, venture_id)
        )
        market_ctx = (
            preloaded_market_context
            if preloaded_market_context is not None
            else self._load_market_context_safe(user_id)
        )
        founder_profile = (
            preloaded_founder_profile
            if preloaded_founder_profile is not None
            else self._load_founder_profile_safe(user_id)
        )
        venture = (
            preloaded_venture
            if preloaded_venture is not None
            else self._load_venture_safe(user_id, venture_id)
        )

        return self.evaluate_inputs(
            stages=stages,
            tree_profile_context=(tree.get("profile_context") if isinstance(tree, dict) else None),
            component_records=components,
            financial_records=fin_records,
            market_context=market_ctx,
            founder_profile=founder_profile,
            venture=venture,
            extra_inputs=extra_inputs,
            entity_track=entity_track,
        )

    def evaluate_inputs(
        self,
        *,
        stages: Optional[Dict[str, Any]] = None,
        tree_profile_context: Optional[Dict[str, Any]] = None,
        component_records: Optional[Iterable[Any]] = None,
        financial_records: Optional[Iterable[Any]] = None,
        market_context: Optional[Any] = None,
        founder_profile: Optional[Any] = None,
        venture: Optional[Any] = None,
        extra_inputs: Optional[Dict[str, Any]] = None,
        entity_track: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Pure in-memory evaluation across pre-supplied stages, records, and overrides."""
        merged_inputs: Dict[str, Any] = {}
        merged_stages: Dict[str, Any] = dict(stages or {})
        merged_ctx: Dict[str, Any] = dict(tree_profile_context or {})

        # 1. FounderReadinessProfile
        if founder_profile is not None:
            raw_ai = (
                founder_profile.get("raw_ai_analysis")
                if isinstance(founder_profile, dict)
                else getattr(founder_profile, "raw_ai_analysis", None)
            )
            macro = (
                founder_profile.get("macro_dimension_assessments")
                if isinstance(founder_profile, dict)
                else getattr(founder_profile, "macro_dimension_assessments", None)
            )
            if isinstance(raw_ai, dict):
                _extract_dict_fields(raw_ai.get("_phase1_inputs"), merged_inputs)
            if isinstance(macro, dict):
                _extract_dict_fields(macro.get("_enablement_pulse"), merged_inputs)

        # 2. Assessment Stages
        for stage_key in ("onboarding", "phase_1", "phase_2", "phase_3", "phase_4", "phase_5", "phase_6", "phase_7"):
            _extract_dict_fields(merged_stages.get(stage_key), merged_inputs)
        _extract_dict_fields(merged_stages, merged_inputs)

        # 3. VentureRecord
        if venture is not None:
            v_track = (
                venture.get("entity_track")
                if isinstance(venture, dict)
                else getattr(venture, "entity_track", None)
            )
            v_legal = (
                venture.get("legal_form")
                if isinstance(venture, dict)
                else getattr(venture, "legal_form", None)
            )
            v_type = (
                venture.get("venture_type")
                if isinstance(venture, dict)
                else getattr(venture, "venture_type", None)
            )
            if v_track:
                merged_inputs.setdefault("entity_track", v_track)
            if v_legal:
                merged_inputs.setdefault("legal_form", v_legal)
            if v_type:
                merged_inputs.setdefault("venture_type", v_type)
                if str(v_type).upper() == "NONPROFIT" and "entity_track" not in merged_inputs:
                    merged_inputs["entity_track"] = "STICHTING"
            v_assumptions = (
                venture.get("assumptions")
                if isinstance(venture, dict)
                else getattr(venture, "assumptions", None)
            )
            if isinstance(v_assumptions, dict):
                _extract_dict_fields(v_assumptions, merged_inputs)

        # 4. MarketContext
        if market_context is not None:
            if isinstance(market_context, dict):
                _extract_dict_fields(market_context, merged_inputs)
                price_range = market_context.get("estimated_price_range")
            else:
                _extract_dict_fields(
                    {
                        "target_segment": getattr(market_context, "target_segment", None),
                        "willingness_to_pay": getattr(market_context, "willingness_to_pay", None),
                    },
                    merged_inputs,
                )
                price_range = getattr(market_context, "estimated_price_range", None)
            if price_range and "arpu_eur" not in merged_inputs and "price_per_unit" not in merged_inputs:
                merged_inputs["estimated_price_range"] = price_range

        # 5. All 44 VentureComponentRecord components
        seen_component_ids = set()
        for rec in (component_records or []):
            comp_id, extracted = _extract_component_record_fields(rec)
            if comp_id in _CANONICAL_COMPONENT_IDS:
                seen_component_ids.add(comp_id)
            for k, v in extracted.items():
                if k not in merged_inputs or merged_inputs[k] in (None, ""):
                    merged_inputs[k] = v

        # 6. FinancialRecord observations
        fin_summary = _aggregate_financial_records(financial_records or [])
        for k, v in fin_summary.items():
            merged_inputs.setdefault(k, v)
        if "cash_reserve_eur" not in merged_inputs and "financial_records_cash_eur" in fin_summary:
            merged_inputs["cash_reserve_eur"] = fin_summary["financial_records_cash_eur"]
        if "declared_runway_months" not in merged_inputs and "financial_records_runway_months" in fin_summary:
            merged_inputs["declared_runway_months"] = fin_summary["financial_records_runway_months"]

        # 7. Explicit overrides & entity_track resolution
        if isinstance(extra_inputs, dict):
            for k, v in extra_inputs.items():
                if v is not None:
                    merged_inputs[k] = v

        resolved_track = str(
            entity_track
            or merged_inputs.get("entity_track")
            or merged_ctx.get("entity_track")
            or ("STICHTING" if str(merged_inputs.get("legal_form") or "").lower() in ("stichting", "stichting_anbi") else "COMMERCIAL")
        ).upper()
        if resolved_track not in ("COMMERCIAL", "STICHTING"):
            resolved_track = "COMMERCIAL"
        merged_inputs["entity_track"] = resolved_track
        merged_ctx["entity_track"] = resolved_track

        # Feed extra_inputs into stages view for DerivedFormulaEngine so both component & stage inputs work
        formula_stages = dict(merged_stages)
        for k in (
            "tam_eur", "sam_eur", "som_eur", "reachable_accounts",
            "conversion_rate", "conversion_rate_pct", "acv_eur",
            "public_benefit_spend_eur", "admin_overhead_eur", "fundraising_cost_eur",
            "total_budget_eur", "dividend_distribution_eur", "distributes_dividends",
            "entity_track", "legal_form",
        ):
            if k in merged_inputs and k not in formula_stages:
                formula_stages[k] = merged_inputs[k]

        p1_stage = dict(formula_stages.get("phase_1") or {})
        for k in ("liquid_savings", "monthly_essential_burn", "monthly_outside_income", "income_stable", "financial_runway_months"):
            if k in merged_inputs and k not in p1_stage:
                p1_stage[k] = merged_inputs[k]
        if "liquid_savings" not in p1_stage and "cash_reserve_eur" in merged_inputs:
            p1_stage["liquid_savings"] = merged_inputs["cash_reserve_eur"]
        if "monthly_essential_burn" not in p1_stage and "monthly_fixed_costs_eur" in merged_inputs:
            p1_stage["monthly_essential_burn"] = merged_inputs["monthly_fixed_costs_eur"]
        formula_stages["phase_1"] = p1_stage

        p4_stage = dict(formula_stages.get("phase_4") or {})
        p4_resp = dict(p4_stage.get("responses") or {})
        for k in ("estimated_cac", "estimated_ltv", "monthly_unit_volume", "year_1_revenue", "year_1_costs"):
            if k in merged_inputs and k not in p4_resp:
                p4_resp[k] = merged_inputs[k]
        if "estimated_cac" not in p4_resp and "cac_eur" in merged_inputs:
            p4_resp["estimated_cac"] = merged_inputs["cac_eur"]
        if "estimated_ltv" not in p4_resp and "ltv_eur" in merged_inputs:
            p4_resp["estimated_ltv"] = merged_inputs["ltv_eur"]
        p4_stage["responses"] = p4_resp
        formula_stages["phase_4"] = p4_stage

        # Run all 3 deterministic engines
        math_res = self._math_svc.evaluate(merged_inputs)
        formulas = self._formula_engine.evaluate(
            formula_stages,
            tree_profile_context=merged_ctx,
            include_reality_formulas=True,
        )
        contradiction_res = self._contradiction_detector.evaluate(merged_inputs)
        contradictions = [_serialize_contradiction(c) for c in contradiction_res.contradictions]

        checks = math_res["checks"]
        blocking_checks = sum(1 for c in checks if c["blocking"])
        warning_checks = sum(1 for c in checks if c["status"] == "warning")

        blocking_contradictions = sum(1 for c in contradictions if c["blocking"])
        warning_contradictions = sum(1 for c in contradictions if not c["blocking"] and c["level"] >= 2)

        total_blocking = blocking_checks + blocking_contradictions
        total_warning = warning_checks + warning_contradictions
        computed_formulas_count = sum(1 for f in formulas if f["status"] == "computed")

        if total_blocking > 0:
            status = "blocked"
        elif total_warning > 0:
            status = "warning"
        elif math_res["computed_count"] > 0 or computed_formulas_count > 0:
            status = "ok"
        else:
            status = "insufficient_inputs"

        return {
            "status": status,
            "blocking_count": total_blocking,
            "warning_count": total_warning,
            "checks": checks,
            "formulas": formulas,
            "contradictions": contradictions,
            "metrics": math_res["metrics"],
            "launch_ready_blocked": total_blocking > 0,
            "entity_track": resolved_track,
            "components_total": len(_CANONICAL_COMPONENT_IDS),
            "components_scanned": len(seen_component_ids),
            "credit_cost": 0,
            "computed_at": datetime.now(timezone.utc).isoformat(),
        }

    # ------------------------------------------------------------------
    # Fail-safe DB loaders (never leak raw exception text)
    # ------------------------------------------------------------------
    def _load_stages_safe(self, user_id: int) -> Dict[str, Any]:
        try:
            from src.services.journey_dependency_graph_service import JourneyDependencyGraphService
            return JourneyDependencyGraphService()._load_stages(user_id) or {}
        except Exception as exc:
            logger.warning("[RealityCheckEngine] stage load skipped error_type=%s", type(exc).__name__)
            return {}

    def _load_tree_safe(self, user_id: int, venture_id: Optional[int]) -> Dict[str, Any]:
        try:
            from src.services.venture_tree_engine import VentureTreeEngine
            return VentureTreeEngine().evaluate(user_id, venture_id=venture_id) or {}
        except Exception as exc:
            logger.warning("[RealityCheckEngine] tree load skipped error_type=%s", type(exc).__name__)
            return {}

    def _load_components_safe(self, user_id: int, venture_id: Optional[int]) -> List[Any]:
        try:
            from src.models.mvp_logic import VentureComponentRecord
            if venture_id is not None:
                scoped = VentureComponentRecord.query.filter_by(
                    user_id=user_id, venture_id=venture_id
                ).all()
                default_scope = VentureComponentRecord.query.filter_by(
                    user_id=user_id, venture_id=None
                ).all()
                by_id = {r.component_id: r for r in default_scope}
                for r in scoped:
                    by_id[r.component_id] = r
                return list(by_id.values())
            return VentureComponentRecord.query.filter_by(
                user_id=user_id, venture_id=None
            ).all()
        except Exception as exc:
            logger.warning("[RealityCheckEngine] components load skipped error_type=%s", type(exc).__name__)
            return []

    def _load_financial_records_safe(self, user_id: int, venture_id: Optional[int]) -> List[Any]:
        try:
            from src.models.vos_records import FinancialRecord
            query = FinancialRecord.query.filter_by(user_id=user_id)
            if venture_id is not None:
                query = query.filter_by(venture_id=venture_id)
            return query.order_by(FinancialRecord.created_at.desc()).limit(100).all()
        except Exception as exc:
            logger.warning("[RealityCheckEngine] financial records load skipped error_type=%s", type(exc).__name__)
            return []

    def _load_market_context_safe(self, user_id: int) -> Any:
        try:
            from src.models.market_research import MarketContext
            return MarketContext.query.filter_by(user_id=user_id).first()
        except Exception as exc:
            logger.warning("[RealityCheckEngine] market context load skipped error_type=%s", type(exc).__name__)
            return None

    def _load_founder_profile_safe(self, user_id: int) -> Any:
        try:
            from src.models.founder_profile import FounderReadinessProfile
            return FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True).first()
        except Exception as exc:
            logger.warning("[RealityCheckEngine] founder profile load skipped error_type=%s", type(exc).__name__)
            return None

    def _load_venture_safe(self, user_id: int, venture_id: Optional[int]) -> Any:
        try:
            from src.models.venture_record import VentureRecord
            if venture_id is not None:
                return VentureRecord.query.filter_by(user_id=user_id, id=venture_id).first()
            return VentureRecord.query.filter_by(user_id=user_id, is_active=True).first()
        except Exception as exc:
            logger.warning("[RealityCheckEngine] venture load skipped error_type=%s", type(exc).__name__)
            return None
