"""Integration & unit tests for RealityCheckEngine, DerivedFormulaEngine extensions, and ContradictionDetector."""
from datetime import date
from decimal import Decimal
import json
from uuid import uuid4

from src.data.venture_component_specs import VENTURE_COMPONENT_SPECS
from src.models.assessment import User, db
from src.models.founder_profile import FounderReadinessProfile
from src.models.market_research import MarketContext
from src.models.mvp_logic import VentureComponentRecord
from src.models.venture_record import VentureRecord
from src.models.vos_records import FinancialRecord
from src.services.contradiction_detector import (
    CONTRADICTION_LEVEL_HARD,
    CONTRADICTION_LEVEL_SOFT,
    ContradictionDetector,
)
from src.services.derived_formula_engine import DerivedFormulaEngine
from src.services.reality_check_engine import RealityCheckEngine


def test_derived_formula_engine_keeps_9_base_and_adds_tam_and_stichting_formulas():
    engine = DerivedFormulaEngine()

    # Default evaluate({}) keeps exact 9 baseline formulas
    assert len(engine.evaluate({})) == 9

    # Extended flag returns all 11 formulas including FX_TAM_SAM_SOM_REALITY & FX_STICHTING_ANBI_ALLOCATION
    extended = engine.evaluate({}, include_reality_formulas=True)
    assert len(extended) == 11
    ids = {f["id"] for f in extended}
    assert "FX_TAM_SAM_SOM_REALITY" in ids
    assert "FX_STICHTING_ANBI_ALLOCATION" in ids

    # Populated TAM/SAM/SOM and Stichting ANBI inputs compute automatically even with default flag
    computed = engine.evaluate(
        {
            "phase_3": {
                "tam_eur": 5000000,
                "sam_eur": 500000,
                "som_eur": 200000,
                "reachable_accounts": 500,
                "conversion_rate": 0.04,
                "acv_eur": 2000,  # bottom-up = 40,000 -> 5.0x divergence
            },
            "phase_4": {
                "responses": {
                    "public_benefit_spend_eur": 91000,
                    "total_budget_eur": 100000,
                }
            },
        },
        tree_profile_context={"entity_track": "STICHTING"},
    )
    by_id = {f["id"]: f for f in computed}
    tam_fx = by_id["FX_TAM_SAM_SOM_REALITY"]
    assert tam_fx["status"] == "computed"
    assert tam_fx["result_value"]["bottom_up_som_eur"] == 40000.0
    assert tam_fx["result_value"]["divergence_ratio"] == 5.0
    assert tam_fx["result_value"]["divergence_gt_3x"] is True
    assert tam_fx["severity"] == "warning"

    anbi_fx = by_id["FX_STICHTING_ANBI_ALLOCATION"]
    assert anbi_fx["status"] == "computed"
    assert anbi_fx["result_value"]["public_benefit_pct"] == 91.0
    assert anbi_fx["result_value"]["anbi_90_pct_compliant"] is True
    assert anbi_fx["severity"] == "info"


def test_contradiction_detector_preserves_10_rules_and_catches_math_contradictions():
    detector = ContradictionDetector()
    res = detector.evaluate({
        "risk_tolerance": 1,
        "intend_to_quit_job": True,
        "tam_eur": 100000,
        "sam_eur": 250000,
        "som_eur": 50000,
        "weekly_available_hours": 5,
        "planned_weekly_outbound_count": 40,  # 10h needed > 5h
        "price_per_unit": 10,
        "variable_cost_per_unit": 12,
        "entity_track": "STICHTING",
        "distributes_dividends": True,
    })
    by_type = {c.type: c for c in res.contradictions}
    assert "RISK_ACTION_MISMATCH" in by_type
    assert "TAM_SAM_SOM_HIERARCHY_CONTRADICTION" in by_type
    assert by_type["TAM_SAM_SOM_HIERARCHY_CONTRADICTION"].level == CONTRADICTION_LEVEL_HARD
    assert "OUTBOUND_CAPACITY_MATH_MISMATCH" in by_type
    assert by_type["OUTBOUND_CAPACITY_MATH_MISMATCH"].level == CONTRADICTION_LEVEL_HARD
    assert "NON_POSITIVE_CONTRIBUTION_MARGIN" in by_type
    assert "STICHTING_EQUITY_DIVIDEND_CONTRADICTION" in by_type
    assert res.has_blocking_contradiction is True


def test_reality_check_engine_in_memory_payload_contract():
    engine = RealityCheckEngine()
    result = engine.evaluate_inputs(
        stages={
            "phase_1": {
                "weekly_available_hours": 12,
                "liquid_savings": 6000,
                "monthly_essential_burn": 3000,
                "income_stable": False,
            }
        },
        extra_inputs={
            "arpu_eur": "49",
            "gross_margin_pct": "80",
            "monthly_churn_ratio": "0.03",
            "cac_eur": "150",
            "tam_eur": "1000000",
            "sam_eur": "250000",
            "som_eur": "150000",
            "reachable_accounts": "500",
            "conversion_rate": "0.02",
            "acv_eur": "2000",  # bottom-up = 20,000 vs 150,000 (7.5x -> critical/blocking)
        },
    )

    assert set(result.keys()) >= {
        "status",
        "blocking_count",
        "warning_count",
        "checks",
        "formulas",
        "contradictions",
        "launch_ready_blocked",
        "entity_track",
        "components_total",
        "components_scanned",
        "credit_cost",
    }
    assert result["credit_cost"] == 0
    assert result["components_total"] == 44
    assert result["status"] == "blocked"
    assert result["launch_ready_blocked"] is True
    assert result["blocking_count"] >= 2  # <3m runway + 7.5x TAM/SAM/SOM divergence
    assert len(result["formulas"]) == 11
    assert json.dumps(result, allow_nan=False)


def test_reality_check_engine_reads_all_44_components_and_vos_records(app):
    with app.app_context():
        suffix = uuid4().hex[:8]
        user = User(
            username=f"rc-{suffix}",
            email=f"rc-{suffix}@example.test",
            password_hash="test-only-hash",
        )
        db.session.add(user)
        db.session.flush()

        venture = VentureRecord(
            user_id=user.id,
            version=1,
            is_active=True,
            venture_type="NONPROFIT",
            problem_statement="Community digital literacy gap",
            target_user_hypothesis="Dutch municipalities",
            value_proposition="Free neighborhood training hubs",
        )
        db.session.add(venture)
        db.session.flush()

        # Populate all 44 VentureComponentRecord rows
        for comp_id, name, domain, _definition, _deps in VENTURE_COMPONENT_SPECS:
            rec = VentureComponentRecord(
                user_id=user.id,
                venture_id=None,
                component_id=comp_id,
                component_name=name,
                domain=domain,
            )
            if comp_id == "economic_model":
                rec.set_section("inputs", {
                    "arpu_eur": "50",
                    "gross_margin_pct": "80",
                    "monthly_churn_pct": "4",
                    "cac_eur": "150",
                    "price_excl_vat": "100.00",
                    "price_incl_vat": "121.00",
                    "vat_rate_pct": "21",
                })
            elif comp_id == "finance_capital":
                rec.set_section("inputs", {
                    "cash_reserve_eur": "30000",
                    "monthly_fixed_costs_eur": "2500",
                    "public_benefit_spend_eur": "82000",  # < 90% -> ANBI block!
                    "total_budget_eur": "100000",
                })
            elif comp_id == "market_demand":
                rec.set_section("inputs", {
                    "tam_eur": "2000000",
                    "sam_eur": "500000",
                    "som_eur": "50000",
                    "reachable_accounts": "250",
                    "conversion_rate": "0.10",
                    "acv_eur": "2000",
                })
            elif comp_id == "legal_compliance":
                rec.set_section("inputs", {
                    "entity_track": "STICHTING",
                    "legal_form": "stichting_anbi",
                    "board_member_count": 3,
                })
            db.session.add(rec)

        db.session.add(
            MarketContext(
                user_id=user.id,
                venture_id=venture.id,
                target_segment="Dutch municipalities",
                pain_intensity="HIGH",
                willingness_to_pay=True,
                estimated_price_range="EUR 2000/yr",
            )
        )
        FounderReadinessProfile.create_latest(
            user.id,
            raw_ai_analysis={"_phase1_inputs": {"weekly_available_hours": 20}},
            macro_dimension_assessments={},
        )
        db.session.add(
            FinancialRecord(
                user_id=user.id,
                venture_id=venture.id,
                record_kind="COST",
                record_basis="ACTUAL",
                amount=Decimal("4000.00"),  # > 1.5x of 2500 planned burn -> critical!
                currency="EUR",
                period_start=date(2026, 1, 1),
                source_label="Monthly bank ledger",
            )
        )
        db.session.commit()

        result = RealityCheckEngine().evaluate(user.id, venture_id=venture.id)
        assert result["components_total"] == 44
        assert result["components_scanned"] == 44
        assert result["entity_track"] == "STICHTING"
        assert result["status"] == "blocked"
        assert result["launch_ready_blocked"] is True

        by_id = {c["id"]: c for c in result["checks"]}
        assert by_id["CHECK_UNIT_ECONOMICS"]["status"] == "ok"
        assert by_id["CHECK_TAM_SAM_SOM"]["status"] == "ok"
        assert by_id["CHECK_STICHTING_ANBI"]["blocking"] is True
        assert by_id["CHECK_STICHTING_ANBI"]["computed_values"]["public_benefit_pct"] == "82.00"
        assert by_id["CHECK_FINANCIAL_RECORD_CONSISTENCY"]["blocking"] is True
        assert json.dumps(result, allow_nan=False)


def test_fx_stichting_anbi_allocation_89_99_blocks_and_component_extracts_churn_aliases():
    formula_engine = DerivedFormulaEngine()

    # 89.99% (8999 / 10000) MUST NOT round up to 90% in FX_STICHTING_ANBI_ALLOCATION
    below = {
        f["id"]: f
        for f in formula_engine.evaluate(
            {
                "phase_4": {
                    "responses": {
                        "public_benefit_spend_eur": 8999,
                        "total_budget_eur": 10000,
                    }
                }
            },
            tree_profile_context={"entity_track": "STICHTING"},
        )
    }
    fx_below = below["FX_STICHTING_ANBI_ALLOCATION"]
    assert fx_below["status"] == "computed"
    assert fx_below["result_value"]["public_benefit_pct"] == 89.99
    assert fx_below["result_value"]["anbi_90_pct_compliant"] is False
    assert fx_below["severity"] == "critical"

    # Exactly 90.00% passes
    exact = {
        f["id"]: f
        for f in formula_engine.evaluate(
            {
                "phase_4": {
                    "responses": {
                        "public_benefit_spend_eur": 9000,
                        "total_budget_eur": 10000,
                    }
                }
            },
            tree_profile_context={"entity_track": "STICHTING"},
        )
    }
    fx_exact = exact["FX_STICHTING_ANBI_ALLOCATION"]
    assert fx_exact["result_value"]["public_benefit_pct"] == 90.0
    assert fx_exact["result_value"]["anbi_90_pct_compliant"] is True
    assert fx_exact["severity"] == "info"

    # RealityCheckEngine component extraction for "churn" and "churn_pct"
    engine = RealityCheckEngine()
    res_pct = engine.evaluate_inputs(
        component_records=[
            {
                "component_id": "economic_model",
                "inputs": {
                    "arpu": "50",
                    "gross_margin_pct": "80",
                    "churn_pct": "4",
                    "cac": "150",
                },
            }
        ]
    )
    ue_pct = {c["id"]: c for c in res_pct["checks"]}["CHECK_UNIT_ECONOMICS"]
    assert ue_pct["status"] == "ok"
    assert ue_pct["computed_values"]["ltv_eur"] == "1000.00"

    res_ratio = engine.evaluate_inputs(
        component_records=[
            {
                "component_id": "economic_model",
                "inputs": {
                    "arpu": "49",
                    "gross_margin_pct": "80",
                    "churn": "0.03",
                    "cac": "150",
                },
            }
        ]
    )
    ue_ratio = {c["id"]: c for c in res_ratio["checks"]}["CHECK_UNIT_ECONOMICS"]
    assert ue_ratio["status"] == "ok"
    assert ue_ratio["computed_values"]["ltv_eur"] == "1306.67"
