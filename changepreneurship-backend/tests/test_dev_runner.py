from pathlib import Path


def test_dev_runner_does_not_log_database_url_value():
    source = (Path(__file__).resolve().parents[1] / 'run_dev.py').read_text(encoding='utf-8')

    assert "DATABASE_URL configured:" in source
    assert "DATABASE_URL: {os.getenv" not in source
