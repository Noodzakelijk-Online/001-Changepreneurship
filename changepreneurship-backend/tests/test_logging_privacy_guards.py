import logging
from datetime import datetime
from pathlib import Path

import pytest

from src.models.assessment import User, db
from src.models.notification import NotificationReminder
from src.routes import dashboard as dashboard_routes
from src.services import ai_consensus
from src.services.ai_consensus import AIConsensusService
from src.services.notification_reminder_worker import NotificationReminderWorker
from src.services.notification_service import NotificationService
from src.utils.llm_cache import LLMCache


BACKEND_ROOT = Path(__file__).resolve().parents[1]
FAILURE_OUTPUT_FILES = (
    "migrate_upgrade.py",
    "wait_for_db.py",
    "seed_database.py",
    "seed_demo.py",
    "src/routes/analytics.py",
    "src/routes/assessment.py",
    "src/routes/dashboard.py",
    "src/routes/data_import.py",
    "src/routes/phase1.py",
    "src/routes/phase3.py",
    "src/services/assessment_to_canonical_artifact_sync.py",
    "src/services/dashboard_service.py",
    "src/services/ai_recommendations_service.py",
    "src/services/ai_consensus.py",
    "src/services/auth_service.py",
    "src/services/complete_user_generator.py",
    "src/services/data_privacy_service.py",
    "src/services/notification_reminder_worker.py",
    "src/services/notification_service.py",
    "src/services/principles_service.py",
    "src/services/test_data_generator.py",
    "src/utils/auth.py",
    "src/utils/llm_cache.py",
    "src/utils/llm_audit_logger.py",
    "src/utils/redis_client.py",
)


@pytest.mark.parametrize("relative_path", FAILURE_OUTPUT_FILES)
def test_failure_output_does_not_expose_exception_details(relative_path):
    source = (BACKEND_ROOT / relative_path).read_text(encoding="utf-8")

    assert "traceback.print_exc" not in source
    assert "logger.exception" not in source
    assert "exc_info=True" not in source
    assert "{e}" not in source
    assert "{exc}" not in source
    assert "str(e)" not in source
    assert "str(exc)" not in source


def test_fixture_scripts_do_not_print_passwords():
    for relative_path in ("seed_database.py", "seed_demo.py"):
        source = (BACKEND_ROOT / relative_path).read_text(encoding="utf-8")
        assert "Password:" not in source


def test_llm_cache_failure_keeps_fallback_without_logging_private_details(
    monkeypatch,
    caplog,
    capsys,
):
    class FailingRedis:
        def get(self, _key):
            raise RuntimeError("private-founder-detail")

    monkeypatch.setenv("LLM_CACHE_ENABLED", "false")
    cache = LLMCache()
    cache.enabled = True
    cache.redis_client = FailingRedis()

    with caplog.at_level(logging.WARNING, logger="src.utils.llm_cache"):
        result = cache.get("provider", "model", "private prompt")

    assert result is None
    assert "RuntimeError" in caplog.text
    assert "private-founder-detail" not in caplog.text
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_ai_consensus_failure_logs_provider_and_type_without_private_details(
    monkeypatch,
    caplog,
):
    class FailingClient:
        def __init__(self, **_kwargs):
            raise RuntimeError("private-provider-detail")

    monkeypatch.setattr(ai_consensus, "LLMClient", FailingClient)
    with caplog.at_level(logging.WARNING, logger="src.services.ai_consensus"):
        result = AIConsensusService()._query("mock-provider", "private prompt")

    assert result is None
    assert "mock-provider" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "private-provider-detail" not in caplog.text


def test_notification_failure_logs_keep_context_without_private_details(
    app,
    monkeypatch,
    caplog,
):
    def fail_emit(*_args, **_kwargs):
        raise RuntimeError("private-notification-detail")

    monkeypatch.setattr(NotificationService, "emit", fail_emit)
    with app.app_context(), caplog.at_level(
        logging.WARNING,
        logger="src.services.notification_service",
    ):
        result = NotificationService.emit_safely(42, kind="TEST", title="Test")

    assert result == (None, False)
    assert "user_id=42" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "private-notification-detail" not in caplog.text


def test_reminder_failure_persists_only_exception_type(app, caplog):
    failure_time = datetime(2026, 1, 1, 12, 0, 0)
    with app.app_context():
        user = User(
            username="logging-privacy-reminder",
            email="logging-privacy-reminder@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        reminder = NotificationReminder(
            user_id=user.id,
            title="Privacy-safe retry",
            due_at=failure_time,
            status="PROCESSING",
            claim_token="logging-privacy-claim",
        )
        db.session.add(reminder)
        db.session.commit()

        with caplog.at_level(
            logging.WARNING,
            logger="src.services.notification_reminder_worker",
        ):
            result = NotificationReminderWorker._record_failure(
                reminder.id,
                "logging-privacy-claim",
                failure_time,
                RuntimeError("private-reminder-detail"),
            )

        persisted = db.session.get(NotificationReminder, reminder.id)
        assert result == "retried"
        assert persisted.last_error == "RuntimeError"

    assert "RuntimeError" in caplog.text
    assert "private-reminder-detail" not in caplog.text


def test_dashboard_error_response_and_log_hide_exception_details(
    client,
    monkeypatch,
    caplog,
):
    def fail_dashboard(_user_id):
        raise RuntimeError("private-dashboard-detail")

    monkeypatch.setattr(
        dashboard_routes.dashboard_service,
        "_generate_fallback_data",
        fail_dashboard,
    )
    with caplog.at_level(logging.ERROR):
        response = client.get("/api/dashboard/health")

    assert response.status_code == 500
    assert response.get_json()["error"] == "Dashboard health check failed"
    assert "RuntimeError" in caplog.text
    assert "private-dashboard-detail" not in caplog.text
