"""Safety boundary for deterministic test data."""
import os


def non_production_test_helpers_enabled() -> bool:
    environment = os.getenv("FLASK_ENV", "").strip().lower()
    helpers_enabled = os.getenv("ENABLE_TEST_HELPERS", "false").strip().lower() in {
        "1", "true", "yes"
    }
    return environment in {"development", "testing"} and helpers_enabled


def require_non_production_test_helpers() -> None:
    if not non_production_test_helpers_enabled():
        raise RuntimeError(
            "Test fixtures require ENABLE_TEST_HELPERS=true in an explicit development or testing environment."
        )
