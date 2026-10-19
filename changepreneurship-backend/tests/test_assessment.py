import json
import hashlib
import json
from datetime import datetime, timedelta, timezone

import pytest

from src.models.assessment import (
    Assessment,
    AssessmentResponse,
    User,
    UserSession,
    db,
)
from src.models.ecosystem import VentureStateSnapshot
from src.models.founder_profile import FounderReadinessProfile
from src.models.mvp_logic import VentureComponentRecord
from src.models.market_research import MarketContext, MarketValidityReport
from src.models.owner_audit_event import OwnerAuditEvent
from src.models.venture import STATUS_ACTIVE, Venture
from src.models.venture_record import VentureRecord
from src.models.user_action import UserAction
from src.routes import assessment as assessment_routes
from src.routes import phase1 as phase1_routes
from src.services import assessment_to_canonical_artifact_sync as artifact_sync
from src.services.assessment_to_canonical_artifact_sync import (
    AssessmentToCanonicalArtifactSyncService,
)
from src.services.founder_operating_matrix_service import (
    FounderOperatingMatrixService,
)
from src.services.venture_state_service import VentureStateService
from src.utils.phase_access import get_phase_access
from tests.assessment_test_data import (
    authoritative_phase1_payload,
    complete_phase_responses,
    phase1_headers,
)


PHASE3_QUESTION_IDS = (
    "primary-persona",
    "competitor-identification",
    "competitive-advantage",
    "market-positioning",
    "customer-journey",
    "customer-validation",
    "stakeholder-ecosystem",
    "problem-type",
    "problem-urgency",
    "problem-frequency",
    "validation-methods",
    "success-metrics",
    "validation-timeline",
)


def strict_gate_verdicts():
    return {
        phase_order: {
            "blocked": False,
            "validated": True,
            "block_level": None,
            "reason": None,
            "unlock_conditions": [],
            "validation_missing": [],
        }
        for phase_order in range(1, 8)
    }


def seed_phase1_in_progress_receipt(
    app,
    *,
    user_id,
    key,
    payload,
    lease_expires_at,
):
    key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()
    payload_hash = hashlib.sha256(json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")).hexdigest()
    with app.app_context():
        result = phase1_routes._rule_engine.evaluate_all(payload)
        profile = phase1_routes._upsert_profile(user_id, result, payload)
        assessment = Assessment(
            user_id=user_id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
            is_completed=True,
            progress_percentage=100.0,
            started_at=profile.created_at,
            completed_at=profile.created_at,
        )
        db.session.add(assessment)
        phase1_routes._set_phase1_submission_response(
            profile,
            key_hash=key_hash,
            payload_hash=payload_hash,
            state=phase1_routes._PHASE1_RECEIPT_IN_PROGRESS,
            claim_id="a" * 32,
            lease_expires_at=lease_expires_at,
        )
        db.session.commit()
        return profile.id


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
            phase_name=assessment_routes.PHASE_NAMES[phase_id],
            started_at=datetime.utcnow(),
        )
        db.session.add(assessment)
        db.session.flush()
        for index in range(response_count):
            question_id = (
                PHASE3_QUESTION_IDS[index]
                if phase_id == "market_research"
                and index < len(PHASE3_QUESTION_IDS)
                else f"question-{index}"
            )
            saved_response = AssessmentResponse(
                assessment_id=assessment.id,
                section_id="general",
                question_id=question_id,
                question_text=f"Question {index}",
                response_type="text",
            )
            response_value = (
                complete_phase_responses("market_research")[question_id]
                if phase_id == "market_research"
                else f"Answer {index}"
            )
            saved_response.set_response_value(response_value)
            db.session.add(saved_response)
        db.session.commit()
        return assessment.id, user.id


def create_user_session(app, session_token):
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
        db.session.commit()
        return user.id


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
        events = OwnerAuditEvent.query.filter_by(
            user_id=updated_response.assessment.user_id,
            event_type="assessment.response_saved",
        ).all()
        assert len(events) == 1
        assert events[0].actor_kind == "OWNER"
        assert events[0].resource_id == str(assessment_id)
        assert events[0].event_metadata == {
            "phase_id": "self_discovery",
            "status": "IN_PROGRESS",
        }
        serialized_metadata = json.dumps(events[0].event_metadata)
        assert "Original answer" not in serialized_metadata
        assert "Updated question" not in serialized_metadata
        assert '"A"' not in serialized_metadata


def test_start_assessment_records_one_owner_event_on_first_creation(app, client):
    token = "assessment-start-audit"
    with app.app_context():
        user = User(
            username="assessment-start-audit",
            email="assessment-start-audit@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        user_id = user.id
        db.session.add(UserSession(
            user_id=user_id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(days=1),
            is_active=True,
        ))
        db.session.commit()

    headers = {"Authorization": f"Bearer {token}"}
    first = client.post(
        "/api/assessment/start/self_discovery",
        headers=headers,
    )
    repeated = client.post(
        "/api/assessment/start/self_discovery",
        headers=headers,
    )

    assert first.status_code == 200
    assert repeated.status_code == 200
    assert first.json["assessment"]["id"] == repeated.json["assessment"]["id"]
    with app.app_context():
        events = OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            event_type="assessment.started",
        ).all()
        assert len(events) == 1
        assert events[0].actor_kind == "OWNER"
        assert events[0].resource_id == str(first.json["assessment"]["id"])
        assert events[0].event_metadata == {
            "phase_id": "self_discovery",
            "status": "IN_PROGRESS",
        }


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


def test_update_progress_clamps_out_of_range_value(app, client, monkeypatch):
    assessment_id, _user_id = create_phase_assessment_with_session(
        app,
        "token-progress-out-of-range",
        phase_id="idea_discovery",
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    headers = {"Authorization": "Bearer token-progress-out-of-range"}
    saved = client.post(
        "/api/assessment/idea_discovery/submit",
        json={"responses": complete_phase_responses("idea_discovery")},
        headers=headers,
    )

    response = client.put(
        f"/api/assessment/{assessment_id}/progress",
        json={"progress_percentage": 150},
        headers=headers,
    )

    assert saved.status_code == 201
    assert response.status_code == 200
    data = response.get_json()
    assert data["assessment"]["progress_percentage"] == 100.0

    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.progress_percentage == 100.0


def test_sub_100_progress_revokes_completion_and_records_one_invalidation(
    app,
    client,
    monkeypatch,
):
    token = "token-progress-invalidation"
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="product_concept_testing",
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    headers = {"Authorization": f"Bearer {token}"}
    submitted = client.post(
        "/api/assessment/product_concept_testing/submit",
        json={
            "responses": complete_phase_responses(
                "product_concept_testing"
            ),
        },
        headers=headers,
    )

    lowered = client.put(
        f"/api/assessment/{assessment_id}/progress",
        json={"progress_percentage": 50},
        headers=headers,
    )
    repeated = client.put(
        f"/api/assessment/{assessment_id}/progress",
        json={"progress_percentage": 50},
        headers=headers,
    )

    assert submitted.status_code == 201
    assert lowered.status_code == repeated.status_code == 200
    for result in (lowered, repeated):
        assert result.json["assessment"]["is_completed"] is False
        assert result.json["assessment"]["progress_percentage"] == 50.0
        assert result.json["assessment"]["completed_at"] is None
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        invalidations = OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            resource_id=str(assessment_id),
            event_type="assessment.invalidated",
        ).all()

        assert assessment.is_completed is False
        assert assessment.progress_percentage == 50.0
        assert assessment.completed_at is None
        assert len(invalidations) == 1
        assert invalidations[0].event_metadata == {
            "phase_id": "product_concept_testing",
            "status": "IN_PROGRESS",
            "reason": "The owner moved assessment progress below completion",
        }


@pytest.mark.parametrize(
    "live_state",
    [
        None,
        [],
        {},
        {
            "_error": "state computation failed",
            "phase_gates": {
                "idea_discovery": {
                    "locked": False,
                    "blocked": False,
                    "status": "NOT_STARTED",
                },
            },
        },
        {"phase_gates": []},
        {"phase_gates": {}},
        {"phase_gates": {"idea_discovery": []}},
        {"phase_gates": {"idea_discovery": {"status": "NOT_STARTED"}}},
        {"phase_gates": {"idea_discovery": {"locked": False}}},
        {
            "phase_gates": {
                "idea_discovery": {
                    "locked": False,
                    "status": "NOT_STARTED",
                },
            },
        },
        {
            "phase_gates": {
                "idea_discovery": {
                    "locked": False,
                    "blocked": True,
                    "status": "NOT_STARTED",
                },
            },
        },
        {
            "phase_gates": {
                "idea_discovery": {
                    "locked": False,
                    "blocked": False,
                    "status": "UNKNOWN_STATUS",
                },
            },
        },
    ],
    ids=[
        "non-dict-none",
        "non-dict-list",
        "missing-phase-gates",
        "error-state",
        "non-dict-phase-gates",
        "absent-requested-gate",
        "non-dict-requested-gate",
        "missing-locked",
        "missing-status",
        "missing-blocked",
        "inconsistent-blocked",
        "unknown-status",
    ],
)
def test_get_phase_access_fails_closed_for_malformed_live_state(
    monkeypatch,
    live_state,
):
    compute_calls = []

    def compute_live_state(_service, user_id):
        compute_calls.append(user_id)
        return live_state

    def cached_state_must_not_be_used(*_args, **_kwargs):
        raise AssertionError("write authorization must bypass cached state")

    monkeypatch.setattr(
        "src.models.assessment.lock_user_rows_for_update",
        lambda user_ids: [(next(iter(user_ids)), "hashed")],
    )
    monkeypatch.setattr(
        VentureStateService,
        "compute_phase_gates_for_authorization",
        compute_live_state,
    )
    monkeypatch.setattr(
        VentureStateService,
        "compute",
        cached_state_must_not_be_used,
    )
    monkeypatch.setattr(
        VentureStateService,
        "get_or_compute",
        cached_state_must_not_be_used,
    )

    access = get_phase_access(41, "idea_discovery")

    assert access == {
        "allowed": False,
        "gate": {
            "status": "BLOCKED",
            "lock_reason": "Phase access check unavailable. Please try again.",
            "unlock_conditions": [],
        },
    }
    assert compute_calls == [41]


@pytest.mark.parametrize(
    "status",
    ["NOT_STARTED", "IN_PROGRESS", "DRAFT_COMPLETE", "VALIDATED_COMPLETE"],
)
def test_get_phase_access_allows_explicit_live_unlocked_gate(
    monkeypatch,
    status,
):
    gate = {"locked": False, "blocked": False, "status": status}
    monkeypatch.setattr(
        "src.models.assessment.lock_user_rows_for_update",
        lambda user_ids: [(next(iter(user_ids)), "hashed")],
    )
    monkeypatch.setattr(
        VentureStateService,
        "compute_phase_gates_for_authorization",
        lambda _service, _user_id: {
            "phase_gates": {"idea_discovery": gate},
        },
    )
    monkeypatch.setattr(
        VentureStateService,
        "compute",
        lambda *_args, **_kwargs: pytest.fail(
            "write authorization must not run committing state computation"
        ),
    )
    monkeypatch.setattr(
        VentureStateService,
        "get_or_compute",
        lambda *_args, **_kwargs: pytest.fail(
            "write authorization must bypass cached state"
        ),
    )

    assert get_phase_access(42, "idea_discovery") == {
        "allowed": True,
        "gate": gate,
    }


def test_get_phase_access_owner_fences_before_live_gate_read(monkeypatch):
    events = []

    def lock_owner(user_ids):
        events.append(("lock", set(user_ids)))
        return [(next(iter(user_ids)), "hashed")]

    def compute_live_gate(_service, user_id):
        events.append(("compute", user_id))
        return {
            "phase_gates": {
                "idea_discovery": {
                    "locked": False,
                    "blocked": False,
                    "status": "NOT_STARTED",
                },
            },
        }

    monkeypatch.setattr(
        "src.models.assessment.lock_user_rows_for_update",
        lock_owner,
    )
    monkeypatch.setattr(
        VentureStateService,
        "compute_phase_gates_for_authorization",
        compute_live_gate,
    )

    assert get_phase_access(43, "idea_discovery")["allowed"] is True
    assert events == [("lock", {43}), ("compute", 43)]


def test_authorization_gate_computation_skips_sync_and_snapshot(monkeypatch):
    compute_calls = []
    gate = {
        "locked": False,
        "blocked": False,
        "status": "NOT_STARTED",
    }

    def compute_gates(
        _service,
        user_id,
        *,
        sync_canonical_artifacts,
        raise_on_evaluator_error,
        enforce_current_blocks,
        validate_evaluator_contract,
    ):
        compute_calls.append({
            "user_id": user_id,
            "sync_canonical_artifacts": sync_canonical_artifacts,
            "raise_on_evaluator_error": raise_on_evaluator_error,
            "enforce_current_blocks": enforce_current_blocks,
            "validate_evaluator_contract": validate_evaluator_contract,
        })
        return {"idea_discovery": gate}, None

    monkeypatch.setattr(
        VentureStateService,
        "_compute_phase_gates",
        compute_gates,
    )
    monkeypatch.setattr(
        VentureStateService,
        "_persist_snapshot",
        lambda *_args, **_kwargs: pytest.fail(
            "authorization must not persist a VentureState snapshot"
        ),
    )

    assert VentureStateService().compute_phase_gates_for_authorization(45) == {
        "phase_gates": {"idea_discovery": gate},
    }
    assert compute_calls == [{
        "user_id": 45,
        "sync_canonical_artifacts": False,
        "raise_on_evaluator_error": True,
        "enforce_current_blocks": True,
        "validate_evaluator_contract": True,
    }]


@pytest.mark.parametrize(
    "malformation",
    [
        "empty",
        "missing_phase",
        "non_object_verdict",
        "non_boolean_blocked",
        "invalid_validated",
        "invalid_evaluation_error",
    ],
)
def test_authorization_gate_computation_rejects_malformed_evaluator_contract(
    app,
    monkeypatch,
    malformation,
):
    verdicts = strict_gate_verdicts()
    if malformation == "empty":
        verdicts = {}
    elif malformation == "missing_phase":
        verdicts.pop(7)
    elif malformation == "non_object_verdict":
        verdicts[4] = []
    elif malformation == "non_boolean_blocked":
        verdicts[4]["blocked"] = 0
    elif malformation == "invalid_validated":
        verdicts[4]["validated"] = "true"
    else:
        verdicts[4]["evaluation_error"] = 1

    monkeypatch.setattr(
        "src.services.phase_gate_evaluator.PhaseGateEvaluator.evaluate_all",
        lambda *_args, **_kwargs: verdicts,
    )
    with app.app_context():
        user = User(
            username=f"malformed-gate-{malformation}",
            email=f"malformed-gate-{malformation}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.commit()

        state = VentureStateService().compute_phase_gates_for_authorization(
            user.id
        )

        assert state == {
            "phase_gates": {},
            "_error": "Authorization gate computation failed",
        }


@pytest.mark.parametrize(
    "phase_id,phase_order",
    [
        ("product_concept_testing", 5),
        ("business_development", 6),
        ("business_prototype_testing", 7),
    ],
)
def test_authorization_enforces_current_hard_block_for_completed_form(
    app,
    client,
    monkeypatch,
    phase_id,
    phase_order,
):
    token = f"current-hard-block-{phase_order}"
    with app.app_context():
        user = User(
            username=f"current-hard-block-{phase_order}",
            email=f"current-hard-block-{phase_order}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(days=1),
            is_active=True,
        ))
        target_assessment_id = None
        for current_order, (current_phase_id, phase_name) in enumerate(
            assessment_routes.PHASE_NAMES.items(),
            start=1,
        ):
            assessment = Assessment(
                user_id=user.id,
                phase_id=current_phase_id,
                phase_name=phase_name,
                is_completed=True,
                progress_percentage=100.0,
                completed_at=datetime.utcnow(),
            )
            db.session.add(assessment)
            db.session.flush()
            if current_order == phase_order:
                target_assessment_id = assessment.id
        db.session.commit()
        user_id = user.id

    verdicts = strict_gate_verdicts()
    verdicts[phase_order] = {
        "blocked": True,
        "validated": False,
        "block_level": "HARD_BLOCK",
        "reason": "A current prerequisite was revoked",
        "unlock_conditions": ["Restore the current prerequisite"],
        "validation_missing": [],
    }
    monkeypatch.setattr(
        "src.services.phase_gate_evaluator.PhaseGateEvaluator.evaluate_all",
        lambda *_args, **_kwargs: verdicts,
    )

    with app.app_context():
        service = VentureStateService()
        display_gates, _venture_id = service._compute_phase_gates(
            user_id,
            sync_canonical_artifacts=False,
        )
        current_phase = service._determine_current_phase(display_gates)
        authorization_state = service.compute_phase_gates_for_authorization(
            user_id
        )
        db.session.rollback()

    assert display_gates[phase_id]["status"] == "DRAFT_COMPLETE"
    assert display_gates[phase_id]["locked"] is False
    assert current_phase == (phase_order, phase_id)
    assert authorization_state["phase_gates"][phase_id]["status"] == "BLOCKED"
    assert authorization_state["phase_gates"][phase_id]["locked"] is True

    response = client.post(
        f"/api/assessment/{target_assessment_id}/response",
        headers=phase1_headers(token),
        json={
            "section_id": "regression",
            "question_id": "must-not-write-while-revoked",
            "question_text": "Must current hard blocks be enforced?",
            "response_type": "text",
            "response_value": "yes",
        },
    )

    assert response.status_code == 403
    assert response.json["error"] == "PHASE_LOCKED"
    with app.app_context():
        assert AssessmentResponse.query.filter_by(
            assessment_id=target_assessment_id,
            question_id="must-not-write-while-revoked",
        ).count() == 0


def test_phase1_access_still_acquires_owner_fence(monkeypatch):
    lock_calls = []

    def lock_owner(user_ids):
        lock_calls.append(set(user_ids))
        return [(next(iter(user_ids)), "hashed")]

    monkeypatch.setattr(
        "src.models.assessment.lock_user_rows_for_update",
        lock_owner,
    )
    monkeypatch.setattr(
        VentureStateService,
        "compute_phase_gates_for_authorization",
        lambda *_args, **_kwargs: pytest.fail(
            "Phase 1 has no prerequisite gate to compute"
        ),
    )

    assert get_phase_access(44, "self_discovery") == {
        "allowed": True,
        "gate": {},
    }
    assert lock_calls == [{44}]


def test_phase_lock_guard_blocks_every_assessment_mutation(
    app,
    client,
    monkeypatch,
):
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        "token-phase-locked",
        phase_id="idea_discovery",
    )
    guard_calls = []

    def malformed_live_state(_service, checked_user_id):
        guard_calls.append(checked_user_id)
        return {"phase_gates": {}}

    monkeypatch.setattr(
        VentureStateService,
        "compute_phase_gates_for_authorization",
        malformed_live_state,
    )
    monkeypatch.setattr(
        VentureStateService,
        "compute",
        lambda *_args, **_kwargs: pytest.fail(
            "write authorization must not run committing state computation"
        ),
    )
    monkeypatch.setattr(
        VentureStateService,
        "get_or_compute",
        lambda *_args, **_kwargs: pytest.fail(
            "write authorization must bypass cached state"
        ),
    )
    headers = {"Authorization": "Bearer token-phase-locked"}

    results = [
        client.post(
            "/api/assessment/start/market_research",
            headers=headers,
        ),
        client.post(
            f"/api/assessment/{assessment_id}/response",
            headers=headers,
            json={
                "section_id": "general",
                "question_id": "q1",
                "question_text": "Question 1",
                "response_type": "text",
                "response_value": "blocked answer",
            },
        ),
        client.put(
            f"/api/assessment/{assessment_id}/progress",
            headers=headers,
            json={"progress_percentage": 50},
        ),
        client.post(
            "/api/assessment/business_pillars/submit",
            headers=headers,
            json={"responses": {"q1": "blocked answer"}},
        ),
    ]

    assert [result.status_code for result in results] == [403] * 4
    assert [result.json["error"] for result in results] == ["PHASE_LOCKED"] * 4
    assert guard_calls == [user_id] * 4
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.progress_percentage == 0
        assert assessment.is_completed is False
        assert Assessment.query.filter_by(user_id=user_id).count() == 1
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id
        ).count() == 0


def test_response_write_recomputes_gate_after_prerequisite_revocation(
    app,
    client,
):
    phase1_id, user_id = create_phase_assessment_with_session(
        app,
        "token-live-gate-revocation",
        phase_id="self_discovery",
    )
    headers = {"Authorization": "Bearer token-live-gate-revocation"}

    with app.app_context():
        phase1 = db.session.get(Assessment, phase1_id)
        phase1.is_completed = True
        phase1.progress_percentage = 100.0
        phase1.completed_at = datetime.utcnow()
        db.session.add(FounderReadinessProfile(user_id=user_id))
        db.session.commit()
        cached_state = VentureStateService().compute(user_id)
        assert cached_state["phase_gates"]["idea_discovery"]["locked"] is False

    started = client.post(
        "/api/assessment/start/idea_discovery",
        headers=headers,
    )

    assert started.status_code == 200
    phase2_id = started.json["assessment"]["id"]
    with app.app_context():
        snapshot = VentureStateSnapshot.query.filter_by(user_id=user_id).one()
        assert snapshot.snapshot_data["phase_gates"]["idea_discovery"][
            "locked"
        ] is False

        phase1 = db.session.get(Assessment, phase1_id)
        phase1.is_completed = False
        phase1.progress_percentage = 0.0
        phase1.completed_at = None
        FounderReadinessProfile.query.filter_by(user_id=user_id).delete()
        db.session.commit()

        stale_snapshot = VentureStateSnapshot.query.filter_by(
            user_id=user_id
        ).one()
        assert stale_snapshot.snapshot_data["phase_gates"]["idea_discovery"][
            "locked"
        ] is False

    response = client.post(
        f"/api/assessment/{phase2_id}/response",
        headers=headers,
        json={
            "section_id": "general",
            "question_id": "problem-experiences",
            "question_text": "What recurring problem have you observed?",
            "response_type": "text",
            "response_value": "A response that must not be saved",
        },
    )

    assert response.status_code == 403
    assert response.json["error"] == "PHASE_LOCKED"
    with app.app_context():
        assert AssessmentResponse.query.filter_by(
            assessment_id=phase2_id
        ).count() == 0
        unchanged_snapshot = VentureStateSnapshot.query.filter_by(
            user_id=user_id
        ).one()
        assert unchanged_snapshot.snapshot_data["phase_gates"][
            "idea_discovery"
        ]["locked"] is False


def test_submit_invalidates_old_snapshot_when_refresh_fails(
    app,
    client,
    monkeypatch,
):
    phase1_id, user_id = create_phase_assessment_with_session(
        app,
        "failed-state-refresh",
        phase_id="self_discovery",
    )
    headers = {"Authorization": "Bearer failed-state-refresh"}

    with app.app_context():
        phase1 = db.session.get(Assessment, phase1_id)
        phase1.is_completed = True
        phase1.progress_percentage = 100.0
        phase1.completed_at = datetime.utcnow()
        db.session.add(FounderReadinessProfile(user_id=user_id))
        db.session.commit()
        VentureStateService().compute(user_id)
        snapshot = VentureStateSnapshot.query.filter_by(user_id=user_id).one()
        assert VentureStateService()._is_fresh(snapshot) is True

    def fail_state_build(*_args, **_kwargs):
        raise RuntimeError("forced state refresh failure")

    monkeypatch.setattr(VentureStateService, "_build_state", fail_state_build)
    submitted = client.post(
        "/api/assessment/idea_discovery/submit",
        headers=headers,
        json={"responses": complete_phase_responses("idea_discovery")},
    )

    assert submitted.status_code == 201, submitted.json
    with app.app_context():
        phase2 = Assessment.query.filter_by(
            user_id=user_id,
            phase_id="idea_discovery",
        ).one()
        snapshot = VentureStateSnapshot.query.filter_by(user_id=user_id).one()
        assert phase2.is_completed is True
        assert snapshot.computed_at == datetime(1970, 1, 1)
        assert VentureStateService()._is_fresh(snapshot) is False


def test_generic_phase1_submit_is_retired_without_mutation(app, client):
    token = 'retired-generic-phase1-submit'
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id='self_discovery',
    )

    response = client.post(
        '/api/assessment/self_discovery/submit',
        headers={'Authorization': f'Bearer {token}'},
        json={'responses': {'personality': {'risk_tolerance': 4}}},
    )

    assert response.status_code == 410
    assert response.json == {
        'success': False,
        'error': 'This endpoint is retired',
        'detail': (
            'Use POST /api/v1/phase1/submit for the current '
            'Phase 1 assessment.'
        ),
    }
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is False
        assert assessment.progress_percentage == 0.0
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id
        ).count() == 0
        assert FounderReadinessProfile.query.filter_by(
            user_id=user_id
        ).count() == 0
        assert OwnerAuditEvent.query.filter_by(user_id=user_id).count() == 0


def test_sync_all_never_synthesizes_phase1_from_generic_answers(app):
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        'phase1-sync-canonical-only',
        phase_id='self_discovery',
    )
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assessment.is_completed = True
        assessment.progress_percentage = 100.0
        assessment.completed_at = datetime.utcnow()
        response = AssessmentResponse(
            assessment_id=assessment_id,
            section_id='legacy',
            question_id='personality',
            question_text='Legacy personality answers',
            response_type='json',
        )
        response.set_response_value({
            'risk_tolerance': 4,
            'decision_making': 4,
            'leadership_style': 4,
        })
        db.session.add(response)
        db.session.commit()

        result = AssessmentToCanonicalArtifactSyncService().sync_all(user_id)

        assert result['self_discovery'] == {
            'synced': False,
            'reason': 'canonical_phase1_submit_required',
        }
        assert FounderReadinessProfile.query.filter_by(
            user_id=user_id
        ).count() == 0


def test_authoritative_phase1_creation_records_started_then_completed(
    app,
    client,
):
    token = "authoritative-phase1-audit-created"
    user_id = create_user_session(app, token)
    payload = authoritative_phase1_payload()

    submitted = client.post(
        "/api/v1/phase1/submit",
        headers=phase1_headers(token),
        json=payload,
    )

    assert submitted.status_code == 200
    with app.app_context():
        assessment = Assessment.query.filter_by(
            user_id=user_id,
            phase_id="self_discovery",
        ).one()
        events = OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            resource_type="assessment",
            resource_id=str(assessment.id),
        ).order_by(OwnerAuditEvent.id.asc()).all()
        assert [event.event_type for event in events] == [
            "assessment.started",
            "assessment.response_saved",
            "assessment.completed",
        ]
        assert all(event.actor_kind == "OWNER" for event in events)
        assert [event.event_metadata for event in events] == [
            {
                "phase_id": "self_discovery",
                "status": "IN_PROGRESS",
            },
            {
                "phase_id": "self_discovery",
                "status": "COMPLETE",
            },
            {
                "phase_id": "self_discovery",
                "status": "COMPLETE",
            },
        ]
        serialized_metadata = json.dumps([
            event.event_metadata for event in events
        ])
        assert payload["idea_description"] not in serialized_metadata
        assert payload["motivation_raw"] not in serialized_metadata
        assert payload["primary_fear"] not in serialized_metadata


def test_phase1_uses_owner_component_signals_but_keeps_framework_details_internal(
    app,
    client,
):
    token = "phase1-macro-dimensions-owner-scope"
    user_id = create_user_session(app, token)
    with app.app_context():
        venture = Venture(
            user_id=user_id,
            venture_name="Private venture",
            status=STATUS_ACTIVE,
            is_primary=True,
        )
        db.session.add(venture)
        db.session.flush()
        record = VentureComponentRecord(
            user_id=user_id,
            venture_id=venture.id,
            component_id="competition_ecosystem",
            component_name="Competition and ecosystem",
            domain="strategy",
            applicability="relevant",
            maturity_level="testing",
            current_state="Current competitive alternatives are documented.",
            desired_state="A differentiated position is being tested.",
            accountable_owner="Founder",
        )
        record.set_section("evidence", [{"summary": "Founder-recorded source"}])
        db.session.add(record)
        db.session.commit()
        component_record_id = record.id

    submitted = client.post(
        "/api/v1/phase1/submit",
        headers=phase1_headers(token),
        json=authoritative_phase1_payload(),
    )

    assert submitted.status_code == 200
    response_payload = submitted.get_json()
    serialized_response = json.dumps(response_payload)
    assert "macro_dimension_assessments" not in serialized_response
    assert "competition_ecosystem" not in serialized_response
    with app.app_context():
        profile = FounderReadinessProfile.query.filter_by(
            user_id=user_id,
            is_latest=True,
        ).one()
        assessment = profile.macro_dimension_assessments["strategic_positioning"]
        assert assessment["status"] == "ASSESSED"
        assert assessment["source_record_ids"] == [component_record_id]
        assert assessment["source_kind"] == "VENTURE_COMPONENT_RECORD"
        assert profile.macro_dimension_assessments.get("problem_solution_fit") is None


def test_authoritative_phase1_existing_incomplete_records_completed_only(
    app,
    client,
):
    token = "authoritative-phase1-audit-existing"
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="self_discovery",
    )

    submitted = client.post(
        "/api/v1/phase1/submit",
        headers=phase1_headers(token),
        json=authoritative_phase1_payload(),
    )

    assert submitted.status_code == 200
    with app.app_context():
        events = OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            resource_type="assessment",
            resource_id=str(assessment_id),
        ).order_by(OwnerAuditEvent.id.asc()).all()
        assert [event.event_type for event in events] == [
            "assessment.response_saved",
            "assessment.completed",
        ]
        assert all(event.actor_kind == "OWNER" for event in events)
        assert events[0].event_metadata == {
            "phase_id": "self_discovery",
            "status": "COMPLETE",
        }
        assert events[1].event_metadata == {
            "phase_id": "self_discovery",
            "status": "COMPLETE",
        }


def test_authoritative_phase1_completed_resubmit_does_not_duplicate_events(
    app,
    client,
):
    token = "authoritative-phase1-audit-resubmit"
    user_id = create_user_session(app, token)
    headers = phase1_headers(token)

    first = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=authoritative_phase1_payload(),
    )
    second = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=authoritative_phase1_payload(),
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json["idempotent_replay"] is False
    assert second.json["idempotent_replay"] is True
    assert second.json["profile_id"] == first.json["profile_id"]
    with app.app_context():
        assessment = Assessment.query.filter_by(
            user_id=user_id,
            phase_id="self_discovery",
        ).one()
        events = OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            resource_type="assessment",
            resource_id=str(assessment.id),
        ).order_by(OwnerAuditEvent.id.asc()).all()
        assert [event.event_type for event in events] == [
            "assessment.started",
            "assessment.response_saved",
            "assessment.completed",
        ]


def test_authoritative_phase1_persists_unassessed_dimensions_as_null(
    app,
    client,
):
    token = "authoritative-phase1-unassessed"
    user_id = create_user_session(app, token)

    submitted = client.post(
        "/api/v1/phase1/submit",
        headers=phase1_headers(token),
        json=authoritative_phase1_payload(),
    )

    assert submitted.status_code == 200
    assert submitted.json["founder_type"] is None
    for dimension_id in ("skills_experience", "founder_idea_fit"):
        assert submitted.json["dimensions"][dimension_id] == {
            "score": None,
            "level": None,
        }

    with app.app_context():
        profile = FounderReadinessProfile.query.filter_by(
            user_id=user_id,
            is_latest=True,
        ).one()
        assert profile.skills_experience_score is None
        assert profile.skills_experience_level is None
        assert profile.founder_idea_fit_score is None
        assert profile.founder_idea_fit_level is None
        assert profile.founder_market_fit_score is None
        assert profile.founder_market_fit_level is None
        assert profile.market_validity_score is None
        assert profile.market_validity_level is None
        assert profile.business_model_score is None
        assert profile.business_model_level is None
        assert profile.network_mentorship_score is None
        assert profile.network_mentorship_level is None

        enriched = FounderOperatingMatrixService()._enrich_dimensions(
            profile.to_dict()["dimensions"]
        )
        for dimension_id in (
            "skills_experience",
            "founder_idea_fit",
            "founder_market_fit",
            "market_validity",
            "business_model",
            "network_mentorship",
        ):
            assert dimension_id not in enriched


def test_authoritative_phase1_matching_active_receipt_does_not_duplicate_work(
    app,
    client,
    monkeypatch,
):
    token = "authoritative-phase1-active-receipt"
    user_id = create_user_session(app, token)
    headers = phase1_headers(token)
    payload = authoritative_phase1_payload()
    profile_id = seed_phase1_in_progress_receipt(
        app,
        user_id=user_id,
        key=headers["Idempotency-Key"],
        payload=payload,
        lease_expires_at=(
            datetime.now(timezone.utc) + timedelta(minutes=5)
        ),
    )

    monkeypatch.setattr(
        phase1_routes._rule_engine,
        "evaluate_all",
        lambda *_args, **_kwargs: pytest.fail(
            "an active matching receipt must fence duplicate evaluation"
        ),
    )
    monkeypatch.setattr(
        phase1_routes._narrative_service,
        "generate_narrative",
        lambda *_args, **_kwargs: pytest.fail(
            "an active matching receipt must fence duplicate narrative work"
        ),
    )

    duplicate = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=payload,
    )

    assert duplicate.status_code == 409
    assert duplicate.json["error_code"] == "PHASE1_SUBMISSION_IN_PROGRESS"
    assert duplicate.headers["Retry-After"] == "2"
    with app.app_context():
        assert FounderReadinessProfile.query.filter_by(
            user_id=user_id,
        ).count() == 1
        receipt = phase1_routes._phase1_submission_metadata(
            db.session.get(FounderReadinessProfile, profile_id)
        )
        assert receipt["state"] == phase1_routes._PHASE1_RECEIPT_IN_PROGRESS
        assert receipt["response"] is None


def test_authoritative_phase1_expired_receipt_is_claimed_and_resumed_once(
    app,
    client,
    monkeypatch,
):
    token = "authoritative-phase1-expired-receipt"
    user_id = create_user_session(app, token)
    headers = phase1_headers(token)
    payload = authoritative_phase1_payload()
    seed_phase1_in_progress_receipt(
        app,
        user_id=user_id,
        key=headers["Idempotency-Key"],
        payload=payload,
        lease_expires_at=(
            datetime.now(timezone.utc) - timedelta(seconds=1)
        ),
    )
    calls = {"narrative": 0, "gates": 0, "action": 0}

    def narrative_once(_result, _data):
        calls["narrative"] += 1
        return phase1_routes._fallback_narrative()

    def gates_once(_user_id, _result):
        calls["gates"] += 1
        return {"1": "IN_PROGRESS"}

    def action_once(_user_id, _result, _profile):
        calls["action"] += 1
        return None

    monkeypatch.setattr(
        phase1_routes._narrative_service,
        "generate_narrative",
        narrative_once,
    )
    monkeypatch.setattr(phase1_routes, "_update_phase_gates", gates_once)
    monkeypatch.setattr(phase1_routes, "_create_first_action", action_once)

    resumed = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=payload,
    )
    replay = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=payload,
    )

    assert resumed.status_code == replay.status_code == 200
    assert resumed.json["idempotent_replay"] is False
    assert replay.json["idempotent_replay"] is True
    assert calls == {"narrative": 1, "gates": 1, "action": 1}
    with app.app_context():
        assert FounderReadinessProfile.query.filter_by(
            user_id=user_id,
        ).count() == 1
        profile = FounderReadinessProfile.query.filter_by(
            user_id=user_id,
        ).one()
        receipt = phase1_routes._phase1_submission_metadata(profile)
        assert receipt["state"] == phase1_routes._PHASE1_RECEIPT_FINAL


def test_phase1_action_insert_integrity_error_does_not_abort_assessment(
    app,
    client,
    monkeypatch,
):
    token = "phase1-action-integrity-is-nonfatal"
    user_id = create_user_session(app, token)
    headers = phase1_headers(token)

    def fail_action_insert(action_user_id, _result, _profile):
        db.session.add(UserAction(user_id=action_user_id, action_type=None))
        db.session.flush()

    monkeypatch.setattr(phase1_routes, "_create_first_action", fail_action_insert)

    response = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=authoritative_phase1_payload(),
    )

    assert response.status_code == 200, response.json
    assert response.json["idempotent_replay"] is False
    assert response.json["first_action"] is None
    with app.app_context():
        profile = FounderReadinessProfile.query.filter_by(
            user_id=user_id,
            is_latest=True,
        ).one()
        receipt = phase1_routes._phase1_submission_metadata(profile)
        assert receipt["state"] == phase1_routes._PHASE1_RECEIPT_FINAL
        assert UserAction.query.filter_by(user_id=user_id).count() == 0


def test_authoritative_phase1_retry_resumes_in_progress_receipt_once(
    app,
    client,
    monkeypatch,
):
    token = "authoritative-phase1-resume-receipt"
    user_id = create_user_session(app, token)
    headers = phase1_headers(token)
    payload = authoritative_phase1_payload()
    calls = {"narrative": 0, "gates": 0, "action": 0}

    def narrative_once(_result, _data):
        calls["narrative"] += 1
        return {
            **phase1_routes._fallback_narrative(),
            "founder_readiness_narrative": "Durable narrative",
        }

    def gates_once(_user_id, _result):
        calls["gates"] += 1
        return {"1": "IN_PROGRESS"}

    def action_once(_user_id, _result, _profile):
        calls["action"] += 1
        return None

    original_set_receipt = phase1_routes._set_phase1_submission_response
    failed_final = False

    def fail_first_final_receipt(profile, **kwargs):
        nonlocal failed_final
        if (
            kwargs["state"] == phase1_routes._PHASE1_RECEIPT_FINAL
            and not failed_final
        ):
            failed_final = True
            raise RuntimeError("simulated final receipt failure")
        return original_set_receipt(profile, **kwargs)

    monkeypatch.setattr(
        phase1_routes._narrative_service,
        "generate_narrative",
        narrative_once,
    )
    monkeypatch.setattr(phase1_routes, "_update_phase_gates", gates_once)
    monkeypatch.setattr(phase1_routes, "_create_first_action", action_once)
    monkeypatch.setattr(
        phase1_routes,
        "_set_phase1_submission_response",
        fail_first_final_receipt,
    )

    failed = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=payload,
    )
    repaired = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=payload,
    )
    replay = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=payload,
    )

    assert failed.status_code == 500
    assert repaired.status_code == replay.status_code == 200
    assert repaired.json["idempotent_replay"] is True
    assert replay.json["idempotent_replay"] is True
    assert repaired.json["profile_id"] == replay.json["profile_id"]
    assert calls == {"narrative": 1, "gates": 1, "action": 1}

    with app.app_context():
        profiles = FounderReadinessProfile.query.filter_by(user_id=user_id).all()
        assert len(profiles) == 1
        receipt = phase1_routes._phase1_submission_metadata(profiles[0])
        assert receipt["state"] == phase1_routes._PHASE1_RECEIPT_FINAL
        assessment = Assessment.query.filter_by(
            user_id=user_id,
            phase_id="self_discovery",
        ).one()
        events = OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            resource_type="assessment",
            resource_id=str(assessment.id),
        ).order_by(OwnerAuditEvent.id.asc()).all()
        assert [event.event_type for event in events] == [
            "assessment.started",
            "assessment.response_saved",
            "assessment.completed",
        ]


def test_authoritative_phase1_audit_failure_rolls_back_lifecycle_events(
    app,
    client,
    monkeypatch,
):
    token = "authoritative-phase1-audit-rollback"
    user_id = create_user_session(app, token)
    original_record_owner_event = phase1_routes.record_owner_event

    def fail_completion_event(**kwargs):
        if kwargs["event_type"] == "assessment.completed":
            raise RuntimeError("simulated audit persistence failure")
        return original_record_owner_event(**kwargs)

    monkeypatch.setattr(
        phase1_routes,
        "record_owner_event",
        fail_completion_event,
    )

    submitted = client.post(
        "/api/v1/phase1/submit",
        headers=phase1_headers(token),
        json=authoritative_phase1_payload(),
    )

    assert submitted.status_code == 500
    with app.app_context():
        assert Assessment.query.filter_by(
            user_id=user_id,
            phase_id="self_discovery",
        ).count() == 0
        assert OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            resource_type="assessment",
        ).count() == 0
        assert FounderReadinessProfile.query.filter_by(
            user_id=user_id,
            is_latest=True,
        ).count() == 0


def test_authoritative_phase1_completion_survives_phase_collection_normalization(
    app,
    client,
):
    token = "authoritative-phase1-normalization"
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="self_discovery",
    )
    headers = phase1_headers(token)
    payload = authoritative_phase1_payload()

    submitted = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=payload,
    )
    phases = client.get("/api/assessment/phases", headers=headers)
    phase2 = client.post(
        "/api/assessment/start/idea_discovery",
        headers=headers,
    )

    assert submitted.status_code == 200
    assert phases.status_code == 200
    assert phase2.status_code == 200
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is True
        assert assessment.progress_percentage == 100.0
        assert assessment.completed_at is not None
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id
        ).count() == 0
        assert FounderReadinessProfile.query.filter_by(
            user_id=user_id,
            is_latest=True,
        ).count() == 1


def test_authoritative_phase1_hard_stop_blocks_phase2_until_safe_resubmit(
    app,
    client,
):
    token = "authoritative-phase1-hard-stop"
    _, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="self_discovery",
    )
    headers = phase1_headers(token, operation_id="phase1-hard-stop-attempt")

    hard_stop_submit = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=authoritative_phase1_payload(illegal_venture=True),
    )
    blocked_phase2 = client.post(
        "/api/assessment/start/idea_discovery",
        headers=headers,
    )

    assert hard_stop_submit.status_code == 200
    assert hard_stop_submit.json["overall_readiness_level"] == 5
    illegal_blocker = next(
        blocker
        for blocker in hard_stop_submit.json["active_blockers"]
        if blocker["type"] == "ILLEGAL_VENTURE_STOP"
    )
    assert blocked_phase2.status_code == 403
    assert blocked_phase2.json["error"] == "PHASE_LOCKED"
    with app.app_context():
        blocked_state = (
            VentureStateService().compute_phase_gates_for_authorization(user_id)
        )
        phase1_gate = blocked_state["phase_gates"]["self_discovery"]
        assert phase1_gate["status"] == "BLOCKED"
        assert phase1_gate["lock_reason"] == illegal_blocker["reason"]
        assert phase1_gate["unlock_conditions"] == [
            illegal_blocker["unlock_condition"]
        ]
        assert Assessment.query.filter_by(
            user_id=user_id,
            phase_id="idea_discovery",
        ).count() == 0

    safe_submit = client.post(
        "/api/v1/phase1/submit",
        headers=phase1_headers(token, operation_id="phase1-safe-resubmit"),
        json=authoritative_phase1_payload(),
    )
    unlocked_phase2 = client.post(
        "/api/assessment/start/idea_discovery",
        headers=headers,
    )

    assert safe_submit.status_code == 200
    assert safe_submit.json["overall_readiness_level"] < 5
    assert unlocked_phase2.status_code == 200
    with app.app_context():
        profiles = (
            FounderReadinessProfile.query
            .filter_by(user_id=user_id)
            .order_by(FounderReadinessProfile.version.asc())
            .all()
        )
        assert len(profiles) == 2
        assert profiles[0].overall_readiness_level == 5
        assert profiles[0].is_latest is False
        assert profiles[1].overall_readiness_level < 5
        assert profiles[1].is_latest is True
        assert Assessment.query.filter_by(
            user_id=user_id,
            phase_id="idea_discovery",
        ).count() == 1


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"idea_description": "Only one answered field"},
    ],
)
def test_authoritative_phase1_rejects_sparse_defaulted_payloads(
    app,
    client,
    payload,
):
    token = f"authoritative-phase1-sparse-{len(payload)}"
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="self_discovery",
    )
    headers = phase1_headers(token)

    submitted = client.post(
        "/api/v1/phase1/submit",
        headers=headers,
        json=payload,
    )
    phase2 = client.post(
        "/api/assessment/start/idea_discovery",
        headers=headers,
    )

    assert submitted.status_code == 400
    assert phase2.status_code == 403
    assert phase2.json["error"] == "PHASE_LOCKED"
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is False
        assert float(assessment.progress_percentage or 0) == 0.0
        assert FounderReadinessProfile.query.filter_by(
            user_id=user_id
        ).count() == 0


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
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    payload = {
        "responses": complete_phase_responses(
            "market_research",
            **{
                "competitor-identification": [
                {
                    "title": "Focused Alternative",
                    "description": "A narrow workflow tool",
                },
                {"title": "", "description": ""},
                ],
            },
        ),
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


def test_phase3_completion_with_zero_responses_is_rejected_without_artifacts(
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
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    progress = client.put(
        f"/api/assessment/{assessment_id}/progress",
        json={"progress_percentage": 100},
        headers={"Authorization": "Bearer token-phase3-progress"},
    )
    submit = client.post(
        "/api/assessment/market_research/submit",
        json={"responses": {}},
        headers={"Authorization": "Bearer token-phase3-progress"},
    )

    assert progress.status_code == submit.status_code == 400
    for result in (progress, submit):
        assert result.json["error"] == (
            "At least one saved response is required before completing "
            "an assessment."
        )
        assert result.json["error_code"] == "ASSESSMENT_RESPONSES_REQUIRED"
    assert generation_calls == []
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment_routes._auto_bridge_pipeline(
            user_id,
            assessment,
            db,
        ) == {
            "bridged": False,
            "reason": "assessment_responses_required",
        }
        assert assessment.is_completed is False
        assert assessment.progress_percentage == 0
        assert VentureRecord.query.filter_by(user_id=user_id).count() == 0
        assert MarketValidityReport.query.filter_by(user_id=user_id).count() == 0


@pytest.mark.parametrize(
    "response_value",
    [
        None,
        "",
        "   ",
        "None",
        "null",
        {},
        [],
        {"answer": " "},
        [None, ""],
    ],
)
def test_substantive_response_predicate_rejects_empty_values(response_value):
    assert assessment_routes._is_substantive_response_value(
        response_value
    ) is False


@pytest.mark.parametrize(
    "response_value",
    [0, False, {"answer": 0}, [False], "none"],
)
def test_substantive_response_predicate_accepts_meaningful_values(
    response_value,
):
    assert assessment_routes._is_substantive_response_value(
        response_value
    ) is True


@pytest.mark.parametrize(
    ("phase_id", "question_id"),
    [
        ("idea_discovery", "problem-experiences"),
        ("market_research", "primary-persona"),
        ("business_pillars", "segment-priority"),
    ],
)
def test_progress_completion_rejects_incomplete_contract_and_keeps_partial_save(
    app,
    client,
    monkeypatch,
    phase_id,
    question_id,
):
    token = f"token-incomplete-{phase_id}"
    assessment_id, _user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id=phase_id,
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    headers = {"Authorization": f"Bearer {token}"}
    saved = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers=headers,
        json={
            "section_id": "general",
            "question_id": question_id,
            "question_text": question_id,
            "response_type": "text",
            "response_value": complete_phase_responses(phase_id)[question_id],
        },
    )
    completed = client.put(
        f"/api/assessment/{assessment_id}/progress",
        headers=headers,
        json={"progress_percentage": 100, "is_completed": True},
    )

    assert saved.status_code == 200
    assert completed.status_code == 400
    assert completed.json["error_code"] == "ASSESSMENT_RESPONSES_INCOMPLETE"
    assert question_id not in completed.json["missing_question_ids"]
    assert completed.json["invalid_question_ids"] == []
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is False
        assert assessment.progress_percentage < 100
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
            question_id=question_id,
        ).count() == 1


@pytest.mark.parametrize(
    ("phase_id", "invalid_question_id"),
    [
        ("idea_discovery", "passion-work-matrix"),
        ("market_research", "competitor-identification"),
        ("business_pillars", "key-resources"),
    ],
)
def test_submit_rejects_incomplete_structured_response(
    app,
    client,
    monkeypatch,
    phase_id,
    invalid_question_id,
):
    token = f"token-invalid-structured-{phase_id}"
    assessment_id, _user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id=phase_id,
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    responses = complete_phase_responses(phase_id)
    if phase_id == "idea_discovery":
        del responses[invalid_question_id]["creative-work"]["skill"]
    elif phase_id == "market_research":
        responses[invalid_question_id][0]["description"] = ""
    else:
        del responses[invalid_question_id]["financial-resources"]

    result = client.post(
        f"/api/assessment/{phase_id}/submit",
        headers={"Authorization": f"Bearer {token}"},
        json={"responses": responses},
    )

    assert result.status_code == 400
    assert result.json == {
        "error": (
            "All required assessment responses must be complete before "
            "submitting the phase."
        ),
        "error_code": "ASSESSMENT_RESPONSES_INCOMPLETE",
        "invalid_question_ids": [invalid_question_id],
        "missing_question_ids": [],
        "success": False,
    }
    with app.app_context():
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id
        ).count() == 0


@pytest.mark.parametrize(
    ("phase_id", "question_id", "invalid_value"),
    [
        (
            "idea_discovery",
            "passion-work-matrix",
            {
                **complete_phase_responses("idea_discovery")[
                    "passion-work-matrix"
                ],
                "creative-work": {
                    "passion": 6,
                    "skill": 4,
                    "potential": 3,
                },
            },
        ),
        ("idea_discovery", "opportunity-criteria", 7.5),
        ("market_research", "market-positioning", "enterprise"),
        ("business_pillars", "revenue-model", "crypto-token"),
    ],
)
def test_save_response_rejects_invalid_current_scale_matrix_and_choice_values(
    app,
    client,
    monkeypatch,
    phase_id,
    question_id,
    invalid_value,
):
    token = f"token-invalid-domain-{phase_id}-{question_id}"
    assessment_id, _user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id=phase_id,
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    response = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "section_id": "current",
            "question_id": question_id,
            "question_text": question_id,
            "response_type": "current-contract",
            "response_value": invalid_value,
        },
    )

    assert response.status_code == 400
    assert response.json["error_code"] == "ASSESSMENT_RESPONSE_INVALID"
    assert response.json["invalid_question_ids"] == [question_id]
    with app.app_context():
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
            question_id=question_id,
        ).count() == 0


@pytest.mark.parametrize(
    ("phase_id", "question_id"),
    [
        ("idea_discovery", "passion-work-matrix"),
        ("idea_discovery", "cause-alignment"),
        ("idea_discovery", "opportunity-criteria"),
        ("market_research", "stakeholder-ecosystem"),
        ("business_pillars", "target-segments"),
        ("business_pillars", "revenue-model"),
    ],
)
def test_browser_wire_types_are_accepted_and_persisted_without_stringification(
    app,
    client,
    monkeypatch,
    phase_id,
    question_id,
):
    token = f"token-wire-type-{phase_id}-{question_id}"
    assessment_id, _user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id=phase_id,
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    expected = complete_phase_responses(phase_id)[question_id]

    response = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "section_id": "current",
            "question_id": question_id,
            "question_text": question_id,
            "response_type": "current-contract",
            "response_value": expected,
        },
    )

    assert response.status_code == 200
    with app.app_context():
        persisted = AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
            question_id=question_id,
        ).one()
        assert persisted.get_response_value() == expected
        assert type(persisted.get_response_value()) is type(expected)


def test_stringified_matrix_from_retired_browser_wire_contract_is_rejected(
    app,
    client,
    monkeypatch,
):
    token = "token-stringified-matrix"
    assessment_id, _user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="idea_discovery",
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    matrix = complete_phase_responses("idea_discovery")["passion-work-matrix"]

    response = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "section_id": "current",
            "question_id": "passion-work-matrix",
            "question_text": "passion-work-matrix",
            "response_type": "multiple-scale",
            "response_value": json.dumps(matrix),
        },
    )

    assert response.status_code == 400
    assert response.json["error_code"] == "ASSESSMENT_RESPONSE_INVALID"


@pytest.mark.parametrize(
    "phase_id",
    ["idea_discovery", "market_research", "business_pillars"],
)
def test_submit_accepts_complete_current_questionnaire_contract(
    app,
    client,
    monkeypatch,
    phase_id,
):
    token = f"token-complete-contract-{phase_id}"
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id=phase_id,
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    if phase_id == "market_research":
        monkeypatch.setattr(
            "src.services.phase3_market_service."
            "Phase3MarketService.generate_market_validity_report",
            phase3_report_stub([]),
        )

    result = client.post(
        f"/api/assessment/{phase_id}/submit",
        headers={"Authorization": f"Bearer {token}"},
        json={"responses": complete_phase_responses(phase_id)},
    )

    assert result.status_code == 201
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is True
        assert assessment.progress_percentage == 100
        events = OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            resource_id=str(assessment_id),
        ).order_by(OwnerAuditEvent.id.asc()).all()
        assert [event.event_type for event in events] == [
            "assessment.response_saved",
            "assessment.completed",
        ]
        assert all(event.actor_kind == "OWNER" for event in events)
        assert events[0].event_metadata == {
            "phase_id": phase_id,
            "status": "COMPLETE",
        }
        assert events[1].event_metadata == {
            "phase_id": phase_id,
            "status": "COMPLETE",
        }


@pytest.mark.parametrize(
    ("phase_id", "cleared_question_id", "next_phase_id"),
    [
        ("idea_discovery", "problem-experiences", "market_research"),
        ("market_research", "primary-persona", "business_pillars"),
        ("business_pillars", "segment-priority", "product_concept_testing"),
    ],
)
def test_clearing_required_current_response_revokes_completion_and_progression(
    app,
    client,
    monkeypatch,
    phase_id,
    cleared_question_id,
    next_phase_id,
):
    token = f"token-clear-required-{phase_id}"
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id=phase_id,
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    monkeypatch.setattr(
        "src.services.phase_gate_evaluator.PhaseGateEvaluator.evaluate_all",
        lambda *_args, **_kwargs: strict_gate_verdicts(),
    )
    if phase_id == "market_research":
        monkeypatch.setattr(
            "src.services.phase3_market_service."
            "Phase3MarketService.generate_market_validity_report",
            phase3_report_stub([]),
        )

    phase_order = list(assessment_routes.PHASE_NAMES)
    with app.app_context():
        for prior_phase_id in phase_order[:phase_order.index(phase_id)]:
            db.session.add(Assessment(
                user_id=user_id,
                phase_id=prior_phase_id,
                phase_name=assessment_routes.PHASE_NAMES[prior_phase_id],
                is_completed=True,
                progress_percentage=100.0,
                completed_at=datetime.utcnow(),
            ))
        db.session.commit()

    headers = {"Authorization": f"Bearer {token}"}
    complete_responses = complete_phase_responses(phase_id)
    submitted = client.post(
        f"/api/assessment/{phase_id}/submit",
        headers=headers,
        json={"responses": complete_responses},
    )

    assert submitted.status_code == 201
    with app.app_context():
        completed_gates = (
            VentureStateService()
            .compute_phase_gates_for_authorization(user_id)["phase_gates"]
        )
        assert completed_gates[phase_id]["status"] == "VALIDATED_COMPLETE"
        assert completed_gates[next_phase_id]["locked"] is False

    cleared = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers=headers,
        json={
            "section_id": "general",
            "question_id": cleared_question_id,
            "question_text": cleared_question_id,
            "response_type": "text",
            "response_value": None,
        },
    )

    assert cleared.status_code == 200
    assert cleared.json["assessment"]["is_completed"] is False
    assert cleared.json["assessment"]["progress_percentage"] < 100
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        cleared_response = AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
            question_id=cleared_question_id,
        ).one()
        current_gates = (
            VentureStateService()
            .compute_phase_gates_for_authorization(user_id)["phase_gates"]
        )

        assert assessment.is_completed is False
        assert assessment.progress_percentage < 100
        assert assessment.completed_at is None
        assert cleared_response.get_response_value() is None
        assert current_gates[phase_id]["status"] == "IN_PROGRESS"
        assert current_gates[next_phase_id]["status"] == "BLOCKED"
        assert current_gates[next_phase_id]["locked"] is True

    restore_payload = {
        "section_id": "general",
        "question_id": cleared_question_id,
        "question_text": cleared_question_id,
        "response_type": "text",
        "response_value": complete_responses[cleared_question_id],
    }
    restored = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers=headers,
        json=restore_payload,
    )
    repeated = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers=headers,
        json=restore_payload,
    )

    assert restored.status_code == 200
    assert restored.json["assessment"]["is_completed"] is True
    assert restored.json["assessment"]["progress_percentage"] == 100.0
    assert repeated.status_code == 200
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        restored_gates = (
            VentureStateService()
            .compute_phase_gates_for_authorization(user_id)["phase_gates"]
        )
        events = OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            resource_id=str(assessment_id),
        ).order_by(OwnerAuditEvent.id.asc()).all()

        assert assessment.is_completed is True
        assert assessment.progress_percentage == 100.0
        assert assessment.completed_at is not None
        assert restored_gates[phase_id]["status"] == "VALIDATED_COMPLETE"
        assert restored_gates[next_phase_id]["locked"] is False
        assert [event.event_type for event in events] == [
            "assessment.response_saved",
            "assessment.completed",
            "assessment.response_saved",
            "assessment.invalidated",
            "assessment.response_saved",
            "assessment.completed",
            "assessment.response_saved",
        ]
        completed_events = [
            event for event in events
            if event.event_type == "assessment.completed"
        ]
        assert len(completed_events) == 2
        assert all(event.actor_kind == "OWNER" for event in events)


@pytest.mark.parametrize(
    ("phase_id", "legacy_question_id"),
    [
        ("idea_discovery", "core_problem"),
        ("business_pillars", "company_vision"),
    ],
)
def test_completed_retired_one_answer_contract_is_demoted(
    app,
    phase_id,
    legacy_question_id,
):
    assessment_id, _user_id = create_phase_assessment_with_session(
        app,
        f"token-completed-legacy-{phase_id}",
        phase_id=phase_id,
    )
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assessment.is_completed = True
        assessment.progress_percentage = 100.0
        assessment.completed_at = datetime.utcnow()
        response = AssessmentResponse(
            assessment_id=assessment_id,
            section_id="legacy",
            question_id=legacy_question_id,
            question_text=legacy_question_id,
            response_type="text",
        )
        response.set_response_value("Substantive legacy answer")
        db.session.add(response)
        db.session.commit()

        assessment_routes.normalize_assessment_completion(assessment)
        db.session.commit()

        assert assessment.is_completed is False
        assert assessment.progress_percentage == 0.0
        assert assessment.completed_at is None


@pytest.mark.parametrize(
    "phase_id",
    [
        "product_concept_testing",
        "business_development",
        "business_prototype_testing",
    ],
)
def test_phase5_to_7_generic_submit_rejects_arbitrary_answers_and_does_not_unlock(
    app,
    client,
    monkeypatch,
    phase_id,
):
    token = f"token-one-answer-{phase_id}"
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id=phase_id,
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    arbitrary_responses = {
        f"arbitrary-{index}": f"Unrecognized answer {index}"
        for index in range(1, 4)
    }
    submitted = client.post(
        f"/api/assessment/{phase_id}/submit",
        headers={"Authorization": f"Bearer {token}"},
        json={"responses": arbitrary_responses},
    )

    assert submitted.status_code == 400
    assert submitted.json["error_code"] == "ASSESSMENT_QUESTION_RETIRED"
    assert submitted.json["unexpected_question_ids"] == sorted(
        arbitrary_responses
    )
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is False
        assert assessment.progress_percentage == 0.0
        assert assessment.completed_at is None
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id
        ).count() == 0

        # This uses the live VentureState authorization path, not the route
        # isolation stub above. Sparse form input never becomes unlock evidence.
        next_phase = {
            "product_concept_testing": "business_development",
            "business_development": "business_prototype_testing",
            "business_prototype_testing": "business_prototype_testing",
        }[phase_id]
        access = get_phase_access(user_id, next_phase)
        assert access["allowed"] is False
        db.session.rollback()


def test_phase2_sector_family_selection_is_saved_from_canonical_taxonomy(
    app, client, monkeypatch,
):
    from src.services.sector_taxonomy import SECTOR_IDS

    token = "phase2-sector-family-save"
    assessment_id, _user_id = create_phase_assessment_with_session(
        app, token, phase_id="idea_discovery",
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    sector_family = sorted(SECTOR_IDS)[0]
    response = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "section_id": "opportunity-scoring",
            "question_id": "sector_family",
            "question_text": "Which sector family best fits your primary venture direction?",
            "response_type": "text",
            "response_value": sector_family,
        },
    )

    assert response.status_code == 200
    with app.app_context():
        saved = AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
            question_id="sector_family",
        ).one()
        assert saved.get_response_value() == sector_family


def test_phase2_sector_family_rejects_values_outside_canonical_taxonomy(
    app, client, monkeypatch,
):
    token = "phase2-invalid-sector-family"
    assessment_id, _user_id = create_phase_assessment_with_session(
        app, token, phase_id="idea_discovery",
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    response = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "section_id": "opportunity-scoring",
            "question_id": "sector_family",
            "question_text": "Which sector family best fits your primary venture direction?",
            "response_type": "text",
            "response_value": "made_up_sector",
        },
    )

    assert response.status_code == 400
    assert response.json["error_code"] == "ASSESSMENT_RESPONSE_INVALID"
    assert response.json["invalid_question_ids"] == ["sector_family"]
    with app.app_context():
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
            question_id="sector_family",
        ).count() == 0


@pytest.mark.parametrize(
    "phase_id",
    [
        "product_concept_testing",
        "business_development",
        "business_prototype_testing",
    ],
)
def test_phase5_to_7_generic_submit_accepts_canonical_required_contract(
    app,
    client,
    monkeypatch,
    phase_id,
):
    token = f"token-canonical-submit-{phase_id}"
    assessment_id, _user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id=phase_id,
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    submitted = client.post(
        f"/api/assessment/{phase_id}/submit",
        headers={"Authorization": f"Bearer {token}"},
        json={"responses": complete_phase_responses(phase_id)},
    )

    assert submitted.status_code == 201
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is True
        assert assessment.progress_percentage == 100.0
        assert assessment.completed_at is not None


@pytest.mark.parametrize(
    ("phase_id", "question_id", "invalid_value"),
    [
        ("product_concept_testing", "pct-s1-3", {"not": "text"}),
        ("product_concept_testing", "pct-s3-5", -1),
        ("product_concept_testing", "pct-s4-3", "UNKNOWN"),
        ("business_development", "bd-s1-3", {"not": "text"}),
        ("business_prototype_testing", "pt-s1-2", -1),
        ("business_prototype_testing", "pt-s3-2", {"not": "text"}),
        ("business_prototype_testing", "pt-s4-2", "UNKNOWN"),
    ],
)
def test_phase5_to_7_generic_submit_rejects_invalid_optional_answers_without_mutation(
    app,
    client,
    monkeypatch,
    phase_id,
    question_id,
    invalid_value,
):
    token = f"token-invalid-optional-{phase_id}-{question_id}"
    assessment_id, _user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id=phase_id,
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    submitted = client.post(
        f"/api/assessment/{phase_id}/submit",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "responses": complete_phase_responses(
                phase_id,
                **{question_id: invalid_value},
            ),
        },
    )

    assert submitted.status_code == 400
    assert submitted.json["error_code"] == "ASSESSMENT_RESPONSE_INVALID"
    assert submitted.json["invalid_question_ids"] == [question_id]
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is False
        assert assessment.progress_percentage == 0.0
        assert assessment.completed_at is None
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id
        ).count() == 0


@pytest.mark.parametrize(
    ("case_name", "response_value"),
    [
        ("null", None),
        ("empty-string", ""),
        ("whitespace", "   "),
        ("empty-object", {}),
        ("empty-list", []),
    ],
)
def test_phase3_meaningless_response_cannot_complete_or_create_artifacts(
    app,
    client,
    monkeypatch,
    case_name,
    response_value,
):
    token = f"token-phase3-meaningless-{case_name}"
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="market_research",
    )
    generation_calls = []
    monkeypatch.setattr(
        "src.services.phase3_market_service."
        "Phase3MarketService.generate_market_validity_report",
        phase3_report_stub(generation_calls),
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    headers = {"Authorization": f"Bearer {token}"}

    saved = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers=headers,
        json={
            "section_id": "customer-research",
            "question_id": "primary-persona",
            "question_text": "Describe the primary customer persona",
            "response_type": "text",
            "response_value": response_value,
        },
    )
    progress = client.put(
        f"/api/assessment/{assessment_id}/progress",
        headers=headers,
        json={"progress_percentage": 100},
    )
    submit = client.post(
        "/api/assessment/market_research/submit",
        headers=headers,
        json={"responses": {"primary-persona": response_value}},
    )

    assert saved.status_code == 200
    assert progress.status_code == submit.status_code == 400
    for result in (progress, submit):
        assert result.json["error"] == (
            "At least one saved response is required before completing "
            "an assessment."
        )
        assert result.json["error_code"] == "ASSESSMENT_RESPONSES_REQUIRED"
    assert generation_calls == []
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is False
        assert assessment.progress_percentage == 0
        saved_response = AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
            question_id="primary-persona",
        ).one()
        if response_value is None:
            assert saved_response.response_value is None
        assert VentureRecord.query.filter_by(user_id=user_id).count() == 0
        assert MarketValidityReport.query.filter_by(user_id=user_id).count() == 0


def test_phase3_irrelevant_question_ids_cannot_complete_or_synthesize(
    app,
    client,
    monkeypatch,
):
    token = "token-phase3-irrelevant-ids"
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="market_research",
    )
    generation_calls = []
    monkeypatch.setattr(
        "src.services.phase3_market_service."
        "Phase3MarketService.generate_market_validity_report",
        phase3_report_stub(generation_calls),
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    headers = {"Authorization": f"Bearer {token}"}

    saved_results = [
        client.post(
            f"/api/assessment/{assessment_id}/response",
            headers=headers,
            json={
                "section_id": "general",
                "question_id": f"made-up-question-{index}",
                "question_text": f"Made-up question {index}",
                "response_type": "text",
                "response_value": f"Answer {index}",
            },
        )
        for index in range(13)
    ]
    submit = client.post(
        "/api/assessment/market_research/submit",
        headers=headers,
        json={"responses": {"made-up-question": "answer"}},
    )

    assert [result.status_code for result in saved_results] == [400] * 13
    assert all(
        result.json["error_code"] == "ASSESSMENT_QUESTION_RETIRED"
        for result in saved_results
    )
    assert submit.status_code == 400
    assert submit.json["error_code"] == "ASSESSMENT_QUESTION_RETIRED"
    assert generation_calls == []
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assert assessment.is_completed is False
        assert assessment.progress_percentage == 0
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
        ).count() == 0
        assert VentureRecord.query.filter_by(user_id=user_id).count() == 0
        assert MarketValidityReport.query.filter_by(user_id=user_id).count() == 0


def test_phase3_submit_without_urgency_is_rejected_without_artifacts(
    app,
    client,
    monkeypatch,
):
    token = "token-phase3-no-urgency"
    _, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="market_research",
    )
    generation_calls = []
    monkeypatch.setattr(
        "src.services.phase3_market_service."
        "Phase3MarketService.generate_market_validity_report",
        phase3_report_stub(generation_calls),
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    responses = complete_phase_responses("market_research")
    responses.pop("problem-urgency")
    response = client.post(
        "/api/assessment/market_research/submit",
        headers={"Authorization": f"Bearer {token}"},
        json={"responses": responses},
    )

    assert response.status_code == 400
    assert response.json["error_code"] == "ASSESSMENT_RESPONSES_INCOMPLETE"
    assert response.json["missing_question_ids"] == ["problem-urgency"]
    assert generation_calls == []
    with app.app_context():
        assert VentureRecord.query.filter_by(user_id=user_id).count() == 0
        assert MarketValidityReport.query.filter_by(user_id=user_id).count() == 0


def test_phase3_legacy_none_answer_is_rejected(
    app,
    client,
    monkeypatch,
):
    token = "token-phase3-legacy-none"
    _, user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="market_research",
    )
    generation_calls = []
    monkeypatch.setattr(
        "src.services.phase3_market_service."
        "Phase3MarketService.generate_market_validity_report",
        phase3_report_stub(generation_calls),
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    response = client.post(
        "/api/assessment/market_research/submit",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "responses": {
                **complete_phase_responses("market_research"),
                "customer-interviews": "none",
            },
        },
    )

    assert response.status_code == 400
    assert response.json["error_code"] == "ASSESSMENT_QUESTION_RETIRED"
    assert response.json["unexpected_question_ids"] == ["customer-interviews"]
    assert generation_calls == []
    with app.app_context():
        assert VentureRecord.query.filter_by(user_id=user_id).count() == 0
        assert MarketValidityReport.query.filter_by(user_id=user_id).count() == 0


def test_completed_phase3_generated_legacy_ids_are_demoted_and_retired(
    app,
    client,
    monkeypatch,
):
    token = "token-phase3-generated-legacy"
    assessment_id, _user_id = create_phase_assessment_with_session(
        app,
        token,
        phase_id="market_research",
    )
    legacy_ids = {
        "market_trends",
        "customer_interviews",
        "competitive_research",
        "pricing_strategy",
        "positioning_statement",
        "distribution_channels",
    }
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assessment.is_completed = True
        assessment.progress_percentage = 100.0
        assessment.completed_at = datetime.utcnow()
        for question_id in legacy_ids:
            response = AssessmentResponse(
                assessment_id=assessment_id,
                section_id="legacy",
                question_id=question_id,
                question_text=question_id,
                response_type="text",
            )
            response.set_response_value(f"Substantive {question_id} answer")
            db.session.add(response)
        db.session.commit()

    generation_calls = []
    monkeypatch.setattr(
        "src.services.phase3_market_service."
        "Phase3MarketService.generate_market_validity_report",
        phase3_report_stub(generation_calls),
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    saved = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "section_id": "legacy",
            "question_id": "legacy-follow-up-note",
            "question_text": "Legacy follow-up note",
            "response_type": "text",
            "response_value": "An unrelated note must not erase completion",
        },
    )

    assert saved.status_code == 400
    assert saved.json["error_code"] == "ASSESSMENT_QUESTION_RETIRED"
    assert generation_calls == []
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assessment_routes.normalize_assessment_completion(assessment)
        assert assessment.is_completed is False
        assert assessment.progress_percentage == 0.0
        assert assessment.completed_at is None


@pytest.mark.parametrize(
    "legacy_segment_id",
    [
        "target-segment",
        "target_segment",
        "market-segment",
        "market_segment",
    ],
)
def test_completed_phase3_legacy_segment_is_demoted(
    app,
    legacy_segment_id,
):
    assessment_id, user_id = create_phase_assessment_with_session(
        app,
        f"token-phase3-{legacy_segment_id}",
        phase_id="market_research",
    )
    with app.app_context():
        assessment = db.session.get(Assessment, assessment_id)
        assessment.is_completed = True
        assessment.progress_percentage = 100.0
        assessment.completed_at = datetime.utcnow()
        response = AssessmentResponse(
            assessment_id=assessment.id,
            section_id="legacy",
            question_id=legacy_segment_id,
            question_text="Legacy market segment",
            response_type="text",
        )
        response.set_response_value("Independent retail operators")
        db.session.add(response)
        db.session.commit()

        assessment_routes.normalize_assessment_completion(assessment)
        db.session.commit()

        assert assessment.is_completed is False
        assert assessment.progress_percentage == 0.0
        assert assessment.completed_at is None
        assert MarketContext.query.filter_by(user_id=user_id).count() == 0


@pytest.mark.parametrize(
    "sync_method",
    [
        "sync_phase2_venture_record",
        "sync_phase3_market_context",
    ],
)
def test_mutating_artifact_sync_acquires_owner_fence_before_database_reads(
    monkeypatch,
    sync_method,
):
    lock_calls = []

    class OwnerFenceObserved(Exception):
        pass

    def stop_at_owner_fence(user_ids):
        lock_calls.append(user_ids)
        raise OwnerFenceObserved

    monkeypatch.setattr(
        artifact_sync,
        "lock_user_rows_for_update",
        stop_at_owner_fence,
    )

    result = getattr(AssessmentToCanonicalArtifactSyncService(), sync_method)(91)

    assert lock_calls == [{91}]
    assert result == {"synced": False, "error": "exception"}


@pytest.mark.parametrize(
    "sync_method",
    [
        "sync_phase2_venture_record",
        "sync_phase3_market_context",
    ],
)
def test_mutating_artifact_sync_rolls_back_after_owner_fence_failure(
    app,
    monkeypatch,
    sync_method,
):
    with app.app_context():
        user = User(
            username=f"sync-rollback-{sync_method}",
            email=f"sync-rollback-{sync_method}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.commit()
        user_id = user.id

        original_lock = artifact_sync.lock_user_rows_for_update
        current_session = db.session()
        original_rollback = current_session.rollback
        rollback_calls = []

        def acquire_then_fail(user_ids):
            original_lock(user_ids)
            raise RuntimeError("forced post-fence sync failure")

        def record_rollback():
            rollback_calls.append(True)
            return original_rollback()

        monkeypatch.setattr(
            artifact_sync,
            "lock_user_rows_for_update",
            acquire_then_fail,
        )
        monkeypatch.setattr(current_session, "rollback", record_rollback)

        result = getattr(
            AssessmentToCanonicalArtifactSyncService(),
            sync_method,
        )(user_id)

        assert result == {"synced": False, "error": "exception"}
        assert rollback_calls == [True]
        assert db.session.get(User, user_id).id == user_id


@pytest.mark.parametrize(
    "invalid_urgency",
    [True, 0, 11, "not-a-rating"],
)
def test_phase3_submit_rejects_invalid_urgency_evidence(
    app,
    client,
    monkeypatch,
    invalid_urgency,
):
    token = f"token-phase3-invalid-urgency-{invalid_urgency}"
    create_phase_assessment_with_session(
        app,
        token,
        phase_id="market_research",
    )
    generation_calls = []
    monkeypatch.setattr(
        "src.services.phase3_market_service."
        "Phase3MarketService.generate_market_validity_report",
        phase3_report_stub(generation_calls),
    )
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    response = client.post(
        "/api/assessment/market_research/submit",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "responses": complete_phase_responses(
                "market_research",
                **{"problem-urgency": invalid_urgency},
            ),
        },
    )

    assert response.status_code == 400
    assert response.json["error_code"] == "ASSESSMENT_RESPONSES_INCOMPLETE"
    assert response.json["invalid_question_ids"] == ["problem-urgency"]
    assert generation_calls == []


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
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    response = client.post(
        f"/api/assessment/{assessment_id}/response",
        json={
            "section_id": "general",
            "question_id": "validation-timeline",
            "question_text": "Question 12",
            "response_type": "text",
            "response_value": "1-month",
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
        response_count=13,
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
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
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
        assert OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            resource_id=str(assessment_id),
            event_type="assessment.completed",
        ).count() == 0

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
        completion_events = OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            resource_id=str(assessment_id),
            event_type="assessment.completed",
        ).all()
        assert len(completion_events) == 1
        assert completion_events[0].actor_kind == "OWNER"
