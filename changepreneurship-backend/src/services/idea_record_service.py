"""Append-only snapshots of the canonical venture idea projection."""

import hashlib
import json

from sqlalchemy import select

from src.models.assessment import User, db
from src.models.vos_records import IdeaRecord


IDEA_SOURCE_LABELS = frozenset({
    'PHASE2_ASSESSMENT',
    'FOUNDER_EDIT',
    'NEW_VENTURE',
})

SNAPSHOT_FIELDS = (
    'idea_raw',
    'idea_clarified',
    'problem_statement',
    'target_user_hypothesis',
    'value_proposition',
    'venture_type',
    'sector',
    'assumptions',
    'open_questions',
)


def append_idea_snapshot(venture, source_label: str) -> tuple[IdeaRecord | None, bool]:
    """Append a changed snapshot within the caller's transaction.

    Locking the owner row serializes version allocation across concurrent
    writers. Empty and unchanged projections do not create duplicate records.
    """
    if source_label not in IDEA_SOURCE_LABELS:
        raise ValueError('Unsupported idea-record source')
    if not venture or not venture.user_id or not venture.id:
        raise ValueError('A persisted, owner-bound venture is required')

    snapshot = {field: getattr(venture, field) for field in SNAPSHOT_FIELDS}
    if not any(value not in (None, '', [], {}) for value in snapshot.values()):
        return None, False

    serialized = json.dumps(
        snapshot,
        ensure_ascii=False,
        sort_keys=True,
        separators=(',', ':'),
    )
    source_version = hashlib.sha256(serialized.encode('utf-8')).hexdigest()

    db.session.execute(
        select(User.id).where(User.id == venture.user_id).with_for_update()
    ).scalar_one()
    latest = (
        IdeaRecord.query
        .filter_by(user_id=venture.user_id, venture_id=venture.id)
        .order_by(IdeaRecord.version.desc(), IdeaRecord.id.desc())
        .with_for_update()
        .first()
    )
    if latest and latest.source_version == source_version:
        return latest, False

    record = IdeaRecord(
        user_id=venture.user_id,
        venture_id=venture.id,
        version=(latest.version + 1) if latest else 1,
        snapshot=snapshot,
        source_label=source_label,
        source_version=source_version,
    )
    db.session.add(record)
    db.session.flush()
    return record, True
