from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import uuid4

import pytest
import requests
from flask import Flask
from sqlalchemy import delete, select, text

from src.models.account_erasure_receipt import AccountErasureReceipt
from src.models.assessment import User, db
from src.models.credits import CHECKOUT_STATUS_OPEN, CreditCheckoutIntent
from src.models.sandbox_execution_log import SandboxExecutionLog
from src.models.sandbox_receipt import SandboxReceipt
from src.models.user_action import UserAction
from src.routes.sandbox import sandbox_bp
from src.services.data_privacy_service import DataPrivacyService
from src.services.sandbox_webhook_executor import SandboxWebhookExecutor
from src.services.stripe_checkout_service import (
    StripeCheckoutConflictError,
    StripeCheckoutError,
    StripeCheckoutService,
)
from src.services.user_action_service import UserActionService
from tests.postgres_runtime import require_disposable_postgres_runtime_url


@pytest.fixture
def postgres_billing_action_app():
    database_url = require_disposable_postgres_runtime_url()

    app = Flask(f"postgres-billing-action-{uuid4().hex}")
    app.config.update(
        SECRET_KEY="postgres-boundary-test-secret-not-for-production",
        INVITATION_LOOKUP_KEY=(
            "postgres-boundary-invitation-key-not-for-production"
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
            with db.engine.begin() as connection:
                if connection.scalar(
                    select(AccountErasureReceipt.receipt_id)
                    .where(
                        AccountErasureReceipt.anonymized_user_id == user_id
                    )
                    .limit(1)
                ) is not None:
                    # Immutable erasure proof deliberately retains its fully
                    # anonymized parent inside this disposable database.
                    continue
                connection.execute(
                    delete(CreditCheckoutIntent.__table__).where(
                        CreditCheckoutIntent.user_id == user_id
                    )
                )
                connection.execute(
                    delete(SandboxReceipt.__table__).where(
                        SandboxReceipt.user_id == user_id
                    )
                )
                connection.execute(
                    delete(SandboxExecutionLog.__table__).where(
                        SandboxExecutionLog.user_id == user_id
                    )
                )
                connection.execute(
                    text(
                        "SELECT set_config("
                        "'app.automation_job_erasure_user_id', :user_id, true)"
                    ),
                    {"user_id": str(user_id)},
                )
                connection.execute(
                    delete(UserAction.__table__).where(
                        UserAction.user_id == user_id
                    )
                )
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
            username=f"billing-action-pg-{suffix}",
            email=f"billing-action-pg-{suffix}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.commit()
        tracked_user_ids.append(user.id)
        return user.id, user.email


def _set_application_name(name):
    db.session.execute(
        text(
            "SELECT set_config("
            "'application_name', :application_name, true)"
        ),
        {"application_name": name},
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


def test_postgres_cancellation_wins_over_concurrent_approval(
    postgres_billing_action_app,
):
    app, tracked_user_ids = postgres_billing_action_app
    user_id, _email = _seed_user(app, tracked_user_ids)
    with app.app_context():
        action = UserAction(
            user_id=user_id,
            action_type="HIGH_IMPACT_ACTION",
            approval_status="PROPOSED",
            audit_trail=[],
        )
        db.session.add(action)
        db.session.commit()
        action_id = action.id

    cancellation_locked = Event()
    release_cancellation = Event()
    approval_name = f"phase116-action-approval-{uuid4().hex}"

    def cancel():
        with app.app_context():
            try:
                User.query.filter_by(id=user_id).with_for_update().one()
                UserAction.query.filter_by(
                    id=action_id,
                    user_id=user_id,
                ).with_for_update().one()
                cancellation_locked.set()
                assert release_cancellation.wait(timeout=10)
                return UserActionService().cancel_action(
                    action_id,
                    user_id,
                    "concurrent cancellation",
                ).approval_status
            finally:
                db.session.remove()

    def approve():
        with app.app_context():
            try:
                _set_application_name(approval_name)
                try:
                    UserActionService().approve_action(
                        action_id,
                        user_id,
                    )
                except ValueError as exc:
                    return str(exc)
                return "approved"
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        cancelled = executor.submit(cancel)
        assert cancellation_locked.wait(timeout=10)
        approved = executor.submit(approve)
        try:
            _assert_database_lock_wait(app, approval_name)
        finally:
            release_cancellation.set()

        assert cancelled.result(timeout=10) == "CANCELLED"
        assert "Cannot approve action in state CANCELLED" in approved.result(
            timeout=10
        )

    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == "CANCELLED"
        assert [
            entry["event"]
            for entry in action.audit_trail
            if entry.get("event") in {"APPROVED", "CANCELLED"}
        ] == ["CANCELLED"]


def test_postgres_deletion_wins_before_checkout_reservation_or_email_disclosure(
    postgres_billing_action_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_billing_action_app
    user_id, _email = _seed_user(app, tracked_user_ids)
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_valid")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_valid")
    monkeypatch.setenv(
        "PUBLIC_BASE_URL",
        "https://changepreneurship.example",
    )
    monkeypatch.delenv("OPERATOR_SAFETY_STOP", raising=False)
    provider_calls = []

    class FakeStripeClient:
        def __init__(self, _api_key, *, stripe_version):
            assert stripe_version == "2026-02-25.clover"
            def create(params=None, options=None):
                provider_calls.append((params, options))
                return {
                    "id": "cs_should_not_be_created",
                    "url": "https://checkout.stripe.test/should-not-be-created",
                }

            self.v1 = SimpleNamespace(
                checkout=SimpleNamespace(
                    sessions=SimpleNamespace(create=create),
                ),
            )

    fake_stripe = SimpleNamespace(StripeClient=FakeStripeClient)
    monkeypatch.setattr(
        StripeCheckoutService,
        "_stripe",
        staticmethod(lambda: fake_stripe),
    )

    deletion_locked = Event()
    release_deletion = Event()
    checkout_name = f"phase116-checkout-{uuid4().hex}"

    def delete_account():
        with app.app_context():
            try:
                User.query.filter_by(id=user_id).with_for_update().one()
                deletion_locked.set()
                assert release_deletion.wait(timeout=10)
                return DataPrivacyService().delete_account(user_id, str(uuid4()))
            finally:
                db.session.remove()

    def create_checkout():
        with app.app_context():
            try:
                # Authentication commonly leaves this instance in the identity
                # map before a competing deletion commits.
                assert db.session.get(User, user_id).password_hash == "hashed"
                _set_application_name(checkout_name)
                try:
                    StripeCheckoutService.create_session(
                        user_id, StripeCheckoutService.MIN_CREDITS
                    )
                except StripeCheckoutError as exc:
                    return str(exc)
                return "created"
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        deleted = executor.submit(delete_account)
        assert deletion_locked.wait(timeout=10)
        checkout = executor.submit(create_checkout)
        try:
            _assert_database_lock_wait(app, checkout_name)
        finally:
            release_deletion.set()

        assert deleted.result(timeout=20)["is_complete"] is True
        assert checkout.result(timeout=10) == (
            "Checkout owner is no longer active"
        )

    assert provider_calls == []
    with app.app_context():
        assert db.session.get(User, user_id).password_hash == "DELETED"
        assert CreditCheckoutIntent.query.filter_by(user_id=user_id).count() == 0


def test_postgres_concurrent_checkout_requests_create_one_active_obligation(
    postgres_billing_action_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_billing_action_app
    user_id, _email = _seed_user(app, tracked_user_ids)
    credits = StripeCheckoutService.MIN_CREDITS
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_valid")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_valid")
    monkeypatch.setenv(
        "PUBLIC_BASE_URL",
        "https://changepreneurship.example",
    )
    monkeypatch.delenv("OPERATOR_SAFETY_STOP", raising=False)
    provider_entered = Event()
    release_provider = Event()
    provider_calls = []

    class FakeStripeClient:
        def __init__(self, _api_key, *, stripe_version):
            assert stripe_version == "2026-02-25.clover"
            def create(params=None, options=None):
                provider_calls.append((params, options))
                provider_entered.set()
                assert release_provider.wait(timeout=10)
                return {
                    "id": "cs_single_concurrent_checkout",
                    "url": (
                        "https://checkout.stripe.test/"
                        "single-concurrent-checkout"
                    ),
                }

            self.v1 = SimpleNamespace(
                checkout=SimpleNamespace(
                    sessions=SimpleNamespace(create=create),
                ),
            )

    fake_stripe = SimpleNamespace(StripeClient=FakeStripeClient)
    monkeypatch.setattr(
        StripeCheckoutService,
        "_stripe",
        staticmethod(lambda: fake_stripe),
    )
    second_name = f"phase116-second-checkout-{uuid4().hex}"

    def create_checkout(application_name=None):
        with app.app_context():
            try:
                if application_name:
                    _set_application_name(application_name)
                try:
                    checkout = StripeCheckoutService.create_session(
                        user_id,
                        credits,
                    )
                except StripeCheckoutConflictError as exc:
                    return "conflict", str(exc)
                return "created", checkout["id"]
            finally:
                db.session.remove()

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(create_checkout)
        assert provider_entered.wait(timeout=10)
        second = executor.submit(create_checkout, second_name)
        try:
            _assert_database_lock_wait(app, second_name)
        finally:
            release_provider.set()

        assert first.result(timeout=20) == (
            "created",
            "cs_single_concurrent_checkout",
        )
        assert second.result(timeout=20) == (
            "conflict",
            "A credit checkout is already in progress",
        )

    assert len(provider_calls) == 1
    with app.app_context():
        intent = CreditCheckoutIntent.query.filter_by(user_id=user_id).one()
        assert intent.credits == credits
        assert intent.status == CHECKOUT_STATUS_OPEN
        assert intent.provider_session_id == "cs_single_concurrent_checkout"


def test_postgres_sandbox_contact_holds_owner_fence_against_deletion(
    postgres_billing_action_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_billing_action_app
    user_id, _email = _seed_user(app, tracked_user_ids)
    monkeypatch.setenv(
        "SANDBOX_WEBHOOK_SECRET",
        "phase116-sandbox-boundary-secret-value",
    )
    monkeypatch.delenv("OPERATOR_SAFETY_STOP", raising=False)
    with app.app_context():
        action = UserAction(
            user_id=user_id,
            action_type="SANDBOX_OUTREACH",
            action_data={"message": "Already-authorized provider contact"},
            approval_status="EXECUTING",
        )
        db.session.add(action)
        db.session.commit()
        action_id = action.id

    provider_entered = Event()
    release_provider = Event()
    deletion_name = f"phase116-sandbox-delete-{uuid4().hex}"
    provider_calls = []

    def contacted_provider(*_args, **_kwargs):
        provider_calls.append(action_id)
        provider_entered.set()
        assert release_provider.wait(timeout=10)
        raise requests.exceptions.Timeout("response unavailable")

    monkeypatch.setattr(
        "src.services.sandbox_webhook_executor.requests.post",
        contacted_provider,
    )

    def execute():
        with app.app_context():
            try:
                action = db.session.get(UserAction, action_id)
                with pytest.raises(
                    RuntimeError,
                    match="Sandbox executor failed \\(Timeout\\)",
                ):
                    SandboxWebhookExecutor().execute(action, user_id)
                return "provider-finished"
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
        dispatched = executor.submit(execute)
        assert provider_entered.wait(timeout=10)
        deleted = executor.submit(delete_account)
        try:
            _assert_database_lock_wait(app, deletion_name)
        finally:
            release_provider.set()

        assert dispatched.result(timeout=10) == "provider-finished"
        assert deleted.result(timeout=20)["is_complete"] is True

    assert provider_calls == [action_id]
    with app.app_context():
        assert db.session.get(User, user_id).password_hash == "DELETED"
        assert UserAction.query.filter_by(id=action_id).count() == 0
        assert SandboxExecutionLog.query.filter_by(
            action_id=action_id,
        ).count() == 0


def test_postgres_sandbox_loopback_receiver_completes_without_lock_cycle(
    postgres_billing_action_app,
    monkeypatch,
):
    app, tracked_user_ids = postgres_billing_action_app
    app.config["RATELIMIT_ENABLED"] = False
    app.register_blueprint(sandbox_bp, url_prefix="/api/v1")
    user_id, _email = _seed_user(app, tracked_user_ids)
    monkeypatch.setenv(
        "SANDBOX_WEBHOOK_SECRET",
        "phase116-sandbox-boundary-secret-value",
    )
    monkeypatch.delenv("OPERATOR_SAFETY_STOP", raising=False)
    with app.app_context():
        action = UserAction(
            user_id=user_id,
            action_type="SANDBOX_OUTREACH",
            action_data={"message": "Commit through the real receiver"},
            approval_status="EXECUTING",
        )
        db.session.add(action)
        db.session.commit()
        action_id = action.id

    def receive_in_separate_session(_url, *, data, headers, timeout):
        def post_to_receiver():
            with app.test_client() as client:
                response = client.post(
                    "/api/v1/sandbox/receive",
                    data=data,
                    headers=headers,
                )
                return (
                    response.status_code,
                    response.get_json(),
                    response.get_data(as_text=True),
                )

        with ThreadPoolExecutor(max_workers=1) as executor:
            status_code, response_json, response_text = executor.submit(
                post_to_receiver
            ).result(timeout=min(timeout, 5))
        return SimpleNamespace(
            status_code=status_code,
            json=lambda: response_json,
            text=response_text,
        )

    monkeypatch.setattr(
        "src.services.sandbox_webhook_executor.requests.post",
        receive_in_separate_session,
    )

    with app.app_context():
        action = db.session.get(UserAction, action_id)
        result = SandboxWebhookExecutor().execute(action, user_id)
        assert result["external_receipt_id"]
        assert result["external_request_id"]

        log = SandboxExecutionLog.query.filter_by(
            action_id=action_id,
        ).one()
        receipt = SandboxReceipt.query.filter_by(
            request_id=result["external_request_id"],
        ).one()
        assert log.status == "DELIVERED"
        assert log.external_receipt_id == receipt.receipt_id
