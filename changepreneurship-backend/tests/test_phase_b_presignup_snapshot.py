"""Phase B tests: anonymous 60-second venture snapshot preview and runway sync round-trip."""

from __future__ import annotations

from src.models.assessment import User, db
from src.models.founder_profile import FounderReadinessProfile
from src.models.onboarding import OnboardingSnapshot
from src.services.platform_email_service import PlatformEmailService


def _register(client, username, email):
    return client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": "FounderPass123!",
            "accept_terms": True,
        },
    )


def test_public_onboarding_preview_stateless_and_detects_regulated(app, client):
    PlatformEmailService.clear_outbox()
    res = client.post(
        "/api/v1/public/onboarding-preview",
        json={
            "starting_point": "regulated_high_risk",
            "answers": {
                "q_problem": "Medical clinic billing triage for compliance reporting",
                "q_who": "Private clinics",
                "q_evidence": "none",
                "q_runway": "underThreeMonths",
                "q_time": "fiveToFifteenHours",
            },
        },
    )
    assert res.status_code == 200
    preview = res.json["preview"]
    assert preview["starting_point"] == "regulated_high_risk"
    assert preview["stage"]
    assert preview["biggest_risk"]
    assert preview["next_step"]
    assert isinstance(preview["do_not_do_yet"], list)
    assert isinstance(preview["recommended_phase"], int)
    assert preview["regulatory_flag"] is True

    # Must create zero user or onboarding rows.
    with app.app_context():
        assert User.query.count() == 0
        assert OnboardingSnapshot.query.count() == 0

    bad = client.post(
        "/api/v1/public/onboarding-preview",
        json={"starting_point": "invalid_choice", "answers": {}},
    )
    assert bad.status_code == 400

    bad_type = client.post(
        "/api/v1/public/onboarding-preview",
        json={"starting_point": "vague_idea", "answers": {"q_problem": 123}},
    )
    assert bad_type.status_code == 400


def test_runway_get_returns_saved_inputs_after_patch(app, client):
    PlatformEmailService.clear_outbox()
    reg = _register(client, "runway_founder", "runway@example.test")
    assert reg.status_code == 201
    user_id = reg.json["user"]["id"]
    token = reg.json["session_token"]
    headers = {"Authorization": f"Bearer {token}"}

    with app.app_context():
        profile = FounderReadinessProfile(
            user_id=user_id,
            is_latest=True,
            financial_readiness_score=40.0,
            financial_readiness_level="LOW",
        )
        db.session.add(profile)
        db.session.commit()

    patch_res = client.patch(
        "/api/v1/user/runway",
        headers=headers,
        json={
            "current_savings": 30000,
            "monthly_expenses": 5000,
            "has_income": True,
        },
    )
    assert patch_res.status_code == 200
    assert patch_res.json["runway_months"] == 6.0

    get_res = client.get("/api/v1/user/runway", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json["runway_months"] == 6.0
    assert get_res.json["current_savings"] == 30000.0
    assert get_res.json["monthly_expenses"] == 5000.0
    assert get_res.json["has_income"] is True
