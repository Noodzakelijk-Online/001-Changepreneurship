"""Unified Financial Readiness Engine tests (cashflow V1, parachute, ledger V3, 2-way sync, matrix & badge isolation)."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.founder_profile import FounderReadinessProfile
from src.models.venture_record import VentureRecord
from src.models.vos_records import FinancialRecord
from src.services.founder_operating_matrix_service import FounderOperatingMatrixService
from src.services.human_enablement_service import HumanEnablementService
from src.services.phase1_rule_engine import (
    LEVEL_HARD_BLOCK,
    LEVEL_HARD_STOP,
    LEVEL_HEALTHY,
    LEVEL_OK,
    LEVEL_SOFT_BLOCK,
    LEVEL_WARNING,
    Phase1RuleEngine,
    reconcile_financial_cashflow,
)
from tests.assessment_test_data import authoritative_phase1_payload


def _create_user_and_token(email: str = "fin_founder@example.com") -> tuple[int, str]:
    user = User(username=email.split("@")[0], email=email, password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    token = f"tok-{user.id}-{email}"
    sess = UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=datetime.utcnow() + timedelta(hours=2),
    )
    db.session.add(sess)
    db.session.commit()
    return user.id, token


def test_operating_matrix_uses_0_indexed_labels_health_energy_and_live_financial_context(app):
    with app.app_context():
        user_id, _ = _create_user_and_token("matrix@example.com")
        profile, _ = FounderReadinessProfile.create_latest(
            user_id,
            financial_readiness_score=75,
            financial_readiness_level=LEVEL_OK,  # 1 -> Adequate
            health_energy_score=95,
            health_energy_level=LEVEL_HEALTHY,  # 0 -> Strong
            time_capacity_score=55,
            time_capacity_level=LEVEL_WARNING,  # 2 -> Watch
            personal_stability_score=35,
            personal_stability_level=LEVEL_SOFT_BLOCK,  # 3 -> Soft Block
            legal_employment_score=15,
            legal_employment_level=LEVEL_HARD_BLOCK,  # 4 -> Hard Block
            overall_readiness_level=LEVEL_HARD_BLOCK,
            macro_dimension_assessments={
                "_enablement_pulse": {
                    "recorded_at": datetime.utcnow().isoformat(),
                    "financial_runway_months": 8.0,
                    "encumbered_runway_share": 0.0,
                    "income_stable": False,
                    "liquid_savings": 16000.0,
                    "monthly_essential_burn": 2000.0,
                }
            },
        )
        assert profile.id is not None
        db.session.commit()

        svc = FounderOperatingMatrixService()
        matrix = svc._get_phase1_matrix(user_id)
        enriched = svc._enrich_dimensions(matrix["dimensions"])

        assert enriched["financial_readiness"]["status_label"] == "Adequate"
        assert "Cashflow-calculated (V1)" in enriched["financial_readiness"]["evidence_basis"]
        assert "safe experiment window" in enriched["financial_readiness"]["meaning"]
        assert enriched["health_energy"]["status_label"] == "Strong"
        assert "Level 0" not in enriched["health_energy"]["meaning"]
        assert enriched["time_capacity"]["status_label"] == "Watch"
        assert enriched["personal_stability"]["status_label"] == "Soft Block"
        assert enriched["legal_employment"]["status_label"] == "Hard Block"
        assert "business_model" not in enriched

        stop_enriched = svc._enrich_dimensions({
            "financial_readiness": {"score": 5, "level": LEVEL_HARD_STOP}
        })
        assert stop_enriched["financial_readiness"]["status_label"] == "Hard Stop"


def test_financial_rules_cashflow_parachute_budget_capex_and_level5_crisis():
    cf = reconcile_financial_cashflow(
        runway_months=8.0,
        liquid_savings=18000.0,
        monthly_essential_burn=2000.0,
        monthly_outside_income=500.0,
    )
    assert cf["provenance"] == "V1_CASHFLOW_CALCULATED"
    assert cf["resolved_runway_months"] == 12.0
    assert cf["net_monthly_burn"] == 1500.0

    overclaim = reconcile_financial_cashflow(
        runway_months=12.0,
        liquid_savings=2000.0,
        monthly_essential_burn=2000.0,
    )
    assert overclaim["mismatch_overclaimed"] is True
    assert overclaim["resolved_runway_months"] == 1.0

    engine = Phase1RuleEngine()

    # Parachute soft block: 3.5m effective - 3.0m default parachute = 0.5m < 1m
    parachute = engine.evaluate_financial_readiness(
        runway_months=3.5,
        income_stable=False,
        liquid_savings=7000.0,
        monthly_essential_burn=2000.0,
    )
    assert parachute.level == LEVEL_SOFT_BLOCK
    assert any(b.get("type") == "REEMPLOYMENT_PARACHUTE_SOFT_BLOCK" for b in parachute.blockers)

    # Unringfenced experiment budget > 50% of liquid savings without stable income
    budget_block = engine.evaluate_financial_readiness(
        runway_months=6.0,
        income_stable=False,
        liquid_savings=12000.0,
        monthly_essential_burn=2000.0,
        venture_experiment_budget=7000.0,
    )
    assert budget_block.level == LEVEL_SOFT_BLOCK
    assert any(b.get("type") == "UNRINGFENCED_EXPERIMENT_BUDGET" for b in budget_block.blockers)

    # Capital intensity fit: HIGH < 6m -> Soft Block, 6-9m -> Watch
    cap_soft = engine.evaluate_financial_readiness(
        runway_months=5.0,
        income_stable=False,
        reemployment_months=0.0,
        venture_capital_intensity="HARDWARE",
    )
    assert cap_soft.level == LEVEL_SOFT_BLOCK
    assert any(b.get("type") == "VENTURE_CAPITAL_INTENSITY_MISMATCH" for b in cap_soft.blockers)

    cap_watch = engine.evaluate_financial_readiness(
        runway_months=7.5,
        income_stable=False,
        reemployment_months=0.0,
        venture_capital_intensity="HIGH",
    )
    assert cap_watch.level == LEVEL_WARNING
    assert any("capital-intensity" in w.lower() for w in cap_watch.warnings)

    # Level 5 Financial Crisis routed cleanly through evaluate_all()
    crisis_payload = authoritative_phase1_payload(
        financial_runway_months=8,
        income_stable=False,
        debt_pressure_level=4,
        has_dependants=True,
    )
    crisis_res = engine.evaluate_all(crisis_payload)
    assert crisis_res.financial.level == LEVEL_HARD_STOP
    assert crisis_res.overall_level == LEVEL_HARD_STOP
    assert any(b.get("type") == "FINANCIAL_CRISIS" for b in crisis_res.financial.blockers)


def test_two_way_sync_user_runway_and_enablement_health(app, client):
    with app.app_context():
        user_id, token = _create_user_and_token("sync@example.com")
    headers = {"Authorization": f"Bearer {token}", "Idempotency-Key": "sync-phase1-0001"}

    submit_payload = authoritative_phase1_payload(
        financial_runway_months=8,
        income_stable=False,
        liquid_savings=16000.0,
        monthly_essential_burn=2000.0,
        debt_pressure_level=1,
        has_dependants=False,
    )
    sub_res = client.post("/api/v1/phase1/submit", headers=headers, json=submit_payload)
    assert sub_res.status_code == 200

    # PATCH /api/v1/user/runway mutates single profile in-place AND syncs _enablement_pulse
    patch_res = client.patch(
        "/api/v1/user/runway",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "current_savings": 24000,
            "monthly_expenses": 2000,
            "monthly_outside_income": 500,
            "has_income": False,
        },
    )
    assert patch_res.status_code == 200
    assert patch_res.json["runway_months"] == 16.0
    assert patch_res.json["provenance_tier"] == "V1_CASHFLOW_CALCULATED"

    with app.app_context():
        assert FounderReadinessProfile.query.filter_by(user_id=user_id).count() == 1

    health_res = client.get("/api/v1/ventures/enablement-health", headers={"Authorization": f"Bearer {token}"})
    assert health_res.status_code == 200
    runway = health_res.json["enablement_health"]["runway"]
    assert runway["declared_months"] == 16.0
    assert runway["provenance_tier"] == "V1_CASHFLOW_CALCULATED"
    assert runway["safe_experiment_window_months"] == 13.0

    # Reverse sync: POST enablement-pulse -> GET /api/v1/user/runway
    pulse_res = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "liquid_savings": 9000,
            "monthly_essential_burn": 3000,
            "income_stable": False,
            "weekly_available_hours": 18,
        },
    )
    assert pulse_res.status_code == 200
    assert pulse_res.json["enablement_health"]["runway"]["effective_months"] == 3.0
    assert pulse_res.json["enablement_health"]["runway"]["status_label"] == "Soft Block"

    get_runway_res = client.get("/api/v1/user/runway", headers={"Authorization": f"Bearer {token}"})
    assert get_runway_res.status_code == 200
    assert get_runway_res.json["runway_months"] == 3.0
    assert get_runway_res.json["current_savings"] == 9000.0
    assert get_runway_res.json["monthly_expenses"] == 3000.0
    assert get_runway_res.json["financial_readiness_level"] == LEVEL_SOFT_BLOCK


def test_financial_records_ledger_provenance_and_contradiction_guard(app, client):
    with app.app_context():
        owner_id, owner_token = _create_user_and_token("ledger_owner@example.com")
        other_id, _ = _create_user_and_token("ledger_other@example.com")
        venture = VentureRecord(
            user_id=owner_id,
            idea_raw="B2B Workflow SaaS",
            sector="SaaS",
            is_active=True,
        )
        db.session.add(venture)
        db.session.flush()
        venture_id = venture.id

        # Seed other user's terrible cash record to confirm strict owner isolation
        db.session.add(
            FinancialRecord(
                user_id=other_id,
                record_kind="CASH_OBSERVATION",
                record_basis="ACTUAL",
                amount=10,
                currency="EUR",
                period_start=date(2026, 11, 1),
                source_label="Other founder bank balance",
            )
        )
        db.session.commit()

    headers = {"Authorization": f"Bearer {owner_token}"}
    pulse_res = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers=headers,
        json={
            "financial_runway_months": 10.0,
            "income_stable": False,
            "weekly_available_hours": 20,
        },
    )
    assert pulse_res.status_code == 200
    assert pulse_res.json["enablement_health"]["runway"]["provenance_tier"] == "V0_SELF_REPORTED"

    # Consistent ACTUAL ledger records upgrade provenance to V3_LEDGER_BACKED
    with app.app_context():
        cash_row = FinancialRecord(
            user_id=owner_id,
            venture_id=venture_id,
            record_kind="CASH_OBSERVATION",
            record_basis="ACTUAL",
            amount=8000,
            currency="EUR",
            period_start=date(2026, 11, 1),
            source_label="Business bank balance",
        )
        cost_row = FinancialRecord(
            user_id=owner_id,
            venture_id=venture_id,
            record_kind="COST",
            record_basis="ACTUAL",
            amount=1000,
            currency="EUR",
            period_start=date(2026, 11, 1),
            source_label="Monthly burn ledger",
        )
        db.session.add_all([cash_row, cost_row])
        db.session.commit()
        old_cash_id = cash_row.id

    health_v3 = client.get("/api/v1/ventures/enablement-health", headers=headers).json["enablement_health"]
    assert health_v3["runway"]["provenance_tier"] == "V3_LEDGER_BACKED"
    assert health_v3["runway"]["provenance_label"] == "Ledger-backed (V3)"
    assert health_v3["runway"]["ledger_implied_runway_months"] == 8.0
    assert health_v3["runway"]["ledger_contradiction"] is False

    # Supersede cash row with dangerously low actual cash (1500 / 2000 = 0.75m < 50% of 10m)
    with app.app_context():
        db.session.add(
            FinancialRecord(
                user_id=owner_id,
                venture_id=venture_id,
                record_kind="CASH_OBSERVATION",
                record_basis="ACTUAL",
                amount=1500,
                currency="EUR",
                period_start=date(2026, 11, 10),
                source_label="Updated bank balance",
                supersedes_record_id=old_cash_id,
            )
        )
        db.session.add(
            FinancialRecord(
                user_id=owner_id,
                venture_id=venture_id,
                record_kind="COST",
                record_basis="ACTUAL",
                amount=1000,
                currency="EUR",
                period_start=date(2026, 11, 10),
                source_label="Unplanned contractor cost",
            )
        )
        db.session.commit()

    contradicted = client.get("/api/v1/ventures/enablement-health", headers=headers).json["enablement_health"]
    assert contradicted["runway"]["ledger_contradiction"] is True
    assert contradicted["runway"]["ledger_implied_runway_months"] == 0.75
    assert contradicted["runway"]["effective_months"] == 0.75
    assert contradicted["spend_and_commitment_blocked"] is True
    codes = {b["code"]: b for b in contradicted["dynamic_blockers"]}
    assert "LEDGER_RUNWAY_CONTRADICTION" in codes
    assert codes["LEDGER_RUNWAY_CONTRADICTION"]["severity"] == LEVEL_HARD_BLOCK


def test_safeguard_tile_isolation_cofounder_ip_does_not_bleed(app, client):
    with app.app_context():
        _, token = _create_user_and_token("iso@example.com")

    headers = {"Authorization": f"Bearer {token}"}
    res = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers=headers,
        json={
            "financial_runway_months": 12.0,
            "encumbered_runway_share": 0.1,
            "income_stable": True,
            "weekly_available_hours": 18,
            "cofounder_count": 2,
            "ip_assigned_all_contributors": False,
            "vesting_cliff_agreed": True,
            "deadlock_mechanism_defined": True,
        },
    )
    assert res.status_code == 200
    health = res.json["enablement_health"]
    assert health["governance"]["status_label"] == "Hard Block"
    assert health["legal_safeguards"]["status_label"] == "Adequate"
    assert health["economic_safeguards"]["status_label"] == "Adequate"
