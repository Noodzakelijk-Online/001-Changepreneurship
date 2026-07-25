from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_restore_runbook_requires_an_isolated_database_target():
    runbook = (ROOT / 'docs' / 'OPERATOR_RUNBOOK.md').read_text(encoding='utf-8')

    assert 'POSTGRES_RESTORE_DATABASE' in runbook
    assert 'test "$POSTGRES_RESTORE_DATABASE" != "$POSTGRES_DB"' in runbook
    assert 'pg_restore --clean --if-exists --no-owner' in runbook
    assert 'developer machine or a shared test environment' in runbook
