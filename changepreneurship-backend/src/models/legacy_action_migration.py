"""Durable one-to-one provenance for legacy MVP action backfills."""

from datetime import datetime

from src.models.assessment import db


class LegacyActionMigrationMap(db.Model):
    __tablename__ = 'legacy_action_migration_map'
    __table_args__ = (
        db.UniqueConstraint(
            'canonical_action_id',
            name='uq_legacy_action_migration_map_canonical_action_id',
        ),
    )

    # No FK to mvp_user_action: this mapping must remain usable if the legacy
    # table is retired after its rows have been safely migrated and retained.
    legacy_action_id = db.Column(db.Integer, primary_key=True)
    canonical_action_id = db.Column(
        db.Integer,
        db.ForeignKey('user_action.id', ondelete='RESTRICT'),
        nullable=False,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    legacy_fingerprint = db.Column(db.String(64), nullable=False)
    migrated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
