import os
import subprocess
import sys


def test_production_rejects_enabled_test_helpers():
    env = os.environ.copy()
    env["FLASK_ENV"] = "production"
    env["ENABLE_TEST_HELPERS"] = "true"
    env["SECRET_KEY"] = "test-only-secret-key"
    env["ALLOWED_ORIGINS"] = "https://example.com"

    result = subprocess.run(
        [sys.executable, "-c", "import src.main"],
        cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), "..")),
        env=env,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )

    assert result.returncode != 0
    assert "ENABLE_TEST_HELPERS must not be enabled" in (result.stderr + result.stdout)
