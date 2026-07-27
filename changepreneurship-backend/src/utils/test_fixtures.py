"""Safety boundary for deterministic test data."""
import os


def require_non_production_test_helpers() -> None:
    environment = os.getenv("FLASK_ENV", "").strip().lower()
    helpers_enabled = os.getenv("ENABLE_TEST_HELPERS", "false").strip().lower() in {
        "1", "true", "yes"
    }
    if environment not in {"development", "testing"} or not helpers_enabled:
        raise RuntimeError(
            "Test fixtures require ENABLE_TEST_HELPERS=true in an explicit development or testing environment."
        )
