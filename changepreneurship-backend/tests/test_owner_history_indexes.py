import runpy
from pathlib import Path

from sqlalchemy import inspect

from src.models.assessment import db


def test_owner_history_indexes_cover_paginated_owner_queries(app):
    expected_assumption_indexes = {
        'ix_assumption_record_user_venture_updated_at': (
            'user_id',
            'venture_id',
            'updated_at',
        ),
        'ix_assumption_record_user_updated_at': ('user_id', 'updated_at'),
    }

    with app.app_context():
        inspector = inspect(db.engine)
        assert 'ix_user_action_user_proposed_at' in {index['name'] for index in inspector.get_indexes('user_action')}
        assert 'ix_evidence_ledger_entry_user_created_at' in {index['name'] for index in inspector.get_indexes('evidence_ledger_entry')}
        assumption_indexes = {
            index['name']: tuple(index['column_names'])
            for index in inspector.get_indexes('assumption_record')
        }
        assert expected_assumption_indexes.items() <= assumption_indexes.items()

    migration = Path(__file__).parents[1] / 'migrations' / 'versions' / '20260723_01_owner_history_indexes.py'
    migration_indexes = {
        name: tuple(columns)
        for name, table_name, columns in runpy.run_path(str(migration))['_INDEXES']
        if table_name == 'assumption_record'
    }
    assert migration_indexes == expected_assumption_indexes
