"""Live Cross-Component Mathematical & Assumption Reality-Check Service.

Pure deterministic Decimal arithmetic (`decimal.localcontext()` + explicit
ROUND_HALF_UP rounding). Zero LLM calls, zero credit cost.

Invariants:
- NEVER calls `exact_amount()` on ratios/divisions (e.g. Churn = 0.03 or LTV/CAC),
  because `exact_amount()` rejects non-terminating denominators.
- NEVER delegates to `RunwayUnitEconomicsService.simulate()` with missing fields,
  because it silently injects defaults (CAC=150, ARPU=49, GM=80%, Churn=4%).
- Missing inputs produce `status='insufficient_inputs'` cleanly without guessing.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
import math
from typing import Any, Dict, List, Optional, Tuple


_QUANT_2 = Decimal("0.01")
_QUANT_1 = Decimal("0.1")
_QUANT_4 = Decimal("0.0001")
_DAYS_PER_MONTH = Decimal("30.4375")
_MAX_RUNWAY_DAYS = 36500  # 100 years cap to keep timedelta safe
_VALID_NL_VAT_RATES = (Decimal("0"), Decimal("9"), Decimal("21"))


def _to_decimal(val: Any) -> Optional[Decimal]:
    """Parse finite numeric input into Decimal without float-precision traps."""
    if val is None or isinstance(val, bool) or val == "":
        return None
    if isinstance(val, Decimal):
        return val if val.is_finite() else None
    if isinstance(val, int):
        return Decimal(val)
    if isinstance(val, float):
        if not math.isfinite(val):
            return None
        return Decimal(str(val))
    if isinstance(val, str):
        cleaned = (
            val.replace("€", "")
            .replace("$", "")
            .replace("%", "")
            .replace(",", "")
            .strip()
        )
        if not cleaned:
            return None
        token = cleaned.split()[0]
        try:
            dec = Decimal(token)
        except (InvalidOperation, ValueError):
            return None
        return dec if dec.is_finite() else None
    return None


def _pick_decimal(inputs: Dict[str, Any], *keys: str) -> Optional[Decimal]:
    for key in keys:
        if key in inputs:
            dec = _to_decimal(inputs.get(key))
            if dec is not None:
                return dec
    return None


def _fmt(value: Decimal, quantum: Decimal = _QUANT_2) -> str:
    with localcontext() as ctx:
        ctx.prec = 28
        q = value.quantize(quantum, rounding=ROUND_HALF_UP)
        text = format(q, "f")
        return text


def _q(value: Decimal, quantum: Decimal = _QUANT_2) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 28
        return value.quantize(quantum, rounding=ROUND_HALF_UP)


def _parse_date(val: Any) -> date:
    if isinstance(val, date):
        return val
    if isinstance(val, str) and val.strip():
        try:
            return date.fromisoformat(val.strip()[:10])
        except ValueError:
            pass
    return date.today()


def _normalize_ratio(
    inputs: Dict[str, Any],
    *,
    ratio_keys: Tuple[str, ...],
    pct_keys: Tuple[str, ...],
) -> Tuple[Optional[Decimal], Optional[str]]:
    """Return a ratio in [0, 1] from explicit ratio or percentage keys."""
    for key in pct_keys:
        if key in inputs:
            pct = _to_decimal(inputs.get(key))
            if pct is not None:
                if pct < 0 or pct > 100:
                    return None, f"{key}_out_of_range"
                with localcontext() as ctx:
                    ctx.prec = 28
                    return pct / Decimal("100"), None
    for key in ratio_keys:
        if key in inputs:
            ratio = _to_decimal(inputs.get(key))
            if ratio is not None:
                if ratio < 0 or ratio > 1:
                    return None, f"{key}_out_of_range"
                return ratio, None
    return None, None


class MathRealityCheckService:
    """Deterministic mathematical and assumption consistency checker."""

    def evaluate(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Run all deterministic math reality checks on the provided input map."""
        data = inputs if isinstance(inputs, dict) else {}
        checks: List[Dict[str, Any]] = [
            self.check_unit_economics(data),
            self.check_burn_and_runway(data),
            self.check_tam_sam_som(data),
            self.check_founder_capacity(data),
            self.check_vat_consistency(data),
            self.check_stichting_anbi(data),
        ]

        fin_rec_check = self.check_financial_record_consistency(data)
        if fin_rec_check is not None:
            checks.append(fin_rec_check)

        blocking_count = sum(1 for c in checks if c["blocking"])
        warning_count = sum(1 for c in checks if c["status"] == "warning")
        computed_count = sum(1 for c in checks if c["status"] != "insufficient_inputs")

        if blocking_count > 0:
            overall_status = "blocked"
        elif warning_count > 0:
            overall_status = "warning"
        elif computed_count > 0:
            overall_status = "ok"
        else:
            overall_status = "insufficient_inputs"

        metrics: Dict[str, Any] = {}
        for chk in checks:
            if chk["status"] != "insufficient_inputs":
                metrics.update(chk.get("computed_values") or {})

        return {
            "status": overall_status,
            "blocking_count": blocking_count,
            "warning_count": warning_count,
            "computed_count": computed_count,
            "launch_ready_blocked": blocking_count > 0,
            "credit_cost": 0,
            "checks": checks,
            "metrics": metrics,
        }

    # ------------------------------------------------------------------
    # 1. Unit Economics: LTV, LTV:CAC, CAC Payback, Contribution Margin
    # ------------------------------------------------------------------
    def check_unit_economics(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        arpu = _pick_decimal(
            inputs,
            "arpu_eur",
            "arpu",
            "arpu_monthly_revenue_per_customer_eur",
        )
        price_per_unit = _pick_decimal(inputs, "price_per_unit", "price_excl_vat")
        var_cost = _pick_decimal(inputs, "variable_cost_per_unit")
        cac = _pick_decimal(
            inputs,
            "cac_eur",
            "cac",
            "estimated_cac",
            "actual_cac",
            "cac_acquisition_cost_eur",
        )
        stated_ltv = _pick_decimal(
            inputs,
            "ltv_eur",
            "estimated_ltv",
            "actual_ltv",
        )
        gm_ratio, gm_err = _normalize_ratio(
            inputs,
            ratio_keys=("gross_margin_ratio", "gross_margin"),
            pct_keys=("gross_margin_pct", "gross_margin_percent"),
        )
        churn_ratio, churn_err = _normalize_ratio(
            inputs,
            ratio_keys=("monthly_churn_ratio", "monthly_churn", "churn_rate", "churn"),
            pct_keys=("monthly_churn_pct", "monthly_churn_rate_percent", "churn_pct"),
        )

        # Derive gross margin from price & variable cost if explicit GM absent
        if gm_ratio is None and gm_err is None and price_per_unit is not None and price_per_unit > 0 and var_cost is not None and var_cost >= 0:
            with localcontext() as ctx:
                ctx.prec = 28
                gm_ratio = (price_per_unit - var_cost) / price_per_unit

        # Derive gross margin from year_1_revenue & year_1_costs if still absent
        y1_rev = _pick_decimal(inputs, "year_1_revenue")
        y1_cost = _pick_decimal(inputs, "year_1_costs")
        if gm_ratio is None and gm_err is None and y1_rev is not None and y1_rev > 0 and y1_cost is not None and y1_cost >= 0:
            with localcontext() as ctx:
                ctx.prec = 28
                gm_ratio = (y1_rev - y1_cost) / y1_rev

        if arpu is None and price_per_unit is not None:
            arpu = price_per_unit

        computed: Dict[str, Any] = {}
        inputs_used: Dict[str, Any] = {}
        issues: List[str] = []
        severity = "info"
        blocking = False
        expected_vs_stated: Optional[Dict[str, Any]] = None

        with localcontext() as ctx:
            ctx.prec = 28

            # Explicit invalid-input guardrails (never silently ignore)
            if arpu is not None and arpu < 0:
                severity = "critical"
                blocking = True
                issues.append("negative_arpu")
                inputs_used["arpu_eur"] = _fmt(arpu)
                computed["arpu_valid"] = False
                expected_vs_stated = expected_vs_stated or {
                    "label_en": "ARPU (Monthly Revenue per Customer)",
                    "label_nl": "ARPU (Maandomzet per Klant)",
                    "stated": f"€{_fmt(arpu)}",
                    "computed": "> €0.00 required",
                }

            if cac is not None and cac <= 0:
                severity = "critical"
                blocking = True
                issues.append("non_positive_cac")
                inputs_used["cac_eur"] = _fmt(cac)
                computed["cac_valid"] = False
                expected_vs_stated = expected_vs_stated or {
                    "label_en": "Customer Acquisition Cost (CAC)",
                    "label_nl": "Klantacquisitiekosten (CAC)",
                    "stated": f"€{_fmt(cac)}",
                    "computed": "> €0.00 required",
                }

            if gm_err is not None:
                severity = "critical"
                blocking = True
                issues.append("gross_margin_out_of_range")
                computed["gross_margin_valid"] = False
                expected_vs_stated = expected_vs_stated or {
                    "label_en": "Gross Margin %",
                    "label_nl": "Brutomarge %",
                    "stated": gm_err,
                    "computed": "Must be between 0% and 100%",
                }

            if churn_err is not None:
                severity = "critical"
                blocking = True
                issues.append("churn_out_of_range")
                computed["churn_valid"] = False
                expected_vs_stated = expected_vs_stated or {
                    "label_en": "Monthly Churn %",
                    "label_nl": "Maandelijkse Churn %",
                    "stated": churn_err,
                    "computed": "Must be > 0% and <= 100%",
                }
            elif churn_ratio is not None and churn_ratio == 0:
                severity = "critical"
                blocking = True
                issues.append("non_positive_churn")
                inputs_used["monthly_churn_pct"] = "0.00"
                computed["churn_valid"] = False
                expected_vs_stated = expected_vs_stated or {
                    "label_en": "Monthly Churn %",
                    "label_nl": "Maandelijkse Churn %",
                    "stated": "0.00%",
                    "computed": "> 0.00% required (LTV = ARPU × GM / Churn)",
                }

            # Contribution margin check
            if price_per_unit is not None and var_cost is not None and price_per_unit >= 0 and var_cost >= 0:
                cm_eur = price_per_unit - var_cost
                inputs_used["price_per_unit"] = _fmt(price_per_unit)
                inputs_used["variable_cost_per_unit"] = _fmt(var_cost)
                computed["contribution_margin_eur"] = _fmt(cm_eur)
                if price_per_unit > 0:
                    cm_pct = (cm_eur / price_per_unit) * Decimal("100")
                    computed["contribution_margin_pct"] = _fmt(cm_pct, _QUANT_1)
                if cm_eur <= 0:
                    severity = "critical"
                    blocking = True
                    issues.append("non_positive_contribution_margin")
                    expected_vs_stated = {
                        "label_en": "Contribution margin per unit",
                        "label_nl": "Contributiemarge per eenheid",
                        "stated": f"€{_fmt(price_per_unit)} price vs €{_fmt(var_cost)} cost",
                        "computed": f"€{_fmt(cm_eur)}/unit (must be > €0.00)",
                    }

            # LTV = (ARPU * GM) / Churn
            derived_ltv: Optional[Decimal] = None
            if (
                arpu is not None and arpu >= 0
                and gm_ratio is not None
                and churn_ratio is not None and churn_ratio > 0
                and gm_err is None and churn_err is None
            ):
                monthly_gp = arpu * gm_ratio
                derived_ltv = _q(monthly_gp / churn_ratio, _QUANT_2)
                inputs_used["arpu_eur"] = _fmt(arpu)
                inputs_used["gross_margin_pct"] = _fmt(gm_ratio * Decimal("100"), _QUANT_1)
                inputs_used["monthly_churn_pct"] = _fmt(churn_ratio * Decimal("100"), _QUANT_2)
                computed["ltv_eur"] = _fmt(derived_ltv)
                computed["monthly_gross_profit_per_customer_eur"] = _fmt(monthly_gp)

                if gm_ratio <= 0:
                    severity = "critical"
                    blocking = True
                    issues.append("non_positive_gross_margin")

                if stated_ltv is not None and stated_ltv >= 0 and derived_ltv > 0:
                    diff_ratio = abs(stated_ltv - derived_ltv) / derived_ltv
                    if diff_ratio > Decimal("0.20"):
                        severity = "critical"
                        blocking = True
                        issues.append("stated_ltv_contradicts_formula")
                        expected_vs_stated = {
                            "label_en": "Customer LTV (ARPU × GM / Churn)",
                            "label_nl": "Klant-LTV (ARPU × Brutomarge / Churn)",
                            "stated": f"€{_fmt(stated_ltv)}",
                            "computed": f"€{_fmt(derived_ltv)}",
                        }

            effective_ltv = derived_ltv if derived_ltv is not None else stated_ltv
            if effective_ltv is not None and "ltv_eur" not in computed:
                computed["ltv_eur"] = _fmt(effective_ltv)
                inputs_used["stated_ltv_eur"] = _fmt(effective_ltv)

            # LTV:CAC ratio
            if effective_ltv is not None and effective_ltv >= 0 and cac is not None and cac > 0:
                ltv_cac = _q(effective_ltv / cac, _QUANT_2)
                inputs_used["cac_eur"] = _fmt(cac)
                computed["ltv_cac_ratio"] = _fmt(ltv_cac)
                if ltv_cac < Decimal("1.50"):
                    severity = "critical"
                    blocking = True
                    issues.append("ltv_cac_below_1_5")
                    expected_vs_stated = expected_vs_stated or {
                        "label_en": "LTV:CAC Ratio",
                        "label_nl": "LTV:CAC Ratio",
                        "stated": f"{_fmt(ltv_cac)}:1",
                        "computed": ">= 3.00:1 healthy (critical < 1.50:1)",
                    }
                elif ltv_cac < Decimal("3.00"):
                    if severity != "critical":
                        severity = "warning"
                    issues.append("ltv_cac_below_3_0")
                    expected_vs_stated = expected_vs_stated or {
                        "label_en": "LTV:CAC Ratio",
                        "label_nl": "LTV:CAC Ratio",
                        "stated": f"{_fmt(ltv_cac)}:1",
                        "computed": ">= 3.00:1 target",
                    }

            # CAC Payback Months = CAC / (ARPU * GM)
            if (
                cac is not None and cac >= 0
                and arpu is not None and arpu > 0
                and gm_ratio is not None and gm_ratio > 0
            ):
                monthly_gp = arpu * gm_ratio
                payback_months = _q(cac / monthly_gp, _QUANT_1)
                inputs_used["cac_eur"] = _fmt(cac)
                inputs_used["arpu_eur"] = _fmt(arpu)
                inputs_used["gross_margin_pct"] = _fmt(gm_ratio * Decimal("100"), _QUANT_1)
                computed["cac_payback_months"] = _fmt(payback_months, _QUANT_1)
                if payback_months > Decimal("18.0"):
                    severity = "critical"
                    blocking = True
                    issues.append("cac_payback_gt_18m")
                elif payback_months > Decimal("12.0"):
                    if severity != "critical":
                        severity = "warning"
                    issues.append("cac_payback_gt_12m")

        if not computed:
            missing = []
            if arpu is None:
                missing.append("arpu_eur")
            if gm_ratio is None:
                missing.append("gross_margin_pct")
            if churn_ratio is None:
                missing.append("monthly_churn_pct")
            if cac is None:
                missing.append("cac_eur")
            return {
                "id": "CHECK_UNIT_ECONOMICS",
                "category": "unit_economics",
                "status": "insufficient_inputs",
                "severity": "info",
                "blocking": False,
                "title_en": "Unit Economics & LTV:CAC Reality Check",
                "title_nl": "Unit Economics & LTV:CAC Realiteitscheck",
                "explanation_en": "Provide ARPU, gross margin %, monthly churn %, and CAC (or price & variable cost) to verify unit economics.",
                "explanation_nl": "Vul ARPU, brutomarge %, maandelijkse churn % en CAC in (of prijs & variabele kosten) om de unit economics te toetsen.",
                "recommendation_en": "Complete pricing, variable costs, churn, and acquisition cost inputs in Economic Model.",
                "recommendation_nl": "Vul prijs, variabele kosten, churn en acquisitiekosten in bij het economisch model.",
                "formula": "LTV = (ARPU * GrossMargin) / Churn; LTV:CAC = LTV / CAC; Payback = CAC / (ARPU * GrossMargin)",
                "inputs_used": {},
                "computed_values": {},
                "expected_vs_stated": None,
                "source_components": ["economic_model", "sales_operations"],
                "source_phase": "phase_4",
                "issues": [],
                "missing_inputs": missing,
            }

        status = "critical" if severity == "critical" else ("warning" if severity == "warning" else "ok")
        summary_parts = []
        if "ltv_cac_ratio" in computed:
            summary_parts.append(f"LTV:CAC {computed['ltv_cac_ratio']}:1")
        if "cac_payback_months" in computed:
            summary_parts.append(f"Payback {computed['cac_payback_months']} mo")
        if "contribution_margin_eur" in computed:
            summary_parts.append(f"Contribution €{computed['contribution_margin_eur']}")
        summary_str = " · ".join(summary_parts) if summary_parts else ", ".join(issues)

        return {
            "id": "CHECK_UNIT_ECONOMICS",
            "category": "unit_economics",
            "status": status,
            "severity": severity,
            "blocking": blocking,
            "title_en": "Unit Economics & LTV:CAC Reality Check",
            "title_nl": "Unit Economics & LTV:CAC Realiteitscheck",
            "explanation_en": (
                f"Unit economics fail viability thresholds ({summary_str})."
                if blocking
                else (
                    f"Unit economics need tightening ({summary_str})."
                    if status == "warning"
                    else f"Unit economics pass deterministic checks ({summary_str})."
                )
            ),
            "explanation_nl": (
                f"Unit economics voldoen niet aan de drempelwaarden ({summary_str})."
                if blocking
                else (
                    f"Unit economics vragen aanscherping ({summary_str})."
                    if status == "warning"
                    else f"Unit economics zijn rekenkundig gezond ({summary_str})."
                )
            ),
            "recommendation_en": (
                "Increase price/gross margin, lower variable costs or churn, or shift from paid to lower-CAC organic/partner channels before scaling."
                if issues
                else "Keep validating CAC and retention with real paying customers."
            ),
            "recommendation_nl": (
                "Verhoog prijs/marge, verlaag variabele kosten of churn, of kies goedkopere organische/partnerkanalen voordat je opschaalt."
                if issues
                else "Blijf CAC en retentie toetsen bij echte betalende klanten."
            ),
            "formula": "LTV = (ARPU * GrossMargin) / Churn; LTV:CAC = LTV / CAC; Payback = CAC / (ARPU * GrossMargin)",
            "inputs_used": inputs_used,
            "computed_values": computed,
            "expected_vs_stated": expected_vs_stated,
            "source_components": ["economic_model", "sales_operations"],
            "source_phase": "phase_4",
            "issues": issues,
            "missing_inputs": [],
        }

    # ------------------------------------------------------------------
    # 2. Net Burn & Cash-Zero Runway Date
    # ------------------------------------------------------------------
    def check_burn_and_runway(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        cash_reserve = _pick_decimal(
            inputs,
            "cash_reserve_eur",
            "opening_cash",
            "liquid_savings",
            "starting_cash_available",
            "current_cash_reserve_eur",
        )
        fixed_costs = _pick_decimal(
            inputs,
            "monthly_fixed_costs_eur",
            "monthly_fixed_cost",
            "monthly_cash_payments",
            "monthly_essential_burn",
        )
        variable_costs = _pick_decimal(inputs, "monthly_variable_costs_eur") or Decimal("0")
        if variable_costs < 0:
            variable_costs = Decimal("0")
        monthly_revenue = _pick_decimal(inputs, "monthly_revenue_eur", "monthly_cash_receipts") or Decimal("0")
        if monthly_revenue < 0:
            monthly_revenue = Decimal("0")
        outside_income = _pick_decimal(inputs, "monthly_outside_income") or Decimal("0")
        if outside_income < 0:
            outside_income = Decimal("0")
        declared_runway = _pick_decimal(inputs, "declared_runway_months", "financial_runway_months", "runway_months")
        income_stable = bool(inputs.get("income_stable", False))
        ref_date = _parse_date(inputs.get("reference_date"))

        if cash_reserve is None or cash_reserve < 0 or fixed_costs is None or fixed_costs < 0:
            return {
                "id": "CHECK_BURN_RUNWAY",
                "category": "runway",
                "status": "insufficient_inputs",
                "severity": "info",
                "blocking": False,
                "title_en": "Net Burn & Cash-Zero Runway Date",
                "title_nl": "Netto Burn & Cash-Zero Runwaydatum",
                "explanation_en": "Provide unrestricted cash reserve and monthly burn/costs to compute cash-zero date.",
                "explanation_nl": "Vul beschikbare liquide middelen en maandelijkse lasten in om de cash-zerodatum te berekenen.",
                "recommendation_en": "Record opening cash and monthly cash commitments in Finance & Capital.",
                "recommendation_nl": "Leg startkas en maandelijkse verplichtingen vast bij Financiën & Kapitaal.",
                "formula": "NetBurn = max(0, FixedCosts + VariableCosts - MonthlyRevenue - OutsideIncome); RunwayMonths = CashReserve / NetBurn",
                "inputs_used": {},
                "computed_values": {},
                "expected_vs_stated": None,
                "source_components": ["finance_capital", "founder_readiness"],
                "source_phase": "phase_1",
                "issues": [],
                "missing_inputs": [
                    k for k, v in (("cash_reserve_eur", cash_reserve), ("monthly_fixed_costs_eur", fixed_costs))
                    if v is None or v < 0
                ],
            }

        with localcontext() as ctx:
            ctx.prec = 28
            total_costs = fixed_costs + variable_costs
            total_inflows = monthly_revenue + outside_income
            raw_net_burn = total_costs - total_inflows
            net_burn = raw_net_burn if raw_net_burn > 0 else Decimal("0")

            issues: List[str] = []
            severity = "info"
            blocking = False
            expected_vs_stated: Optional[Dict[str, Any]] = None

            if net_burn == 0:
                runway_months_str = None
                cash_zero_date_str = None
                self_sustaining = True
            else:
                self_sustaining = False
                runway_months = _q(cash_reserve / net_burn, _QUANT_1)
                runway_months_str = _fmt(runway_months, _QUANT_1)
                daily_burn = net_burn / _DAYS_PER_MONTH
                days_left_dec = (cash_reserve / daily_burn).to_integral_value(rounding=ROUND_HALF_UP)
                days_left = min(max(int(days_left_dec), 0), _MAX_RUNWAY_DAYS)
                cash_zero_date_str = (ref_date + timedelta(days=days_left)).isoformat()

                if cash_reserve == 0 or (runway_months < Decimal("3.0") and not income_stable):
                    severity = "critical"
                    blocking = True
                    issues.append("runway_below_3_months")
                elif runway_months < Decimal("6.0") and not income_stable:
                    severity = "warning"
                    issues.append("runway_below_6_months")

                if declared_runway is not None and declared_runway >= 0:
                    abs_diff = abs(declared_runway - runway_months)
                    rel_diff = (abs_diff / runway_months) if runway_months > 0 else abs_diff
                    if abs_diff > Decimal("2.0") and rel_diff > Decimal("0.25"):
                        if severity != "critical":
                            severity = "warning"
                        issues.append("declared_runway_mismatch")
                        expected_vs_stated = {
                            "label_en": "Effective Runway (months)",
                            "label_nl": "Effectieve Runway (maanden)",
                            "stated": f"{_fmt(declared_runway, _QUANT_1)} mo",
                            "computed": f"{runway_months_str} mo (cash-zero {cash_zero_date_str})",
                        }

            computed = {
                "total_monthly_costs_eur": _fmt(total_costs),
                "net_monthly_burn_eur": _fmt(net_burn),
                "runway_months": runway_months_str,
                "cash_zero_date": cash_zero_date_str,
                "self_sustaining_cash_flow": self_sustaining,
            }
            inputs_used = {
                "cash_reserve_eur": _fmt(cash_reserve),
                "monthly_fixed_costs_eur": _fmt(fixed_costs),
                "monthly_variable_costs_eur": _fmt(variable_costs),
                "monthly_revenue_eur": _fmt(monthly_revenue),
                "monthly_outside_income_eur": _fmt(outside_income),
                "income_stable": income_stable,
            }

        status = "critical" if severity == "critical" else ("warning" if severity == "warning" else "ok")
        return {
            "id": "CHECK_BURN_RUNWAY",
            "category": "runway",
            "status": status,
            "severity": severity,
            "blocking": blocking,
            "title_en": "Net Burn & Cash-Zero Runway Date",
            "title_nl": "Netto Burn & Cash-Zero Runwaydatum",
            "explanation_en": (
                "Cash inflows cover monthly costs (zero net burn)."
                if self_sustaining
                else f"Net burn €{computed['net_monthly_burn_eur']}/mo gives {computed['runway_months']} months runway (cash-zero {computed['cash_zero_date']})."
            ),
            "explanation_nl": (
                "Maandelijkse inkomsten dekken de vaste en variabele lasten (nul netto burn)."
                if self_sustaining
                else f"Netto burn €{computed['net_monthly_burn_eur']}/mnd geeft {computed['runway_months']} maanden runway (cash-zero {computed['cash_zero_date']})."
            ),
            "recommendation_en": (
                "Reduce fixed monthly commitments or build outside income before irreversible spend."
                if issues
                else "Monitor cash timing weekly so receipts land before bills come due."
            ),
            "recommendation_nl": (
                "Verlaag vaste maandlasten of behoud neveninkomen voordat je onomkeerbare uitgaven doet."
                if issues
                else "Bewaak wekelijks het kasritme zodat ontvangsten vóór betalingen binnenkomen."
            ),
            "formula": "NetBurn = max(0, Fixed + Variable - Revenue - OutsideIncome); CashZero = RefDate + round(Cash / (NetBurn / 30.4375))",
            "inputs_used": inputs_used,
            "computed_values": computed,
            "expected_vs_stated": expected_vs_stated,
            "source_components": ["finance_capital", "founder_readiness"],
            "source_phase": "phase_1",
            "issues": issues,
            "missing_inputs": [],
        }

    # ------------------------------------------------------------------
    # 3. Bottom-Up vs Top-Down TAM >= SAM >= SOM
    # ------------------------------------------------------------------
    def check_tam_sam_som(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        tam = _pick_decimal(inputs, "tam_eur", "tam")
        sam = _pick_decimal(inputs, "sam_eur", "sam")
        stated_som = _pick_decimal(inputs, "som_eur", "som", "stated_som_eur", "target_som_eur")
        reachable_accounts = _pick_decimal(inputs, "reachable_accounts", "reachable_customers")
        acv = _pick_decimal(inputs, "acv_eur", "acv", "annual_contract_value")
        if acv is None:
            arpu = _pick_decimal(inputs, "arpu_eur", "arpu", "arpu_monthly_revenue_per_customer_eur")
            if arpu is not None and arpu > 0:
                with localcontext() as ctx:
                    ctx.prec = 28
                    acv = arpu * Decimal("12")

        conv_rate, conv_err = _normalize_ratio(
            inputs,
            ratio_keys=("conversion_rate", "expected_conversion_rate"),
            pct_keys=("conversion_rate_pct", "expected_conversion_pct"),
        )

        has_hierarchy = any(v is not None for v in (tam, sam, stated_som))
        has_bottom_up = (
            reachable_accounts is not None and reachable_accounts >= 0
            and conv_rate is not None and conv_err is None
            and acv is not None and acv >= 0
        )

        if not has_hierarchy and not has_bottom_up:
            return {
                "id": "CHECK_TAM_SAM_SOM",
                "category": "market_sizing",
                "status": "insufficient_inputs",
                "severity": "info",
                "blocking": False,
                "title_en": "Bottom-Up vs Top-Down TAM / SAM / SOM",
                "title_nl": "Bottom-Up vs Top-Down TAM / SAM / SOM",
                "explanation_en": "Provide TAM/SAM/SOM and bottom-up inputs (reachable accounts × conversion rate × ACV) to check market sizing consistency.",
                "explanation_nl": "Vul TAM/SAM/SOM en bottom-up invoer (bereikbare accounts × conversie × ACV) in om de marktomvang te toetsen.",
                "recommendation_en": "Quantify reachable accounts, conversion rate, and ACV alongside TAM/SAM/SOM.",
                "recommendation_nl": "Kwantificeer bereikbare accounts, conversieratio en ACV naast TAM/SAM/SOM.",
                "formula": "TAM >= SAM >= SOM; BottomUp_SOM = ReachableAccounts * ConversionRate * ACV; Divergence <= 3.0x",
                "inputs_used": {},
                "computed_values": {},
                "expected_vs_stated": None,
                "source_components": ["market_demand", "economic_model"],
                "source_phase": "phase_3",
                "issues": [],
                "missing_inputs": ["tam_eur", "sam_eur", "som_eur", "reachable_accounts", "conversion_rate", "acv_eur"],
            }

        issues: List[str] = []
        severity = "info"
        blocking = False
        computed: Dict[str, Any] = {}
        inputs_used: Dict[str, Any] = {}
        expected_vs_stated: Optional[Dict[str, Any]] = None

        with localcontext() as ctx:
            ctx.prec = 28

            for label, val in (("tam_eur", tam), ("sam_eur", sam), ("som_eur", stated_som)):
                if val is not None:
                    inputs_used[label] = _fmt(val)
                    if val < 0:
                        severity = "critical"
                        blocking = True
                        issues.append(f"{label}_negative")

            hierarchy_valid = True
            if tam is not None and sam is not None and sam > tam:
                hierarchy_valid = False
                severity = "critical"
                blocking = True
                issues.append("sam_exceeds_tam")
                expected_vs_stated = {
                    "label_en": "TAM >= SAM Hierarchy",
                    "label_nl": "TAM >= SAM Hiërarchie",
                    "stated": f"SAM €{_fmt(sam)} > TAM €{_fmt(tam)}",
                    "computed": f"SAM must be <= €{_fmt(tam)}",
                }
            if sam is not None and stated_som is not None and stated_som > sam:
                hierarchy_valid = False
                severity = "critical"
                blocking = True
                issues.append("som_exceeds_sam")
                expected_vs_stated = {
                    "label_en": "SAM >= SOM Hierarchy",
                    "label_nl": "SAM >= SOM Hiërarchie",
                    "stated": f"SOM €{_fmt(stated_som)} > SAM €{_fmt(sam)}",
                    "computed": f"SOM must be <= €{_fmt(sam)}",
                }
            if tam is not None and stated_som is not None and stated_som > tam:
                hierarchy_valid = False
                severity = "critical"
                blocking = True
                issues.append("som_exceeds_tam")

            computed["hierarchy_valid"] = hierarchy_valid

            bottom_up_som: Optional[Decimal] = None
            if has_bottom_up:
                bottom_up_som = _q(reachable_accounts * conv_rate * acv, _QUANT_2)
                inputs_used["reachable_accounts"] = _fmt(reachable_accounts, Decimal("1"))
                inputs_used["conversion_rate_pct"] = _fmt(conv_rate * Decimal("100"), _QUANT_2)
                inputs_used["acv_eur"] = _fmt(acv)
                computed["bottom_up_som_eur"] = _fmt(bottom_up_som)
                computed["implied_customers"] = _fmt(_q(reachable_accounts * conv_rate, _QUANT_1), _QUANT_1)

                if sam is not None and bottom_up_som > sam:
                    severity = "critical"
                    blocking = True
                    issues.append("bottom_up_som_exceeds_sam")

            if bottom_up_som is not None and stated_som is not None:
                if bottom_up_som > 0 and stated_som > 0:
                    div_ratio = _q(max(stated_som, bottom_up_som) / min(stated_som, bottom_up_som), _QUANT_2)
                elif stated_som == bottom_up_som:
                    div_ratio = Decimal("1.00")
                else:
                    div_ratio = Decimal("999.00")
                computed["som_divergence_ratio"] = _fmt(div_ratio)
                computed["som_divergence_gt_3x"] = div_ratio > Decimal("3.00")
                if div_ratio > Decimal("3.00"):
                    issues.append("tam_sam_som_divergence_gt_3x")
                    if div_ratio > Decimal("5.00"):
                        severity = "critical"
                        blocking = True
                    elif severity != "critical":
                        severity = "warning"
                    expected_vs_stated = expected_vs_stated or {
                        "label_en": "Top-Down vs Bottom-Up SOM",
                        "label_nl": "Top-Down vs Bottom-Up SOM",
                        "stated": f"€{_fmt(stated_som)}",
                        "computed": f"€{_fmt(bottom_up_som)} ({_fmt(div_ratio)}x divergence)",
                    }
            else:
                computed["som_divergence_gt_3x"] = False

        status = "critical" if severity == "critical" else ("warning" if severity == "warning" else "ok")
        return {
            "id": "CHECK_TAM_SAM_SOM",
            "category": "market_sizing",
            "status": status,
            "severity": severity,
            "blocking": blocking,
            "title_en": "Bottom-Up vs Top-Down TAM / SAM / SOM",
            "title_nl": "Bottom-Up vs Top-Down TAM / SAM / SOM",
            "explanation_en": (
                "Market sizing hierarchy or bottom-up vs top-down SOM diverges materially (>3x)."
                if issues
                else "Market sizing hierarchy (TAM >= SAM >= SOM) and bottom-up math are consistent."
            ),
            "explanation_nl": (
                "De hiërarchie van de marktomvang of het verschil tussen bottom-up en top-down SOM wijkt sterk af (>3x)."
                if issues
                else "Marktomvang-hiërarchie (TAM >= SAM >= SOM) en bottom-up berekening kloppen."
            ),
            "recommendation_en": (
                "Reconcile stated SOM with reachable accounts × realistic conversion × ACV, and enforce TAM >= SAM >= SOM."
                if issues
                else "Validate reachable-account conversion rate with outbound/pilot outcomes."
            ),
            "recommendation_nl": (
                "Stem de opgegeven SOM af op bereikbare accounts × realistische conversie × ACV, en borgt TAM >= SAM >= SOM."
                if issues
                else "Toets het conversiepercentage van bereikbare accounts met echte pilotresultaten."
            ),
            "formula": "TAM >= SAM >= SOM; BottomUp_SOM = ReachableAccounts * ConversionRate * ACV; Divergence <= 3.0x",
            "inputs_used": inputs_used,
            "computed_values": computed,
            "expected_vs_stated": expected_vs_stated,
            "source_components": ["market_demand", "economic_model"],
            "source_phase": "phase_3",
            "issues": issues,
            "missing_inputs": [],
        }

    # ------------------------------------------------------------------
    # 4. Founder Weekly Hours vs Outbound & Delivery Capacity
    # ------------------------------------------------------------------
    def check_founder_capacity(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        weekly_hours = _pick_decimal(inputs, "weekly_available_hours", "weekly_hours")
        outbound_touches = _pick_decimal(
            inputs,
            "planned_weekly_outbound_count",
            "weekly_outbound_touches",
            "weekly_sales_calls",
        )
        hours_per_touch = _pick_decimal(inputs, "hours_per_outbound_touch") or Decimal("0.25")
        active_customers = _pick_decimal(inputs, "active_customers", "planned_active_customers")
        delivery_hrs_per_cust = _pick_decimal(inputs, "delivery_hours_per_customer_week") or Decimal("0")
        goal_type = str(inputs.get("venture_goal_type") or "").upper()

        has_workload = (
            outbound_touches is not None
            or (active_customers is not None and delivery_hrs_per_cust > 0)
            or goal_type in ("FULL_TIME_REPLACEMENT", "SCALE_FAST", "FULL_TIME")
        )
        if weekly_hours is None or not has_workload:
            return {
                "id": "CHECK_FOUNDER_CAPACITY",
                "category": "capacity",
                "status": "insufficient_inputs",
                "severity": "info",
                "blocking": False,
                "title_en": "Founder Weekly Hours vs Outbound & Delivery Capacity",
                "title_nl": "Beschikbare Weekuren vs Outbound- & Leveringscapaciteit",
                "explanation_en": "Provide weekly available hours and planned weekly outbound volume (or delivery hours) to check capacity.",
                "explanation_nl": "Vul beschikbare weekuren en gepland wekelijks outbound-volume in om de capaciteit te toetsen.",
                "recommendation_en": "Align weekly outreach targets with real founder hours available.",
                "recommendation_nl": "Stem wekelijkse acquisitiedoelen af op daadwerkelijk beschikbare uren.",
                "formula": "RequiredHours = OutboundCount * HoursPerTouch + ActiveCustomers * DeliveryHoursPerCustomer",
                "inputs_used": {},
                "computed_values": {},
                "expected_vs_stated": None,
                "source_components": ["founder_readiness", "sales_operations", "operations_delivery"],
                "source_phase": "phase_1",
                "issues": [],
                "missing_inputs": [
                    k for k, v in (("weekly_available_hours", weekly_hours),) if v is None
                ] + ([] if has_workload else ["planned_weekly_outbound_count"]),
            }

        with localcontext() as ctx:
            ctx.prec = 28
            outbound_hours = (outbound_touches * hours_per_touch) if (outbound_touches is not None and outbound_touches > 0) else Decimal("0")
            delivery_hours = (active_customers * delivery_hrs_per_cust) if (active_customers is not None and active_customers > 0 and delivery_hrs_per_cust > 0) else Decimal("0")
            required_hours = outbound_hours + delivery_hours
            if required_hours == 0 and goal_type in ("FULL_TIME_REPLACEMENT", "SCALE_FAST", "FULL_TIME"):
                required_hours = Decimal("15")

            max_outbound_capacity = (
                _q(weekly_hours / hours_per_touch, _QUANT_1)
                if (weekly_hours > 0 and hours_per_touch > 0)
                else Decimal("0.0")
            )
            utilization_pct = (
                _q((required_hours / weekly_hours) * Decimal("100"), _QUANT_1)
                if weekly_hours > 0
                else Decimal("999.0")
            )

            issues: List[str] = []
            severity = "info"
            blocking = False
            expected_vs_stated: Optional[Dict[str, Any]] = None

            if weekly_hours <= 0 and required_hours > 0:
                severity = "critical"
                blocking = True
                issues.append("zero_weekly_hours_with_workload")
            elif required_hours > weekly_hours:
                ratio = required_hours / weekly_hours
                if ratio > Decimal("1.5"):
                    severity = "critical"
                    blocking = True
                    issues.append("capacity_overcommitted_critical")
                else:
                    severity = "warning"
                    issues.append("capacity_overcommitted_warning")
                expected_vs_stated = {
                    "label_en": "Weekly Hours Required vs Available",
                    "label_nl": "Benodigde vs Beschikbare Weekuren",
                    "stated": f"{_fmt(required_hours, _QUANT_1)} hrs/wk needed",
                    "computed": f"{_fmt(weekly_hours, _QUANT_1)} hrs/wk available ({_fmt(utilization_pct, _QUANT_1)}%)",
                }
            elif weekly_hours < Decimal("5") and goal_type in ("FULL_TIME_REPLACEMENT", "SCALE_FAST", "FULL_TIME"):
                severity = "warning"
                issues.append("sub_5h_full_time_goal")

        status = "critical" if severity == "critical" else ("warning" if severity == "warning" else "ok")
        return {
            "id": "CHECK_FOUNDER_CAPACITY",
            "category": "capacity",
            "status": status,
            "severity": severity,
            "blocking": blocking,
            "title_en": "Founder Weekly Hours vs Outbound & Delivery Capacity",
            "title_nl": "Beschikbare Weekuren vs Outbound- & Leveringscapaciteit",
            "explanation_en": (
                f"Planned workload requires {_fmt(required_hours, _QUANT_1)} hrs/wk against {_fmt(weekly_hours, _QUANT_1)} hrs/wk available ({_fmt(utilization_pct, _QUANT_1)}% capacity)."
            ),
            "explanation_nl": (
                f"Gepland werk vraagt {_fmt(required_hours, _QUANT_1)} u/wk tegenover {_fmt(weekly_hours, _QUANT_1)} u/wk beschikbaar ({_fmt(utilization_pct, _QUANT_1)}% bezetting)."
            ),
            "recommendation_en": (
                "Reduce weekly outbound target, automate low-value steps, or free up dedicated weekly hours."
                if issues
                else "Weekly outreach and delivery fit within stated founder hours."
            ),
            "recommendation_nl": (
                "Verlaag wekelijkse outbound-aantallen, schrap ruis of maak meer wekelijkse uren vrij."
                if issues
                else "Outbound en levering passen binnen de beschikbare uren."
            ),
            "formula": "RequiredHours = OutboundCount * HoursPerTouch + ActiveCustomers * DeliveryHoursPerCustomer",
            "inputs_used": {
                "weekly_available_hours": _fmt(weekly_hours, _QUANT_1),
                "planned_weekly_outbound_count": _fmt(outbound_touches, Decimal("1")) if outbound_touches is not None else None,
                "hours_per_outbound_touch": _fmt(hours_per_touch),
            },
            "computed_values": {
                "required_weekly_hours": _fmt(required_hours, _QUANT_1),
                "max_weekly_outbound_capacity": _fmt(max_outbound_capacity, _QUANT_1),
                "capacity_utilization_pct": _fmt(utilization_pct, _QUANT_1),
            },
            "expected_vs_stated": expected_vs_stated,
            "source_components": ["founder_readiness", "sales_operations", "operations_delivery"],
            "source_phase": "phase_1",
            "issues": issues,
            "missing_inputs": [],
        }

    # ------------------------------------------------------------------
    # 5. VAT / Ex-VAT Consistency
    # ------------------------------------------------------------------
    def check_vat_consistency(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        price_excl = _pick_decimal(inputs, "price_excl_vat")
        price_incl = _pick_decimal(inputs, "price_incl_vat")
        vat_rate_pct = _pick_decimal(inputs, "vat_rate_pct", "btw_rate_pct")
        rev_incl_vat = inputs.get("revenue_includes_vat")
        costs_incl_vat = inputs.get("costs_include_vat")

        has_prices = price_excl is not None and price_incl is not None
        has_basis_mix = rev_incl_vat is True and costs_incl_vat is False
        has_basis_both = isinstance(rev_incl_vat, bool) and isinstance(costs_incl_vat, bool)

        if not has_prices and not has_basis_both:
            return {
                "id": "CHECK_VAT_CONSISTENCY",
                "category": "tax_vat",
                "status": "insufficient_inputs",
                "severity": "info",
                "blocking": False,
                "title_en": "VAT / Ex-VAT Consistency",
                "title_nl": "BTW / Ex-BTW Consistentie",
                "explanation_en": "Provide ex-VAT and incl-VAT prices (or VAT accounting basis flags) to check consistency.",
                "explanation_nl": "Vul prijzen ex- en incl. btw in (of btw-grondslag) om btw-consistentie te controleren.",
                "recommendation_en": "Keep all unit economics and financial models consistently ex-VAT.",
                "recommendation_nl": "Reken alle unit economics en financiële modellen consequent exclusief btw door.",
                "formula": "PriceInclVAT = PriceExclVAT * (1 + VATRate / 100)",
                "inputs_used": {},
                "computed_values": {},
                "expected_vs_stated": None,
                "source_components": ["economic_model", "legal_compliance"],
                "source_phase": "phase_4",
                "issues": [],
                "missing_inputs": ["price_excl_vat", "price_incl_vat"],
            }

        issues: List[str] = []
        severity = "info"
        blocking = False
        computed: Dict[str, Any] = {}
        inputs_used: Dict[str, Any] = {}
        expected_vs_stated: Optional[Dict[str, Any]] = None

        with localcontext() as ctx:
            ctx.prec = 28
            if has_prices:
                inputs_used["price_excl_vat"] = _fmt(price_excl)
                inputs_used["price_incl_vat"] = _fmt(price_incl)
                if price_excl < 0 or price_incl < 0 or price_incl < price_excl:
                    severity = "critical"
                    blocking = True
                    issues.append("invalid_vat_price_order")
                elif price_excl > 0:
                    implied_pct = _q(((price_incl - price_excl) / price_excl) * Decimal("100"), _QUANT_1)
                    computed["implied_vat_rate_pct"] = _fmt(implied_pct, _QUANT_1)
                    if vat_rate_pct is not None:
                        inputs_used["vat_rate_pct"] = _fmt(vat_rate_pct, _QUANT_1)
                        expected_incl = _q(price_excl * (Decimal("1") + vat_rate_pct / Decimal("100")), _QUANT_2)
                        computed["expected_price_incl_vat"] = _fmt(expected_incl)
                        if abs(expected_incl - price_incl) > Decimal("0.02"):
                            severity = "critical"
                            blocking = True
                            issues.append("vat_price_mismatch")
                            expected_vs_stated = {
                                "label_en": "Price incl. VAT",
                                "label_nl": "Prijs incl. btw",
                                "stated": f"€{_fmt(price_incl)}",
                                "computed": f"€{_fmt(expected_incl)} (at {_fmt(vat_rate_pct, _QUANT_1)}% VAT)",
                            }
                    else:
                        if not any(abs(implied_pct - rate) <= Decimal("0.5") for rate in _VALID_NL_VAT_RATES):
                            severity = "warning"
                            issues.append("non_standard_nl_vat_rate")

            if has_basis_mix:
                if severity != "critical":
                    severity = "warning"
                issues.append("vat_margin_basis_mixed")
                computed["vat_basis_consistent"] = False
                expected_vs_stated = expected_vs_stated or {
                    "label_en": "VAT Accounting Basis",
                    "label_nl": "BTW-grondslag",
                    "stated": "Revenue incl. VAT vs Costs excl. VAT",
                    "computed": "Both must be excl. VAT (or margin is overstated)",
                }
            elif has_basis_both:
                computed["vat_basis_consistent"] = True

        status = "critical" if severity == "critical" else ("warning" if severity == "warning" else "ok")
        return {
            "id": "CHECK_VAT_CONSISTENCY",
            "category": "tax_vat",
            "status": status,
            "severity": severity,
            "blocking": blocking,
            "title_en": "VAT / Ex-VAT Consistency",
            "title_nl": "BTW / Ex-BTW Consistentie",
            "explanation_en": (
                "VAT pricing or ex-VAT/incl-VAT margin basis is inconsistent."
                if issues
                else "VAT calculation and ex-VAT accounting basis are consistent."
            ),
            "explanation_nl": (
                "De btw-berekening of de ex-btw/incl-btw margegrondslag is inconsistent."
                if issues
                else "De btw-berekening en ex-btw grondslag zijn consistent."
            ),
            "recommendation_en": (
                "Use ex-VAT amounts across revenue, COGS, and unit economics, and align incl-VAT customer quotes to 0%/9%/21%."
                if issues
                else "Keep commercial financial models strictly ex-VAT."
            ),
            "recommendation_nl": (
                "Gebruik ex-btw bedragen voor omzet, kostprijs en unit economics en lijn klantprijzen uit met 0%/9%/21% btw."
                if issues
                else "Houd commerciële modellen consequent exclusief btw."
            ),
            "formula": "PriceInclVAT = PriceExclVAT * (1 + VATRate / 100)",
            "inputs_used": inputs_used,
            "computed_values": computed,
            "expected_vs_stated": expected_vs_stated,
            "source_components": ["economic_model", "legal_compliance"],
            "source_phase": "phase_4",
            "issues": issues,
            "missing_inputs": [],
        }

    # ------------------------------------------------------------------
    # 6. Dutch Stichting / ANBI >= 90% Public-Benefit & Zero-Dividend
    # ------------------------------------------------------------------
    def check_stichting_anbi(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        entity_track = str(inputs.get("entity_track") or "").upper()
        legal_form = str(inputs.get("legal_form") or "").lower()
        is_stichting = entity_track == "STICHTING" or legal_form in ("stichting", "stichting_anbi")

        public_spend = _pick_decimal(inputs, "public_benefit_spend_eur", "algemeen_nut_spend_eur")
        admin_overhead = _pick_decimal(inputs, "admin_overhead_eur", "management_overhead_eur")
        fundraising_cost = _pick_decimal(inputs, "fundraising_cost_eur")
        total_budget = _pick_decimal(inputs, "total_budget_eur", "annual_budget_eur")
        dividend_eur = _pick_decimal(inputs, "dividend_distribution_eur")
        profit_dist_pct = _pick_decimal(inputs, "profit_distribution_pct")
        distributes_dividends = inputs.get("distributes_dividends")
        has_equity_shareholders = inputs.get("has_equity_shareholders")
        board_count = _pick_decimal(inputs, "board_member_count", "bestuur_member_count")

        if total_budget is None and public_spend is not None and (admin_overhead is not None or fundraising_cost is not None):
            total_budget = public_spend + (admin_overhead or Decimal("0")) + (fundraising_cost or Decimal("0"))

        has_anbi_data = any(
            v is not None
            for v in (public_spend, total_budget, dividend_eur, profit_dist_pct, distributes_dividends, has_equity_shareholders, board_count)
        )
        if not is_stichting and not has_anbi_data:
            return {
                "id": "CHECK_STICHTING_ANBI",
                "category": "stichting_anbi",
                "status": "insufficient_inputs",
                "severity": "info",
                "blocking": False,
                "title_en": "Stichting & ANBI >= 90% Public-Benefit Compliance",
                "title_nl": "Stichting & ANBI >= 90% Algemeen-Nut Toets",
                "explanation_en": "Not applicable or awaiting Stichting/ANBI budget allocation inputs.",
                "explanation_nl": "Niet van toepassing of wachtend op Stichting/ANBI-begrotingsgegevens.",
                "recommendation_en": "Select Stichting track to validate >=90% public-benefit spend and zero-dividend compliance.",
                "recommendation_nl": "Kies het Stichting-spoor om >=90% algemeen-nutbesteding en het uitkeringsverbod te toetsen.",
                "formula": "PublicBenefitPct = (PublicBenefitSpend / TotalBudget) * 100 >= 90.0%; Dividend = 0 (Art. 2:285 BW & Art. 5b AWR)",
                "inputs_used": {},
                "computed_values": {},
                "expected_vs_stated": None,
                "source_components": ["legal_compliance", "ownership_rights", "governance_decisions"],
                "source_phase": "phase_4",
                "issues": [],
                "missing_inputs": ["public_benefit_spend_eur", "total_budget_eur"],
            }

        issues: List[str] = []
        severity = "info"
        blocking = False
        computed: Dict[str, Any] = {}
        inputs_used: Dict[str, Any] = {"entity_track": entity_track or "STICHTING"}
        expected_vs_stated: Optional[Dict[str, Any]] = None

        if (
            distributes_dividends is True
            or has_equity_shareholders is True
            or (dividend_eur is not None and dividend_eur > 0)
            or (profit_dist_pct is not None and profit_dist_pct > 0)
        ):
            severity = "critical"
            blocking = True
            issues.append("stichting_dividend_or_equity_prohibited")
            computed["zero_dividend_compliant"] = False
            expected_vs_stated = {
                "label_en": "Stichting Profit Distribution (Art. 2:285(3) BW)",
                "label_nl": "Uitkeringsverbod Stichting (Art. 2:285 lid 3 BW)",
                "stated": "Dividend / equity distribution configured",
                "computed": "€0.00 / 0% (strictly prohibited for a Stichting)",
            }
        else:
            computed["zero_dividend_compliant"] = True

        if public_spend is not None and total_budget is not None and total_budget > 0 and public_spend >= 0:
            with localcontext() as ctx:
                ctx.prec = 28
                raw_pb_pct = (public_spend / total_budget) * Decimal("100")
                pb_pct_display = _q(raw_pb_pct, _QUANT_2)
                anbi_compliant = raw_pb_pct >= Decimal("90")
                inputs_used["public_benefit_spend_eur"] = _fmt(public_spend)
                inputs_used["total_budget_eur"] = _fmt(total_budget)
                computed["public_benefit_pct"] = _fmt(pb_pct_display, _QUANT_2)
                computed["anbi_90_pct_compliant"] = anbi_compliant
                if not anbi_compliant:
                    severity = "critical"
                    blocking = True
                    issues.append("anbi_public_benefit_below_90_pct")
                    expected_vs_stated = expected_vs_stated or {
                        "label_en": "ANBI Public-Benefit Spend (Art. 5b AWR)",
                        "label_nl": "ANBI Algemeen-Nut Besteding (Art. 5b AWR)",
                        "stated": f"{_fmt(pb_pct_display, _QUANT_2)}%",
                        "computed": ">= 90.00% required for ANBI eligibility",
                    }
        elif is_stichting and not issues:
            return {
                "id": "CHECK_STICHTING_ANBI",
                "category": "stichting_anbi",
                "status": "insufficient_inputs",
                "severity": "info",
                "blocking": False,
                "title_en": "Stichting & ANBI >= 90% Public-Benefit Compliance",
                "title_nl": "Stichting & ANBI >= 90% Algemeen-Nut Toets",
                "explanation_en": "Stichting selected; add total budget and public-benefit spend to verify the >=90% ANBI threshold.",
                "explanation_nl": "Stichting geselecteerd; vul totaalbudget en algemeen-nutbesteding in voor de >=90% ANBI-toets.",
                "recommendation_en": "Enter public-benefit spend and overhead/fundraising budget in the Stichting ANBI panel.",
                "recommendation_nl": "Vul algemeen-nutbesteding en beheer-/wervingskosten in bij het Stichting ANBI-paneel.",
                "formula": "PublicBenefitPct = (PublicBenefitSpend / TotalBudget) * 100 >= 90.0%; Dividend = 0",
                "inputs_used": inputs_used,
                "computed_values": computed,
                "expected_vs_stated": None,
                "source_components": ["legal_compliance", "ownership_rights", "governance_decisions"],
                "source_phase": "phase_4",
                "issues": [],
                "missing_inputs": ["public_benefit_spend_eur", "total_budget_eur"],
            }

        if board_count is not None:
            inputs_used["board_member_count"] = _fmt(board_count, Decimal("1"))
            computed["board_member_count"] = int(board_count)
            if board_count < Decimal("3"):
                issues.append("anbi_board_below_3_members")
                if legal_form == "stichting_anbi":
                    severity = "critical"
                    blocking = True
                elif severity != "critical":
                    severity = "warning"

        status = "critical" if severity == "critical" else ("warning" if severity == "warning" else "ok")
        return {
            "id": "CHECK_STICHTING_ANBI",
            "category": "stichting_anbi",
            "status": status,
            "severity": severity,
            "blocking": blocking,
            "title_en": "Stichting & ANBI >= 90% Public-Benefit Compliance",
            "title_nl": "Stichting & ANBI >= 90% Algemeen-Nut Toets",
            "explanation_en": (
                "Stichting or ANBI compliance rule violated (check >=90% public-benefit spend, zero-dividend Art. 2:285 BW, and 3-member board)."
                if issues
                else "Stichting zero-dividend and >=90% ANBI public-benefit allocation rules pass."
            ),
            "explanation_nl": (
                "Stichting- of ANBI-norm geschonden (controleer >=90% algemeen nut, uitkeringsverbod Art. 2:285 BW en 3-koppig bestuur)."
                if issues
                else "Stichting voldoet aan het uitkeringsverbod en de >=90% ANBI-norm."
            ),
            "recommendation_en": (
                "Remove any dividend/equity clauses and raise direct public-benefit allocation to >= 90% with >= 3 independent board roles."
                if issues
                else "Maintain >= 90% algemeen nut ratio in your ANBI beleidsplan."
            ),
            "recommendation_nl": (
                "Verwijder dividend-/aandelenbepalingen en breng directe algemeen-nutbesteding naar >= 90% met >= 3 onafhankelijke bestuursleden."
                if issues
                else "Houd de >= 90% algemeen-nutverhouding vast in het ANBI-beleidsplan."
            ),
            "formula": "PublicBenefitPct = (PublicBenefitSpend / TotalBudget) * 100 >= 90.0%; Dividend = 0 (Art. 2:285 BW & Art. 5b AWR)",
            "inputs_used": inputs_used,
            "computed_values": computed,
            "expected_vs_stated": expected_vs_stated,
            "source_components": ["legal_compliance", "ownership_rights", "governance_decisions"],
            "source_phase": "phase_4",
            "issues": issues,
            "missing_inputs": [],
        }

    # ------------------------------------------------------------------
    # 7. Cross-Source FinancialRecord vs Stated Plan Consistency
    # ------------------------------------------------------------------
    def check_financial_record_consistency(self, inputs: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        observed_burn = _pick_decimal(inputs, "financial_records_observed_cost_eur")
        planned_burn = _pick_decimal(inputs, "monthly_fixed_costs_eur", "monthly_essential_burn")
        if observed_burn is None or planned_burn is None or planned_burn <= 0:
            return None

        with localcontext() as ctx:
            ctx.prec = 28
            ratio = _q(observed_burn / planned_burn, _QUANT_2)
            issues: List[str] = []
            severity = "info"
            blocking = False
            expected_vs_stated = None
            if ratio > Decimal("1.50"):
                severity = "critical"
                blocking = True
                issues.append("observed_cost_exceeds_plan_by_50pct")
            elif ratio > Decimal("1.25"):
                severity = "warning"
                issues.append("observed_cost_exceeds_plan_by_25pct")

            if issues:
                expected_vs_stated = {
                    "label_en": "Planned Burn vs Observed FinancialRecords",
                    "label_nl": "Geplande Burn vs Gemeten Financiële Records",
                    "stated": f"€{_fmt(planned_burn)}/mo planned",
                    "computed": f"€{_fmt(observed_burn)}/mo recorded ({_fmt(ratio)}x)",
                }

        status = "critical" if severity == "critical" else ("warning" if severity == "warning" else "ok")
        return {
            "id": "CHECK_FINANCIAL_RECORD_CONSISTENCY",
            "category": "runway",
            "status": status,
            "severity": severity,
            "blocking": blocking,
            "title_en": "Financial Records vs Stated Burn Consistency",
            "title_nl": "Financiële Records vs Opgegeven Burn",
            "explanation_en": (
                f"Recorded FinancialRecord costs (€{_fmt(observed_burn)}) exceed planned burn (€{_fmt(planned_burn)}) by {_fmt(ratio)}x."
                if issues
                else f"Recorded FinancialRecord costs (€{_fmt(observed_burn)}) align with planned burn (€{_fmt(planned_burn)})."
            ),
            "explanation_nl": (
                f"Vastgelegde kosten (€{_fmt(observed_burn)}) overstijgen de geplande burn (€{_fmt(planned_burn)}) met factor {_fmt(ratio)}x."
                if issues
                else f"Vastgelegde kosten (€{_fmt(observed_burn)}) sluiten aan op de geplande burn (€{_fmt(planned_burn)})."
            ),
            "recommendation_en": "Update your Phase 1/4 monthly burn assumption to match observed FinancialRecords." if issues else "Continue logging actual costs as successor FinancialRecords.",
            "recommendation_nl": "Werk je maandelijkse burn-aanname bij zodat deze aansluit op de vastgelegde financiële records." if issues else "Blijf werkelijke kosten vastleggen als opvolgende FinancialRecords.",
            "formula": "ObservedMonthlyCosts / PlannedMonthlyBurn <= 1.25",
            "inputs_used": {
                "financial_records_observed_cost_eur": _fmt(observed_burn),
                "planned_monthly_burn_eur": _fmt(planned_burn),
            },
            "computed_values": {
                "observed_vs_planned_cost_ratio": _fmt(ratio),
            },
            "expected_vs_stated": expected_vs_stated,
            "source_components": ["finance_capital"],
            "source_phase": "phase_4",
            "issues": issues,
            "missing_inputs": [],
        }

    # ------------------------------------------------------------------
    # Pure Decimal Sensitivity Simulator (parity with UI sliders)
    # ------------------------------------------------------------------
    @staticmethod
    def simulate_sensitivity(
        *,
        arpu_eur: Any,
        gross_margin_pct: Any,
        monthly_churn_pct: Any,
        cac_eur: Any,
        cash_reserve_eur: Any = None,
        monthly_net_burn_eur: Any = None,
    ) -> Dict[str, Any]:
        """Pure Decimal sensitivity calculation matching RealityCheckDrawer sliders."""
        arpu = _to_decimal(arpu_eur)
        gm_pct = _to_decimal(gross_margin_pct)
        churn_pct = _to_decimal(monthly_churn_pct)
        cac = _to_decimal(cac_eur)
        cash = _to_decimal(cash_reserve_eur)
        burn = _to_decimal(monthly_net_burn_eur)

        if any(v is None for v in (arpu, gm_pct, churn_pct, cac)):
            return {"status": "insufficient_inputs", "credit_cost": 0}
        if arpu <= 0 or gm_pct <= 0 or gm_pct > 100 or churn_pct <= 0 or churn_pct > 100 or cac <= 0:
            return {"status": "invalid_inputs", "credit_cost": 0}

        with localcontext() as ctx:
            ctx.prec = 28
            gm_ratio = gm_pct / Decimal("100")
            churn_ratio = churn_pct / Decimal("100")
            monthly_gp = arpu * gm_ratio
            ltv = _q(monthly_gp / churn_ratio, _QUANT_2)
            ltv_cac = _q(ltv / cac, _QUANT_2)
            payback = _q(cac / monthly_gp, _QUANT_1)
            runway = _q(cash / burn, _QUANT_1) if (cash is not None and cash >= 0 and burn is not None and burn > 0) else None

        return {
            "status": "computed",
            "credit_cost": 0,
            "ltv_eur": _fmt(ltv),
            "ltv_cac_ratio": _fmt(ltv_cac),
            "cac_payback_months": _fmt(payback, _QUANT_1),
            "runway_months": _fmt(runway, _QUANT_1) if runway is not None else None,
        }
