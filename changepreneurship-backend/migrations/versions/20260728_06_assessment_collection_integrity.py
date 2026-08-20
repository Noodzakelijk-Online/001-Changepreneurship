"""Enforce assessment collection identity and referential integrity.

Revision ID: assessment_collection_integrity
Revises: collection_query_indexes
"""

from alembic import op
import sqlalchemy as sa


revision = "assessment_collection_integrity"
down_revision = "collection_query_indexes"
branch_labels = None
depends_on = None


_FK_NAMING_CONVENTION = {
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
}


def _find_foreign_key(table_name, column_name):
    for foreign_key in sa.inspect(op.get_bind()).get_foreign_keys(table_name):
        if foreign_key["constrained_columns"] == [column_name]:
            return foreign_key
    return None


def _has_unique(table_name, columns):
    expected = tuple(columns)
    return any(
        tuple(constraint["column_names"]) == expected
        for constraint in sa.inspect(op.get_bind()).get_unique_constraints(table_name)
    )


def _has_index(table_name, index_name):
    return any(
        index["name"] == index_name
        for index in sa.inspect(op.get_bind()).get_indexes(table_name)
    )


def _deduplicate_assessments():
    bind = op.get_bind()
    metadata = sa.MetaData()
    assessment = sa.Table("assessment", metadata, autoload_with=bind)
    response = sa.Table("assessment_response", metadata, autoload_with=bind)

    duplicate_keys = bind.execute(
        sa.select(assessment.c.user_id, assessment.c.phase_id)
        .group_by(assessment.c.user_id, assessment.c.phase_id)
        .having(sa.func.count(assessment.c.id) > 1)
    ).all()

    for user_id, phase_id in duplicate_keys:
        rows = bind.execute(
            sa.select(assessment)
            .where(
                assessment.c.user_id == user_id,
                assessment.c.phase_id == phase_id,
            )
            .order_by(assessment.c.id.asc())
        ).mappings().all()
        keeper = rows[0]
        duplicate_ids = [row["id"] for row in rows[1:]]

        bind.execute(
            sa.update(response)
            .where(response.c.assessment_id.in_(duplicate_ids))
            .values(assessment_id=keeper["id"])
        )

        started_values = [
            row["started_at"] for row in rows if row["started_at"] is not None
        ]
        completed_values = [
            row["completed_at"] for row in rows if row["completed_at"] is not None
        ]
        progress_values = [
            row["progress_percentage"]
            for row in rows
            if row["progress_percentage"] is not None
        ]
        phase_name = next(
            (row["phase_name"] for row in reversed(rows) if row["phase_name"]),
            keeper["phase_name"],
        )
        assessment_data = next(
            (
                row["assessment_data"]
                for row in reversed(rows)
                if row["assessment_data"]
            ),
            keeper["assessment_data"],
        )

        bind.execute(
            sa.update(assessment)
            .where(assessment.c.id == keeper["id"])
            .values(
                phase_name=phase_name,
                started_at=min(started_values) if started_values else None,
                completed_at=max(completed_values) if completed_values else None,
                is_completed=any(bool(row["is_completed"]) for row in rows),
                progress_percentage=max(progress_values) if progress_values else 0,
                assessment_data=assessment_data,
            )
        )
        bind.execute(
            sa.delete(assessment).where(assessment.c.id.in_(duplicate_ids))
        )

    duplicate_responses = bind.execute(
        sa.select(response.c.assessment_id, response.c.question_id)
        .group_by(response.c.assessment_id, response.c.question_id)
        .having(sa.func.count(response.c.id) > 1)
    ).all()

    for assessment_id, question_id in duplicate_responses:
        response_ids = bind.execute(
            sa.select(response.c.id)
            .where(
                response.c.assessment_id == assessment_id,
                response.c.question_id == question_id,
            )
            .order_by(
                sa.case((response.c.updated_at.is_(None), 1), else_=0),
                response.c.updated_at.desc(),
                sa.case((response.c.created_at.is_(None), 1), else_=0),
                response.c.created_at.desc(),
                response.c.id.desc(),
            )
        ).scalars().all()
        bind.execute(
            sa.delete(response).where(response.c.id.in_(response_ids[1:]))
        )


def _upgrade_table(
    table_name,
    foreign_key_column,
    referred_table,
    unique_name,
    unique_columns,
):
    foreign_key = _find_foreign_key(table_name, foreign_key_column)
    cascade_exists = (
        foreign_key is not None
        and (foreign_key.get("options") or {}).get("ondelete", "").upper()
        == "CASCADE"
    )
    unique_exists = _has_unique(table_name, unique_columns)
    if cascade_exists and unique_exists:
        return

    generated_fk_name = (
        f"fk_{table_name}_{foreign_key_column}_{referred_table}"
    )
    with op.batch_alter_table(
        table_name,
        naming_convention=_FK_NAMING_CONVENTION,
    ) as batch_op:
        if not cascade_exists:
            if foreign_key is not None:
                batch_op.drop_constraint(
                    foreign_key["name"] or generated_fk_name,
                    type_="foreignkey",
                )
            batch_op.create_foreign_key(
                generated_fk_name,
                referred_table,
                [foreign_key_column],
                ["id"],
                ondelete="CASCADE",
            )
        if not unique_exists:
            batch_op.create_unique_constraint(unique_name, unique_columns)


def upgrade():
    _deduplicate_assessments()
    _upgrade_table(
        "assessment",
        "user_id",
        "user",
        "uq_assessment_user_phase",
        ["user_id", "phase_id"],
    )
    _upgrade_table(
        "assessment_response",
        "assessment_id",
        "assessment",
        "uq_assessment_response_question",
        ["assessment_id", "question_id"],
    )
    if not _has_index(
        "assessment_response",
        "ix_assessment_response_assessment_created_id",
    ):
        op.create_index(
            "ix_assessment_response_assessment_created_id",
            "assessment_response",
            ["assessment_id", "created_at", "id"],
            unique=False,
        )


def _downgrade_table(
    table_name,
    foreign_key_column,
    referred_table,
    unique_name,
    unique_columns,
):
    foreign_key = _find_foreign_key(table_name, foreign_key_column)
    cascade_exists = (
        foreign_key is not None
        and (foreign_key.get("options") or {}).get("ondelete", "").upper()
        == "CASCADE"
    )
    unique_exists = _has_unique(table_name, unique_columns)
    if not cascade_exists and not unique_exists:
        return

    generated_fk_name = (
        f"fk_{table_name}_{foreign_key_column}_{referred_table}"
    )
    with op.batch_alter_table(
        table_name,
        naming_convention=_FK_NAMING_CONVENTION,
    ) as batch_op:
        if unique_exists:
            batch_op.drop_constraint(unique_name, type_="unique")
        if cascade_exists:
            batch_op.drop_constraint(
                foreign_key["name"] or generated_fk_name,
                type_="foreignkey",
            )
            batch_op.create_foreign_key(
                generated_fk_name,
                referred_table,
                [foreign_key_column],
                ["id"],
            )


def downgrade():
    if _has_index(
        "assessment_response",
        "ix_assessment_response_assessment_created_id",
    ):
        op.drop_index(
            "ix_assessment_response_assessment_created_id",
            table_name="assessment_response",
        )
    _downgrade_table(
        "assessment_response",
        "assessment_id",
        "assessment",
        "uq_assessment_response_question",
        ["assessment_id", "question_id"],
    )
    _downgrade_table(
        "assessment",
        "user_id",
        "user",
        "uq_assessment_user_phase",
        ["user_id", "phase_id"],
    )
