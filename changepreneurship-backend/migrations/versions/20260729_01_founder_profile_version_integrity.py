"""Serialize founder-profile history versions.

Revision ID: founder_profile_version_integrity
Revises: assessment_collection_integrity
"""

from alembic import op
import sqlalchemy as sa


revision = "founder_profile_version_integrity"
down_revision = "assessment_collection_integrity"
branch_labels = None
depends_on = None


_TABLE = "founder_readiness_profile"
_INDEX = "uq_founder_readiness_profile_user_version"


def _has_index(index_name):
    return any(
        index["name"] == index_name
        for index in sa.inspect(op.get_bind()).get_indexes(_TABLE)
    )


def _has_equivalent_unique():
    expected = ("user_id", "version")
    inspector = sa.inspect(op.get_bind())
    return any(
        index.get("unique")
        and tuple(index["column_names"]) == expected
        for index in inspector.get_indexes(_TABLE)
    ) or any(
        tuple(constraint["column_names"]) == expected
        for constraint in inspector.get_unique_constraints(_TABLE)
    )


def _renumber_duplicate_versions():
    bind = op.get_bind()
    profile = sa.Table(_TABLE, sa.MetaData(), autoload_with=bind)
    duplicate_user_ids = {
        user_id
        for user_id, in bind.execute(
            sa.select(profile.c.user_id)
            .group_by(profile.c.user_id, profile.c.version)
            .having(sa.func.count(profile.c.id) > 1)
        )
    }

    for user_id in duplicate_user_ids:
        profile_ids = bind.execute(
            sa.select(profile.c.id)
            .where(profile.c.user_id == user_id)
            .order_by(
                profile.c.is_latest.asc(),
                profile.c.version.asc(),
                profile.c.id.asc(),
            )
        ).scalars().all()
        for version, profile_id in enumerate(profile_ids, start=1):
            bind.execute(
                sa.update(profile)
                .where(profile.c.id == profile_id)
                .values(version=version)
            )


def upgrade():
    if not sa.inspect(op.get_bind()).has_table(_TABLE):
        return
    _renumber_duplicate_versions()
    if not _has_equivalent_unique():
        op.create_index(
            _INDEX,
            _TABLE,
            ["user_id", "version"],
            unique=True,
        )


def downgrade():
    if (
        sa.inspect(op.get_bind()).has_table(_TABLE)
        and _has_index(_INDEX)
    ):
        op.drop_index(_INDEX, table_name=_TABLE)
