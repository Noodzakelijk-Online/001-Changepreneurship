from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

import pytest
from flask import Flask
from sqlalchemy import delete, text

from src.models.assessment import User, db
from src.models.credits import CreditLedgerEntry
from src.models.data_consent_log import (
    CATEGORY_AI_PROCESSING,
    has_consent,
    record_consent,
)
from src.routes import ai_routes
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import InsightsPrompt
from tests.postgres_runtime import require_disposable_postgres_runtime_url


@pytest.fixture
def postgres_ai_app():
    database_url = require_disposable_postgres_runtime_url()

    app = Flask(f"postgres-ai-boundary-{uuid4().hex}")
    app.config.update(
        SECRET_KEY="postgres-ai-test-secret-not-for-production",
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        TESTING=True,
    )
    db.init_app(app)
    tracked_user_ids = []
    with app.app_context():
        assert db.engine.dialect.name == "postgresql"

    yield app, tracked_user_ids

    with app.app_context():
        db.session.remove()
        for user_id in tracked_user_ids:
            user = db.session.get(User, user_id)
            if user is not None and user.password_hash != "DELETED":
                receipt = DataPrivacyService().delete_account(user_id)
                assert receipt["is_complete"] is True
                db.session.remove()
            with db.engine.begin() as connection:
                connection.execute(
                    text(
                        "SELECT set_config("
                        "'app.data_consent_erasure_user_id', :user_id, true)"
                    ),
                    {"user_id": str(user_id)},
                )
                connection.execute(
                    delete(User.__table__).where(User.id == user_id)
                )
        db.engine.dispose()


def _seed_user(app, tracked_user_ids):
    suffix = uuid4().hex
    with app.app_context():
        user = User(
            username=f"ai-pg-{suffix}",
            email=f"ai-pg-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        tracked_user_ids.append(user.id)
        record_consent(user.id, CATEGORY_AI_PROCESSING, True)
        db.session.commit()
        return user.id


def _configure_live_report(monkeypatch, user_id, provider_call):
    class Provider:
        groq_key = "configured"
        groq_model = "test-model"

        def invalidate_cache(self, _user_id):
            return None

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def build_prompt(self, _user_id, _assessment_data):
            return InsightsPrompt("system", "assessment data")

        def generate_report(self, *_args, **_kwargs):
            provider_call()
            return {
                "entrepreneur": {},
                "venture": {},
                "alignment": {},
                "readiness": {},
                "_metering": {
                    "provider": "groq",
                    "model": self.groq_model,
                    "input_tokens": 10,
                    "output_tokens": 10,
                },
            }

    monkeypatch.setattr(ai_routes, "InsightsReportService", Provider)
    monkeypatch.setattr(
        ai_routes,
        "verify_session_token",
        lambda: (SimpleNamespace(id=user_id), None, None, None),
    )
    monkeypatch.setattr(ai_routes, "token_pricing_configured", lambda: True)
    monkeypatch.setattr(ai_routes, "is_capability_stopped", lambda _name: False)
    monkeypatch.setattr(
        ai_routes,
        "collect_assessment_data",
        lambda _user_id: {"phases": [], "responses": {}},
    )
    monkeypatch.setattr(
        ai_routes,
        "quote",
        lambda *_args, **_kwargs: {
            "actual_cost_eur": 0.40,
            "input_tokens": 100,
            "output_tokens": 100,
        },
    )
    monkeypatch.setattr(ai_routes, "cost_eur", lambda *_args: 0.10)
    monkeypatch.setattr(ai_routes, "_insights_confidence", lambda _data: {})


def _request_report(app):
    with app.test_request_context(
        "/api/ai/insights-report",
        method="POST",
        json={},
    ):
        try:
            result = ai_routes.get_insights_report.__wrapped__()
            if isinstance(result, tuple):
                response, status = result[:2]
            else:
                response, status = result, result.status_code
            return status, response.get_json()
        finally:
            db.session.remove()


def _set_application_name(application_name):
    db.session.execute(
        text(
            "SELECT set_config("
            "'application_name', :application_name, true)"
        ),
        {"application_name": application_name},
    )


def _assert_database_lock_wait(app, application_name):
    deadline = monotonic() + 5
    with app.app_context():
        try:
            while monotonic() < deadline:
                waiting = db.session.execute(
                    text(
                        """
                        SELECT EXISTS (
                            SELECT 1
                            FROM pg_catalog.pg_locks AS lock
                            JOIN pg_catalog.pg_stat_activity AS activity
                              ON activity.pid = lock.pid
                            WHERE activity.datname = current_database()
                              AND activity.application_name = :application_name
                              AND lock.granted = false
                              AND activity.wait_event_type = 'Lock'
                        )
                        """
                    ),
                    {"application_name": application_name},
                ).scalar_one()
                db.session.rollback()
                if waiting:
                    return
                sleep(0.02)
        finally:
            db.session.remove()
    pytest.fail(
        f"PostgreSQL did not expose a lock waiter for {application_name}"
    )


def test_postgres_ai_revocation_before_final_boundary_refunds_without_provider(
    postgres_ai_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_ai_app
    user_id = _seed_user(app, tracked_user_ids)
    provider_calls = []
    boundary_waiting = Event()
    release_boundary = Event()
    original_boundary = ai_routes._lock_metered_ai_dispatch

    def pause_before_boundary(boundary_user_id):
        boundary_waiting.set()
        assert release_boundary.wait(timeout=10)
        return original_boundary(boundary_user_id)

    _configure_live_report(
        monkeypatch,
        user_id,
        lambda: provider_calls.append(True),
    )
    monkeypatch.setattr(
        ai_routes,
        "_lock_metered_ai_dispatch",
        pause_before_boundary,
    )

    with ThreadPoolExecutor(max_workers=1) as executor:
        requesting = executor.submit(_request_report, app)
        assert boundary_waiting.wait(timeout=10)
        with app.app_context():
            record_consent(user_id, CATEGORY_AI_PROCESSING, False)
            db.session.commit()
        release_boundary.set()
        status, payload = requesting.result(timeout=20)

    assert status == 403
    assert payload["error_code"] == "AI_PROCESSING_CONSENT_REQUIRED"
    assert payload["credits_charged"] is False
    assert provider_calls == []
    with app.app_context():
        assert not has_consent(user_id, CATEGORY_AI_PROCESSING)
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).one().status == (
            "REFUNDED"
        )


def test_postgres_ai_account_deletion_before_final_boundary_skips_provider(
    postgres_ai_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_ai_app
    user_id = _seed_user(app, tracked_user_ids)
    provider_calls = []
    boundary_waiting = Event()
    release_boundary = Event()
    original_boundary = ai_routes._lock_metered_ai_dispatch

    def pause_before_boundary(boundary_user_id):
        boundary_waiting.set()
        assert release_boundary.wait(timeout=10)
        return original_boundary(boundary_user_id)

    _configure_live_report(
        monkeypatch,
        user_id,
        lambda: provider_calls.append(True),
    )
    monkeypatch.setattr(
        ai_routes,
        "_lock_metered_ai_dispatch",
        pause_before_boundary,
    )

    with ThreadPoolExecutor(max_workers=1) as executor:
        requesting = executor.submit(_request_report, app)
        assert boundary_waiting.wait(timeout=10)
        with app.app_context():
            receipt = DataPrivacyService().delete_account(user_id)
            db.session.remove()
        assert receipt["is_complete"] is True
        release_boundary.set()
        status, payload = requesting.result(timeout=20)

    assert status == 401
    assert payload["error_code"] == "ACCOUNT_UNAVAILABLE"
    assert payload["credits_charged"] is False
    assert provider_calls == []
    with app.app_context():
        assert db.session.get(User, user_id).password_hash == "DELETED"
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0


@pytest.mark.parametrize("mutation", ("revoke", "delete"))
def test_postgres_ai_final_boundary_serializes_revocation_and_deletion(
    postgres_ai_app,
    monkeypatch,
    mutation,
):
    app, tracked_user_ids = postgres_ai_app
    user_id = _seed_user(app, tracked_user_ids)
    provider_entered = Event()
    release_provider = Event()
    mutation_started = Event()
    mutation_finished = Event()
    provider_calls = []
    application_name = f"p116-ai-{mutation}-{uuid4().hex}"

    def provider_call():
        provider_calls.append(True)
        provider_entered.set()
        assert release_provider.wait(timeout=10)

    def mutate():
        with app.app_context():
            try:
                _set_application_name(application_name)
                mutation_started.set()
                if mutation == "revoke":
                    record_consent(
                        user_id,
                        CATEGORY_AI_PROCESSING,
                        False,
                    )
                    db.session.commit()
                    result = None
                else:
                    result = DataPrivacyService().delete_account(user_id)
                mutation_finished.set()
                return result
            finally:
                db.session.remove()

    _configure_live_report(monkeypatch, user_id, provider_call)

    with ThreadPoolExecutor(max_workers=2) as executor:
        requesting = executor.submit(_request_report, app)
        assert provider_entered.wait(timeout=10)
        mutating = executor.submit(mutate)
        assert mutation_started.wait(timeout=10)
        _assert_database_lock_wait(app, application_name)
        assert not mutation_finished.is_set()
        release_provider.set()

        status, payload = requesting.result(timeout=20)
        mutation_result = mutating.result(timeout=20)

    assert status == 200
    assert payload["success"] is True
    assert provider_calls == [True]
    assert mutation_finished.is_set()
    with app.app_context():
        if mutation == "revoke":
            assert not has_consent(user_id, CATEGORY_AI_PROCESSING)
            assert (
                CreditLedgerEntry.query
                .filter_by(user_id=user_id)
                .one()
                .status
                == "CHARGED"
            )
        else:
            assert mutation_result["is_complete"] is True
            assert db.session.get(User, user_id).password_hash == "DELETED"
