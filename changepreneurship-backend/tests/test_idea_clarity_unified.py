from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.founder_profile import FounderReadinessProfile
from src.models.venture_record import VentureRecord
from src.models.vos_records import AssumptionRecord
from src.services.founder_operating_matrix_service import FounderOperatingMatrixService
from src.services.human_enablement_service import HumanEnablementService
from src.services.idea_record_service import append_idea_snapshot
from src.services.phase1_rule_engine import (
    IDEA_PROVENANCE_V1,
    IDEA_PROVENANCE_V3,
    LEVEL_HARD_BLOCK,
    LEVEL_HEALTHY,
    LEVEL_OK,
    LEVEL_SOFT_BLOCK,
    LEVEL_WARNING,
    Phase1RuleEngine,
    reconcile_idea_clarity,
)
from src.services.phase2_idea_service import Phase2IdeaService
from tests.assessment_test_data import authoritative_phase1_payload


def _auth_user_headers(suffix: str = "idea"):
    user = User(
        username=f"idea_founder_{suffix}",
        email=f"idea_{suffix}@example.com",
        password_hash="x",
    )
    db.session.add(user)
    db.session.flush()
    sess = UserSession(
        user_id=user.id,
        session_token=f"tok-idea-{suffix}",
        expires_at=datetime.utcnow() + timedelta(hours=2),
        is_active=True,
    )
    db.session.add(sess)
    db.session.commit()
    return user, {"Authorization": f"Bearer {sess.session_token}"}


def test_reconcile_and_rule_engine_idea_clarity_levels():
    engine = Phase1RuleEngine()

    # 1. Broad audience overrides client boolean target_user_specific=True -> Hard Block
    broad = reconcile_idea_clarity(
        problem_defined=True,
        target_user_specific=True,
        idea_description="Workflow automation to cut billing errors for clinics",
        target_user_description="Everyone in the general public who wants efficiency",
    )
    assert broad["broad_target_detected"] is True
    assert broad["target_user_specific"] is False
    broad_dim = engine.evaluate_idea_clarity(
        problem_defined=broad["problem_defined"],
        target_user_specific=broad["target_user_specific"],
        value_prop_clear=broad["value_prop_clear"],
        idea_is_just_features=broad["idea_is_just_features"],
    )
    assert broad_dim.level == LEVEL_HARD_BLOCK
    assert "IDEA_CLARITY_HARD_BLOCK" in [
        b.get("type") if isinstance(b, dict) else b for b in broad_dim.blockers
    ]

    # 2. Feature-only description without pain overrides client problem_defined -> Soft Block
    feature_only = reconcile_idea_clarity(
        problem_defined=True,
        target_user_specific=True,
        idea_description="An AI-powered SaaS platform with dashboard widgets and integrations",
        target_user_description="Independent physical therapy clinics with 3-10 clinicians",
    )
    assert feature_only["feature_only_detected"] is True
    assert feature_only["idea_is_just_features"] is True
    feature_dim = engine.evaluate_idea_clarity(
        problem_defined=feature_only["problem_defined"],
        target_user_specific=feature_only["target_user_specific"],
        value_prop_clear=feature_only["value_prop_clear"],
        idea_is_just_features=feature_only["idea_is_just_features"],
    )
    assert feature_dim.level == LEVEL_SOFT_BLOCK
    assert "IDEA_FEATURES_WITHOUT_PROBLEM" in [
        b.get("type") if isinstance(b, dict) else b for b in feature_dim.blockers
    ]

    # 3. Desk-only structured concept capped at Adequate (LEVEL_OK, <= 84)
    desk = reconcile_idea_clarity(
        problem_defined=True,
        target_user_specific=True,
        idea_description="Independent PT clinics lose 3 hours daily reconciling denied insurance claims manually.",
        target_user_description="Independent outpatient physical therapy clinics with 3-10 therapists",
        value_proposition="Cuts denied-claim reconciliation time from 3 hours daily to 20 minutes per clinic.",
        first_use_case="Weekly payer remittance audit and denial appeal drafting for clinic billing leads",
        falsification_criteria="Stop if fewer than 3 of 10 interviewed clinics agree to a paid pilot.",
        user_customer_payer_same=True,
        has_spoken_to_users="no",
        direct_evidence_count=0,
    )
    assert desk["provenance"] == IDEA_PROVENANCE_V1
    assert desk["structured_concept_ready"] is True
    desk_dim = engine.evaluate_idea_clarity(
        problem_defined=desk["problem_defined"],
        target_user_specific=desk["target_user_specific"],
        value_prop_clear=desk["value_prop_clear"],
        idea_is_just_features=desk["idea_is_just_features"],
        user_customer_payer_same=desk["user_customer_payer_same"],
        first_use_case_defined=desk["first_use_case_defined"],
        falsification_criteria_defined=desk["falsification_criteria_defined"],
        has_spoken_to_users=desk["has_spoken_to_users"],
        direct_evidence_count=desk["direct_evidence_count"],
    )
    assert desk_dim.level == LEVEL_OK
    assert desk_dim.score <= 84

    # 4. Real user contact + structured concept anatomy unlocks Strong (LEVEL_HEALTHY)
    evidenced = reconcile_idea_clarity(
        problem_defined=True,
        target_user_specific=True,
        idea_description="Independent PT clinics lose 3 hours daily reconciling denied insurance claims manually.",
        target_user_description="Independent outpatient physical therapy clinics with 3-10 therapists",
        value_proposition="Cuts denied-claim reconciliation time from 3 hours daily to 20 minutes per clinic.",
        first_use_case="Weekly payer remittance audit and denial appeal drafting for clinic billing leads",
        falsification_criteria="Stop if fewer than 3 of 10 interviewed clinics agree to a paid pilot.",
        user_customer_payer_same=True,
        has_spoken_to_users="yes_multiple",
        direct_evidence_count=2,
    )
    assert evidenced["provenance"] == IDEA_PROVENANCE_V3
    evidenced_dim = engine.evaluate_idea_clarity(
        problem_defined=evidenced["problem_defined"],
        target_user_specific=evidenced["target_user_specific"],
        value_prop_clear=evidenced["value_prop_clear"],
        idea_is_just_features=evidenced["idea_is_just_features"],
        user_customer_payer_same=evidenced["user_customer_payer_same"],
        first_use_case_defined=evidenced["first_use_case_defined"],
        falsification_criteria_defined=evidenced["falsification_criteria_defined"],
        has_spoken_to_users=evidenced["has_spoken_to_users"],
        direct_evidence_count=evidenced["direct_evidence_count"],
    )
    assert evidenced_dim.level == LEVEL_HEALTHY
    assert evidenced_dim.score >= 85


def test_phase2_idea_service_strips_placeholders_and_adds_falsification():
    service = Phase2IdeaService()
    responses = {
        "problem_description": "[problem] placeholder should not pollute",
        "target_user_description": "Independent retail store owners in Benelux",
        "value_proposition": "short",
        "has_spoken_to_users": "yes_briefly",
        "falsification_criteria": "Stop if fewer than 3 of 10 interviewed store owners book a pilot",
    }
    eval_res = service.evaluate_idea_clarity(responses)
    eval_res.can_generate_cvc = True
    cvc = service.generate_cvc_from_responses(responses, eval_res)

    assert cvc.cvc_generated is True
    assert cvc.problem_statement is None
    assert cvc.value_proposition is None
    assert cvc.target_user_hypothesis == "Independent retail store owners in Benelux"
    falsif = [a for a in cvc.assumptions if a.get("id") == "a_falsification"]
    assert len(falsif) == 1
    assert falsif[0]["provenance"] == "USER"
    assert "3 of 10" in falsif[0]["claim"]


def test_phase1_api_persists_idea_flags_and_returns_non_contradictory_matrix(client):
    with client.application.app_context():
        user, headers = _auth_user_headers("api_desk")
        user_id = user.id

    payload = authoritative_phase1_payload(
        has_spoken_to_users="no",
        idea_description="Independent PT clinics lose 3 hours daily manually reconciling denied insurance claims.",
        target_user_description="Independent outpatient physical therapy clinics with 3-10 clinicians",
        value_proposition="Cuts denied-claim reconciliation time from 3 hours daily to 20 minutes per clinic.",
        first_use_case="Weekly remittance mismatch detection and appeal packet drafting.",
        falsification_criteria="Pivot or stop if under 3 of 10 interviewed clinics agree to a paid pilot.",
        user_customer_payer_same=True,
    )
    resp = client.post(
        "/api/v1/phase1/submit",
        json=payload,
        headers={**headers, "Idempotency-Key": "phase1-unified-idea-test-1"},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    idea_dim_res = body["dimensions"]["idea_clarity"]
    assert idea_dim_res["level"] == LEVEL_OK
    assert idea_dim_res["score"] <= 84

    with client.application.app_context():
        frp = FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True).first()
        pulse = (frp.macro_dimension_assessments or {}).get("_enablement_pulse", {})
        assert pulse.get("has_spoken_to_users") == "no"
        assert pulse.get("value_prop_clear") is True
        assert pulse.get("first_use_case_defined") is True
        assert pulse.get("falsification_criteria_defined") is True
        assert pulse.get("user_customer_payer_same") is True
        assert "remittance mismatch" not in str(pulse)

        matrix = FounderOperatingMatrixService().compute(user_id)
        matrix_idea = matrix["dimensions"]["idea_clarity"]
        assert matrix_idea["level"] == LEVEL_OK
        assert matrix_idea["status_label"] == "Adequate"
        assert "2+ direct customer" in matrix_idea["recommended_action"]


def test_bidirectional_idea_clarity_upgrade_regression_and_pivot_churn_cog07(client):
    with client.application.app_context():
        user, headers = _auth_user_headers("bidirectional")
        user_id = user.id
        frp = FounderReadinessProfile(
            user_id=user_id,
            financial_readiness_score=75,
            financial_readiness_level=1,
            time_capacity_score=75,
            time_capacity_level=1,
            personal_stability_score=75,
            personal_stability_level=1,
            motivation_quality_score=75,
            motivation_quality_level=1,
            skills_experience_score=75,
            skills_experience_level=1,
            founder_idea_fit_score=75,
            founder_idea_fit_level=1,
            founder_market_fit_score=75,
            founder_market_fit_level=1,
            idea_clarity_score=76,
            idea_clarity_level=LEVEL_OK,
            market_validity_score=75,
            market_validity_level=1,
            business_model_score=75,
            business_model_level=1,
            legal_employment_score=85,
            legal_employment_level=0,
            health_energy_score=80,
            health_energy_level=0,
            network_mentorship_score=75,
            network_mentorship_level=1,
            overall_readiness_level=1,
            macro_dimension_assessments={
                "_enablement_pulse": {
                    "has_spoken_to_users": "no",
                    "value_prop_clear": True,
                    "user_customer_payer_same": True,
                    "falsification_criteria_defined": True,
                    "idea_clarity_provenance": IDEA_PROVENANCE_V1,
                }
            },
        )
        db.session.add(frp)
        venture = VentureRecord(
            user_id=user_id,
            is_active=True,
            status="CLARIFIED",
            idea_raw="Billing reconciliation workflow automation for outpatient PT clinics.",
            problem_statement="Independent PT clinics lose 3 hours daily manually reconciling denied insurance claims.",
            target_user_hypothesis="Independent outpatient physical therapy clinics with 3-10 therapists",
            value_proposition="Cuts denied-claim reconciliation time from 3 hours daily to 20 minutes per clinic.",
        )
        db.session.add(venture)
        db.session.flush()
        append_idea_snapshot(venture, "PHASE2_ASSESSMENT")
        db.session.commit()

        enablement = HumanEnablementService()
        initial_health = enablement.evaluate_health(user_id)
        assert initial_health["idea_clarity"]["status_level"] == LEVEL_OK
        assert initial_health["idea_clarity"]["provenance"] == IDEA_PROVENANCE_V1

        # Add falsifiable USER assumption + 2 DIRECT evidence entries -> upgrades to Strong (0) V3
        db.session.add(
            AssumptionRecord(
                user_id=user_id,
                venture_id=venture.id,
                phase=2,
                assumption_text="At least 3 of 10 interviewed clinics will book a paid pilot within 14 days.",
                assumption_type="HYPOTHESIS",
                status="UNTESTED",
                provenance="USER",
                evidence_ids=[],
            )
        )
        for idx in (1, 2):
            db.session.add(
                EvidenceLedgerEntry(
                    user_id=user_id,
                    venture_id=venture.id,
                    phase=2,
                    evidence_type="INTERVIEW",
                    strength="DIRECT",
                    description=f"Interview {idx}: clinic billing manager paid $450/mo workaround cost and objected to setup effort.",
                    source_url=f"https://notes.example.com/pt-{idx}",
                )
            )
        db.session.commit()

        upgraded_health = enablement.evaluate_health(user_id)
        assert upgraded_health["idea_clarity"]["status_level"] == LEVEL_HEALTHY
        assert upgraded_health["idea_clarity"]["provenance"] == IDEA_PROVENANCE_V3

    # Verify /api/v1/ventures/profile returns synchronized Strong (0) across founder_matrix & deliverables.phase1
    profile_resp = client.get("/api/v1/ventures/profile", headers=headers)
    assert profile_resp.status_code == 200
    profile_data = profile_resp.get_json()
    assert profile_data["founder_matrix"]["dimensions"]["idea_clarity"]["level"] == LEVEL_HEALTHY
    assert profile_data["deliverables"]["phase1"]["dimensions"]["idea_clarity"]["level"] == LEVEL_HEALTHY

    with client.application.app_context():
        # Regress to feature-only text -> Soft Block
        venture = VentureRecord.query.filter_by(user_id=user_id, is_active=True).first()
        venture.problem_statement = "An AI-powered SaaS platform with dashboard widgets and Slack integrations"
        venture.value_proposition = "All-in-one smart AI platform with customizable analytics portal"
        db.session.commit()
        soft_health = enablement.evaluate_health(user_id)
        assert soft_health["idea_clarity"]["status_level"] == LEVEL_SOFT_BLOCK
        assert any(b["code"] == "IDEA_FEATURES_WITHOUT_PROBLEM" for b in soft_health["dynamic_blockers"])

        # Regress to broad audience -> Hard Block
        venture.problem_statement = "Independent clinics lose 3 hours daily manually reconciling denied insurance claims."
        venture.target_user_hypothesis = "Everyone in the general public"
        db.session.commit()
        hard_health = enablement.evaluate_health(user_id)
        assert hard_health["idea_clarity"]["status_level"] == LEVEL_HARD_BLOCK
        assert any(b["code"] == "IDEA_CLARITY_HARD_BLOCK" for b in hard_health["dynamic_blockers"])

        # Restore specific target & problem, then record 3 concept pivots with < 5 interviews -> COG-07 Watch
        venture.target_user_hypothesis = "Independent outpatient physical therapy clinics with 3-10 therapists"
        venture.value_proposition = "Cuts denied-claim reconciliation time from 3 hours daily to 20 minutes per clinic."
        db.session.commit()

        for pivot_idx in range(1, 4):
            venture.problem_statement = f"Pivot concept {pivot_idx}: distinct pain #{pivot_idx} for vertical buyers"
            venture.target_user_hypothesis = f"Pivot buyer segment #{pivot_idx} with 10+ staff"
            db.session.commit()
            append_idea_snapshot(venture, "FOUNDER_EDIT")
            db.session.commit()

        churn_health = enablement.evaluate_health(user_id)
        assert churn_health["idea_clarity"]["pivot_count"] == 3
        assert churn_health["idea_clarity"]["churn_warning"] is True
        assert churn_health["idea_clarity"]["status_level"] >= LEVEL_WARNING
        assert any(b["code"] == "IDEA_CHURN_WITHOUT_EVIDENCE" for b in churn_health["dynamic_blockers"])

        # Add 3 more interviews (total 5) -> COG-07 churn warning clears
        for idx in range(3, 6):
            db.session.add(
                EvidenceLedgerEntry(
                    user_id=user_id,
                    venture_id=venture.id,
                    phase=3,
                    evidence_type="INTERVIEW",
                    strength="DIRECT",
                    description=f"Interview {idx}: prospect confirmed workflow friction and $300 budget constraint.",
                    source_url=f"https://notes.example.com/pt-{idx}",
                )
            )
        db.session.commit()

        cleared_health = enablement.evaluate_health(user_id)
        assert cleared_health["idea_clarity"]["interview_count"] == 5
        assert cleared_health["idea_clarity"]["churn_warning"] is False
        assert not any(b["code"] == "IDEA_CHURN_WITHOUT_EVIDENCE" for b in cleared_health["dynamic_blockers"])
