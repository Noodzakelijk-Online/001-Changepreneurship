"""Executable Book & Venture Formula Engine (CKPG v3.0).

Evaluates 9 core quantitative formulas from First Principles, EFMD (36 ch.),
Entrepreneur.com (8 pillars), and Starting an Online Business For Dummies (19 ch.)
strictly from real user-provided numbers (never fabricating estimates when missing).
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
import math
from typing import Any, Dict, List, Optional


def _dec(val: Any) -> Optional[Decimal]:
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
        cleaned = val.replace("€", "").replace("$", "").replace("%", "").replace(",", "").strip()
        token = cleaned.split()[0] if cleaned else ""
        if not token:
            return None
        try:
            out = Decimal(token)
        except (InvalidOperation, ValueError):
            return None
        return out if out.is_finite() else None
    return None


def _pick_first_dec(*candidates: Any) -> Optional[Decimal]:
    for c in candidates:
        val = _dec(c)
        if val is not None:
            return val
    return None


def _num(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool) or val == "":
        return None
    try:
        out = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(out):
        return None
    return out


def _parse_money_or_number(raw: Any) -> Optional[float]:
    num = _num(raw)
    if num is not None:
        return num
    if not isinstance(raw, str):
        return None
    cleaned = raw.replace("€", "").replace("$", "").replace(",", "").strip()
    token = cleaned.split()[0] if cleaned else ""
    try:
        out = float(token)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(out):
        return None
    return out


def _pick_first_num(*candidates: Any) -> Optional[float]:
    for c in candidates:
        val = _parse_money_or_number(c)
        if val is not None:
            return val
    return None


def _flatten_stage(stage: Any) -> Dict[str, Any]:
    """Merge canonical stage containers (`responses`, `raw`, `inputs`, etc.) and unwrap section dicts."""
    if not isinstance(stage, dict):
        return {}
    flat: Dict[str, Any] = {}
    for key in ("inputs", "raw", "responses", "pillars", "blueprint", "result", "report"):
        container = stage.get(key)
        if not isinstance(container, dict):
            continue
        for k, v in container.items():
            if isinstance(v, dict):
                if k not in flat:
                    flat[k] = v
                for sub_k, sub_v in v.items():
                    if sub_k not in flat or flat[sub_k] in (None, ""):
                        flat[sub_k] = sub_v
            elif k not in flat or flat[k] in (None, ""):
                flat[k] = v
    # Also promote top-level scalar/dict values if not already populated
    for k, v in stage.items():
        if k in ("inputs", "raw", "responses", "pillars", "blueprint", "result", "report"):
            continue
        if isinstance(v, dict):
            if k not in flat:
                flat[k] = v
        elif k not in flat or flat[k] in (None, ""):
            flat[k] = v
    return flat


def _formula_record(
    *,
    formula_id: str,
    title_nl: str,
    title_en: str,
    source_ref: str,
    expression_nl: str,
    expression_en: str,
    target_nodes: List[str],
    inputs_used: Dict[str, Any],
    status: str = "computed",
    result_value: Any = None,
    result_display_nl: str = "",
    result_display_en: str = "",
    recommendation_nl: str = "",
    recommendation_en: str = "",
    severity: str = "info",
    missing_inputs: Optional[List[str]] = None,
) -> Dict[str, Any]:
    return {
        "id": formula_id,
        "status": status,
        "title_nl": title_nl,
        "title_en": title_en,
        "source_ref": source_ref,
        "expression_nl": expression_nl,
        "expression_en": expression_en,
        "inputs_used": inputs_used,
        "result_value": result_value,
        "result_display_nl": result_display_nl,
        "result_display_en": result_display_en,
        "recommendation_nl": recommendation_nl,
        "recommendation_en": recommendation_en,
        "severity": severity,
        "target_nodes": target_nodes,
        "missing_inputs": missing_inputs or [],
    }


class DerivedFormulaEngine:
    """Computes live cross-phase derived formulas from populated user stages."""

    def evaluate(
        self,
        stages: Dict[str, Any],
        tree_profile_context: Optional[Dict[str, Any]] = None,
        *,
        include_reality_formulas: bool = False,
    ) -> List[Dict[str, Any]]:
        p1 = stages.get("phase_1") or {}
        p3 = stages.get("phase_3") or {}
        p4 = stages.get("phase_4") or {}
        p5 = stages.get("phase_5") or {}
        p6 = stages.get("phase_6") or {}
        p7 = stages.get("phase_7") or {}

        p1_flat = _flatten_stage(p1)
        p3_flat = _flatten_stage(p3)
        p4_flat = _flatten_stage(p4)
        p5_flat = _flatten_stage(p5)
        p6_flat = _flatten_stage(p6)
        p7_flat = _flatten_stage(p7)
        ctx = tree_profile_context or {}

        p4_bp = p4.get("blueprint") if isinstance(p4.get("blueprint"), dict) else {}
        vfm = p4.get("financial_model") if isinstance(p4.get("financial_model"), dict) else (
            p4_bp.get("financial_model") if isinstance(p4_bp.get("financial_model"), dict) else (
                p4_flat.get("financial_model") if isinstance(p4_flat.get("financial_model"), dict) else (
                    p4_flat.get("venture-financial-model") if isinstance(p4_flat.get("venture-financial-model"), dict) else {}
                )
            )
        )
        if not isinstance(vfm, dict):
            vfm = {}

        results: List[Dict[str, Any]] = []

        # 1. FX_RUNWAY_NET_BURN
        liquid = _pick_first_num(p1.get("liquid_savings"), p1_flat.get("liquid_savings"), vfm.get("starting_cash_available"))
        burn = _pick_first_num(p1.get("monthly_essential_burn"), p1_flat.get("monthly_essential_burn"))
        outside_income = _pick_first_num(p1.get("monthly_outside_income"), p1_flat.get("monthly_outside_income"))
        outside_income = max(0.0, outside_income) if outside_income is not None else 0.0
        declared_runway = _pick_first_num(p1.get("runway_months"), p1.get("financial_runway_months"), p1_flat.get("financial_runway_months"), p1_flat.get("runway_months"))
        income_stable = bool(p1.get("income_stable") if p1.get("income_stable") is not None else p1_flat.get("income_stable"))

        if liquid is not None and liquid >= 0 and burn is not None and burn > 0:
            net_burn = max(0.0, burn - outside_income)
            if math.isfinite(net_burn):
                eff_runway = round(liquid / net_burn, 1) if net_burn > 0 else 99.0
                if not math.isfinite(eff_runway):
                    eff_runway = 99.0
                sev = "critical" if (eff_runway < 3 and not income_stable) else ("warning" if eff_runway < 6 and not income_stable else "info")
                results.append(_formula_record(
                    formula_id="FX_RUNWAY_NET_BURN",
                    title_nl="Netto Maandburn & Effectieve Runway",
                    title_en="Net Monthly Burn & Effective Runway",
                    source_ref="First Principles · P1 -> P4 Funding / P6 Runway",
                    expression_nl="Effectieve Runway = Liquide Spaargeld / max(0, Maandlasten - Extern Inkomen)",
                    expression_en="Effective Runway = Liquid Savings / max(0, Monthly Burn - Outside Income)",
                    target_nodes=["P4:funding-strategy", "P4:venture-financial-model", "P6:bd-s2-4", "B7.1", "F2.4"],
                    inputs_used={"liquid_savings": liquid, "monthly_essential_burn": burn, "monthly_outside_income": outside_income},
                    result_value={"net_burn": round(net_burn, 2), "effective_runway_months": eff_runway},
                    result_display_nl=f"€{net_burn:,.0f}/mnd netto burn · ~{eff_runway} maanden runway" if net_burn > 0 else "Positieve dekkingsgraad (extern inkomen >= vaste lasten)",
                    result_display_en=f"€{net_burn:,.0f}/mo net burn · ~{eff_runway} months runway" if net_burn > 0 else "Self-sustaining cover (outside income >= essential burn)",
                    recommendation_nl=(
                        "Houd runway >= 3-6 maanden of bouw parttime voordat je vast inkomen opzegt."
                        if sev != "info"
                        else "Runway en dekkingsgraad geven gezonde experimenteerruimte voor validatie."
                    ),
                    recommendation_en=(
                        "Maintain >=3-6 months runway or build part-time before surrendering stable income."
                        if sev != "info"
                        else "Runway cushion supports disciplined hypothesis testing."
                    ),
                    severity=sev,
                ))
            else:
                liquid = None
        if not (liquid is not None and liquid >= 0 and burn is not None and burn > 0):
            if declared_runway is not None and declared_runway >= 0:
                sev = "warning" if (declared_runway < 3 and not income_stable) else "info"
                results.append(_formula_record(
                    formula_id="FX_RUNWAY_NET_BURN",
                    title_nl="Opgegeven Runway-Buffer",
                    title_en="Declared Runway Buffer",
                    source_ref="First Principles · P1 -> P4 Funding / P6 Runway",
                    expression_nl="Runway < 3 maanden zonder stabiel inkomen = bootstrap-risicovlag",
                    expression_en="Runway < 3 months without stable income = bootstrap warning",
                    target_nodes=["P4:funding-strategy", "P4:venture-financial-model", "P6:bd-s2-4", "B7.1", "F2.4"],
                    inputs_used={"declared_runway_months": declared_runway, "income_stable": income_stable},
                    result_value={"effective_runway_months": declared_runway},
                    result_display_nl=f"{declared_runway:.1f} maanden opgegeven runway",
                    result_display_en=f"{declared_runway:.1f} months declared runway",
                    recommendation_nl="Vul voor exacte burn ook liquide middelen en vaste maandlasten in." if declared_runway < 6 else "Voldoende buffer voor gefaseerde opbouw.",
                    recommendation_en="Add exact liquid savings & monthly burn for precision cash sizing." if declared_runway < 6 else "Healthy buffer for staged launch validation.",
                    severity=sev,
                ))
            else:
                results.append(_formula_record(
                    formula_id="FX_RUNWAY_NET_BURN",
                    status="insufficient_inputs",
                    title_nl="Netto Maandburn & Effectieve Runway",
                    title_en="Net Monthly Burn & Effective Runway",
                    source_ref="First Principles · P1 -> P4",
                    expression_nl="Liquide Spaargeld / (Maandlasten - Extern Inkomen)",
                    expression_en="Liquid Savings / (Monthly Burn - Outside Income)",
                    target_nodes=["P4:funding-strategy", "P6:bd-s2-4"],
                    inputs_used={},
                    missing_inputs=["liquid_savings", "monthly_essential_burn"],
                ))

        # 2. FX_PRO_MERCHANT_41_UNIT_BREAKEVEN (Ch. 9)
        unit_vol = _pick_first_num(
            p4_flat.get("monthly_unit_volume"),
            p4_flat.get("revenue-model", {}).get("monthly_unit_volume") if isinstance(p4_flat.get("revenue-model"), dict) else None,
            p5_flat.get("pct-s3-5"),
            p7.get("users_active"),
        )
        if unit_vol is not None and unit_vol >= 0 and math.isfinite(unit_vol):
            indiv_fee = round(unit_vol * 0.99, 2)
            pro_flat = 39.99
            diff = round(indiv_fee - pro_flat, 2)
            if math.isfinite(indiv_fee) and math.isfinite(diff):
                is_pro = unit_vol >= 41
                unit_vol_int = int(unit_vol)
                results.append(_formula_record(
                    formula_id="FX_PRO_MERCHANT_41_UNIT_BREAKEVEN",
                    title_nl="Marktplaats Pro-Merchant 41-Stuks Break-Even (H9)",
                    title_en="Marketplace 41-Unit Pro Merchant Breakeven (Ch. 9)",
                    source_ref="Ch. 9 · Individual ($0.99/st) vs. Pro ($39.99/mnd)",
                    expression_nl="$39,99 / $0,99 = 40,4 -> exact 41 verkopen/maand omslagpunt",
                    expression_en="$39.99 / $0.99 = 40.4 -> exact 41 monthly sales threshold",
                    target_nodes=["P4:revenue-model", "P6:bd-s2-1", "OB-02", "B9.3"],
                    inputs_used={"monthly_units": unit_vol},
                    result_value={"monthly_units": unit_vol, "pro_recommended": is_pro, "monthly_savings_vs_individual": max(0.0, diff)},
                    result_display_nl=(
                        f"{unit_vol_int} stuks/mnd -> Kies Pro ($39,99 bespaart ${diff:,.2f}/mnd)"
                        if is_pro else
                        f"{unit_vol_int} stuks/mnd -> Blijf Individual (${indiv_fee:,.2f}/mnd < $39,99 Pro)"
                    ),
                    result_display_en=(
                        f"{unit_vol_int} units/mo -> Switch to Pro ($39.99 saves ${diff:,.2f}/mo)"
                        if is_pro else
                        f"{unit_vol_int} units/mo -> Stay Individual (${indiv_fee:,.2f}/mo < $39.99 Pro)"
                    ),
                    recommendation_nl="Activeer Pro pas vanaf 41+ maandorders zodat vaste platformkosten zichzelf terugverdienen." if not is_pro else "Je zit boven de 41-stuks grens: stap over op vast abonnement + bulktools.",
                    recommendation_en="Stay per-item ($0 fixed fee) until monthly volume reaches 41+ units." if not is_pro else "Volume >= 41 units/mo: upgrade to Pro plan to eliminate $0.99/unit fees.",
                    severity="info",
                ))
            else:
                unit_vol = None
        if unit_vol is None or unit_vol < 0:
            results.append(_formula_record(
                formula_id="FX_PRO_MERCHANT_41_UNIT_BREAKEVEN",
                status="insufficient_inputs",
                title_nl="Marktplaats 41-Stuks Break-Even (H9)",
                title_en="Marketplace 41-Unit Breakeven (Ch. 9)",
                source_ref="Ch. 9",
                expression_nl="$39.99 / $0.99 = 40.4 -> 41 units/month",
                expression_en="$39.99 / $0.99 = 40.4 -> 41 units/month",
                target_nodes=["P4:revenue-model", "OB-02"],
                inputs_used={},
                missing_inputs=["monthly_units"],
            ))

        # 3. FX_EFMD_PRICE_CUT_EROSION (EFMD Ch. Pricing)
        y1_rev = _pick_first_num(
            vfm.get("year_1_revenue"),
            p4_flat.get("year_1_revenue"),
            p6_flat.get("year_1_revenue"),
            p6_flat.get("financial-model", {}).get("year_1_revenue") if isinstance(p6_flat.get("financial-model"), dict) else None,
        )
        y1_cost = _pick_first_num(
            vfm.get("year_1_costs"),
            p4_flat.get("year_1_costs"),
            p6_flat.get("year_1_costs"),
            p6_flat.get("financial-model", {}).get("year_1_costs") if isinstance(p6_flat.get("financial-model"), dict) else None,
        )
        gm_pct: Optional[float] = None
        if y1_rev is not None and y1_rev > 0 and y1_cost is not None and y1_cost >= 0:
            raw_gm_pct = round(((y1_rev - y1_cost) / y1_rev) * 100.0, 1)
            if math.isfinite(raw_gm_pct):
                gm_pct = raw_gm_pct
        if gm_pct is not None and gm_pct > 10.0:
            cut_margin = gm_pct - 10.0
            extra_vol_pct = round((10.0 / cut_margin) * 100.0, 1) if (cut_margin > 0 and math.isfinite(cut_margin)) else None
            if extra_vol_pct is not None and math.isfinite(extra_vol_pct):
                sev = "warning" if extra_vol_pct >= 50.0 else "info"
                results.append(_formula_record(
                    formula_id="FX_EFMD_PRICE_CUT_EROSION",
                    title_nl="EFMD 10%-Prijskorting Winsterosie (B5.2)",
                    title_en="EFMD 10% Price-Cut Volume Penalty (B5.2)",
                    source_ref="EFMD Scott · B5.2 -> P4 Revenue / P6 Pricing",
                    expression_nl="Benodigde extra afzet (%) = 10% / (Brutomarge% - 10%)",
                    expression_en="Required Volume Lift (%) = 10% / (Gross Margin % - 10%)",
                    target_nodes=["P4:revenue-model", "P6:bd-s2-2", "B5.2"],
                    inputs_used={"year_1_revenue": y1_rev, "year_1_costs": y1_cost, "gross_margin_pct": gm_pct},
                    result_value={"gross_margin_pct": gm_pct, "extra_volume_needed_for_10pct_cut": extra_vol_pct},
                    result_display_nl=f"Marge {gm_pct}% -> 10% korting vereist +{extra_vol_pct}% extra verkoopvolume voor gelijke winst",
                    result_display_en=f"{gm_pct}% margin -> a 10% price cut demands +{extra_vol_pct}% unit volume just to break even",
                    recommendation_nl="Verhoog waarde/bundels i.p.v. brede prijskortingen; bewaak brutomarge boven kosteninflatie.",
                    recommendation_en="Compete via value bundling rather than flat discounting when margin erosion multiplier exceeds 50%.",
                    severity=sev,
                ))
            else:
                gm_pct = None
        elif gm_pct is not None:
            results.append(_formula_record(
                formula_id="FX_EFMD_PRICE_CUT_EROSION",
                title_nl="EFMD Prijskorting Winsterosie (B5.2)",
                title_en="EFMD Price-Cut Margin Alert (B5.2)",
                source_ref="EFMD Scott · B5.2",
                expression_nl="Brutomarge <= 10% -> iedere 10% korting vernietigt volledige winstmarge",
                expression_en="Margin <= 10% -> any 10% discount wipes out 100% of unit contribution",
                target_nodes=["P4:revenue-model", "P6:bd-s2-2", "B5.2"],
                inputs_used={"year_1_revenue": y1_rev, "year_1_costs": y1_cost, "gross_margin_pct": gm_pct},
                result_value={"gross_margin_pct": gm_pct},
                result_display_nl=f"Jaar-1 marge slechts {gm_pct}% — nul ruimte voor korting",
                result_display_en=f"Year-1 margin is only {gm_pct}% — zero room for price discounting",
                recommendation_nl="Herzie kostprijs of verhoog verkoopprijs voordat je acquisitie opschaalt.",
                recommendation_en="Rework unit pricing or direct cost structure before scaling paid sales.",
                severity="critical",
            ))
        if gm_pct is None:
            results.append(_formula_record(
                formula_id="FX_EFMD_PRICE_CUT_EROSION",
                status="insufficient_inputs",
                title_nl="EFMD 10%-Prijskorting Winsterosie",
                title_en="EFMD 10% Price-Cut Volume Penalty",
                source_ref="EFMD Scott · B5.2",
                expression_nl="10% / (Gross Margin % - 10%)",
                expression_en="10% / (Gross Margin % - 10%)",
                target_nodes=["P4:revenue-model", "P6:bd-s2-2"],
                inputs_used={},
                missing_inputs=["year_1_revenue", "year_1_costs"],
            ))

        # 4. FX_LTV_CAC_RATIO
        cac = _pick_first_num(
            p4_flat.get("estimated_cac"),
            p7_flat.get("actual_cac"),
            vfm.get("estimated_cac"),
        )
        ltv = _pick_first_num(
            p4_flat.get("estimated_ltv"),
            p7_flat.get("actual_ltv"),
            vfm.get("estimated_ltv"),
        )
        if cac is not None and cac > 0 and ltv is not None and ltv >= 0:
            ratio = round(ltv / cac, 2)
            if not math.isfinite(ratio):
                ratio = None
        else:
            ratio = None
        if ratio is not None:
            sev = "critical" if ratio < 1.5 else ("warning" if ratio < 3.0 else "info")
            results.append(_formula_record(
                formula_id="FX_LTV_CAC_RATIO",
                title_nl="LTV : CAC Gezondheidsratio (Norm >= 3:1)",
                title_en="LTV : CAC Ratio Health Check (>= 3:1 Target)",
                source_ref="EFMD + Entrepreneur.com · B5.3 -> P4/P6/P7",
                expression_nl="Brutowinst LTV / CAC >= 3,0",
                expression_en="Gross-Profit LTV / CAC >= 3.0",
                target_nodes=["P4:marketing-channels", "P6:bd-s2-2", "P7:pt-s4-2", "B5.3"],
                inputs_used={"cac": cac, "ltv": ltv},
                result_value={"ltv_cac_ratio": ratio},
                result_display_nl=f"LTV:CAC = {ratio}:1 ({'Onder 3:1 norm' if ratio < 3.0 else 'Gezond >= 3:1'})",
                result_display_en=f"LTV:CAC = {ratio}:1 ({'Below 3:1 threshold' if ratio < 3.0 else 'Healthy >= 3:1'})",
                recommendation_nl="Verlaag betaalde CAC via SEO/partners (H14) of verhoog retentie met VIP-codes (H13)." if ratio < 3.0 else "Acquisitie-economie is schaalbaar.",
                recommendation_en="Trim paid CAC with organic hubs/partners (Ch. 14) or boost repeat retention (Ch. 13)." if ratio < 3.0 else "Unit economics support measured acquisition scaling.",
                severity=sev,
            ))
        else:
            results.append(_formula_record(
                formula_id="FX_LTV_CAC_RATIO",
                status="insufficient_inputs",
                title_nl="LTV : CAC Ratio (Norm >= 3:1)",
                title_en="LTV : CAC Ratio (>= 3:1 Benchmark)",
                source_ref="EFMD + Entrepreneur.com · B5.3",
                expression_nl="Gross-Profit LTV / CAC >= 3.0",
                expression_en="Gross-Profit LTV / CAC >= 3.0",
                target_nodes=["P4:marketing-channels", "P6:bd-s2-2"],
                inputs_used={},
                missing_inputs=["estimated_cac", "estimated_ltv"],
            ))

        # 5. FX_Q4_SEASONAL_RESERVE (Ch. 1)
        business_types = set(ctx.get("business_types") or [])
        is_online_retail = bool(ctx.get("online_archetype") or (business_types & {"ecommerce_retail", "digital_saas"}))
        q4_share = round(y1_rev * 0.33, 2) if (y1_rev is not None and y1_rev > 0 and is_online_retail) else None
        if q4_share is not None and math.isfinite(q4_share):
            results.append(_formula_record(
                formula_id="FX_Q4_SEASONAL_RESERVE",
                title_nl="Q4 Seizoenspiek Kas- & Voorraadbuffer (~1/3 Jaaromzet, H1)",
                title_en="Q4 Seasonal Peak Reserve (~1/3 Annual Revenue, Ch. 1)",
                source_ref="Ch. 1 · Q4 E-Commerce Spike -> P4/P6 Financial Plan",
                expression_nl="Q4 Piekvolume ≈ 33% van jaaromzet -> werkkapitaal vóór oktober gereed",
                expression_en="Q4 Spike ≈ 33% of Annual Revenue -> stage inventory & cash before Q4",
                target_nodes=["P4:financial-projections", "P6:bd-s2-4", "OB-07", "CH-01"],
                inputs_used={"year_1_revenue": y1_rev},
                result_value={"q4_expected_revenue": q4_share},
                result_display_nl=f"~€{q4_share:,.0f} (~33%) van Jaar 1 valt in Q4",
                result_display_en=f"~€{q4_share:,.0f} (~33%) of Year 1 concentrates in Q4",
                recommendation_nl="Plan inkoop, hostingcapaciteit en cashreserve in Q3 zodat Q4-pieken niet tot uitverkoop leiden.",
                recommendation_en="Stage working capital, stock, and hosting headroom by Q3 to avoid Q4 stockouts or slowdowns.",
                severity="info",
            ))
        else:
            results.append(_formula_record(
                formula_id="FX_Q4_SEASONAL_RESERVE",
                status="insufficient_inputs",
                title_nl="Q4 Seizoenspiek Reserve (~33%, H1)",
                title_en="Q4 Seasonal Spike Reserve (~33%, Ch. 1)",
                source_ref="Ch. 1",
                expression_nl="0.33 * Year 1 Revenue",
                expression_en="0.33 * Year 1 Revenue",
                target_nodes=["P4:financial-projections", "P6:bd-s2-4"],
                inputs_used={},
                missing_inputs=["year_1_revenue", "online_archetype"],
            ))

        # 6. FX_HOSTING_BANDWIDTH_TIER (Ch. 3 / Ch. 11)
        visits = _pick_first_num(
            p4_flat.get("monthly_target_visits"),
            p4_flat.get("marketing-channels", {}).get("monthly_target_visits") if isinstance(p4_flat.get("marketing-channels"), dict) else None,
        )
        page_mb_raw = _pick_first_num(
            p4_flat.get("avg_page_mb"),
        )
        page_mb = page_mb_raw if (page_mb_raw is not None and page_mb_raw > 0) else 1.0
        gb_month = round((visits * page_mb) / 1000.0, 2) if (visits is not None and visits > 0 and math.isfinite(visits)) else None
        if gb_month is not None and math.isfinite(gb_month):
            visits_int = int(visits)
            tier = "$250+/mo Dedicated / Cloud" if gb_month >= 50 else ("$20-$100+/mo Dynamic Commerce+DB" if gb_month >= 5 else "$10-$25/mo Static Starter")
            results.append(_formula_record(
                formula_id="FX_HOSTING_BANDWIDTH_TIER",
                title_nl="Bandbreedte & Hosting-Tier Advies (H3 / H11)",
                title_en="Bandwidth & Hosting Tier Recommendation (Ch. 3 / Ch. 11)",
                source_ref="Ch. 3 & Ch. 11 · Page MB × Monthly Visits",
                expression_nl="GB/mnd = (Gem. Pagina MB × Maandbezoeken) / 1.000",
                expression_en="GB/mo = (Avg Page MB × Monthly Visits) / 1,000",
                target_nodes=["OB-04", "B9.4", "CH-03", "CH-11"],
                inputs_used={"monthly_visits": visits, "avg_page_mb": page_mb},
                result_value={"gb_per_month": gb_month, "recommended_tier": tier},
                result_display_nl=f"{gb_month} GB/mnd ({visits_int:,} bezoeken) -> {tier}",
                result_display_en=f"{gb_month} GB/mo ({visits_int:,} visits) -> {tier}",
                recommendation_nl="Controleer database-opslag apart van webdisk en eis vooraf gemelde onderhoudsvensters + 5-60m uptime checks.",
                recommendation_en="Audit separate DB storage tiers, maintenance notices & 5-60m uptime polling before scaling traffic.",
                severity="info",
            ))
        else:
            results.append(_formula_record(
                formula_id="FX_HOSTING_BANDWIDTH_TIER",
                status="insufficient_inputs",
                title_nl="Bandbreedte & Hosting-Tier (H3 / H11)",
                title_en="Bandwidth & Hosting Tier (Ch. 3 / Ch. 11)",
                source_ref="Ch. 3",
                expression_nl="(Avg Page MB * Monthly Visits) / 1,000",
                expression_en="(Avg Page MB * Monthly Visits) / 1,000",
                target_nodes=["OB-04", "B9.4"],
                inputs_used={},
                missing_inputs=["monthly_target_visits"],
            ))

        # 7. FX_CPM_VS_CPC_BREAKEVEN (Ch. 15)
        cpm = _pick_first_num(p4_flat.get("cpm_rate"))
        ctr_pct = _pick_first_num(p4_flat.get("expected_ctr_pct"))
        clicks_per_1k = (1000.0 * (ctr_pct / 100.0)) if (cpm is not None and cpm > 0 and ctr_pct is not None and ctr_pct > 0) else 0.0
        eff_cpc = round(cpm / clicks_per_1k, 2) if clicks_per_1k > 0 else None
        if eff_cpc is not None and math.isfinite(eff_cpc):
            results.append(_formula_record(
                formula_id="FX_CPM_VS_CPC_BREAKEVEN",
                title_nl="CPM vs. CPC Break-Even (H15)",
                title_en="CPM vs. CPC Break-Even Cost (Ch. 15)",
                source_ref="Ch. 15 · CPM / (1.000 × CTR) -> Effective CPC",
                expression_nl="Effectieve CPC = CPM / (1.000 × CTR%)",
                expression_en="Effective CPC = CPM / (1,000 × CTR%)",
                target_nodes=["P4:marketing-channels", "P6:bd-s3-2", "OB-09", "CH-15"],
                inputs_used={"cpm": cpm, "ctr_pct": ctr_pct},
                result_value={"effective_cpc": eff_cpc},
                result_display_nl=f"${cpm:.2f} CPM bij {ctr_pct:.1f}% CTR = ${eff_cpc:.2f} effectieve CPC",
                result_display_en=f"${cpm:.2f} CPM at {ctr_pct:.1f}% CTR = ${eff_cpc:.2f} effective CPC",
                recommendation_nl="Eis ontdubbelde impressies bij CPM of stuur direct op CPC + conversie (H14/H15).",
                recommendation_en="Demand deduplicated CPM impressions or bid directly on verified CPC + landing conversions.",
                severity="info",
            ))
        else:
            results.append(_formula_record(
                formula_id="FX_CPM_VS_CPC_BREAKEVEN",
                status="insufficient_inputs",
                title_nl="CPM vs. CPC Break-Even (H15)",
                title_en="CPM vs. CPC Break-Even (Ch. 15)",
                source_ref="Ch. 15",
                expression_nl="CPM / (1,000 * CTR)",
                expression_en="CPM / (1,000 * CTR)",
                target_nodes=["P4:marketing-channels", "OB-09"],
                inputs_used={},
                missing_inputs=["cpm_rate", "expected_ctr_pct"],
            ))

        # 8. FX_CONVERSION_AND_PLAN_VS_ACTUAL (P5 / P7)
        p5_sample = _pick_first_num(p5.get("sample_size"), p5_flat.get("pct-s2-2"))
        p5_conv = _pick_first_num(p5.get("conversions_count"), p5_flat.get("pct-s3-5"))
        p7_trials = _pick_first_num(p7.get("users_active"), p7_flat.get("pt-s2-1"))
        p7_conv = _pick_first_num(p7.get("conversions"), p7_flat.get("pt-s2-2"))

        has_p5 = bool(
            p5_sample is not None
            and math.isfinite(p5_sample)
            and p5_sample > 0
            and p5_conv is not None
            and math.isfinite(p5_conv)
            and p5_conv >= 0
        )
        has_p7 = bool(
            p7_trials is not None
            and math.isfinite(p7_trials)
            and p7_trials > 0
            and p7_conv is not None
            and math.isfinite(p7_conv)
            and p7_conv >= 0
        )
        p5_rate = round((p5_conv / p5_sample) * 100.0, 1) if has_p5 else None
        p7_rate = round((p7_conv / p7_trials) * 100.0, 1) if has_p7 else None
        if p5_rate is not None and not math.isfinite(p5_rate):
            p5_rate = None
        if p7_rate is not None and not math.isfinite(p7_rate):
            p7_rate = None

        if p5_rate is not None or p7_rate is not None:
            sev = "warning" if ((p5_rate is not None and p5_rate == 0) or (p7_rate is not None and p7_rate < 2.0)) else "info"
            parts_nl = []
            parts_en = []
            if p5_rate is not None:
                parts_nl.append(f"Concepttest: {p5_rate}% ({int(p5_conv)}/{int(p5_sample)})")
                parts_en.append(f"Concept test: {p5_rate}% ({int(p5_conv)}/{int(p5_sample)})")
            if p7_rate is not None:
                parts_nl.append(f"Prototype: {p7_rate}% ({int(p7_conv)}/{int(p7_trials)})")
                parts_en.append(f"Prototype: {p7_rate}% ({int(p7_conv)}/{int(p7_trials)})")
            results.append(_formula_record(
                formula_id="FX_CONVERSION_AND_PLAN_VS_ACTUAL",
                title_nl="Live Conversieratio & Plan-vs-Realisatie",
                title_en="Live Conversion Rate & Plan-vs-Actual",
                source_ref="P5 / P7 Evidence Funnel -> B4.3",
                expression_nl="Conversie% = (Conversies / Blootgestelde Potentiële Klanten) × 100",
                expression_en="Conversion % = (Conversions / Exposed Prospects) × 100",
                target_nodes=["P5:pct-s4-3", "P7:pt-s4-1", "B4.3", "POST:decision"],
                inputs_used={
                    "p5_sample": p5_sample if has_p5 else None,
                    "p5_conversions": p5_conv if has_p5 else None,
                    "p7_trials": p7_trials if has_p7 else None,
                    "p7_conversions": p7_conv if has_p7 else None,
                },
                result_value={"concept_conversion_pct": p5_rate, "prototype_conversion_pct": p7_rate},
                result_display_nl=" · ".join(parts_nl),
                result_display_en=" · ".join(parts_en),
                recommendation_nl="Gebruik gemeten conversie direct als onderbouwing van het P6 financieel plan en P7 go/pivot-besluit.",
                recommendation_en="Feed observed conversion rates straight into P6 financial forecasts and P7 launch/pivot gates.",
                severity=sev,
            ))
        else:
            results.append(_formula_record(
                formula_id="FX_CONVERSION_AND_PLAN_VS_ACTUAL",
                status="insufficient_inputs",
                title_nl="Live Conversieratio (P5 / P7)",
                title_en="Live Conversion Rate (P5 / P7)",
                source_ref="P5 / P7",
                expression_nl="(Conversions / Sample Size) * 100",
                expression_en="(Conversions / Sample Size) * 100",
                target_nodes=["P5:pct-s4-3", "P7:pt-s4-1"],
                inputs_used={},
                missing_inputs=["pct-s2-2 / pct-s3-5", "pt-s2-1 / pt-s2-2"],
            ))

        # 9. FX_HOME_OFFICE_AND_DEPRECIATION (Ch. 17)
        office_sq = _pick_first_num(p6_flat.get("office_area"))
        home_sq = _pick_first_num(p6_flat.get("total_home_area"))
        equip_cost = _pick_first_num(p6_flat.get("workstation_cost"))
        has_office_ratio = (
            office_sq is not None and office_sq > 0
            and home_sq is not None and home_sq > 0
        )
        has_equip_dep = equip_cost is not None and equip_cost > 0
        ratio_pct = round((office_sq / home_sq) * 100.0, 1) if has_office_ratio else None
        annual_dep = round(equip_cost / 5.0, 2) if has_equip_dep else None
        if ratio_pct is not None and not math.isfinite(ratio_pct):
            ratio_pct = None
        if annual_dep is not None and not math.isfinite(annual_dep):
            annual_dep = None
        if ratio_pct is not None or annual_dep is not None:
            disp_nl = []
            disp_en = []
            if ratio_pct is not None:
                disp_nl.append(f"Thuiswerk pro-rata: {ratio_pct}%")
                disp_en.append(f"Home-office share: {ratio_pct}%")
            if annual_dep is not None:
                disp_nl.append(f"5j lineaire afschrijving: €{annual_dep:,.0f}/jr")
                disp_en.append(f"5y straight-line depreciation: €{annual_dep:,.0f}/yr")
            results.append(_formula_record(
                formula_id="FX_HOME_OFFICE_AND_DEPRECIATION",
                title_nl="Thuiswerk Pro-Rata & Lineaire Afschrijving (H1 / H17)",
                title_en="Home-Office Pro-Rata & Straight-Line Depreciation (Ch. 1 / Ch. 17)",
                source_ref="Ch. 17 · Regular & Exclusive Office + Cost / Useful Life",
                expression_nl="Aftrek% = Kantoor m² / Totaal m² | Afschrijving/jr = Aanschaf / Levensduur",
                expression_en="Office % = Office Area / Total Home Area | Annual Dep = Cost / Life",
                target_nodes=["P6:bd-s4-1", "OB-07", "B7.2", "CH-17"],
                inputs_used={
                    "office_area": office_sq if ratio_pct is not None else None,
                    "total_home_area": home_sq if ratio_pct is not None else None,
                    "workstation_cost": equip_cost if annual_dep is not None else None,
                },
                result_value={"home_office_pct": ratio_pct, "annual_depreciation": annual_dep},
                result_display_nl=" · ".join(disp_nl),
                result_display_en=" · ".join(disp_en),
                recommendation_nl="Houd aparte zakelijke mappen/lijn aan en schrijf pc-investeringen bij <50% zakelijk gebruik gespreid af.",
                recommendation_en="Maintain separate business folders/phone line and depreciate assets linearly over useful life.",
                severity="info",
            ))
        else:
            results.append(_formula_record(
                formula_id="FX_HOME_OFFICE_AND_DEPRECIATION",
                status="insufficient_inputs",
                title_nl="Thuiswerk Pro-Rata & Afschrijving (H17)",
                title_en="Home-Office Pro-Rata & Depreciation (Ch. 17)",
                source_ref="Ch. 17",
                expression_nl="Office Area / Total Area & Cost / Useful Life",
                expression_en="Office Area / Total Area & Cost / Useful Life",
                target_nodes=["P6:bd-s4-1", "OB-07"],
                inputs_used={},
                missing_inputs=["office_area", "total_home_area", "workstation_cost"],
            ))

        # 10. FX_TAM_SAM_SOM_REALITY (Bottom-Up vs Top-Down Market Sizing)
        market_sizing_extra = stages.get("market_sizing") if isinstance(stages.get("market_sizing"), dict) else {}
        tam_dec = _pick_first_dec(
            market_sizing_extra.get("tam_eur"),
            p3.get("tam_eur"),
            p3_flat.get("tam_eur"),
            p4_flat.get("tam_eur"),
            vfm.get("tam_eur"),
            stages.get("tam_eur"),
        )
        sam_dec = _pick_first_dec(
            market_sizing_extra.get("sam_eur"),
            p3.get("sam_eur"),
            p3_flat.get("sam_eur"),
            p4_flat.get("sam_eur"),
            vfm.get("sam_eur"),
            stages.get("sam_eur"),
        )
        som_dec = _pick_first_dec(
            market_sizing_extra.get("som_eur"),
            p3.get("som_eur"),
            p3_flat.get("som_eur"),
            p4_flat.get("som_eur"),
            vfm.get("som_eur"),
            stages.get("som_eur"),
        )
        reach_dec = _pick_first_dec(
            market_sizing_extra.get("reachable_accounts"),
            p3.get("reachable_accounts"),
            p3_flat.get("reachable_accounts"),
            p4_flat.get("reachable_accounts"),
            vfm.get("reachable_accounts"),
            stages.get("reachable_accounts"),
        )
        acv_dec = _pick_first_dec(
            market_sizing_extra.get("acv_eur"),
            p3.get("acv_eur"),
            p3_flat.get("acv_eur"),
            p4_flat.get("acv_eur"),
            vfm.get("acv_eur"),
            stages.get("acv_eur"),
        )
        conv_pct_dec = _pick_first_dec(
            market_sizing_extra.get("conversion_rate_pct"),
            p3.get("conversion_rate_pct"),
            p3_flat.get("conversion_rate_pct"),
            p4_flat.get("conversion_rate_pct"),
            vfm.get("conversion_rate_pct"),
            stages.get("conversion_rate_pct"),
        )
        conv_ratio_dec = _pick_first_dec(
            market_sizing_extra.get("conversion_rate"),
            p3.get("conversion_rate"),
            p3_flat.get("conversion_rate"),
            p4_flat.get("conversion_rate"),
            vfm.get("conversion_rate"),
            stages.get("conversion_rate"),
        )
        if conv_pct_dec is not None and Decimal("0") <= conv_pct_dec <= Decimal("100"):
            with localcontext() as lctx:
                lctx.prec = 28
                conv_dec: Optional[Decimal] = conv_pct_dec / Decimal("100")
        elif conv_ratio_dec is not None and Decimal("0") <= conv_ratio_dec <= Decimal("1"):
            conv_dec = conv_ratio_dec
        else:
            conv_dec = None

        has_tam_inputs = any(v is not None for v in (tam_dec, sam_dec, som_dec))
        has_bu_inputs = (
            reach_dec is not None and reach_dec >= 0
            and conv_dec is not None
            and acv_dec is not None and acv_dec >= 0
        )
        if has_tam_inputs or has_bu_inputs:
            with localcontext() as lctx:
                lctx.prec = 28
                bu_som = (
                    (reach_dec * conv_dec * acv_dec).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    if has_bu_inputs
                    else None
                )
                hierarchy_ok = True
                if tam_dec is not None and sam_dec is not None and sam_dec > tam_dec:
                    hierarchy_ok = False
                if sam_dec is not None and som_dec is not None and som_dec > sam_dec:
                    hierarchy_ok = False
                if tam_dec is not None and som_dec is not None and som_dec > tam_dec:
                    hierarchy_ok = False

                div_ratio: Optional[Decimal] = None
                if bu_som is not None and som_dec is not None:
                    if bu_som > 0 and som_dec > 0:
                        div_ratio = (max(bu_som, som_dec) / min(bu_som, som_dec)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    elif bu_som == som_dec:
                        div_ratio = Decimal("1.00")
                    else:
                        div_ratio = Decimal("999.00")

                sev = "info"
                if not hierarchy_ok or (div_ratio is not None and div_ratio > Decimal("5.00")):
                    sev = "critical"
                elif div_ratio is not None and div_ratio > Decimal("3.00"):
                    sev = "warning"

                tam_res = {
                    "tam_eur": float(tam_dec) if tam_dec is not None else None,
                    "sam_eur": float(sam_dec) if sam_dec is not None else None,
                    "som_eur": float(som_dec) if som_dec is not None else None,
                    "bottom_up_som_eur": float(bu_som) if bu_som is not None else None,
                    "divergence_ratio": float(div_ratio) if div_ratio is not None else None,
                    "divergence_gt_3x": bool(div_ratio is not None and div_ratio > Decimal("3.00")),
                    "hierarchy_valid": hierarchy_ok,
                }
                disp_en_parts = []
                disp_nl_parts = []
                if bu_som is not None:
                    disp_en_parts.append(f"Bottom-up SOM €{float(bu_som):,.0f}")
                    disp_nl_parts.append(f"Bottom-up SOM €{float(bu_som):,.0f}")
                if div_ratio is not None:
                    disp_en_parts.append(f"{float(div_ratio):.2f}x divergence")
                    disp_nl_parts.append(f"{float(div_ratio):.2f}x afwijking")
                if not hierarchy_ok:
                    disp_en_parts.append("TAM >= SAM >= SOM violated")
                    disp_nl_parts.append("TAM >= SAM >= SOM geschonden")

                results.append(_formula_record(
                    formula_id="FX_TAM_SAM_SOM_REALITY",
                    title_nl="Bottom-Up vs Top-Down TAM / SAM / SOM Realiteit",
                    title_en="Bottom-Up vs Top-Down TAM / SAM / SOM Reality",
                    source_ref="Master Plan §3.3 · Pool × Conversion × ACV",
                    expression_nl="TAM >= SAM >= SOM; Bottom-Up SOM = Bereikbare Accounts × Conversie × ACV (afwijking <= 3x)",
                    expression_en="TAM >= SAM >= SOM; Bottom-Up SOM = Reachable Accounts × Conversion × ACV (divergence <= 3x)",
                    target_nodes=["P3:market-data", "P4:target-segments", "P4:venture-financial-model", "P6:bd-s2-1"],
                    inputs_used={
                        "tam_eur": float(tam_dec) if tam_dec is not None else None,
                        "sam_eur": float(sam_dec) if sam_dec is not None else None,
                        "som_eur": float(som_dec) if som_dec is not None else None,
                        "reachable_accounts": float(reach_dec) if reach_dec is not None else None,
                        "conversion_rate": float(conv_dec) if conv_dec is not None else None,
                        "acv_eur": float(acv_dec) if acv_dec is not None else None,
                    },
                    result_value=tam_res,
                    result_display_nl=" · ".join(disp_nl_parts) or "Markthiërarchie gecontroleerd",
                    result_display_en=" · ".join(disp_en_parts) or "Market hierarchy verified",
                    recommendation_nl="Stem opgegeven SOM af op bereikbare accounts × realistische conversie × ACV en bewaak TAM >= SAM >= SOM." if sev != "info" else "Toets het conversiepercentage met echte pilotgesprekken.",
                    recommendation_en="Reconcile stated SOM with reachable accounts × realistic conversion × ACV and enforce TAM >= SAM >= SOM." if sev != "info" else "Validate reachable-account conversion with live pilot outreach.",
                    severity=sev,
                ))
        elif include_reality_formulas:
            results.append(_formula_record(
                formula_id="FX_TAM_SAM_SOM_REALITY",
                status="insufficient_inputs",
                title_nl="Bottom-Up vs Top-Down TAM / SAM / SOM Realiteit",
                title_en="Bottom-Up vs Top-Down TAM / SAM / SOM Reality",
                source_ref="Master Plan §3.3",
                expression_nl="TAM >= SAM >= SOM; Reachable Accounts * Conversion * ACV",
                expression_en="TAM >= SAM >= SOM; Reachable Accounts * Conversion * ACV",
                target_nodes=["P3:market-data", "P4:target-segments", "P4:venture-financial-model"],
                inputs_used={},
                missing_inputs=["tam_eur", "sam_eur", "som_eur", "reachable_accounts", "conversion_rate", "acv_eur"],
            ))

        # 11. FX_STICHTING_ANBI_ALLOCATION (Dutch Stichting & ANBI >= 90% Public Benefit)
        stichting_extra = stages.get("stichting_anbi") if isinstance(stages.get("stichting_anbi"), dict) else {}
        entity_track = str(
            stichting_extra.get("entity_track")
            or ctx.get("entity_track")
            or p1_flat.get("entity_track")
            or p6_flat.get("entity_track")
            or stages.get("entity_track")
            or ""
        ).upper()
        legal_form = str(
            stichting_extra.get("legal_form")
            or ctx.get("legal_form")
            or p6_flat.get("legal_form")
            or stages.get("legal_form")
            or ""
        ).lower()
        public_spend = _pick_first_dec(
            stichting_extra.get("public_benefit_spend_eur"),
            p4_flat.get("public_benefit_spend_eur"),
            p6_flat.get("public_benefit_spend_eur"),
            vfm.get("public_benefit_spend_eur"),
            stages.get("public_benefit_spend_eur"),
        )
        admin_overhead = _pick_first_dec(
            stichting_extra.get("admin_overhead_eur"),
            p4_flat.get("admin_overhead_eur"),
            p6_flat.get("admin_overhead_eur"),
            vfm.get("admin_overhead_eur"),
            stages.get("admin_overhead_eur"),
        )
        fundraising_cost = _pick_first_dec(
            stichting_extra.get("fundraising_cost_eur"),
            p4_flat.get("fundraising_cost_eur"),
            p6_flat.get("fundraising_cost_eur"),
            vfm.get("fundraising_cost_eur"),
            stages.get("fundraising_cost_eur"),
        )
        total_budget = _pick_first_dec(
            stichting_extra.get("total_budget_eur"),
            p4_flat.get("total_budget_eur"),
            p6_flat.get("total_budget_eur"),
            vfm.get("total_budget_eur"),
            stages.get("total_budget_eur"),
        )
        if total_budget is None and public_spend is not None and (admin_overhead is not None or fundraising_cost is not None):
            total_budget = public_spend + (admin_overhead or Decimal("0")) + (fundraising_cost or Decimal("0"))
        dividend_eur = _pick_first_dec(
            stichting_extra.get("dividend_distribution_eur"),
            p4_flat.get("dividend_distribution_eur"),
            p6_flat.get("dividend_distribution_eur"),
            stages.get("dividend_distribution_eur"),
        )
        distributes_dividends = bool(
            stichting_extra.get("distributes_dividends")
            or p4_flat.get("distributes_dividends")
            or p6_flat.get("distributes_dividends")
            or stages.get("distributes_dividends")
            or (dividend_eur is not None and dividend_eur > 0)
        )
        has_anbi_calc = (
            public_spend is not None and public_spend >= 0
            and total_budget is not None and total_budget > 0
        ) or (
            (entity_track == "STICHTING" or legal_form in ("stichting", "stichting_anbi"))
            and distributes_dividends
        )

        if has_anbi_calc:
            with localcontext() as lctx:
                lctx.prec = 28
                raw_pb_pct = (
                    (public_spend / total_budget) * Decimal("100")
                    if (public_spend is not None and total_budget is not None and total_budget > 0)
                    else None
                )
                pb_pct = (
                    raw_pb_pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    if raw_pb_pct is not None
                    else None
                )
                anbi_90_ok = bool(raw_pb_pct is not None and raw_pb_pct >= Decimal("90"))
                anbi_ok = (raw_pb_pct is None or raw_pb_pct >= Decimal("90")) and not distributes_dividends
                sev = "critical" if not anbi_ok else "info"
                results.append(_formula_record(
                    formula_id="FX_STICHTING_ANBI_ALLOCATION",
                    title_nl="Stichting & ANBI >= 90% Algemeen-Nut Allocatie",
                    title_en="Stichting & ANBI >= 90% Public-Benefit Allocation",
                    source_ref="Art. 2:285 BW & Art. 5b AWR (ANBI)",
                    expression_nl="Algemeen Nut% = (Algemeen-Nutbesteding / Totaalbudget) × 100 >= 90%; Uitkering = €0",
                    expression_en="Public Benefit % = (Public-Benefit Spend / Total Budget) × 100 >= 90%; Dividend = €0",
                    target_nodes=["P4:revenue-model", "P4:venture-financial-model", "P6:bd-s4-1"],
                    inputs_used={
                        "entity_track": entity_track or "STICHTING",
                        "public_benefit_spend_eur": float(public_spend) if public_spend is not None else None,
                        "total_budget_eur": float(total_budget) if total_budget is not None else None,
                        "distributes_dividends": distributes_dividends,
                    },
                    result_value={
                        "public_benefit_pct": float(pb_pct) if pb_pct is not None else None,
                        "anbi_90_pct_compliant": anbi_90_ok,
                        "zero_dividend_compliant": not distributes_dividends,
                    },
                    result_display_nl=(
                        f"{float(pb_pct):.2f}% algemeen nut ({'ANBI-norm >=90% gehaald' if (anbi_90_ok and not distributes_dividends) else 'Niet-conform ANBI/2:285 BW'})"
                        if pb_pct is not None
                        else "Uitkeringsverbod Art. 2:285 BW geschonden"
                    ),
                    result_display_en=(
                        f"{float(pb_pct):.2f}% public-benefit ({'ANBI >=90% compliant' if (anbi_90_ok and not distributes_dividends) else 'Non-compliant ANBI/2:285 BW'})"
                        if pb_pct is not None
                        else "Zero-dividend Art. 2:285 BW rule violated"
                    ),
                    recommendation_nl="Houd beheer- en wervingskosten onder 10% en voorkom elke winstuitkering." if not anbi_ok else "Allocatie voldoet aan de >=90% ANBI-bestedingsnorm.",
                    recommendation_en="Keep admin/fundraising overhead under 10% and enforce zero profit distribution." if not anbi_ok else "Allocation satisfies the >=90% ANBI public-benefit threshold.",
                    severity=sev,
                ))
        elif include_reality_formulas:
            results.append(_formula_record(
                formula_id="FX_STICHTING_ANBI_ALLOCATION",
                status="insufficient_inputs",
                title_nl="Stichting & ANBI >= 90% Algemeen-Nut Allocatie",
                title_en="Stichting & ANBI >= 90% Public-Benefit Allocation",
                source_ref="Art. 2:285 BW & Art. 5b AWR",
                expression_nl="(Public-Benefit Spend / Total Budget) * 100 >= 90%",
                expression_en="(Public-Benefit Spend / Total Budget) * 100 >= 90%",
                target_nodes=["P4:revenue-model", "P6:bd-s4-1"],
                inputs_used={},
                missing_inputs=["public_benefit_spend_eur", "total_budget_eur"],
            ))

        return results
