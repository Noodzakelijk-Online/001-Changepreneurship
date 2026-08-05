from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


_ALLOWED_TYPES = (
    "HYPOTHESIS",
    "USER_BELIEF",
    "AI_RESEARCH",
    "DESK_RESEARCH",
    "PROFESSIONAL_OPINION",
    "WEAK_SIGNAL",
    "PARTIAL_VALIDATION",
    "STRONG_VALIDATION",
    "BEHAVIORAL_EVIDENCE",
    "VERIFIED_FACT",
)
_ALLOWED_STATUSES = ("UNTESTED", "TESTED", "VALIDATED", "INVALIDATED")
_ALLOWED_PROVENANCES = (
    "USER",
    "TEMPLATE",
    "SYSTEM_RULE",
    "ACTION_OUTCOME",
    "EVIDENCE",
    "AI_PROVIDER",
    "LEGACY_UNKNOWN",
)
_WEAK_EVIDENCE_TRUTH = (
    "(assumption_type NOT IN ('BEHAVIORAL_EVIDENCE', 'DESK_RESEARCH', "
    "'PARTIAL_VALIDATION', 'PROFESSIONAL_OPINION', 'STRONG_VALIDATION', "
    "'VERIFIED_FACT', 'WEAK_SIGNAL') AND provenance <> 'EVIDENCE') OR "
    "(provenance = 'EVIDENCE' AND json_array_length(evidence_ids) > 0)"
)


def _migration():
    path = Path(__file__).parents[1] / "migrations" / "versions" / (
        "20260801_04_assumption_provenance_forward.py"
    )
    spec = spec_from_file_location(path.stem, path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def _old_revision_schema(metadata):
    venture = sa.Table(
        "venture_record",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("assumptions", sa.JSON, nullable=False),
    )
    evidence = sa.Table(
        "evidence_ledger_entry",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("venture_id", sa.Integer),
        sa.Column(
            "evidence_type",
            sa.String(50),
            nullable=False,
            server_default="customer_interview",
        ),
        sa.Column("strength", sa.String(20), nullable=False),
        sa.Column("collected_at", sa.Date),
        sa.Column("externally_validated", sa.Boolean, nullable=False),
        sa.Column("validated_by", sa.String(200)),
        sa.Column("stale_at", sa.DateTime),
        sa.Column(
            "created_at",
            sa.DateTime,
            nullable=False,
            server_default=sa.func.current_timestamp(),
        ),
    )
    assumption = sa.Table(
        "assumption_record",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("venture_id", sa.Integer),
        sa.Column("phase", sa.Integer),
        sa.Column("assumption_text", sa.Text, nullable=False),
        sa.Column(
            "assumption_type",
            sa.String(50),
            nullable=False,
            server_default="HYPOTHESIS",
        ),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("evidence_ids", sa.JSON, nullable=False),
        sa.Column(
            "provenance",
            sa.String(30),
            nullable=False,
            server_default="LEGACY_UNKNOWN",
        ),
        sa.Column("source_action_id", sa.Integer),
        sa.Column("source_version", sa.String(100)),
        sa.CheckConstraint(
            "assumption_type IN (" + ", ".join(
                f"'{value}'" for value in _ALLOWED_TYPES
            ) + ")",
            name="ck_assumption_record_type",
        ),
        sa.CheckConstraint(
            "status IN (" + ", ".join(
                f"'{value}'" for value in _ALLOWED_STATUSES
            ) + ")",
            name="ck_assumption_record_status",
        ),
        sa.CheckConstraint(
            "provenance IN (" + ", ".join(
                f"'{value}'" for value in _ALLOWED_PROVENANCES
            ) + ")",
            name="ck_assumption_record_provenance",
        ),
        sa.CheckConstraint(
            "assumption_type <> 'AI_RESEARCH' OR provenance = 'AI_PROVIDER'",
            name="ck_assumption_record_ai_provenance",
        ),
    )
    return venture, evidence, assumption


def _snapshot(connection):
    result = {}
    for table_name in (
        "venture_record",
        "evidence_ledger_entry",
        "assumption_record",
    ):
        table = sa.Table(table_name, sa.MetaData(), autoload_with=connection)
        result[table_name] = [
            dict(row)
            for row in connection.execute(
                sa.select(table).order_by(table.c.id)
            ).mappings()
        ]
    return result


def test_forward_revision_repairs_old_revision_and_is_idempotent():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    venture, evidence, assumption = _old_revision_schema(metadata)
    fresh_at = datetime.utcnow() + timedelta(days=1)

    with engine.begin() as connection:
        metadata.create_all(connection)
        connection.execute(evidence.insert(), ({
            "id": 10,
            "user_id": 1,
            "venture_id": 1,
            "strength": "DIRECT",
            "externally_validated": False,
            "validated_by": None,
            "stale_at": fresh_at,
        }, {
            "id": 11,
            "user_id": 1,
            "venture_id": 1,
            "strength": "OPINION",
            "externally_validated": True,
            "validated_by": "Founder-entered reviewer",
            "stale_at": None,
        }, {
            "id": 12,
            "user_id": 2,
            "venture_id": 2,
            "strength": "BEHAVIORAL",
            "externally_validated": False,
            "validated_by": None,
            "stale_at": None,
        }))
        connection.execute(assumption.insert(), ({
            "id": 1,
            "user_id": 1,
            "venture_id": 1,
            "phase": 3,
            "assumption_text": "Founder-asserted external validation",
            "assumption_type": "VERIFIED_FACT",
            "status": "VALIDATED",
            "evidence_ids": [11],
            "provenance": "EVIDENCE",
        }, {
            "id": 2,
            "user_id": 1,
            "venture_id": 1,
            "phase": 3,
            "assumption_text": "Direct evidence supports demand",
            "assumption_type": "VERIFIED_FACT",
            "status": "VALIDATED",
            "evidence_ids": [10, 12],
            "provenance": "EVIDENCE",
        }, {
            "id": 3,
            "user_id": 1,
            "venture_id": 1,
            "phase": 3,
            "assumption_text": "Provider research",
            "assumption_type": "AI_RESEARCH",
            "status": "UNTESTED",
            "evidence_ids": [],
            "provenance": "AI_PROVIDER",
        }, {
            "id": 4,
            "user_id": 1,
            "venture_id": 1,
            "phase": 3,
            "assumption_text": "Founder confidence claim",
            "assumption_type": "STRONG_VALIDATION",
            "status": "VALIDATED",
            "evidence_ids": [],
            "provenance": "USER",
        }, {
            "id": 5,
            "user_id": 1,
            "venture_id": 1,
            "phase": 3,
            "assumption_text": "Legacy founder hypothesis with linked evidence",
            "assumption_type": "HYPOTHESIS",
            "status": "TESTED",
            "evidence_ids": [10],
            "provenance": "USER",
        }, {
            "id": 6,
            "user_id": 1,
            "venture_id": 1,
            "phase": 3,
            "assumption_text": "Legacy provider research with linked evidence",
            "assumption_type": "AI_RESEARCH",
            "status": "UNTESTED",
            "evidence_ids": [10],
            "provenance": "AI_PROVIDER",
        }))
        connection.execute(venture.insert(), {
            "id": 1,
            "user_id": 1,
            "assumptions": [{
                "claim": "Founder-asserted external validation",
                "assumption_type": "VERIFIED_FACT",
                "status": "VALIDATED",
                "evidence_ids": [11],
                "tested": True,
                "provenance": "EVIDENCE",
            }, {
                "claim": "Provider research",
                "assumption_type": "AI_RESEARCH",
                "provenance": "AI_PROVIDER",
            }, {
                "claim": "Founder confidence claim",
                "assumption_type": "STRONG_VALIDATION",
                "status": "VALIDATED",
                "evidence_ids": [],
                "provenance": "USER",
            }, {
                "claim": "Legacy founder hypothesis with linked evidence",
                "assumption_type": "HYPOTHESIS",
                "status": "TESTED",
                "evidence_ids": [10],
                "provenance": "USER",
            }, {
                "claim": "Legacy provider research with linked evidence",
                "assumption_type": "AI_RESEARCH",
                "status": "UNTESTED",
                "evidence_ids": [10],
                "provenance": "AI_PROVIDER",
            }],
        })

        migration = _migration()
        assert migration.revision == "assumption_provenance_forward"
        assert migration.down_revision == "assumption_provenance_truth"
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()

        first_snapshot = _snapshot(connection)
        assumption_rows = first_snapshot["assumption_record"]
        assert (
            assumption_rows[0]["assumption_type"],
            assumption_rows[0]["status"],
            assumption_rows[0]["provenance"],
        ) == ("WEAK_SIGNAL", "UNTESTED", "EVIDENCE")
        assert (
            assumption_rows[1]["assumption_type"],
            assumption_rows[1]["status"],
            assumption_rows[1]["evidence_ids"],
        ) == ("STRONG_VALIDATION", "VALIDATED", [10])
        assert (
            assumption_rows[2]["assumption_type"],
            assumption_rows[2]["provenance"],
        ) == ("AI_RESEARCH", "AI_PROVIDER")
        assert (
            assumption_rows[3]["assumption_type"],
            assumption_rows[3]["status"],
            assumption_rows[3]["provenance"],
        ) == ("HYPOTHESIS", "UNTESTED", "USER")
        assert (
            assumption_rows[4]["assumption_type"],
            assumption_rows[4]["status"],
            assumption_rows[4]["evidence_ids"],
            assumption_rows[4]["provenance"],
        ) == ("HYPOTHESIS", "TESTED", [10], "EVIDENCE")
        assert (
            assumption_rows[5]["assumption_type"],
            assumption_rows[5]["status"],
            assumption_rows[5]["evidence_ids"],
            assumption_rows[5]["provenance"],
        ) == ("STRONG_VALIDATION", "UNTESTED", [10], "EVIDENCE")

        assert all(
            row["externally_validated"] is False
            and row["validated_by"] is None
            for row in first_snapshot["evidence_ledger_entry"]
        )
        json_rows = first_snapshot["venture_record"][0]["assumptions"]
        assert (
            json_rows[0]["assumption_type"],
            json_rows[0]["status"],
            json_rows[0]["provenance"],
        ) == ("WEAK_SIGNAL", "TESTED", "EVIDENCE")
        assert (
            json_rows[1]["assumption_type"],
            json_rows[1]["provenance"],
        ) == ("AI_RESEARCH", "AI_PROVIDER")
        assert (
            json_rows[2]["assumption_type"],
            json_rows[2]["status"],
            json_rows[2]["provenance"],
        ) == ("HYPOTHESIS", "UNTESTED", "USER")
        assert (
            json_rows[3]["assumption_type"],
            json_rows[3]["status"],
            json_rows[3]["evidence_ids"],
            json_rows[3]["provenance"],
        ) == ("HYPOTHESIS", "TESTED", [10], "EVIDENCE")
        assert (
            json_rows[4]["assumption_type"],
            json_rows[4]["status"],
            json_rows[4]["evidence_ids"],
            json_rows[4]["provenance"],
        ) == ("STRONG_VALIDATION", "UNTESTED", [10], "EVIDENCE")

        inspector = sa.inspect(connection)
        assert "ck_assumption_record_evidence_truth" in {
            item["name"]
            for item in inspector.get_check_constraints("assumption_record")
        }
        assert "ck_evidence_ledger_no_self_validation" in {
            item["name"]
            for item in inspector.get_check_constraints("evidence_ledger_entry")
        }

        migrated_assumption = sa.Table(
            "assumption_record", sa.MetaData(), autoload_with=connection
        )
        migrated_evidence = sa.Table(
            "evidence_ledger_entry", sa.MetaData(), autoload_with=connection
        )
        with pytest.raises(sa.exc.IntegrityError):
            with connection.begin_nested():
                connection.execute(
                    migrated_assumption.insert().values(
                        user_id=1,
                        assumption_text="Unsupported confidence",
                        assumption_type="STRONG_VALIDATION",
                        status="VALIDATED",
                        evidence_ids=[],
                        provenance="USER",
                    )
                )
        with pytest.raises(sa.exc.IntegrityError):
            with connection.begin_nested():
                connection.execute(
                    migrated_assumption.insert().values(
                        user_id=1,
                        assumption_text="Unsupported validated hypothesis",
                        assumption_type="HYPOTHESIS",
                        status="VALIDATED",
                        evidence_ids=[],
                        provenance="USER",
                    )
                )
        with pytest.raises(sa.exc.IntegrityError):
            with connection.begin_nested():
                connection.execute(
                    migrated_evidence.update()
                    .where(migrated_evidence.c.id == 11)
                    .values(externally_validated=True)
                )

        migration.upgrade()
        assert _snapshot(connection) == first_snapshot
        migration.downgrade()
        assert _snapshot(connection) == first_snapshot
        downgraded_inspector = sa.inspect(connection)
        assert "ck_assumption_record_evidence_truth" not in {
            item["name"]
            for item in downgraded_inspector.get_check_constraints(
                "assumption_record"
            )
        }
        assert "ck_evidence_ledger_no_self_validation" not in {
            item["name"]
            for item in downgraded_inspector.get_check_constraints(
                "evidence_ledger_entry"
            )
        }


def test_forward_revision_backfills_legacy_null_freshness_before_validation():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    venture, evidence, assumption = _old_revision_schema(metadata)
    today = datetime.utcnow().date()
    expired_collected_at = today - timedelta(days=61)
    fresh_collected_at = today - timedelta(days=59)
    future_created_at = datetime.combine(today, datetime.min.time())

    with engine.begin() as connection:
        metadata.create_all(connection)
        connection.execute(venture.insert(), {
            "id": 1,
            "user_id": 1,
            "assumptions": [],
        })
        connection.execute(evidence.insert(), ({
            "id": 1,
            "user_id": 1,
            "venture_id": 1,
            "evidence_type": "revenue_signal",
            "strength": "DIRECT",
            "collected_at": expired_collected_at,
            "created_at": future_created_at,
            "externally_validated": False,
            "validated_by": None,
            "stale_at": None,
        }, {
            "id": 2,
            "user_id": 1,
            "venture_id": 1,
            "evidence_type": "PAYMENT",
            "strength": "DIRECT",
            "collected_at": fresh_collected_at,
            "created_at": future_created_at,
            "externally_validated": False,
            "validated_by": None,
            "stale_at": None,
        }, {
            "id": 3,
            "user_id": 1,
            "venture_id": 1,
            "evidence_type": "PAYMENT",
            "strength": "DIRECT",
            "collected_at": datetime.max.date(),
            "created_at": future_created_at,
            "externally_validated": False,
            "validated_by": None,
            "stale_at": datetime.max,
        }))
        connection.execute(assumption.insert(), ({
            "id": 1,
            "user_id": 1,
            "venture_id": 1,
            "phase": 3,
            "assumption_text": "Expired legacy direct evidence",
            "assumption_type": "STRONG_VALIDATION",
            "status": "VALIDATED",
            "evidence_ids": [1],
            "provenance": "EVIDENCE",
        }, {
            "id": 2,
            "user_id": 1,
            "venture_id": 1,
            "phase": 3,
            "assumption_text": "Fresh legacy direct evidence",
            "assumption_type": "STRONG_VALIDATION",
            "status": "VALIDATED",
            "evidence_ids": [2],
            "provenance": "EVIDENCE",
        }))

        migration = _migration()
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()

        snapshot = _snapshot(connection)
        evidence_rows = snapshot["evidence_ledger_entry"]
        assert evidence_rows[0]["stale_at"] == (
            datetime.combine(expired_collected_at, datetime.min.time())
            + timedelta(days=60)
        )
        assert evidence_rows[1]["stale_at"] == (
            datetime.combine(fresh_collected_at, datetime.min.time())
            + timedelta(days=60)
        )
        assert evidence_rows[2]["stale_at"] == (
            future_created_at + timedelta(days=60)
        )
        assert evidence_rows[0]["stale_at"] < datetime.utcnow()
        assert evidence_rows[1]["stale_at"] > datetime.utcnow()

        assumption_rows = snapshot["assumption_record"]
        assert (
            assumption_rows[0]["assumption_type"],
            assumption_rows[0]["status"],
        ) == ("HYPOTHESIS", "UNTESTED")
        assert (
            assumption_rows[1]["assumption_type"],
            assumption_rows[1]["status"],
        ) == ("STRONG_VALIDATION", "VALIDATED")


def test_forward_revision_replaces_same_named_weak_constraint():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    venture, _evidence, assumption = _old_revision_schema(metadata)

    with engine.begin() as connection:
        metadata.create_all(connection)
        operations = Operations(MigrationContext.configure(connection))
        with operations.batch_alter_table("assumption_record") as batch_op:
            batch_op.create_check_constraint(
                "ck_assumption_record_evidence_truth",
                _WEAK_EVIDENCE_TRUTH,
            )

        connection.execute(venture.insert(), {
            "id": 1,
            "user_id": 1,
            "assumptions": [],
        })
        connection.execute(assumption.insert(), {
            "id": 1,
            "user_id": 1,
            "venture_id": 1,
            "phase": 3,
            "assumption_text": "Legacy validated hypothesis",
            "assumption_type": "HYPOTHESIS",
            "status": "VALIDATED",
            "evidence_ids": [],
            "provenance": "USER",
        })

        migration = _migration()
        migration.op = operations
        migration.upgrade()

        migrated_assumption = sa.Table(
            "assumption_record",
            sa.MetaData(),
            autoload_with=connection,
        )
        migrated_row = connection.execute(
            sa.select(migrated_assumption)
        ).mappings().one()
        assert migrated_row["status"] == "UNTESTED"

        constraints = sa.inspect(connection).get_check_constraints(
            "assumption_record"
        )
        matching_constraints = [
            item
            for item in constraints
            if item["name"] == "ck_assumption_record_evidence_truth"
        ]
        assert len(matching_constraints) == 1
        assert "status <> 'VALIDATED'" in matching_constraints[0]["sqltext"]

        with pytest.raises(sa.exc.IntegrityError):
            with connection.begin_nested():
                connection.execute(
                    migrated_assumption.insert().values(
                        user_id=1,
                        assumption_text="Still unsupported",
                        assumption_type="HYPOTHESIS",
                        status="VALIDATED",
                        evidence_ids=[],
                        provenance="USER",
                    )
                )
