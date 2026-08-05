import importlib.util
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier, local

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models.assessment import (
    Assessment,
    AssessmentResponse,
    User,
    UserSession,
    db,
)
from src.models.owner_audit_event import OwnerAuditEvent
from src.routes import assessment as assessment_routes
from src.utils.limiter import limiter
from tests.assessment_test_data import complete_phase_responses


def _authenticated_user(suffix):
    user = User(
        username=f"assessment-{suffix}",
        email=f"assessment-{suffix}@example.com",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    token = f"assessment-token-{suffix}"
    db.session.add(
        UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(days=1),
            is_active=True,
        )
    )
    db.session.commit()
    return user.id, {"Authorization": f"Bearer {token}"}


def _response(assessment_id, question_id, value, created_at=None):
    response = AssessmentResponse(
        assessment_id=assessment_id,
        section_id="general",
        question_id=question_id,
        question_text=question_id,
        response_type="text",
        created_at=created_at,
        updated_at=created_at,
    )
    response.set_response_value(value)
    return response


def test_repeated_phase_submit_upserts_instead_of_appending(
    app,
    client,
    monkeypatch,
):
    with app.app_context():
        user_id, headers = _authenticated_user("repeat")
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    first_responses = complete_phase_responses("idea_discovery")
    second_responses = complete_phase_responses("idea_discovery")
    second_responses["problem-experiences"] = "updated problem evidence"

    first = client.post(
        "/api/assessment/idea_discovery/submit",
        headers=headers,
        json={"responses": first_responses},
    )
    second = client.post(
        "/api/assessment/idea_discovery/submit",
        headers=headers,
        json={"responses": second_responses},
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json["assessment_id"] == first.json["assessment_id"]

    with app.app_context():
        assessments = Assessment.query.filter_by(
            user_id=user_id,
            phase_id="idea_discovery",
        ).all()
        assert len(assessments) == 1
        responses = AssessmentResponse.query.filter_by(
            assessment_id=assessments[0].id
        ).all()
        assert {response.question_id for response in responses} == set(
            first_responses
        )
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessments[0].id,
            question_id="problem-experiences",
        ).one().get_response_value() == "updated problem evidence"


@pytest.mark.parametrize(
    ("path", "payload", "expected_status", "phase_id"),
    (
        ("/api/assessment/start/self_discovery", None, 200, "self_discovery"),
        (
            "/api/assessment/idea_discovery/submit",
            {"responses": complete_phase_responses("idea_discovery")},
            201,
            "idea_discovery",
        ),
    ),
)
def test_first_assessment_unique_race_recovers_without_500(
    app,
    client,
    monkeypatch,
    path,
    payload,
    expected_status,
    phase_id,
):
    with app.app_context():
        user_id, headers = _authenticated_user(f"race-{expected_status}")
        winner = Assessment(
            user_id=user_id,
            phase_id=phase_id,
            phase_name=assessment_routes.PHASE_NAMES[phase_id],
        )
        db.session.add(winner)
        db.session.commit()
        winner_id = winner.id

    original_scalar = Session.scalar
    hidden_winner = False

    def simulate_initial_miss(session, statement, *args, **kwargs):
        nonlocal hidden_winner
        entity = (
            statement.column_descriptions[0].get("entity")
            if getattr(statement, "column_descriptions", None)
            else None
        )
        if entity is Assessment and not hidden_winner:
            hidden_winner = True
            return None
        return original_scalar(session, statement, *args, **kwargs)

    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    monkeypatch.setattr(Session, "scalar", simulate_initial_miss)
    result = client.post(path, headers=headers, json=payload)

    assert result.status_code == expected_status
    assert result.json.get("assessment_id", result.json.get("assessment", {}).get("id")) == winner_id
    with app.app_context():
        assert Assessment.query.filter_by(
            user_id=user_id,
            phase_id=phase_id,
        ).count() == 1
        if payload:
            assert AssessmentResponse.query.filter_by(
                assessment_id=winner_id,
                question_id="problem-experiences",
            ).one().get_response_value() == payload["responses"][
                "problem-experiences"
            ]


def test_first_assessment_race_recovers_across_two_connections(tmp_path):
    engine = sa.create_engine(
        f"sqlite:///{tmp_path / 'assessment-race.sqlite'}",
        connect_args={"timeout": 30},
    )
    User.__table__.create(engine)
    Assessment.__table__.create(engine)
    OwnerAuditEvent.__table__.create(engine)
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
        connection.commit()
    with Session(engine) as setup_session:
        user = User(
            username="two-connection-race",
            email="two-connection-race@example.com",
            password_hash="hashed",
        )
        setup_session.add(user)
        setup_session.commit()
        user_id = user.id

    first_lookup_barrier = Barrier(2)
    thread_state = local()

    def synchronize_initial_lookup(
        _connection,
        _cursor,
        statement,
        _parameters,
        _context,
        _executemany,
    ):
        normalized = " ".join(statement.lower().split())
        if (
            not getattr(thread_state, "initial_lookup_seen", False)
            and " from assessment " in f" {normalized} "
            and "assessment.phase_id" in normalized
        ):
            thread_state.initial_lookup_seen = True
            first_lookup_barrier.wait(timeout=10)

    def start_from_independent_session():
        with Session(engine, expire_on_commit=False) as session:
            assessment = assessment_routes._get_or_create_assessment(
                user_id=user_id,
                phase_id="self_discovery",
                db_session=session,
            )
            session.commit()
            return assessment.id

    event.listen(engine, "after_cursor_execute", synchronize_initial_lookup)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(start_from_independent_session)
                for _index in range(2)
            ]
            assessment_ids = [future.result(timeout=20) for future in futures]
    finally:
        event.remove(
            engine,
            "after_cursor_execute",
            synchronize_initial_lookup,
        )

    with Session(engine) as verification_session:
        assert verification_session.query(Assessment).filter_by(
            user_id=user_id,
            phase_id="self_discovery",
        ).count() == 1
        audit_event = verification_session.query(OwnerAuditEvent).one()
        assert audit_event.event_type == "assessment.started"
        assert audit_event.actor_kind == "OWNER"
        assert audit_event.resource_id == str(assessment_ids[0])
        assert audit_event.event_metadata == {
            "phase_id": "self_discovery",
            "status": "IN_PROGRESS",
        }
    assert assessment_ids[0] == assessment_ids[1]
    engine.dispose()


def test_database_rejects_duplicate_assessments_and_questions(app):
    with app.app_context():
        user_id, _headers = _authenticated_user("constraints")
        assessment = Assessment(
            user_id=user_id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
        )
        db.session.add(assessment)
        db.session.flush()
        db.session.add(_response(assessment.id, "q1", "first"))
        db.session.commit()
        assessment_id = assessment.id

        db.session.add(
            Assessment(
                user_id=user_id,
                phase_id="self_discovery",
                phase_name="Duplicate",
            )
        )
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        db.session.add(_response(assessment_id, "q1", "duplicate"))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        assessment_foreign_key = next(iter(Assessment.__table__.foreign_keys))
        response_foreign_key = next(
            iter(AssessmentResponse.__table__.foreign_keys)
        )
        assert assessment_foreign_key.ondelete == "CASCADE"
        assert response_foreign_key.ondelete == "CASCADE"


def test_user_response_collections_are_bounded_and_deterministic(app, client):
    shared_timestamp = datetime(2026, 7, 28, 12, 0, 0)
    with app.app_context():
        user_id, headers = _authenticated_user("pagination")
        assessment = Assessment(
            user_id=user_id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
        )
        db.session.add(assessment)
        db.session.flush()
        db.session.add_all(
            [
                _response(
                    assessment.id,
                    f"q-{index:03d}",
                    str(index),
                    shared_timestamp,
                )
                for index in range(105)
            ]
        )
        db.session.commit()
        expected_ids = [
            response_id
            for response_id, in db.session.query(AssessmentResponse.id)
            .filter_by(assessment_id=assessment.id)
            .order_by(AssessmentResponse.id.desc())
            .all()
        ]

    capped = client.get(
        "/api/assessment/responses?per_page=1000",
        headers=headers,
    )
    assert capped.status_code == 200
    assert capped.json["total_responses"] == 105
    assert capped.json["returned_responses"] == 100
    assert capped.json["pagination"] == {
        "page": 1,
        "per_page": 100,
        "total": 105,
        "total_pages": 2,
        "returned": 100,
        "has_next": True,
        "has_prev": False,
        "has_previous": False,
    }
    assert [item["id"] for item in capped.json["responses"]] == expected_ids[:100]

    second_page = client.get(
        "/api/assessment/responses?page=2&per_page=3",
        headers=headers,
    )
    assert second_page.status_code == 200
    assert [item["id"] for item in second_page.json["responses"]] == expected_ids[3:6]

    detailed_page = client.get(
        f"/api/assessment/responses/user/{user_id}?page=2&per_page=3",
        headers=headers,
    )
    assert detailed_page.status_code == 200
    assert detailed_page.json["total_responses"] == 105
    assert detailed_page.json["returned_responses"] == 3
    assert [item["id"] for item in detailed_page.json["responses"]] == expected_ids[3:6]
    assert list(detailed_page.json["by_phase"]) == ["Self Discovery"]

    invalid = client.get(
        "/api/assessment/responses?page=0",
        headers=headers,
    )
    assert invalid.status_code == 400


def test_assessment_response_page_is_bounded_and_deterministic(app, client):
    shared_timestamp = datetime(2026, 7, 28, 12, 0, 0)
    with app.app_context():
        user_id, headers = _authenticated_user("assessment-page")
        assessment = Assessment(
            user_id=user_id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
        )
        db.session.add(assessment)
        db.session.flush()
        db.session.add_all(
            [
                _response(
                    assessment.id,
                    f"q-{index:03d}",
                    str(index),
                    shared_timestamp,
                )
                for index in range(105)
            ]
        )
        db.session.commit()
        assessment_id = assessment.id
        expected_ids = [
            response_id
            for response_id, in db.session.query(AssessmentResponse.id)
            .filter_by(assessment_id=assessment_id)
            .order_by(AssessmentResponse.id.asc())
            .all()
        ]

    first = client.get(
        f"/api/assessment/{assessment_id}/responses?per_page=1000",
        headers=headers,
    )
    second = client.get(
        f"/api/assessment/{assessment_id}/responses?page=2&per_page=3",
        headers=headers,
    )

    assert first.status_code == 200
    assert first.json["total_responses"] == 105
    assert first.json["returned_responses"] == 100
    assert [item["id"] for item in first.json["responses"]] == expected_ids[:100]
    assert second.status_code == 200
    assert [item["id"] for item in second.json["responses"]] == expected_ids[3:6]


def test_submit_validates_phase_question_count_values_and_total_growth(
    app,
    client,
    monkeypatch,
):
    with app.app_context():
        user_id, headers = _authenticated_user("write-bounds")
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    unknown = client.post(
        "/api/assessment/not_a_phase/submit",
        headers=headers,
        json={"responses": {"q1": "answer"}},
    )
    too_many = client.post(
        "/api/assessment/idea_discovery/submit",
        headers=headers,
        json={
            "responses": {
                f"q-{index:03d}": "answer"
                for index in range(
                    assessment_routes.MAX_RESPONSES_PER_ASSESSMENT + 1
                )
            }
        },
    )
    too_large = client.post(
        "/api/assessment/idea_discovery/submit",
        headers=headers,
        json={
            "responses": {
                "q1": "x" * (assessment_routes.MAX_RESPONSE_VALUE_BYTES + 1)
            }
        },
    )

    assert unknown.status_code == 400
    assert too_many.status_code == 400
    assert too_large.status_code == 400

    complete_responses = complete_phase_responses("idea_discovery")
    with app.app_context():
        assert Assessment.query.filter_by(user_id=user_id).count() == 0
        assessment = Assessment(
            user_id=user_id,
            phase_id="idea_discovery",
            phase_name="Idea Discovery",
        )
        db.session.add(assessment)
        db.session.flush()
        existing_values = dict(complete_responses)
        existing_values.update({
            f"q-{index:03d}": "old"
            for index in range(
                assessment_routes.MAX_RESPONSES_PER_ASSESSMENT
                - len(complete_responses)
            )
        })
        db.session.add_all([
            _response(assessment.id, question_id, value)
            for question_id, value in existing_values.items()
        ])
        db.session.commit()
        assessment_id = assessment.id

    update_payload = complete_phase_responses("idea_discovery")
    update_payload["problem-experiences"] = "updated"
    update_at_capacity = client.post(
        "/api/assessment/idea_discovery/submit",
        headers=headers,
        json={"responses": update_payload},
    )
    append_over_capacity = client.post(
        "/api/assessment/idea_discovery/submit",
        headers=headers,
        json={
            "responses": {
                **complete_phase_responses("idea_discovery"),
                "new-question": "rejected",
            }
        },
    )
    single_update_at_capacity = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers=headers,
        json={
            "section_id": "general",
            "question_id": "problem-experiences",
            "question_text": "Existing question",
            "response_type": "text",
            "response_value": "updated individually",
        },
    )
    single_append_over_capacity = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers=headers,
        json={
            "section_id": "general",
            "question_id": "another-new-question",
            "question_text": "Rejected question",
            "response_type": "text",
            "response_value": "rejected",
        },
    )
    single_value_too_large = client.post(
        f"/api/assessment/{assessment_id}/response",
        headers=headers,
        json={
            "section_id": "general",
            "question_id": "q-002",
            "question_text": "Existing question",
            "response_type": "text",
            "response_value": (
                "x" * (assessment_routes.MAX_RESPONSE_VALUE_BYTES + 1)
            ),
        },
    )

    assert update_at_capacity.status_code == 201
    assert append_over_capacity.status_code == 400
    assert single_update_at_capacity.status_code == 200
    assert single_append_over_capacity.status_code == 400
    assert single_value_too_large.status_code == 400
    with app.app_context():
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id
        ).count() == assessment_routes.MAX_RESPONSES_PER_ASSESSMENT
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
            question_id="problem-experiences",
        ).one().get_response_value() == "updated individually"
        assert AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
            question_id="q-001",
        ).one().get_response_value() == "old"


def test_progress_metadata_is_object_only_and_bounded_after_merge(app, client):
    with app.app_context():
        user_id, headers = _authenticated_user("metadata-bounds")
        assessment = Assessment(
            user_id=user_id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
        )
        db.session.add(assessment)
        db.session.commit()
        assessment_id = assessment.id

    wrong_type = client.put(
        f"/api/assessment/{assessment_id}/progress",
        headers=headers,
        json={"assessment_data": "not-an-object"},
    )
    first = client.put(
        f"/api/assessment/{assessment_id}/progress",
        headers=headers,
        json={"assessment_data": {"first": "a" * 40_000}},
    )
    merged_too_large = client.put(
        f"/api/assessment/{assessment_id}/progress",
        headers=headers,
        json={"assessment_data": {"second": "b" * 40_000}},
    )
    non_finite = client.put(
        f"/api/assessment/{assessment_id}/progress",
        headers=headers,
        json={"progress_percentage": "nan"},
    )
    non_boolean_completion = client.put(
        f"/api/assessment/{assessment_id}/progress",
        headers=headers,
        json={"is_completed": "false"},
    )
    boolean_progress = client.put(
        f"/api/assessment/{assessment_id}/progress",
        headers=headers,
        json={"progress_percentage": True},
    )
    ignored_boolean_progress = client.put(
        f"/api/assessment/{assessment_id}/progress",
        headers=headers,
        json={"is_completed": True, "progress_percentage": False},
    )

    assert wrong_type.status_code == 400
    assert first.status_code == 200
    assert merged_too_large.status_code == 400
    assert non_finite.status_code == 400
    assert non_boolean_completion.status_code == 400
    assert boolean_progress.status_code == 400
    assert ignored_boolean_progress.status_code == 400
    with app.app_context():
        metadata = db.session.get(Assessment, assessment_id).get_assessment_data()
        assert len(metadata["first"]) == 40_000
        assert "second" not in metadata


def test_lengthless_assessment_body_is_still_bounded(
    app,
    client,
    monkeypatch,
):
    with app.app_context():
        _user_id, headers = _authenticated_user("lengthless-body")
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    body = json.dumps({
        "responses": {
            "q1": "x" * assessment_routes.MAX_ASSESSMENT_REQUEST_BYTES
        }
    })
    result = client.open(
        "/api/assessment/idea_discovery/submit",
        method="POST",
        headers={**headers, "Content-Type": "application/json"},
        data=body,
        environ_overrides={
            "CONTENT_LENGTH": "",
            "wsgi.input_terminated": True,
        },
    )
    small_body = json.dumps({
        "responses": complete_phase_responses("idea_discovery")
    })
    small_result = client.open(
        "/api/assessment/idea_discovery/submit",
        method="POST",
        headers={**headers, "Content-Type": "application/json"},
        data=small_body,
        environ_overrides={
            "CONTENT_LENGTH": "",
            "wsgi.input_terminated": True,
        },
    )

    assert result.status_code == 413
    assert small_result.status_code == 201


def test_lengthless_assessment_body_uses_the_same_exact_size_boundary(
    app,
    client,
    monkeypatch,
):
    with app.app_context():
        _user_id, headers = _authenticated_user("lengthless-exact-boundary")
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )

    valid_json = json.dumps({
        "responses": complete_phase_responses("idea_discovery")
    }).encode("utf-8")
    exact_body = valid_json + (
        b" "
        * (assessment_routes.MAX_ASSESSMENT_REQUEST_BYTES - len(valid_json))
    )
    oversized_body = exact_body + b" "
    request_headers = {**headers, "Content-Type": "application/json"}
    lengthless_environ = {
        "CONTENT_LENGTH": "",
        "wsgi.input_terminated": True,
    }

    exact_result = client.open(
        "/api/assessment/idea_discovery/submit",
        method="POST",
        headers=request_headers,
        data=exact_body,
        environ_overrides=lengthless_environ,
    )
    oversized_result = client.open(
        "/api/assessment/idea_discovery/submit",
        method="POST",
        headers=request_headers,
        data=oversized_body,
        environ_overrides=lengthless_environ,
    )

    assert len(exact_body) == assessment_routes.MAX_ASSESSMENT_REQUEST_BYTES
    assert exact_result.status_code == 201
    assert oversized_result.status_code == 413


def test_generic_submit_is_rate_limited_per_authenticated_user(
    app,
    client,
    monkeypatch,
):
    with app.app_context():
        _user_id, first_headers = _authenticated_user("limit-one")
        _other_user_id, second_headers = _authenticated_user("limit-two")
    monkeypatch.setattr(
        assessment_routes,
        "require_phase_unlocked",
        lambda *_args: None,
    )
    payload = {"responses": complete_phase_responses("idea_discovery")}

    previous_enabled = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    try:
        for _index in range(10):
            response = client.post(
                "/api/assessment/idea_discovery/submit",
                headers=first_headers,
                json=payload,
            )
            assert response.status_code == 201
        limited = client.post(
            "/api/assessment/idea_discovery/submit",
            headers=first_headers,
            json=payload,
        )
        other_user = client.post(
            "/api/assessment/idea_discovery/submit",
            headers=second_headers,
            json=payload,
        )
    finally:
        limiter.reset()
        limiter.enabled = previous_enabled

    assert limited.status_code == 429
    assert other_user.status_code == 201


def test_sync_all_fetches_response_rows_once(app, client):
    with app.app_context():
        user_id, headers = _authenticated_user("sync")
        for index, phase_id in enumerate(
            ("self_discovery", "idea_discovery", "market_research", "business_pillars")
        ):
            assessment = Assessment(
                user_id=user_id,
                phase_id=phase_id,
                phase_name=phase_id,
            )
            db.session.add(assessment)
            db.session.flush()
            db.session.add(_response(assessment.id, f"q-{index}", index))
        db.session.commit()

        statements = []

        def capture_select(_conn, _cursor, statement, _params, _context, _many):
            if statement.lstrip().upper().startswith("SELECT"):
                statements.append(" ".join(statement.lower().split()))

        event.listen(db.engine, "before_cursor_execute", capture_select)
        try:
            result = client.get("/api/assessment/sync-all", headers=headers)
        finally:
            event.remove(db.engine, "before_cursor_execute", capture_select)

    assert result.status_code == 200
    assert result.json["totalAssessments"] == 4
    response_selects = [
        statement
        for statement in statements
        if " from assessment_response " in statement
    ]
    assert len(response_selects) == 1


def test_sync_all_pages_assessments_and_bounds_nested_responses(app, client):
    shared_timestamp = datetime(2026, 7, 28, 12, 0, 0)
    with app.app_context():
        user_id, headers = _authenticated_user("sync-pages")
        assessment_ids = []
        for index in range(9):
            assessment = Assessment(
                user_id=user_id,
                phase_id=f"legacy-phase-{index}",
                phase_name=f"Legacy Phase {index}",
            )
            db.session.add(assessment)
            db.session.flush()
            assessment_ids.append(assessment.id)
            if index == 0:
                db.session.add_all(
                    [
                        _response(
                            assessment.id,
                            f"q-{response_index:03d}",
                            response_index,
                            shared_timestamp,
                        )
                        for response_index in range(105)
                    ]
                )
        db.session.commit()

    first = client.get(
        "/api/assessment/sync-all?per_page=1000",
        headers=headers,
    )
    second = client.get(
        "/api/assessment/sync-all?page=2&per_page=7",
        headers=headers,
    )

    assert first.status_code == 200
    assert first.json["totalAssessments"] == 9
    assert first.json["returnedAssessments"] == 7
    assert first.json["pagination"]["per_page"] == 7
    assert first.json["pagination"]["has_next"] is True
    assert [
        phase["assessmentId"]
        for phase in first.json["assessmentData"].values()
    ] == assessment_ids[:7]
    first_phase = first.json["assessmentData"]["legacy-phase-0"]
    assert first_phase["responseCount"] == 105
    assert first_phase["returnedResponseCount"] == (
        assessment_routes.MAX_SYNC_RESPONSE_ROWS
    )
    assert first_phase["responsesTruncated"] is True
    assert first_phase["responsesPagination"]["has_next"] is True

    assert second.status_code == 200
    assert second.json["returnedAssessments"] == 2
    assert [
        phase["assessmentId"]
        for phase in second.json["assessmentData"].values()
    ] == assessment_ids[7:]


def test_integrity_migration_deduplicates_and_is_reversible():
    migration_path = (
        Path(__file__).parents[1]
        / "migrations"
        / "versions"
        / "20260728_06_assessment_collection_integrity.py"
    )
    spec = importlib.util.spec_from_file_location(
        "assessment_collection_integrity_migration",
        migration_path,
    )
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = sa.create_engine("sqlite:///:memory:")
    metadata = sa.MetaData()
    user = sa.Table("user", metadata, sa.Column("id", sa.Integer, primary_key=True))
    assessment = sa.Table(
        "assessment",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("user.id"), nullable=False),
        sa.Column("phase_id", sa.String(50), nullable=False),
        sa.Column("phase_name", sa.String(100), nullable=False),
        sa.Column("started_at", sa.DateTime),
        sa.Column("completed_at", sa.DateTime),
        sa.Column("is_completed", sa.Boolean),
        sa.Column("progress_percentage", sa.Float),
        sa.Column("assessment_data", sa.Text),
    )
    response = sa.Table(
        "assessment_response",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "assessment_id",
            sa.Integer,
            sa.ForeignKey("assessment.id"),
            nullable=False,
        ),
        sa.Column("section_id", sa.String(100), nullable=False),
        sa.Column("question_id", sa.String(100), nullable=False),
        sa.Column("question_text", sa.Text, nullable=False),
        sa.Column("response_type", sa.String(50), nullable=False),
        sa.Column("response_value", sa.Text),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    with engine.begin() as connection:
        metadata.create_all(connection)
        now = datetime(2026, 7, 28, 10, 0, 0)
        later = now + timedelta(minutes=1)
        connection.execute(user.insert(), [{"id": 1}])
        connection.execute(
            assessment.insert(),
            [
                {
                    "id": 10,
                    "user_id": 1,
                    "phase_id": "self_discovery",
                    "phase_name": "Self Discovery",
                    "started_at": now,
                    "is_completed": False,
                    "progress_percentage": 50,
                },
                {
                    "id": 11,
                    "user_id": 1,
                    "phase_id": "self_discovery",
                    "phase_name": "Self Discovery",
                    "started_at": later,
                    "completed_at": later,
                    "is_completed": True,
                    "progress_percentage": 100,
                },
            ],
        )
        connection.execute(
            response.insert(),
            [
                {
                    "id": 20,
                    "assessment_id": 10,
                    "section_id": "general",
                    "question_id": "q1",
                    "question_text": "q1",
                    "response_type": "text",
                    "response_value": "old",
                    "created_at": now,
                    "updated_at": now,
                },
                {
                    "id": 21,
                    "assessment_id": 11,
                    "section_id": "general",
                    "question_id": "q1",
                    "question_text": "q1",
                    "response_type": "text",
                    "response_value": "new",
                    "created_at": later,
                    "updated_at": later,
                },
            ],
        )

        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()

        assert connection.execute(
            sa.select(sa.func.count()).select_from(assessment)
        ).scalar_one() == 1
        remaining = connection.execute(sa.select(response)).mappings().one()
        assert remaining["assessment_id"] == 10
        assert remaining["response_value"] == "new"

        inspector = sa.inspect(connection)
        assert {
            constraint["name"]
            for constraint in inspector.get_unique_constraints("assessment")
        } == {"uq_assessment_user_phase"}
        assert {
            constraint["name"]
            for constraint in inspector.get_unique_constraints(
                "assessment_response"
            )
        } == {"uq_assessment_response_question"}
        assert (
            inspector.get_foreign_keys("assessment")[0]["options"]["ondelete"]
            == "CASCADE"
        )
        assert (
            inspector.get_foreign_keys("assessment_response")[0]["options"][
                "ondelete"
            ]
            == "CASCADE"
        )

        migration.downgrade()
        inspector = sa.inspect(connection)
        assert not inspector.get_unique_constraints("assessment")
        assert not inspector.get_unique_constraints("assessment_response")
        assert "ix_assessment_response_assessment_created_id" not in {
            index["name"]
            for index in inspector.get_indexes("assessment_response")
        }
