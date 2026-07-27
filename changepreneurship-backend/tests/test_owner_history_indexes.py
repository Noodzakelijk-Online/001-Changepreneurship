from pathlib import Path

from sqlalchemy import inspect

from src.models.assessment import db


def test_owner_history_indexes_cover_paginated_owner_queries(app):
    with app.app_context():
        inspector = inspect(db.engine)
        assert 'ix_user_action_user_proposed_at' in {index['name'] for index in inspector.get_indexes('user_action')}
        assert 'ix_evidence_ledger_entry_user_created_at' in {index['name'] for index in inspector.get_indexes('evidence_ledger_entry')}
        assumption_indexes = {index['name'] for index in inspector.get_indexes('assumption_record')}
        assert 'ix_assumption_record_user_venture_updated_at' in assumption_indexes

    migration = Path(__file__).parents[1] / 'migrations' / 'versions' / '20260723_01_owner_history_indexes.py'
    assert "('ix_assumption_record_user_updated_at', 'assumption_record', ['user_id', 'updated_at'])" in migration.read_text(encoding='utf-8')
