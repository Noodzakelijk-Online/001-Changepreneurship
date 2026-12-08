"""Tests for the Human Venture Capability & Continuous Enablement Framework v2.0."""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from src.models.assessment import User, UserSession, db
from src.models.business_development import VentureEnvironment
from src.models.business_pillars import BusinessPillarsBlueprint
from src.models.concept_testing import ConceptTestResult
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.founder_profile import FounderReadinessProfile
from src.models.prototype_testing import PrototypeTestResult
from src.models.venture_record import VentureRecord
from src.models.workspace import Workspace, WorkspaceMembership
from src.services.commitment_gate_service import (
    COMMITMENT_DISCLOSURE_VERSION,
    COMMITMENT_TYPES,
    CommitmentGateError,
    CommitmentGateService,
)
from src.services.contradiction_detector import (
    CONTRADICTION_LEVEL_HARD,
    CONTRADICTION_LEVEL_SOFT,
    ContradictionDetector,
)
from src.services.human_enablement_service import HumanEnablementService
from src.services.phase1_rule_engine import (
    LEVEL_HARD_BLOCK,
    LEVEL_HARD_STOP,
    LEVEL_SOFT_BLOCK,
    LEVEL_WARNING,
    Phase1RuleEngine,
)
from src.services.phase_gate_evaluator import PhaseGateEvaluator

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
CANONICAL_STATUS_LABELS = (
    "Strong",
    "Adequate",
    "Watch",
    "Soft Block",
    "Hard Block",
    "Hard Stop",
    "Unknown",
)


def _create_user_with_session(prefix: str) -> tuple[User, str]:
    user = User(
        username=f"{prefix}-user",
        email=f"{prefix}@example.test",
        password_hash="test-only-hash",
    )
    db.session.add(user)
    db.session.flush()
    token = f"{prefix}-session-token"
    db.session.add(
        UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=2),
        )
    )
    db.session.flush()
    return user, token


def _seed_green_phase4_to_7_artifacts(user_id: int, venture_id: int) -> None:
    db.session.add(
        EvidenceLedgerEntry(
            user_id=user_id,
            venture_id=venture_id,
            phase=3,
            evidence_type="INTERVIEW",
            strength="DIRECT",
            description="Paid pilot buyer confirmed monthly workflow cost savings and budget pain.",
        )
    )
    db.session.add(
        BusinessPillarsBlueprint(
            user_id=user_id,
            venture_id=venture_id,
            blueprint_data={"venture_model_summary": "Focused workflow tool"},
            deliverable_status="APPROVED",
            generated_at=datetime.utcnow(),
        )
    )
    db.session.add(
        ConceptTestResult(
            user_id=user_id,
            venture_id=venture_id,
            result_data={},
            adoption_signal="STRONG",
            deliverable_status="APPROVED",
            generated_at=datetime.utcnow(),
        )
    )
    db.session.add(
        VentureEnvironment(
            user_id=user_id,
            venture_id=venture_id,
            environment_data={},
            decision="PROCEED",
            deliverable_status="APPROVED",
            generated_at=datetime.utcnow(),
        )
    )
    db.session.add(
        PrototypeTestResult(
            user_id=user_id,
            venture_id=venture_id,
            result_data={},
            scale_readiness="HIGH",
            decision="SCALE_CAREFULLY",
            deliverable_status="APPROVED",
            generated_at=datetime.utcnow(),
        )
    )


def _create_healthy_profile(
    user_id: int,
    *,
    created_at: datetime | None = None,
    macro_dimension_assessments: dict | None = None,
    active_blockers: list | None = None,
) -> FounderReadinessProfile:
    ts = created_at or datetime.utcnow()
    profile, _ = FounderReadinessProfile.create_latest(
        user_id,
        financial_readiness_score=80,
        financial_readiness_level=0,
        time_capacity_score=75,
        time_capacity_level=1,
        personal_stability_score=80,
        personal_stability_level=0,
        motivation_quality_score=80,
        motivation_quality_level=0,
        skills_experience_score=75,
        skills_experience_level=1,
        founder_idea_fit_score=80,
        founder_idea_fit_level=0,
        idea_clarity_score=80,
        idea_clarity_level=0,
        legal_employment_score=85,
        legal_employment_level=0,
        health_energy_score=80,
        health_energy_level=0,
        overall_readiness_level=1,
        recommended_route="CONTINUE",
        active_blockers=active_blockers or [],
        macro_dimension_assessments=macro_dimension_assessments or {},
        created_at=ts,
        updated_at=ts,
    )
    return profile


def test_elapsed_runway_burndown_and_encumbered_haircut_gate_phase4_to_7(app, client):
    with app.app_context():
        user, token = _create_user_with_session("burndown")
        venture = VentureRecord(user_id=user.id, version=1, is_active=True, status="TESTING")
        db.session.add(venture)
        db.session.flush()
        _seed_green_phase4_to_7_artifacts(user.id, venture.id)
        _create_healthy_profile(user.id)
        db.session.commit()
        user_id = user.id
        venture_id = venture.id

    res = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "financial_runway_months": 4.0,
            "encumbered_runway_share": 0.5,
            "income_stable": False,
            "weekly_available_hours": 15,
        },
    )
    assert res.status_code == 200
    runway = res.json["enablement_health"]["runway"]
    assert runway["declared_months"] == 4.0
    assert runway["encumbered_share"] == 0.5
    assert runway["unencumbered_months"] == 2.0

    with app.app_context():
        svc = HumanEnablementService()
        future_health = svc.evaluate_health(
            user_id,
            venture_id=venture_id,
            now=datetime.utcnow() + timedelta(days=45),
        )
        assert future_health["runway"]["effective_months"] < 1.0
        assert future_health["runway"]["burndown_critical"] is True
        assert future_health["spend_and_commitment_blocked"] is True
        assert future_health["gate_progression_blocked"] is True
        blocker_codes = {b["code"]: b for b in future_health["dynamic_blockers"]}
        assert "RUNWAY_BURNDOWN_CRITICAL" in blocker_codes
        assert blocker_codes["RUNWAY_BURNDOWN_CRITICAL"]["severity"] == LEVEL_HARD_BLOCK

        # Simulate elapsed timestamp in stored pulse and check Phase 4-7 gates
        profile = FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True).first()
        old_ts = (datetime.utcnow() - timedelta(days=45)).isoformat()
        macro = dict(profile.macro_dimension_assessments or {})
        macro["_enablement_pulse"] = {**macro["_enablement_pulse"], "recorded_at": old_ts}
        profile.macro_dimension_assessments = macro
        profile.created_at = datetime.utcnow() - timedelta(days=45)
        db.session.commit()

        verdicts = PhaseGateEvaluator().evaluate_all(user_id, venture_id)
        for phase in (4, 5, 6, 7):
            assert verdicts[phase]["blocked"] is True
            assert verdicts[phase]["block_level"] == "HARD_BLOCK"
            assert "runway below 1 month" in verdicts[phase]["reason"].lower()

        # Verify income_stable=True exempts elapsed burn-down
        macro["_enablement_pulse"] = {
            **macro["_enablement_pulse"],
            "income_stable": True,
        }
        profile.macro_dimension_assessments = macro
        db.session.commit()
        protected = svc.evaluate_health(user_id, venture_id=venture_id)
        assert protected["runway"]["burndown_critical"] is False
        assert protected["runway"]["effective_months"] == 2.0


def test_readiness_90_day_expiry_blocks_phase4_to_7_and_pulse_refreshes_gate(app, client):
    with app.app_context():
        user, token = _create_user_with_session("expiry")
        venture = VentureRecord(user_id=user.id, version=1, is_active=True, status="TESTING")
        db.session.add(venture)
        db.session.flush()
        _seed_green_phase4_to_7_artifacts(user.id, venture.id)
        old_time = datetime.utcnow() - timedelta(days=95)
        _create_healthy_profile(
            user.id,
            created_at=old_time,
            macro_dimension_assessments={"vision": {"score": 82}},
        )
        db.session.commit()
        user_id = user.id
        venture_id = venture.id

        health = HumanEnablementService().evaluate_health(user_id, venture_id=venture_id)
        assert health["readiness_freshness"]["state"] == "EXPIRED"
        assert health["readiness_freshness"]["expired"] is True
        assert health["gate_progression_blocked"] is True
        assert any(b["code"] == "READINESS_EXPIRED_RECHECK_REQUIRED" for b in health["dynamic_blockers"])

        blocked_verdicts = PhaseGateEvaluator().evaluate_all(user_id, venture_id)
        for phase in (4, 5, 6, 7):
            assert blocked_verdicts[phase]["blocked"] is True
            assert "90-day refresh required" in blocked_verdicts[phase]["reason"]

    pulse_res = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "financial_runway_months": 9.0,
            "encumbered_runway_share": 0.0,
            "income_stable": False,
            "weekly_available_hours": 15,
            "stress_level": 2,
            "energy_level": 4,
            "cofounder_count": 1,
            "solo_continuity_runbook_ready": True,
        },
    )
    assert pulse_res.status_code == 200
    assert pulse_res.json["pulse_saved"] is True
    refreshed_health = pulse_res.json["enablement_health"]
    assert refreshed_health["readiness_freshness"]["state"] == "CURRENT"
    assert refreshed_health["readiness_freshness"]["expired"] is False
    assert refreshed_health["gate_progression_blocked"] is False

    with app.app_context():
        latest_profile = FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True).first()
        serialized = latest_profile.to_dict()
        assert "macro_dimension_assessments" not in serialized
        assert "_enablement_pulse" not in str(serialized)

        refreshed_venture = db.session.get(VentureRecord, venture_id)
        pulse_logs = [
            e for e in (refreshed_venture.assumptions or [])
            if isinstance(e, dict) and e.get("type") == "ENABLEMENT_PULSE"
        ]
        assert len(pulse_logs) == 1

        unblocked_verdicts = PhaseGateEvaluator().evaluate_all(user_id, venture_id)
        for phase in (4, 5, 6, 7):
            assert unblocked_verdicts[phase]["blocked"] is False
            assert unblocked_verdicts[phase]["validated"] is True


def test_civic_economic_safeguards_and_prior_blocker_preservation(app, client):
    with app.app_context():
        user, token = _create_user_with_session("safeguards")
        prior_blockers = [
            {
                "type": "NON_COMPETE_SOFT_BLOCK",
                "dimension": "legal_employment",
                "severity": LEVEL_SOFT_BLOCK,
                "reason": "Prior non-compete restriction flagged in Phase 1.",
                "what_is_blocked": ["public_launch"],
                "what_is_allowed": ["planning"],
                "unlock_condition": "Confirm clean scope with counsel.",
            },
            {
                "type": "EMPLOYER_IP_HARD_BLOCK",
                "dimension": "legal_employment",
                "severity": LEVEL_HARD_BLOCK,
                "reason": "Prior employer IP overlap flagged in Phase 1.",
                "what_is_blocked": ["incorporate"],
                "what_is_allowed": ["planning"],
                "unlock_condition": "Obtain written employer IP waiver.",
            },
        ]
        _create_healthy_profile(user.id, active_blockers=prior_blockers)
        db.session.commit()
        user_id = user.id

    res = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "financial_runway_months": 8.0,
            "encumbered_runway_share": 0.0,
            "income_stable": False,
            "weekly_available_hours": 14,
            "active_visa_work_bar": True,
            "kyc_or_disqualification_bar": True,
            "university_or_grant_ip_risk": True,
            "non_solicitation_risk": True,
            "benefit_cliff_risk": True,
            "healthcare_continuity_risk": True,
            "caregiving_without_backup": True,
            "concurrent_life_disruptions": 1,
        },
    )
    assert res.status_code == 200
    health = res.json["enablement_health"]
    assert health["overall_level"] == LEVEL_HARD_STOP
    assert health["overall_status_label"] == "Hard Stop"

    by_code = {b["code"]: b for b in health["dynamic_blockers"]}
    assert by_code["VISA_ACTIVE_WORK_HARD_STOP"]["severity"] == LEVEL_HARD_STOP
    assert by_code["KYC_FIDUCIARY_HARD_BLOCK"]["severity"] == LEVEL_HARD_BLOCK
    assert by_code["BACKGROUND_IP_ENCUMBRANCE_BLOCK"]["severity"] == LEVEL_HARD_BLOCK
    assert by_code["NON_SOLICITATION_SOFT_BLOCK"]["severity"] == LEVEL_SOFT_BLOCK
    assert by_code["BENEFIT_CLIFF_SOFT_BLOCK"]["severity"] == LEVEL_SOFT_BLOCK
    assert by_code["HEALTHCARE_CONTINUITY_WATCH"]["severity"] == LEVEL_SOFT_BLOCK
    assert by_code["CAREGIVING_BACKUP_GAP"]["severity"] == LEVEL_SOFT_BLOCK

    with app.app_context():
        latest = FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True).first()
        active_types = {b.get("type") for b in latest.get_active_blockers()}
        assert "NON_COMPETE_SOFT_BLOCK" in active_types
        assert "EMPLOYER_IP_HARD_BLOCK" in active_types
        gate_block = HumanEnablementService().evaluate_gate_sustainment_blockers(user_id, None, 4)
        assert gate_block is not None
        assert "visa/work authorization" in gate_block["reason"].lower()

    # Explicitly clear both legacy and newly raised flags
    clear_res = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "financial_runway_months": 12.0,
            "income_stable": True,
            "weekly_available_hours": 20,
            "active_visa_work_bar": False,
            "kyc_or_disqualification_bar": False,
            "university_or_grant_ip_risk": False,
            "non_solicitation_risk": False,
            "benefit_cliff_risk": False,
            "healthcare_continuity_risk": False,
            "caregiving_without_backup": False,
            "concurrent_life_disruptions": 0,
            "has_non_compete": False,
            "employer_ip_risk": False,
        },
    )
    assert clear_res.status_code == 200
    assert clear_res.json["enablement_health"]["gate_progression_blocked"] is False


def test_cofounder_governance_triad_and_workspace_collaborator_watch(app, client):
    with app.app_context():
        owner, token = _create_user_with_session("owner-cofounder")
        collab = User(username="collab-user", email="collab@example.test", password_hash="test-only-hash")
        db.session.add(collab)
        db.session.flush()
        ws = Workspace(name="Shared Venture WS", owner_id=owner.id)
        db.session.add(ws)
        db.session.flush()
        db.session.add(WorkspaceMembership(workspace_id=ws.id, user_id=owner.id, role="owner"))
        db.session.add(WorkspaceMembership(workspace_id=ws.id, user_id=collab.id, role="member"))
        _create_healthy_profile(owner.id)
        db.session.commit()
        owner_id = owner.id

        initial_health = HumanEnablementService().evaluate_health(owner_id)
        assert initial_health["governance"]["workspace_collaborator_count"] == 2
        assert any(
            b["code"] == "WORKSPACE_COLLABORATOR_GOVERNANCE_WATCH"
            for b in initial_health["dynamic_blockers"]
        )

    # Report 2 founders missing IP assignment, vesting, and deadlock resolver
    res = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "financial_runway_months": 10.0,
            "income_stable": True,
            "weekly_available_hours": 15,
            "cofounder_count": 2,
            "ip_assigned_all_contributors": False,
            "vesting_cliff_agreed": False,
            "deadlock_mechanism_defined": False,
        },
    )
    assert res.status_code == 200
    health = res.json["enablement_health"]
    codes = {b["code"]: b for b in health["dynamic_blockers"]}
    assert codes["COFOUNDER_IP_UNASSIGNED_BLOCK"]["severity"] == LEVEL_HARD_BLOCK
    assert codes["COFOUNDER_UNVESTED_SPLIT_BLOCK"]["severity"] == LEVEL_SOFT_BLOCK
    assert codes["COFOUNDER_DEADLOCK_WATCH"]["severity"] == LEVEL_WARNING

    with app.app_context():
        svc = HumanEnablementService()
        assert svc.evaluate_gate_sustainment_blockers(owner_id, None, 4) is not None

    # Assign IP but keep vesting unagreed -> Phase 4 unblocked, Phase 6 blocked
    res2 = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "financial_runway_months": 10.0,
            "income_stable": True,
            "weekly_available_hours": 15,
            "cofounder_count": 2,
            "ip_assigned_all_contributors": True,
            "vesting_cliff_agreed": False,
            "deadlock_mechanism_defined": True,
        },
    )
    assert res2.status_code == 200
    with app.app_context():
        svc = HumanEnablementService()
        assert svc.evaluate_gate_sustainment_blockers(owner_id, None, 4) is None
        phase6_block = svc.evaluate_gate_sustainment_blockers(owner_id, None, 6)
        assert phase6_block is not None
        assert "vesting" in phase6_block["reason"].lower()

        # Verify Phase1RuleEngine.evaluate_all preserves the 13 typed FounderReadinessProfile dimensions
        engine_res = Phase1RuleEngine().evaluate_all({
            "financial_runway_months": 8,
            "income_stable": False,
            "encumbered_runway_share": 0.25,
            "benefit_cliff_risk": True,
            "healthcare_continuity_risk": True,
            "reemployment_months": 4,
            "weekly_available_hours": 12,
            "paying_customers_exist": False,
            "stress_level": 2,
            "burnout_signals": [],
            "life_chaos_signals": [],
            "caregiving_without_backup": True,
            "motivation_type": "INTRINSIC",
            "problem_defined": True,
            "target_user_specific": True,
            "has_non_compete": False,
            "employer_ip_risk": False,
            "non_solicitation_risk": True,
            "university_or_grant_ip_risk": False,
            "kyc_or_disqualification_bar": False,
            "immigration_restriction": False,
            "illegal_venture": False,
            "energy_level": 4,
            "cofounder_count": 2,
            "vesting_cliff_agreed": False,
            "ip_assigned_all_contributors": False,
            "deadlock_mechanism_defined": False,
        })
        assert engine_res.legal_employment.level >= LEVEL_HARD_BLOCK
        profile, _ = FounderReadinessProfile.create_latest(
            owner_id,
            financial_readiness_score=engine_res.financial.score,
            financial_readiness_level=engine_res.financial.level,
            time_capacity_score=engine_res.time_capacity.score,
            time_capacity_level=engine_res.time_capacity.level,
            personal_stability_score=engine_res.personal_stability.score,
            personal_stability_level=engine_res.personal_stability.level,
            motivation_quality_score=engine_res.motivation_quality.score,
            motivation_quality_level=engine_res.motivation_quality.level,
            idea_clarity_score=engine_res.idea_clarity.score,
            idea_clarity_level=engine_res.idea_clarity.level,
            legal_employment_score=engine_res.legal_employment.score,
            legal_employment_level=engine_res.legal_employment.level,
            health_energy_score=engine_res.health_energy.score,
            health_energy_level=engine_res.health_energy.level,
            overall_readiness_level=engine_res.overall_level,
        )
        dims = profile.to_dict()["dimensions"]
        assert len(dims) == 14
        assert "cofounder_governance" not in dims


def test_contradiction_rules_8_9_10_and_commitment_preflight_all_types(app, client):
    detector = ContradictionDetector()
    result = detector.evaluate({
        "risk_tolerance": 4,
        "venture_goal_type": "FULL_TIME_REPLACEMENT",
        "cofounder_count": 2,
        "cofounder_vesting_agreed": False,
        "equal_equity_split": True,
        "benefit_cliff_risk": True,
        "intend_to_incorporate": True,
        "status_avoidance": True,
    })
    by_type = {c.type: c for c in result.contradictions}
    assert "COFOUNDER_UNVESTED_EQUAL_SPLIT" in by_type
    assert by_type["COFOUNDER_UNVESTED_EQUAL_SPLIT"].level == CONTRADICTION_LEVEL_HARD
    assert "BENEFIT_CLIFF_UNHEDGED_INCORPORATION" in by_type
    assert by_type["BENEFIT_CLIFF_UNHEDGED_INCORPORATION"].level == CONTRADICTION_LEVEL_HARD
    assert "OUTBOUND_SALES_VISIBILITY_AVOIDANCE" in by_type
    assert by_type["OUTBOUND_SALES_VISIBILITY_AVOIDANCE"].level == CONTRADICTION_LEVEL_SOFT
    assert result.has_blocking_contradiction is True

    with app.app_context():
        user, token = _create_user_with_session("preflight")
        _create_healthy_profile(user.id)
        db.session.commit()
        user_id = user.id

    client.post(
        "/api/v1/ventures/enablement-pulse",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "financial_runway_months": 7.0,
            "income_stable": False,
            "weekly_available_hours": 14,
            "benefit_cliff_risk": True,
        },
    )

    with app.app_context():
        gate_svc = CommitmentGateService()
        for ctype in COMMITMENT_TYPES:
            summary = gate_svc.preflight_summary(user_id, ctype)
            assert summary["commitment_type"] == ctype
            assert summary["disclosure_version"] == COMMITMENT_DISCLOSURE_VERSION
            assert len(summary["checklist"]) >= 2

        inc_summary = gate_svc.preflight_summary(user_id, "INCORPORATE")
        quit_summary = gate_svc.preflight_summary(user_id, "QUIT_JOB")
        assert any(b["code"] == "BENEFIT_CLIFF_SOFT_BLOCK" for b in inc_summary["matching_blockers"])
        assert any(b["code"] == "BENEFIT_CLIFF_SOFT_BLOCK" for b in quit_summary["matching_blockers"])

        try:
            gate_svc.preflight_summary(user_id, "UNKNOWN_COMMITMENT")
            raise AssertionError("Expected CommitmentGateError for unsupported commitment type")
        except CommitmentGateError:
            pass


def test_evidence_provenance_anti_gaming_burst_duplicate_and_zero_objection(app):
    with app.app_context():
        user_burst, _ = _create_user_with_session("burst")
        now = datetime.utcnow()
        for i in range(6):
            db.session.add(
                EvidenceLedgerEntry(
                    user_id=user_burst.id,
                    phase=3,
                    evidence_type="INTERVIEW",
                    strength="DIRECT",
                    description="Interview participant liked the concept very much.",
                    source_url=f"https://notes.example.test/{i % 2}",
                    created_at=now + timedelta(seconds=i * 3),
                )
            )
        db.session.commit()

        burst_health = HumanEnablementService().evaluate_health(user_burst.id)
        prov = burst_health["evidence_provenance"]
        assert prov["burst_stuffing_detected"] is True
        assert prov["duplicate_signal_detected"] is True
        assert any(b["code"] == "EVIDENCE_INTEGRITY_BURST_WARNING" for b in burst_health["dynamic_blockers"])

        user_bias, _ = _create_user_with_session("bias")
        for i in range(5):
            db.session.add(
                EvidenceLedgerEntry(
                    user_id=user_bias.id,
                    phase=3,
                    evidence_type="INTERVIEW",
                    strength="DIRECT",
                    description=f"Founder interview #{i + 1}: buyer praised dashboard layout and speed.",
                    created_at=now - timedelta(days=5 - i),
                )
            )
        db.session.commit()

        bias_health = HumanEnablementService().evaluate_health(user_bias.id)
        assert bias_health["evidence_provenance"]["burst_stuffing_detected"] is False
        assert bias_health["evidence_provenance"]["confirmation_bias_warning"] is True
        assert any(b["code"] == "CONFIRMATION_BIAS_ADVISORY" for b in bias_health["dynamic_blockers"])

        db.session.add(
            EvidenceLedgerEntry(
                user_id=user_bias.id,
                phase=3,
                evidence_type="INTERVIEW",
                strength="DIRECT",
                description="Interview #6 raised pricing objection and procurement friction.",
                created_at=now,
            )
        )
        db.session.commit()

        balanced_health = HumanEnablementService().evaluate_health(user_bias.id)
        assert balanced_health["evidence_provenance"]["confirmation_bias_warning"] is False


def test_enablement_api_auth_validation_owner_isolation_and_status_first_contract(app, client):
    assert client.get("/api/v1/ventures/enablement-health").status_code == 401
    assert client.post("/api/v1/ventures/enablement-pulse", json={}).status_code == 401

    with app.app_context():
        user_a, token_a = _create_user_with_session("owner-a")
        user_b, token_b = _create_user_with_session("owner-b")
        db.session.commit()
        _ = (user_a.id, user_b.id)

    for bad_payload in (
        [],
        {"financial_runway_months": -1},
        {"income_stable": "yes"},
        {"cofounder_count": 0},
    ):
        bad_res = client.post(
            "/api/v1/ventures/enablement-pulse",
            headers={"Authorization": f"Bearer {token_a}"},
            json=bad_payload,
        )
        assert bad_res.status_code == 400

    a_pulse = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "financial_runway_months": 6.0,
            "income_stable": False,
            "weekly_available_hours": 10,
            "active_visa_work_bar": True,
        },
    )
    assert a_pulse.status_code == 200
    a_health = a_pulse.json["enablement_health"]
    assert a_health["overall_status_label"] == "Hard Stop"
    assert a_health["status_headline"].startswith(CANONICAL_STATUS_LABELS)

    b_get = client.get(
        "/api/v1/ventures/enablement-health",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert b_get.status_code == 200
    b_health = b_get.json["enablement_health"]
    assert b_health["overall_status_label"] == "Unknown"
    assert b_health["legal_safeguards"]["active_visa_work_bar"] is False
    assert b_health["status_headline"].startswith(CANONICAL_STATUS_LABELS)


def test_v2_framework_doc_88_subfactors_and_repo_traceability():
    doc_path = REPOSITORY_ROOT / "docs" / "HUMAN_VENTURE_CAPABILITY_FRAMEWORK.md"
    content = doc_path.read_text(encoding="utf-8")
    assert "DOC-HVCF-002" in content

    subfactor_ids = re.findall(
        r"\|\s*`((?:LEG|COG|FIN|REL|EPI|SKI|OPD|SUS)-\d{2})`\s*\|",
        content,
    )
    assert len(subfactor_ids) == 88
    assert len(set(subfactor_ids)) == 88

    counts = Counter(sid.split("-")[0] for sid in subfactor_ids)
    assert counts == {
        "LEG": 10,
        "COG": 10,
        "FIN": 11,
        "REL": 11,
        "EPI": 11,
        "SKI": 12,
        "OPD": 11,
        "SUS": 12,
    }

    cited_paths = sorted(
        set(
            re.findall(
                r"`((?:changepreneurship-backend|changepreneurship-enhanced|docs)/[A-Za-z0-9_./-]+\.[A-Za-z0-9]+)`",
                content,
            )
        )
    )
    assert len(cited_paths) >= 15
    for rel_path in cited_paths:
        assert (REPOSITORY_ROOT / rel_path).exists(), f"Missing cited repo path: {rel_path}"


def test_apply_pulse_before_phase1_preserves_venture_tree_context_and_step0(app, client):
    from src.services.step0_founder_fit_service import STEP0_DIMENSIONS
    from src.services.venture_tree_engine import VentureTreeEngine

    with app.app_context():
        user, token = _create_user_with_session("pre-phase1-pulse")
        db.session.commit()
        user_id = user.id

    headers = {"Authorization": f"Bearer {token}"}

    ctx_res = client.post(
        "/api/v1/venture/tree/profile-context",
        headers=headers,
        json={
            "entry_route": "part_time_side_hustle",
            "business_types": ["digital_saas"],
            "online_archetype": "digital_tools_saas",
        },
    )
    assert ctx_res.status_code == 200, ctx_res.json

    step0_res = client.post(
        "/api/v1/step0/founder-fit",
        headers=headers,
        json={
            "answers": {dim["id"]: 4 for dim in STEP0_DIMENSIONS},
            "reflection": "Testing pre-Phase-1 pulse preservation.",
        },
    )
    assert step0_res.status_code == 200, step0_res.json

    pulse_res = client.post(
        "/api/v1/ventures/enablement-pulse",
        headers=headers,
        json={
            "financial_runway_months": 8.0,
            "income_stable": True,
            "weekly_available_hours": 14,
        },
    )
    assert pulse_res.status_code == 200, pulse_res.json

    tree_res = client.get("/api/v1/venture/tree", headers=headers)
    assert tree_res.status_code == 200, tree_res.json
    pctx = tree_res.json["profile_context"]
    assert pctx["entry_route"] == "part_time_side_hustle"
    assert pctx["business_types"] == ["digital_saas"]
    assert pctx["online_archetype"] == "digital_tools_saas"
    assert pctx["step0_founder_fit"]["completed"] is True
    assert pctx["step0_founder_fit"]["score"] == 80

    with app.app_context():
        vr = VentureRecord.query.filter_by(user_id=user_id, is_active=True).first()
        assert isinstance(vr.assumptions, dict)
        assert "venture_tree_context" in vr.assumptions
        assert len(vr.assumptions.get("enablement_pulses") or []) == 1
        eval_ctx = VentureTreeEngine().evaluate(user_id)["profile_context"]
        assert eval_ctx["step0_founder_fit"]["completed"] is True
