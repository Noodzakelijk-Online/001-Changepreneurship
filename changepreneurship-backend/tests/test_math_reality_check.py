"""Unit tests for MathRealityCheckService (pure Decimal, zero LLM/credit cost)."""
import json
from datetime import date

from src.services.math_reality_check import MathRealityCheckService


def test_missing_inputs_return_insufficient_inputs_without_fake_defaults():
    svc = MathRealityCheckService()
    res = svc.evaluate({})

    assert res["status"] == "insufficient_inputs"
    assert res["credit_cost"] == 0
    assert res["blocking_count"] == 0
    assert res["warning_count"] == 0
    assert res["launch_ready_blocked"] is False
    assert len(res["checks"]) == 6
    for chk in res["checks"]:
        assert chk["status"] == "insufficient_inputs"
        assert chk["blocking"] is False
        assert chk["computed_values"] == {}
    assert json.dumps(res, allow_nan=False)


def test_non_terminating_churn_decimal_precision_ltv_cac_and_payback():
    svc = MathRealityCheckService()
    # Non-terminating denominator: Churn = 0.03 (3%).
    # LTV = (49 * 0.80) / 0.03 = 39.20 / 0.03 = 1306.6666... -> 1306.67
    # LTV:CAC = 1306.67 / 150 = 8.7111... -> 8.71
    # Payback = 150 / 39.20 = 3.8265... -> 3.8 months
    res = svc.evaluate({
        "arpu_eur": "49",
        "gross_margin_pct": "80",
        "monthly_churn_ratio": "0.03",
        "cac_eur": "150",
    })
    by_id = {c["id"]: c for c in res["checks"]}
    ue = by_id["CHECK_UNIT_ECONOMICS"]
    assert ue["status"] == "ok"
    assert ue["blocking"] is False
    assert ue["computed_values"]["ltv_eur"] == "1306.67"
    assert ue["computed_values"]["ltv_cac_ratio"] == "8.71"
    assert ue["computed_values"]["cac_payback_months"] == "3.8"

    # Low LTV:CAC (< 1.5) must block; 1.5 <= LTV:CAC < 3.0 warns
    low_res = svc.evaluate({
        "arpu_eur": "20",
        "gross_margin_pct": "50",
        "monthly_churn_pct": "10",
        "cac_eur": "100",  # LTV = 10/0.10 = 100 -> LTV:CAC = 1.00
    })
    low_ue = {c["id"]: c for c in low_res["checks"]}["CHECK_UNIT_ECONOMICS"]
    assert low_ue["status"] == "critical"
    assert low_ue["blocking"] is True
    assert low_ue["computed_values"]["ltv_cac_ratio"] == "1.00"
    assert low_res["launch_ready_blocked"] is True

    warn_res = svc.evaluate({
        "arpu_eur": "40",
        "gross_margin_pct": "50",
        "monthly_churn_pct": "10",
        "cac_eur": "100",  # LTV = 200 -> LTV:CAC = 2.00 (<3.0)
    })
    warn_ue = {c["id"]: c for c in warn_res["checks"]}["CHECK_UNIT_ECONOMICS"]
    assert warn_ue["status"] == "warning"
    assert warn_ue["blocking"] is False


def test_contribution_margin_and_stated_ltv_contradiction():
    svc = MathRealityCheckService()
    res = svc.evaluate({
        "price_per_unit": "25.00",
        "variable_cost_per_unit": "30.00",
    })
    ue = {c["id"]: c for c in res["checks"]}["CHECK_UNIT_ECONOMICS"]
    assert ue["status"] == "critical"
    assert ue["blocking"] is True
    assert ue["computed_values"]["contribution_margin_eur"] == "-5.00"
    assert ue["expected_vs_stated"] is not None

    # Stated LTV contradicting derived LTV by > 20%
    mismatch = svc.evaluate({
        "arpu_eur": "50",
        "gross_margin_pct": "80",
        "monthly_churn_pct": "5",  # derived = 800
        "stated_ltv": None,
        "estimated_ltv": "2500",
        "cac_eur": "200",
    })
    m_ue = {c["id"]: c for c in mismatch["checks"]}["CHECK_UNIT_ECONOMICS"]
    assert m_ue["blocking"] is True
    assert "stated_ltv_contradicts_formula" in m_ue["issues"]


def test_net_burn_and_cash_zero_runway_date():
    svc = MathRealityCheckService()
    res = svc.evaluate({
        "cash_reserve_eur": "12000",
        "monthly_fixed_costs_eur": "3500",
        "monthly_variable_costs_eur": "500",
        "monthly_revenue_eur": "1000",
        "monthly_outside_income": "1000",
        "income_stable": False,
        "declared_runway_months": "18",
        "reference_date": "2026-01-01",
    })
    rw = {c["id"]: c for c in res["checks"]}["CHECK_BURN_RUNWAY"]
    # Net burn = 4000 - 2000 = 2000/mo -> 6.0 months -> ~183 days from 2026-01-01
    assert rw["computed_values"]["net_monthly_burn_eur"] == "2000.00"
    assert rw["computed_values"]["runway_months"] == "6.0"
    assert rw["computed_values"]["cash_zero_date"] == date(2026, 7, 3).isoformat()
    assert "declared_runway_mismatch" in rw["issues"]
    assert rw["status"] == "warning"

    # Self-sustaining cash flow
    ok_res = svc.evaluate({
        "cash_reserve_eur": "5000",
        "monthly_fixed_costs_eur": "2000",
        "monthly_revenue_eur": "2500",
    })
    ok_rw = {c["id"]: c for c in ok_res["checks"]}["CHECK_BURN_RUNWAY"]
    assert ok_rw["status"] == "ok"
    assert ok_rw["computed_values"]["net_monthly_burn_eur"] == "0.00"
    assert ok_rw["computed_values"]["cash_zero_date"] is None
    assert ok_rw["computed_values"]["self_sustaining_cash_flow"] is True


def test_tam_sam_som_hierarchy_and_3x_divergence():
    svc = MathRealityCheckService()
    # Hierarchy violated: SOM > SAM
    bad_hier = svc.evaluate({
        "tam_eur": "1000000",
        "sam_eur": "200000",
        "som_eur": "300000",
    })
    t_bad = {c["id"]: c for c in bad_hier["checks"]}["CHECK_TAM_SAM_SOM"]
    assert t_bad["status"] == "critical"
    assert t_bad["blocking"] is True
    assert "som_exceeds_sam" in t_bad["issues"]

    # Bottom-up vs Top-down > 3x divergence:
    # reachable_accounts=1000, conversion_rate=0.02 (2%), acv=1000 -> bottom_up_som = 20,000
    # stated_som = 90,000 -> 4.5x divergence (> 3x)
    div_res = svc.evaluate({
        "tam_eur": "10000000",
        "sam_eur": "1000000",
        "som_eur": "90000",
        "reachable_accounts": "1000",
        "conversion_rate": "0.02",
        "acv_eur": "1000",
    })
    t_div = {c["id"]: c for c in div_res["checks"]}["CHECK_TAM_SAM_SOM"]
    assert t_div["computed_values"]["bottom_up_som_eur"] == "20000.00"
    assert t_div["computed_values"]["som_divergence_ratio"] == "4.50"
    assert t_div["computed_values"]["som_divergence_gt_3x"] is True
    assert t_div["status"] == "warning"

    # Realistic alignment (<= 3x)
    aligned = svc.evaluate({
        "tam_eur": "10000000",
        "sam_eur": "1000000",
        "som_eur": "30000",
        "reachable_accounts": "1000",
        "conversion_rate": "0.02",
        "acv_eur": "1000",
    })
    t_ok = {c["id"]: c for c in aligned["checks"]}["CHECK_TAM_SAM_SOM"]
    assert t_ok["status"] == "ok"
    assert t_ok["computed_values"]["som_divergence_gt_3x"] is False


def test_founder_capacity_vat_and_stichting_anbi_checks():
    svc = MathRealityCheckService()

    # Overcommitted capacity (>1.5x) + VAT mismatch + ANBI < 90% + dividend
    res = svc.evaluate({
        "weekly_available_hours": "10",
        "planned_weekly_outbound_count": "80",  # 80 * 0.25 = 20 hrs -> 200%
        "price_excl_vat": "100.00",
        "price_incl_vat": "115.00",
        "vat_rate_pct": "21",
        "entity_track": "STICHTING",
        "legal_form": "stichting_anbi",
        "public_benefit_spend_eur": "80000",
        "admin_overhead_eur": "20000",
        "distributes_dividends": True,
        "board_member_count": 2,
    })
    by_id = {c["id"]: c for c in res["checks"]}
    assert by_id["CHECK_FOUNDER_CAPACITY"]["blocking"] is True
    assert by_id["CHECK_FOUNDER_CAPACITY"]["computed_values"]["capacity_utilization_pct"] == "200.0"

    assert by_id["CHECK_VAT_CONSISTENCY"]["blocking"] is True
    assert by_id["CHECK_VAT_CONSISTENCY"]["computed_values"]["expected_price_incl_vat"] == "121.00"

    anbi = by_id["CHECK_STICHTING_ANBI"]
    assert anbi["blocking"] is True
    assert anbi["computed_values"]["public_benefit_pct"] == "80.00"
    assert anbi["computed_values"]["anbi_90_pct_compliant"] is False
    assert anbi["computed_values"]["zero_dividend_compliant"] is False
    assert "anbi_board_below_3_members" in anbi["issues"]

    # Compliant Stichting ANBI (>= 90%, zero dividend, 3 board members) + valid VAT
    good_res = svc.evaluate({
        "weekly_available_hours": "25",
        "planned_weekly_outbound_count": "40",  # 10 hrs
        "price_excl_vat": "100.00",
        "price_incl_vat": "121.00",
        "vat_rate_pct": "21",
        "entity_track": "STICHTING",
        "legal_form": "stichting_anbi",
        "public_benefit_spend_eur": "92000",
        "admin_overhead_eur": "8000",
        "distributes_dividends": False,
        "board_member_count": 3,
    })
    g_by_id = {c["id"]: c for c in good_res["checks"]}
    assert g_by_id["CHECK_FOUNDER_CAPACITY"]["status"] == "ok"
    assert g_by_id["CHECK_VAT_CONSISTENCY"]["status"] == "ok"
    assert g_by_id["CHECK_STICHTING_ANBI"]["status"] == "ok"
    assert g_by_id["CHECK_STICHTING_ANBI"]["computed_values"]["public_benefit_pct"] == "92.00"
    assert g_by_id["CHECK_STICHTING_ANBI"]["computed_values"]["anbi_90_pct_compliant"] is True
    assert good_res["launch_ready_blocked"] is False


def test_simulate_sensitivity_handles_non_finite_and_matches_decimal():
    out = MathRealityCheckService.simulate_sensitivity(
        arpu_eur="49",
        gross_margin_pct="80",
        monthly_churn_pct="3",
        cac_eur="150",
        cash_reserve_eur="12000",
        monthly_net_burn_eur="2000",
    )
    assert out["status"] == "computed"
    assert out["credit_cost"] == 0
    assert out["ltv_eur"] == "1306.67"
    assert out["ltv_cac_ratio"] == "8.71"
    assert out["cac_payback_months"] == "3.8"
    assert out["runway_months"] == "6.0"

    assert MathRealityCheckService.simulate_sensitivity(
        arpu_eur="nan", gross_margin_pct="80", monthly_churn_pct="3", cac_eur="150"
    )["status"] == "insufficient_inputs"


def test_stichting_anbi_89_99_rounding_trap_blocks_while_90_00_passes():
    svc = MathRealityCheckService()

    # 89.99% (8999 / 10000) MUST NOT round up to 90.0% and pass!
    just_below = svc.evaluate({
        "entity_track": "STICHTING",
        "legal_form": "stichting_anbi",
        "public_benefit_spend_eur": "8999",
        "total_budget_eur": "10000",
        "board_member_count": 3,
    })
    anbi_below = {c["id"]: c for c in just_below["checks"]}["CHECK_STICHTING_ANBI"]
    assert anbi_below["status"] == "critical"
    assert anbi_below["blocking"] is True
    assert anbi_below["computed_values"]["public_benefit_pct"] == "89.99"
    assert anbi_below["computed_values"]["anbi_90_pct_compliant"] is False
    assert "anbi_public_benefit_below_90_pct" in anbi_below["issues"]
    assert just_below["launch_ready_blocked"] is True

    # 89.999% (89999 / 100000) still strictly < 90% -> MUST block
    tiny_below = svc.evaluate({
        "entity_track": "STICHTING",
        "legal_form": "stichting_anbi",
        "public_benefit_spend_eur": "89999",
        "total_budget_eur": "100000",
        "board_member_count": 3,
    })
    anbi_tiny = {c["id"]: c for c in tiny_below["checks"]}["CHECK_STICHTING_ANBI"]
    assert anbi_tiny["blocking"] is True
    assert anbi_tiny["computed_values"]["anbi_90_pct_compliant"] is False

    # Exactly 90.00% (9000 / 10000) -> compliant
    exact = svc.evaluate({
        "entity_track": "STICHTING",
        "legal_form": "stichting_anbi",
        "public_benefit_spend_eur": "9000",
        "total_budget_eur": "10000",
        "board_member_count": 3,
    })
    anbi_ok = {c["id"]: c for c in exact["checks"]}["CHECK_STICHTING_ANBI"]
    assert anbi_ok["status"] == "ok"
    assert anbi_ok["blocking"] is False
    assert anbi_ok["computed_values"]["public_benefit_pct"] == "90.00"
    assert anbi_ok["computed_values"]["anbi_90_pct_compliant"] is True


def test_invalid_unit_economics_inputs_emit_explicit_critical_blocking_checks():
    svc = MathRealityCheckService()

    # Churn == 0
    zero_churn = svc.evaluate({
        "arpu_eur": "50",
        "gross_margin_pct": "80",
        "monthly_churn_pct": "0",
        "cac_eur": "150",
    })
    ue_zc = {c["id"]: c for c in zero_churn["checks"]}["CHECK_UNIT_ECONOMICS"]
    assert ue_zc["status"] == "critical"
    assert ue_zc["blocking"] is True
    assert "non_positive_churn" in ue_zc["issues"]

    # Negative ARPU
    neg_arpu = svc.evaluate({
        "arpu_eur": "-25",
        "gross_margin_pct": "80",
        "monthly_churn_pct": "4",
        "cac_eur": "150",
    })
    ue_na = {c["id"]: c for c in neg_arpu["checks"]}["CHECK_UNIT_ECONOMICS"]
    assert ue_na["status"] == "critical"
    assert ue_na["blocking"] is True
    assert "negative_arpu" in ue_na["issues"]

    # Zero or negative CAC
    for bad_cac in ("0", "-100"):
        res_cac = svc.evaluate({
            "arpu_eur": "50",
            "gross_margin_pct": "80",
            "monthly_churn_pct": "4",
            "cac_eur": bad_cac,
        })
        ue_cac = {c["id"]: c for c in res_cac["checks"]}["CHECK_UNIT_ECONOMICS"]
        assert ue_cac["status"] == "critical"
        assert ue_cac["blocking"] is True
        assert "non_positive_cac" in ue_cac["issues"]

    # Gross margin < 0% or > 100%
    for bad_gm in ("-5", "120"):
        res_gm = svc.evaluate({
            "arpu_eur": "50",
            "gross_margin_pct": bad_gm,
            "monthly_churn_pct": "4",
            "cac_eur": "150",
        })
        ue_gm = {c["id"]: c for c in res_gm["checks"]}["CHECK_UNIT_ECONOMICS"]
        assert ue_gm["status"] == "critical"
        assert ue_gm["blocking"] is True
        assert "gross_margin_out_of_range" in ue_gm["issues"]

    # Negative churn
    neg_churn = svc.evaluate({
        "arpu_eur": "50",
        "gross_margin_pct": "80",
        "monthly_churn_pct": "-2",
        "cac_eur": "150",
    })
    ue_nc = {c["id"]: c for c in neg_churn["checks"]}["CHECK_UNIT_ECONOMICS"]
    assert ue_nc["status"] == "critical"
    assert ue_nc["blocking"] is True
    assert "churn_out_of_range" in ue_nc["issues"]
