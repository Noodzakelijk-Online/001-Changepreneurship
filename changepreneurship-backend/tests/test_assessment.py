from datetime import datetime, timedelta

from src.models.assessment import (
    Assessment,
    AssessmentResponse,
    User,
    UserSession,
    db,
)
from src.models.market_research import MarketValidityReport
from src.models.venture_record import VentureRecord


def create_assessment_with_session(app, session_token):
    with app.app_context():
        user = User(username="tester", email=f"{session_token}@example.com", password_hash="hashed")
        db.session.add(user)
        db.session.flush()

        session = UserSession(
            user_id=user.id,
            session_token=session_token,
            expires_at=datetime.utcnow() + timedelta(days=1),
            is_active=True,
        )
        db.session.add(session)

        assessment = Assessment(
            user_id=user.id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
            started_at=datetime.utcnow(),
        )
        db.session.add(assessment)
        db.session.commit()

        return assessment.id


def create_phase_assessment_with_session(
    app,
    session_token,
    *,
    phase_id,
    response_count=0,
):
    with app.app_context():
        user = User(
            username=f"tester-{session_token}",
            email=f"{session_token}@example.com",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()

        db.session.add(UserSession(
            user_id=user.id,
            session_token=session_token,
            expires_at=datetime.utcnow() + timedelta(days=1),
            is_active=True,
        ))
        assessment = Assessment(
            user_id=user.id,
            phase_id=phase_id,
            phase_name="Market Research",
            started_at=datetime.utcnow(),
        )
        db.session.add(assessment)
        db.session.flush()
        for index in range(response_count):
            saved_response = AssessmentResponse(
                assessment_id=assessment.id,
                section_id="general",
                question_id=f"question-{index}",
                question_text=f"Question {index}",
                response_type="text",
            )
            saved_response.set_response_value(f"Answer {index}")
            db.session.add(saved_response)
        db.session.commit()
        return assessment.id, user.id


def phase3_report_stub(generation_calls):
    def generate_report(
        _service,
        *,
        venture_record,
        evidence_items,
        competitors,
        market_data,
    ):
        generation_calls.append({
            "venture_id": venture_record.id,
            "evidence_count": len(evidence_items),
            "evidence_strengths": [
                item["strength"] for item in evidence_items
            ],
            "competitors": competitors,
            "market_data": market_data,
        })
        return {
            "generated_at": datetime.utcnow().isoformat(),
            "venture_id": venture_record.id,
            "validity_score": 20,
            "validation_gaps": [],
            "ready_for_business_pillars": False,
        }

    return generate_report



def test_save_response_updates_existing_response(app, client):
    with app.app_context():
        user = User(username="tester", email="tester@example.com", password_hash="hashed")
        db.session.add(user)
        db.session.flush()

        session = UserSession(
            user_id=user.id,
            session_token="test-token",
            expires_at=datetime.utcnow() + timedelta(days=1),
            is_active=True,
        )
        db.session.add(session)

        assessment = Assessment(
            user_id=user.id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
            started_at=datetime.utcnow(),
        )
        db.session.add(assessment)
        db.session.flush()

        existing_response = AssessmentResponse(
            assessment_id=assessment.id,
            section_id="section-1",
            question_id="q1",
            question_text="Original question",
            response_type="text",
        )
        existing_response.set_response_value("Original answer")
        db.session.add(existing_response)
        db.session.commit()

        assessment_id = assessment.id
        question_id = existing_response.question_id

    payload = {
        "section_id": "section-1",
        "question_id": question_id,
        "question_text": "Updated question",
        "response_type": "json",
        "response_value": {"answer": ["A", "B"]},
    }
    headers = {"Authorization": "Bearer test-token"}

    response = client.post(
        f"/api/assessment/{assessment_id}/response",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 200

    with app.app_context():
        updated_response = AssessmentResponse.query.filter_by(
            assessment_id=assessment_id, question_id=question_id
        ).one()

        assert updated_response.response_type == "json"
        assert updated_response.question_text == "Updated question"
        assert updated_response.get_response_value() == {"answer": ["A", "B"]}
        assert updated_response.updated_at is not None


def test_update_progress_valid_value(app, client):
    assessment_id = create_assessment_with_session(app, "token-progress-valid")
    headers = {"Authorization": "Bearer token-progress-valid"}

    response = client.put(
        f"/api/assessment/{assessment_id}/progress",
        json={"progress_percentage": 45.5},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["assessment"]["progress_percentage"] == 45.5

    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.progress_percentage == 45.5


def test_update_progress_rejects_non_numeric_value(app, client):
    assessment_id = create_assessment_with_session(app, "token-progress-invalid")
    headers = {"Authorization": "Bearer token-progress-invalid"}

    response = client.put(
        f"/api/assessment/{assessment_id}/progress",
        json={"progress_percentage": "not-a-number"},
        headers=headers,
    )

    assert response.status_code == 400
    data = response.get_json()
    assert data["error"] == "Invalid progress_percentage. Must be a numeric value."

    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.progress_percentage == 0.0


def test_update_progress_clamps_out_of_range_value(app, client):
    assessment_id = create_assessment_with_session(app, "token-progress-out-of-range")
    headers = {"Authorization": "Bearer token-progress-out-of-range"}

    response = client.put(
        f"/api/assessment/{assessment_id}/progress",
        json={"progress_percentage": 150},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["assessment"]["progress_percentage"] == 100.0

    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.progress_percentage == 100.0


def test_generic_phase3_submit_generates_one_report_and_retry_is_idempotent(
    app,
    client,
    monkeypatch,
):
    _, user_id = create_phase_assessment_with_session(
        app,
        "token-phase3-submit",
        phase_id="market_research",
    )
    generation_calls = []
    monkeypatch.setattr(
        "src.services.phase3_market_service."
        "Phase3MarketService.generate_market_validity_report",
        phase3_report_stub(generation_calls),
    )
    payload = {
        "responses": {
            "customer-validation": "interviews",
            "validation-methods": "Interview five prospective customers",
            "success-metrics": "Three confirmed painful workflows",
            "problem-urgency": 8,
            "customer-journey": "Discovery, evaluation, and purchase",
            "primary-persona": "Independent consultants",
            "competitor-identification": [
                {
                    "title": "Focused Alternative",
                    "description": "A narrow workflow tool",
                },
                {"title": "", "description": ""},
            ],
        },
    }
    headers = {"Authorization": "Bearer token-phase3-submit"}

    first = client.post(
        "/api/assessment/market_research/submit",
        json=payload,
        headers=headers,
    )
    retry = client.post(
        "/api/assessment/market_research/submit",
        json=payload,
        headers=headers,
    )

    assert first.status_code == retry.status_code == 201
    assert first.json["bridge"]["bridged"] is True
    assert len(generation_calls) == 1
    assert retry.json["bridge"] == {
        "bridged": False,
        "reason": "report_already_current",
        "venture_id": first.json["bridge"]["venture_id"],
        "report_id": first.json["bridge"]["report_id"],
    }
    corrected_payload = {
        "responses": {
            **payload["responses"],
            "success-metrics": "Four confirmed painful workflows",
        },
    }
    corrected = client.post(
        "/api/assessment/market_research/submit",
        json=corrected_payload,
        headers=headers,
    )

    assert corrected.status_code == 201
    assert corrected.json["bridge"]["bridged"] is True
    assert corrected.json["bridge"]["refreshed"] is True
    assert (
        corrected.json["bridge"]["report_id"]
        == first.json["bridge"]["report_id"]
    )
    assert len(generation_calls) == 2
    assert set(generation_calls[0]["evidence_strengths"]) == {"OPINION"}
    assert generation_calls[0]["competitors"] == [{
        "name": "Focused Alternative",
        "description": "A narrow workflow tool",
    }]
    assert generation_calls[0]["market_data"] == {
        "pain_intensity": "HIGH",
        "target_segment": "Independent consultants",
        "willingness_to_pay": False,
    }
    with app.app_context():
        assert VentureRecord.query.filter_by(user_id=user_id).count() == 1
        assert (
            MarketValidityReport.query.filter_by(user_id=user_id).count()
            == 1
        )


def test_phase3_progress_reaching_100_generates_report(
    app,
    client,
    monkeypatch,
):
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        "token-phase3-progress",
        phase_id="market_research",
    )
    generation_calls = []
    monkeypatch.setattr(
        "src.services.phase3_market_service."
        "Phase3MarketService.generate_market_validity_report",
        phase3_report_stub(generation_calls),
    )

    response = client.put(
        f"/api/assessment/{assessment_id}/progress",
        json={"progress_percentage": 100},
        headers={"Authorization": "Bearer token-phase3-progress"},
    )

    assert response.status_code == 200
    assert response.json["assessment"]["is_completed"] is True
    assert response.json["bridge"]["bridged"] is True
    assert len(generation_calls) == 1

    refreshed = client.post(
        f"/api/assessment/{assessment_id}/response",
        json={
            "section_id": "general",
            "question_id": "problem-urgency",
            "question_text": "How urgent is the problem?",
            "response_type": "scale",
            "response_value": 9,
        },
        headers={"Authorization": "Bearer token-phase3-progress"},
    )

    assert refreshed.status_code == 200
    assert refreshed.json["bridge"]["bridged"] is True
    assert refreshed.json["bridge"]["refreshed"] is True
    assert (
        refreshed.json["bridge"]["report_id"]
        == response.json["bridge"]["report_id"]
    )
    assert len(generation_calls) == 2
    with app.app_context():
        assert (
            MarketValidityReport.query.filter_by(user_id=user_id).count()
            == 1
        )


def test_phase3_final_saved_response_generates_report(
    app,
    client,
    monkeypatch,
):
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        "token-phase3-final-response",
        phase_id="market_research",
        response_count=12,
    )
    generation_calls = []
    monkeypatch.setattr(
        "src.services.phase3_market_service."
        "Phase3MarketService.generate_market_validity_report",
        phase3_report_stub(generation_calls),
    )

    response = client.post(
        f"/api/assessment/{assessment_id}/response",
        json={
            "section_id": "general",
            "question_id": "question-12",
            "question_text": "Question 12",
            "response_type": "text",
            "response_value": "Answer 12",
        },
        headers={"Authorization": "Bearer token-phase3-final-response"},
    )

    assert response.status_code == 200
    assert response.json["assessment"]["is_completed"] is True
    assert response.json["bridge"]["bridged"] is True
    assert len(generation_calls) == 1
    with app.app_context():
        assert (
            MarketValidityReport.query.filter_by(user_id=user_id).count()
            == 1
        )


def test_phase3_bridge_failure_is_reported_and_retry_repairs_deliverable(
    app,
    client,
    monkeypatch,
):
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        "token-phase3-bridge-retry",
        phase_id="market_research",
    )
    generation_calls = []
    generate_report = phase3_report_stub(generation_calls)

    def fail_once(service, **kwargs):
        if not generation_calls:
            generation_calls.append({"failed": True})
            raise RuntimeError("simulated bridge failure")
        return generate_report(service, **kwargs)

    monkeypatch.setattr(
        "src.services.phase3_market_service."
        "Phase3MarketService.generate_market_validity_report",
        fail_once,
    )
    headers = {"Authorization": "Bearer token-phase3-bridge-retry"}

    failed = client.put(
        f"/api/assessment/{assessment_id}/progress",
        json={"progress_percentage": 100},
        headers=headers,
    )
    with app.app_context():
        rolled_back = db.session.get(Assessment, assessment_id)
        assert rolled_back.is_completed is False
        assert rolled_back.progress_percentage == 0
        assert (
            MarketValidityReport.query.filter_by(user_id=user_id).count()
            == 0
        )

    repaired = client.put(
        f"/api/assessment/{assessment_id}/progress",
        json={"progress_percentage": 100},
        headers=headers,
    )

    assert failed.status_code == 500
    assert repaired.status_code == 200
    assert repaired.json["bridge"]["bridged"] is True
    assert len(generation_calls) == 2
    with app.app_context():
        assert (
            MarketValidityReport.query.filter_by(user_id=user_id).count()
            == 1
        )
