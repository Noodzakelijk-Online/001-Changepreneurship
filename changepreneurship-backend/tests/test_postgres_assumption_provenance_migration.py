from datetime import datetime
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from tests.postgres_runtime import require_disposable_postgres_runtime_url
from tests.test_assumption_provenance_migration import _legacy_schema, _migration


def test_postgres_populated_provenance_upgrade_downgrade_reupgrade_is_stable():
    database_url = require_disposable_postgres_runtime_url()
    engine = sa.create_engine(database_url)
    schema = f"assumption_provenance_{uuid4().hex}"
    quoted_schema = engine.dialect.identifier_preparer.quote(schema)
    metadata = sa.MetaData()
    venture, evidence, assumption = _legacy_schema(metadata)
    legacy_venture_assumptions = [{
        "claim": "Direct evidence supports demand",
        "assumption_type": "VERIFIED_FACT",
        "status": "VALIDATED",
        "evidence_ids": [10, 11, 999],
        "tested": True,
    }, {
        "id": "a2",
        "claim": "Current solutions are insufficient for this use case.",
        "type": "AI_RESEARCH",
    }, {
        "claim": "Founder-entered external validation",
        "assumption_type": "VERIFIED_FACT",
        "status": "VALIDATED",
        "evidence_ids": [12],
        "tested": True,
    }]
    legacy_evidence = ({
        "id": 10,
        "user_id": 1,
        "venture_id": 1,
        "strength": "DIRECT",
        "externally_validated": False,
        "validated_by": None,
        "stale_at": datetime(2099, 1, 1),
    }, {
        "id": 11,
        "user_id": 2,
        "venture_id": 2,
        "strength": "BEHAVIORAL",
        "externally_validated": False,
        "validated_by": None,
        "stale_at": None,
    }, {
        "id": 12,
        "user_id": 1,
        "venture_id": 1,
        "strength": "OPINION",
        "externally_validated": True,
        "validated_by": "Founder-entered reviewer",
        "stale_at": None,
    })
    legacy_assumptions = ({
        "id": 1,
        "user_id": 1,
        "venture_id": 1,
        "phase": 2,
        "assumption_text": "Current solutions are insufficient for this use case.",
        "assumption_type": "AI_RESEARCH",
        "status": "UNTESTED",
        "evidence_ids": [],
        "source_action_id": None,
        "source_version": None,
    }, {
        "id": 2,
        "user_id": 1,
        "venture_id": 1,
        "phase": 3,
        "assumption_text": "Direct evidence supports demand",
        "assumption_type": "VERIFIED_FACT",
        "status": "VALIDATED",
        "evidence_ids": [10, 11, 999],
        "source_action_id": None,
        "source_version": None,
    }, {
        "id": 3,
        "user_id": 1,
        "venture_id": 1,
        "phase": 5,
        "assumption_text": "Founder action outcome",
        "assumption_type": "BELIEF",
        "status": "TESTED",
        "evidence_ids": [],
        "source_action_id": 77,
        "source_version": None,
    }, {
        "id": 4,
        "user_id": 1,
        "venture_id": 1,
        "phase": 4,
        "assumption_text": "Founder-entered external validation",
        "assumption_type": "VERIFIED_FACT",
        "status": "VALIDATED",
        "evidence_ids": [12],
        "source_action_id": None,
        "source_version": None,
    })
    expected_assumptions = [
        dict(legacy_assumptions[0], assumption_type="HYPOTHESIS", provenance="TEMPLATE"),
        dict(
            legacy_assumptions[1],
            assumption_type="STRONG_VALIDATION",
            evidence_ids=[10],
            provenance="EVIDENCE",
        ),
        dict(
            legacy_assumptions[2],
            assumption_type="USER_BELIEF",
            provenance="ACTION_OUTCOME",
        ),
        dict(
            legacy_assumptions[3],
            provenance="EVIDENCE",
        ),
    ]
    expected_venture_assumptions = [{
        "claim": "Direct evidence supports demand",
        "assumption_type": "STRONG_VALIDATION",
        "status": "VALIDATED",
        "evidence_ids": [10],
        "tested": True,
        "provenance": "EVIDENCE",
    }, {
        "id": "a2",
        "claim": "Current solutions are insufficient for this use case.",
        "assumption_type": "HYPOTHESIS",
        "provenance": "TEMPLATE",
        "tested": False,
    }, {
        "claim": "Founder-entered external validation",
        "assumption_type": "VERIFIED_FACT",
        "status": "VALIDATED",
        "evidence_ids": [12],
        "tested": True,
        "provenance": "EVIDENCE",
    }]
    expected_evidence = [dict(row) for row in legacy_evidence]
    expected_snapshot = {
        "assumption_record": expected_assumptions,
        "evidence_ledger_entry": expected_evidence,
        "venture_record": [{
            "id": 1,
            "user_id": 1,
            "assumptions": expected_venture_assumptions,
        }],
    }

    def use_schema(connection):
        connection.exec_driver_sql(
            f"SET LOCAL search_path TO {quoted_schema}"
        )

    def run_migration(connection, direction):
        migration = _migration()
        migration.op = Operations(MigrationContext.configure(connection))
        getattr(migration, direction)()

    def rows(connection, table_name):
        table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
        return [
            dict(row)
            for row in connection.execute(
                sa.select(table).order_by(table.c.id)
            ).mappings()
        ]

    def database_snapshot(connection):
        return {
            table_name: rows(connection, table_name)
            for table_name in (
                "assumption_record",
                "evidence_ledger_entry",
                "venture_record",
            )
        }

    def schema_signature(connection):
        inspector = sa.inspect(connection)

        def sorted_signature(items):
            return tuple(sorted(items, key=repr))

        def table_signature(table_name):
            primary_key = inspector.get_pk_constraint(table_name)
            return (
                tuple(
                    (
                        column["name"],
                        str(column["type"]),
                        column["nullable"],
                        column.get("default"),
                    )
                    for column in inspector.get_columns(table_name)
                ),
                (
                    primary_key.get("name"),
                    tuple(primary_key.get("constrained_columns") or ()),
                ),
                sorted_signature(
                    (
                        constraint.get("name"),
                        tuple(constraint.get("column_names") or ()),
                    )
                    for constraint in inspector.get_unique_constraints(
                        table_name
                    )
                ),
                sorted_signature(
                    (
                        constraint.get("name"),
                        " ".join((constraint.get("sqltext") or "").split()),
                    )
                    for constraint in inspector.get_check_constraints(
                        table_name
                    )
                ),
                sorted_signature(
                    (
                        constraint.get("name"),
                        tuple(constraint.get("constrained_columns") or ()),
                        constraint.get("referred_schema"),
                        constraint.get("referred_table"),
                        tuple(constraint.get("referred_columns") or ()),
                        tuple(sorted((constraint.get("options") or {}).items())),
                    )
                    for constraint in inspector.get_foreign_keys(table_name)
                ),
                sorted_signature(
                    (
                        index.get("name"),
                        bool(index.get("unique")),
                        tuple(index.get("column_names") or ()),
                    )
                    for index in inspector.get_indexes(table_name)
                ),
            )

        return tuple(
            (table_name, table_signature(table_name))
            for table_name in (
                "assumption_record",
                "evidence_ledger_entry",
                "venture_record",
            )
        )

    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f"CREATE SCHEMA {quoted_schema}")
            use_schema(connection)
            metadata.create_all(connection)
            connection.execute(venture.insert(), {
                "id": 1,
                "user_id": 1,
                "assumptions": legacy_venture_assumptions,
            })
            connection.execute(evidence.insert(), legacy_evidence)
            connection.execute(assumption.insert(), legacy_assumptions)
            legacy_schema = schema_signature(connection)

        with engine.begin() as connection:
            use_schema(connection)
            run_migration(connection, "upgrade")

        with engine.begin() as connection:
            use_schema(connection)
            assert database_snapshot(connection) == expected_snapshot
            upgraded_schema = schema_signature(connection)

        with engine.begin() as connection:
            use_schema(connection)
            connection.execute(venture.update().values(assumptions=[]))
            with pytest.raises(
                RuntimeError,
                match="assumption rows exist",
            ):
                run_migration(connection, "downgrade")
            assert rows(connection, "assumption_record") == expected_assumptions
            assert rows(connection, "evidence_ledger_entry") == expected_evidence
            assert schema_signature(connection) == upgraded_schema

        with engine.begin() as connection:
            use_schema(connection)
            connection.execute(sa.delete(assumption))
            connection.execute(
                venture.update().values(
                    assumptions=expected_venture_assumptions
                )
            )
            with pytest.raises(
                RuntimeError,
                match="venture assumptions exist",
            ):
                run_migration(connection, "downgrade")
            assert rows(connection, "assumption_record") == []
            assert rows(connection, "venture_record")[0][
                "assumptions"
            ] == expected_venture_assumptions
            assert schema_signature(connection) == upgraded_schema

        with engine.begin() as connection:
            use_schema(connection)
            connection.execute(venture.update().values(assumptions=[]))
            run_migration(connection, "downgrade")

        with engine.begin() as connection:
            use_schema(connection)
            assert schema_signature(connection) == legacy_schema
            assert rows(connection, "assumption_record") == []
            assert rows(connection, "venture_record")[0]["assumptions"] == []
            assert rows(connection, "evidence_ledger_entry") == expected_evidence
            connection.execute(assumption.insert(), legacy_assumptions)
            connection.execute(
                venture.update().values(
                    assumptions=legacy_venture_assumptions
                )
            )
            connection.execute(
                evidence.update()
                .where(evidence.c.id == 12)
                .values(
                    externally_validated=True,
                    validated_by="Founder-entered reviewer",
                )
            )

        with engine.begin() as connection:
            use_schema(connection)
            run_migration(connection, "upgrade")

        with engine.begin() as connection:
            use_schema(connection)
            assert database_snapshot(connection) == expected_snapshot
            assert schema_signature(connection) == upgraded_schema
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                f"DROP SCHEMA IF EXISTS {quoted_schema} CASCADE"
            )
        engine.dispose()
