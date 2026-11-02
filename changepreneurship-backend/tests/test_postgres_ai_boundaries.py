from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event
from time import monotonic, sleep, time
from types import SimpleNamespace
from uuid import uuid4

import pytest
from flask import Flask
from sqlalchemy import text

from src.models.assessment import User, db
from src.models.credits import CATEGORY_AI_REASONING, CreditAccount, CreditLedgerEntry
from src.models.data_consent_log import (
    CATEGORY_AI_PROCESSING,
    CATEGORY_SENSITIVE,
    has_consent,
    record_consent,
)
from src.routes import ai_routes
from src.routes import dashboard as dashboard_routes
from src.services import credit_service
from src.services.data_privacy_service import DataPrivacyService
from src.services.insights_report_service import InsightsPrompt, InsightsReportService
from src.services.personal_cache_service import PersonalCacheState
from tests.concurrency_probe import (
    ConcurrencyBoundaryHoldExpired,
    hold_concurrency_boundary,
    wait_for_concurrency_boundary,
)
from tests.postgres_runtime import require_disposable_postgres_runtime_url
from src.utils.exact_amount import exact_amount


@pytest.fixture
def postgres_ai_app():
    database_url = require_disposable_postgres_runtime_url()

    app = Flask(f"postgres-ai-boundary-{uuid4().hex}")
    app.config.update(
        SECRET_KEY="postgres-ai-test-secret-not-for-production",
        INVITATION_LOOKUP_KEY=(
            "postgres-ai-invitation-key-not-for-production"
        ),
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
                receipt = DataPrivacyService().delete_account(user_id, str(uuid4()))
                assert receipt["is_complete"] is True
                db.session.remove()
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
        record_consent(user.id, CATEGORY_SENSITIVE, True)
        db.session.commit()
        return user.id


@pytest.mark.parametrize(
    ("identity_change", "age_seconds", "expected_error"),
    (
        pytest.param(None, 0, "ACTION_IN_PROGRESS", id="same-fresh"),
        pytest.param(None, 181, "ACTION_MANUAL_RECONCILIATION_REQUIRED", id="same-stale"),
        pytest.param("prompt", 0, "ACTION_MANUAL_RECONCILIATION_REQUIRED", id="changed-prompt"),
        pytest.param("model", 0, "ACTION_MANUAL_RECONCILIATION_REQUIRED", id="changed-model"),
    ),
)
def test_postgres_ai_raw_reservation_survives_dispatch_rollback_and_new_connection(
    postgres_ai_app,
    identity_change,
    age_seconds,
    expected_error,
):
    """Retain committed billing state; this does not simulate a live AI child."""
    app, tracked_user_ids = postgres_ai_app
    user_id = _seed_user(app, tracked_user_ids)

    def identity():
        # Real request fingerprinting, with synthetic data and no SDK call.
        service = InsightsReportService()
        service.configured_provider = "groq"
        service.groq_model = "synthetic-model"
        return service

    prompt = InsightsPrompt("synthetic system", "synthetic assessment A")
    service = identity()
    attempt_key = ai_routes._insights_attempt_key(service, user_id, prompt)
    charge_args = dict(
        user_id=user_id,
        action_type="ai_insights_report",
        category=CATEGORY_AI_REASONING,
        actual_cost_eur=0.40,
        input_tokens=10,
        output_tokens=10,
        provider="groq",
        model=service.groq_model,
        attempt_key=attempt_key,
    )
    with app.app_context():
        reservation_session = db.session()
        starting = credit_service.get_balance(user_id)
        allowed, receipt = credit_service.charge(**charge_args)
        assert allowed is True
        entry_id = receipt["entry"]["id"]
        entry = db.session.get(CreditLedgerEntry, entry_id)
        billed_credits = entry.billed_credits
        if age_seconds:
            entry.created_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=age_seconds)
            db.session.commit()
        assert ai_routes._lock_metered_ai_dispatch(user_id) is None
        previous_pid = db.session.execute(text("SELECT pg_backend_pid()")).scalar_one()
        # Model an aborted post-reservation transaction without refunding or
        # resolving its already committed raw attempt marker.
        entry.output_tokens = 999
        db.session.flush()
        db.session.rollback()

    for _ in range(2):
        with app.app_context():
            # Close the old pool as well as the scoped session: retries must
            # consult PostgreSQL, not a previous ORM identity map/connection.
            db.engine.dispose()
            assert db.session() is not reservation_session
            current_pid = db.session.execute(text("SELECT pg_backend_pid()")).scalar_one()
            assert current_pid != previous_pid
            previous_pid = current_pid
            retry_service = identity()
            retry_prompt = prompt
            if identity_change == "prompt":
                retry_prompt = InsightsPrompt("synthetic system", "synthetic assessment B")
            elif identity_change == "model":
                retry_service.groq_model = "synthetic-other-model"
            retry_key = ai_routes._insights_attempt_key(retry_service, user_id, retry_prompt)
            assert (retry_key == attempt_key) is (identity_change is None)
            allowed, rejection = credit_service.charge(**{
                **charge_args, "attempt_key": retry_key, "model": retry_service.groq_model,
            })
            assert allowed is False
            assert rejection["error"] == expected_error
            assert rejection["pending_entry_id"] == entry_id
            assert "entry" not in rejection
            entry = CreditLedgerEntry.query.filter_by(user_id=user_id).one()
            assert (entry.id, entry.status, entry.description, entry.refunded_at) == (
                entry_id, "CHARGED", attempt_key, None,
            )
            assert entry.output_tokens == 10
            assert entry.billed_credits == billed_credits
            account = CreditAccount.query.filter_by(user_id=user_id).one()
            assert account.balance == exact_amount(starting["balance"]) - billed_credits
            assert account.monthly_spend == exact_amount(starting["monthly_spend"]) + billed_credits


def _configure_live_report(monkeypatch, user_id, provider_call):
    cached_reports = {}

    class Provider:
        groq_key = "configured"
        groq_model = "test-model"

        def invalidate_cache(self, _user_id):
            return None

        def will_hit_cache(self, _user_id, _assessment_data):
            return False

        def probe_cached_report(self, probe_user_id, prompt):
            cached = cached_reports.get((probe_user_id, prompt))
            return True, None if cached is None else dict(cached)

        def probe_personal_cache_state(self, _user_id):
            return PersonalCacheState.AVAILABLE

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

        def publish_cached_report(self, publish_user_id, prompt, report):
            owner = (
                User.query
                .populate_existing()
                .filter_by(id=publish_user_id)
                .first()
            )
            if owner is None or owner.password_hash == "DELETED":
                return False
            cached_reports[(publish_user_id, prompt)] = dict(report)
            return True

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


def _request_report_once(app, body):
    with app.test_request_context(
        "/api/ai/insights-report",
        method="POST",
        json=body,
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


def _request_report(app):
    # Reach the real dispatch boundary through the current cost-approval
    # protocol. A quote is not permission to call the provider or charge.
    status, preview = _request_report_once(app, {})
    assert status == 428, preview
    assert preview["error_code"] == "AI_USAGE_APPROVAL_REQUIRED"
    assert preview["credits_charged"] is False
    token = preview["quote"]["approval_token"]
    assert token
    return _request_report_once(app, {
        "approved": True,
        "approval_token": token,
    })


def _wait_for_report_boundary(boundary, requesting):
    wait_for_concurrency_boundary(
        boundary, requesting, name="ai_report_dispatch", timeout=10,
    )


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
        _wait_for_report_boundary(boundary_waiting, requesting)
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
    boundary_hold_expired = Event()
    original_boundary = ai_routes._lock_metered_ai_dispatch

    def pause_before_boundary(boundary_user_id):
        boundary_waiting.set()
        try:
            hold_concurrency_boundary(
                release_boundary, name="ai_pre_dispatch_deletion", timeout=10,
            )
        except ConcurrencyBoundaryHoldExpired:
            boundary_hold_expired.set()
            raise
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
        try:
            _wait_for_report_boundary(boundary_waiting, requesting)
            with app.app_context():
                try:
                    receipt = DataPrivacyService().delete_account(user_id, str(uuid4()))
                finally:
                    db.session.remove()
            assert receipt["is_complete"] is True
        finally:
            # Release before executor.__exit__ waits, including assertion and
            # deletion failures. Do not renew either existing wait budget.
            release_boundary.set()
        status, payload = requesting.result(timeout=20)

    assert not boundary_hold_expired.is_set(), (
        "ai_pre_dispatch_deletion: injected ten-second hold expired"
    )
    assert status == 401
    assert payload["error_code"] == "ACCOUNT_UNAVAILABLE"
    assert payload["credits_charged"] is False
    assert provider_calls == []
    with app.app_context():
        assert db.session.get(User, user_id).password_hash == "DELETED"
        assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0


@pytest.mark.parametrize(
    ("mutator", "expected_result"),
    (
        ("resolve_attempt", False),
        ("renew_attempt_publication_lease", False),
        ("relinquish_attempt_publication_lease", False),
        ("settle_quote", None),
        ("refund", False),
    ),
)
def test_postgres_credit_mutators_lock_user_before_deletion_dependents(
    postgres_ai_app,
    monkeypatch,
    mutator,
    expected_result,
):
    app, tracked_user_ids = postgres_ai_app
    user_id = _seed_user(app, tracked_user_ids)
    attempt_key = f"credit-delete-{mutator}-{uuid4().hex}"
    result_digest = "a" * 64
    with app.app_context():
        allowed, charge = credit_service.charge(
            user_id,
            "ai_insights_report",
            "AI_USAGE",
            0.40,
            input_tokens=100,
            output_tokens=100,
            attempt_key=attempt_key,
        )
        assert allowed is True
        entry_id = charge["entry"]["id"]
        if mutator in {
            "renew_attempt_publication_lease",
            "relinquish_attempt_publication_lease",
        }:
            assert credit_service.settle_quote(
                entry_id,
                user_id,
                0.10,
                10,
                10,
                reconciliation_attempt_key=attempt_key,
                reconciliation_result_digest=result_digest,
                reconciliation_publication_lease_expires_at=int(time()) + 300,
            ) is not None

    deletion_holds_user = Event()
    release_deletion = Event()
    mutator_started = Event()
    mutator_finished = Event()
    application_name = f"p116-credit-{mutator[:8]}-{uuid4().hex[:12]}"

    def blocking_cache_invalidation(_service, cache_user_id):
        assert cache_user_id == user_id
        deletion_holds_user.set()
        assert release_deletion.wait(timeout=10)
        return True

    monkeypatch.setattr(
        InsightsReportService,
        "invalidate_cache",
        blocking_cache_invalidation,
    )

    def delete_account():
        with app.app_context():
            try:
                return DataPrivacyService().delete_account(user_id, str(uuid4()))
            finally:
                db.session.remove()

    def mutate_credit():
        with app.app_context():
            try:
                _set_application_name(application_name)
                mutator_started.set()
                if mutator == "resolve_attempt":
                    return credit_service.resolve_attempt(
                        entry_id,
                        user_id,
                        attempt_key,
                        "AI insights report",
                    )
                if mutator == "renew_attempt_publication_lease":
                    return credit_service.renew_attempt_publication_lease(
                        entry_id,
                        user_id,
                        attempt_key,
                        result_digest,
                        300,
                    )
                if mutator == "relinquish_attempt_publication_lease":
                    return credit_service.relinquish_attempt_publication_lease(
                        entry_id,
                        user_id,
                        attempt_key,
                        result_digest,
                    )
                if mutator == "settle_quote":
                    return credit_service.settle_quote(
                        entry_id,
                        user_id,
                        0.10,
                        10,
                        10,
                    )
                return credit_service.refund(entry_id, user_id)
            finally:
                mutator_finished.set()
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        deleting = executor.submit(delete_account)
        assert deletion_holds_user.wait(timeout=10)
        mutating = executor.submit(mutate_credit)
        assert mutator_started.wait(timeout=10)
        try:
            _assert_database_lock_wait(app, application_name)
            assert not mutator_finished.is_set()
        finally:
            release_deletion.set()
        deletion_result = deleting.result(timeout=20)
        mutation_result = mutating.result(timeout=20)

    assert deletion_result["is_complete"] is True
    assert mutation_result is expected_result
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
                    result = DataPrivacyService().delete_account(user_id, str(uuid4()))
                mutation_finished.set()
                return result
            finally:
                db.session.remove()

    _configure_live_report(monkeypatch, user_id, provider_call)
    real_settle_quote = ai_routes.credit_service.settle_quote

    def settle_quote(*args, **kwargs):
        receipt = real_settle_quote(*args, **kwargs)
        assert mutation_finished.wait(timeout=10)
        return receipt

    monkeypatch.setattr(
        ai_routes.credit_service,
        "settle_quote",
        settle_quote,
    )

    with ThreadPoolExecutor(max_workers=2) as executor:
        requesting = executor.submit(_request_report, app)
        _wait_for_report_boundary(provider_entered, requesting)
        mutating = executor.submit(mutate)
        assert mutation_started.wait(timeout=10)
        _assert_database_lock_wait(app, application_name)
        assert not mutation_finished.is_set()
        release_provider.set()

        status, payload = requesting.result(timeout=20)
        mutation_result = mutating.result(timeout=20)

    assert provider_calls == [True]
    assert mutation_finished.is_set()
    with app.app_context():
        if mutation == "revoke":
            assert status == 200
            assert payload["success"] is True
            assert payload["from_cache"] is False
            assert payload["usage_receipt"]["status"] == "CHARGED"
            assert "report" in payload
            assert not has_consent(user_id, CATEGORY_AI_PROCESSING)
            assert (
                CreditLedgerEntry.query
                .filter_by(user_id=user_id)
                .one()
                .status
                == "CHARGED"
            )
        else:
            assert status == 503
            assert payload["success"] is False
            assert payload["error_code"] == "AI_INSIGHTS_UNAVAILABLE"
            assert payload["retryable"] is True
            assert payload["credits_charged"] is False
            assert "reconciliation_required" not in payload
            assert "report" not in payload
            assert mutation_result["is_complete"] is True
            assert db.session.get(User, user_id).password_hash == "DELETED"
            assert CreditLedgerEntry.query.filter_by(user_id=user_id).count() == 0


def test_postgres_ai_post_probe_disclosure_holds_erasure_fence_until_return(
    postgres_ai_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_ai_app
    user_id = _seed_user(app, tracked_user_ids)
    probe_complete = Event()
    release_response = Event()
    deletion_name = f"p116-ai-post-probe-{uuid4().hex}"

    _configure_live_report(monkeypatch, user_id, lambda: None)
    real_final_boundary = ai_routes._final_insights_privacy_boundary_available

    def pause_after_final_probe(service, requested_user_id):
        available = real_final_boundary(service, requested_user_id)
        assert available is True
        probe_complete.set()
        assert release_response.wait(timeout=10)
        return True

    monkeypatch.setattr(
        ai_routes,
        "_final_insights_privacy_boundary_available",
        pause_after_final_probe,
    )

    def delete_account():
        with app.app_context():
            try:
                _set_application_name(deletion_name)
                return DataPrivacyService().delete_account(user_id, str(uuid4()))
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        requesting = executor.submit(_request_report, app)
        _wait_for_report_boundary(probe_complete, requesting)
        deleting = executor.submit(delete_account)
        try:
            _assert_database_lock_wait(app, deletion_name)
        finally:
            release_response.set()

        status, payload = requesting.result(timeout=20)
        deletion_result = deleting.result(timeout=20)

    assert status == 200
    assert payload["success"] is True
    assert "report" in payload
    assert deletion_result["is_complete"] is True
    with app.app_context():
        assert db.session.get(User, user_id).password_hash == "DELETED"


def test_postgres_no_redis_dashboard_holds_erasure_fence_until_return(
    postgres_ai_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_ai_app
    user_id = _seed_user(app, tracked_user_ids)
    private_marker = "serialized dashboard disclosure"
    probe_complete = Event()
    release_response = Event()
    deletion_name = f"p116-dashboard-post-probe-{uuid4().hex}"

    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.setattr(dashboard_routes, "get_redis_client", lambda: None)
    monkeypatch.setattr(
        dashboard_routes,
        "verify_session_token",
        lambda: (SimpleNamespace(id=user_id), None, None, None),
    )
    monkeypatch.setattr(
        dashboard_routes.dashboard_service,
        "generate_executive_summary",
        lambda requested_user_id: (
            {"private_founder_summary": private_marker}
            if requested_user_id == user_id
            else pytest.fail("dashboard requested the wrong owner")
        ),
    )
    real_final_boundary = dashboard_routes._lock_dashboard_disclosure_boundary

    def pause_after_final_probe(requested_user_id):
        available = real_final_boundary(requested_user_id)
        assert available is True
        probe_complete.set()
        assert release_response.wait(timeout=10)
        return True

    monkeypatch.setattr(
        dashboard_routes,
        "_lock_dashboard_disclosure_boundary",
        pause_after_final_probe,
    )

    def request_dashboard():
        with app.test_request_context(
            "/api/dashboard/executive-summary",
            method="GET",
        ):
            try:
                result = dashboard_routes.get_executive_summary.__wrapped__()
                if isinstance(result, tuple):
                    response, status = result[:2]
                else:
                    response, status = result, result.status_code
                return status, response.get_json()
            finally:
                db.session.remove()

    def delete_account():
        with app.app_context():
            try:
                _set_application_name(deletion_name)
                return DataPrivacyService().delete_account(user_id, str(uuid4()))
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        requesting = executor.submit(request_dashboard)
        assert probe_complete.wait(timeout=10)
        deleting = executor.submit(delete_account)
        try:
            _assert_database_lock_wait(app, deletion_name)
        finally:
            release_response.set()

        status, payload = requesting.result(timeout=20)
        deletion_result = deleting.result(timeout=20)

    assert status == 200
    assert payload["success"] is True
    assert payload["data"] == {"private_founder_summary": private_marker}
    assert deletion_result["is_complete"] is True
    with app.app_context():
        assert db.session.get(User, user_id).password_hash == "DELETED"
