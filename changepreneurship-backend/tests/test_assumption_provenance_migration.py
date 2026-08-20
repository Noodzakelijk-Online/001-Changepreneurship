from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def _migration():
    path = Path(__file__).parents[1] / "migrations" / "versions" / (
        "20260801_03_assumption_provenance_truth.py"
    )
    spec = spec_from_file_location(path.stem, path)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def _legacy_schema(metadata):
    venture = sa.Table(
        "venture_record", metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("assumptions", sa.JSON, nullable=False),
    )
    evidence = sa.Table(
        "evidence_ledger_entry", metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("venture_id", sa.Integer),
        sa.Column("strength", sa.String(20), nullable=False),
        sa.Column("externally_validated", sa.Boolean, nullable=False),
        sa.Column("validated_by", sa.String(200)),
        sa.Column("stale_at", sa.DateTime),
    )
    assumption = sa.Table(
        "assumption_record", metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("venture_id", sa.Integer),
        sa.Column("phase", sa.Integer),
        sa.Column("assumption_text", sa.Text, nullable=False),
        sa.Column("assumption_type", sa.String(50), nullable=False, server_default="BELIEF"),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("evidence_ids", sa.JSON, nullable=False),
        sa.Column("source_action_id", sa.Integer),
        sa.Column("source_version", sa.String(100)),
    )
    return venture, evidence, assumption


def test_sqlite_backfill_constraints_and_lossy_downgrade():
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    venture, evidence, assumption = _legacy_schema(metadata)
    now = datetime.utcnow()
    with engine.begin() as connection:
        metadata.create_all(connection)
        connection.execute(venture.insert(), ({
            "id": 1, "user_id": 1,
            "assumptions": [{
                "id": "a2",
                "claim": "Current solutions are insufficient for this use case.",
                "type": "AI_RESEARCH",
            }, {
                "claim": "Founder belief",
                "type": "BELIEF",
            }, {
                "claim": "Unsupported JSON validation",
                "assumption_type": "VERIFIED_FACT",
                "status": "VALIDATED",
                "evidence_ids": [],
                "tested": True,
            }],
        }, {"id": 2, "user_id": 2, "assumptions": []}))
        connection.execute(evidence.insert(), ({
            "id": 10, "user_id": 1, "venture_id": 1,
            "strength": "DIRECT", "externally_validated": False,
            "stale_at": now + timedelta(days=1),
        }, {
            "id": 11, "user_id": 2, "venture_id": 2,
            "strength": "BEHAVIORAL", "externally_validated": False,
            "stale_at": None,
        }))
        connection.execute(assumption.insert(), ({
            "id": 1, "user_id": 1, "venture_id": 1, "phase": 2,
            "assumption_text": "Current solutions are insufficient for this use case.",
            "assumption_type": "AI_RESEARCH", "status": "UNTESTED", "evidence_ids": [],
            "source_action_id": None, "source_version": None,
        }, {
            "id": 2, "user_id": 1, "venture_id": 1, "phase": 3,
            "assumption_text": "The market signal is incomplete",
            "assumption_type": "AI_RESEARCH", "status": "UNTESTED", "evidence_ids": [],
            "source_action_id": None, "source_version": "AI_GENERATED",
        }, {
            "id": 3, "user_id": 1, "venture_id": 1, "phase": 3,
            "assumption_text": "Direct evidence supports demand",
            "assumption_type": "VERIFIED_FACT", "status": "VALIDATED",
            "evidence_ids": [10, 11, 999], "source_action_id": None,
            "source_version": None,
        }, {
            "id": 4, "user_id": 1, "venture_id": 1, "phase": 4,
            "assumption_text": "Unsupported validation",
            "assumption_type": "VERIFIED_FACT", "status": "VALIDATED", "evidence_ids": [],
            "source_action_id": None, "source_version": None,
        }, {
            "id": 5, "user_id": 1, "venture_id": 1, "phase": 5,
            "assumption_text": "Action outcome", "assumption_type": "BELIEF",
            "status": "TESTED", "evidence_ids": [], "source_action_id": 7,
            "source_version": None,
        }))

        migration = _migration()
        migration.op = Operations(MigrationContext.configure(connection))
        migration.upgrade()
        migrated = sa.Table("assumption_record", sa.MetaData(), autoload_with=connection)
        rows = connection.execute(sa.select(migrated).order_by(migrated.c.id)).mappings().all()
        assert (rows[0]["assumption_type"], rows[0]["provenance"]) == ("HYPOTHESIS", "TEMPLATE")
        assert (rows[1]["assumption_type"], rows[1]["provenance"]) == ("HYPOTHESIS", "SYSTEM_RULE")
        assert (
            rows[2]["assumption_type"], rows[2]["status"],
            rows[2]["evidence_ids"], rows[2]["provenance"],
        ) == ("STRONG_VALIDATION", "VALIDATED", [10], "EVIDENCE")
        assert (rows[3]["assumption_type"], rows[3]["status"]) == ("HYPOTHESIS", "UNTESTED")
        assert (rows[4]["assumption_type"], rows[4]["provenance"]) == ("USER_BELIEF", "ACTION_OUTCOME")

        normalized = connection.scalar(sa.select(venture.c.assumptions).where(venture.c.id == 1))
        assert (normalized[0]["assumption_type"], normalized[0]["provenance"]) == ("HYPOTHESIS", "TEMPLATE")
        assert "type" not in normalized[0]
        assert (normalized[1]["assumption_type"], normalized[1]["provenance"]) == ("USER_BELIEF", "LEGACY_UNKNOWN")
        assert (
            normalized[2]["assumption_type"],
            normalized[2]["status"],
            normalized[2]["provenance"],
        ) == ("HYPOTHESIS", "TESTED", "LEGACY_UNKNOWN")

        with pytest.raises(sa.exc.IntegrityError):
            connection.execute(migrated.insert().values(
                user_id=1, assumption_text="Forged AI origin",
                assumption_type="AI_RESEARCH", status="UNTESTED",
                evidence_ids=[], provenance="LEGACY_UNKNOWN",
            ))
        with pytest.raises(RuntimeError, match="origin would be lost"):
            migration.downgrade()
        connection.execute(sa.delete(migrated))
        connection.execute(venture.update().values(assumptions=[]))
        migration.downgrade()
        assert "provenance" not in {
            column["name"]
            for column in sa.inspect(connection).get_columns("assumption_record")
        }
