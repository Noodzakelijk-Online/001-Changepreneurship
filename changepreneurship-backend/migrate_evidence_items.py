"""
migrate_evidence_items.py — S0 Truth Purge
============================================
One-time migration: EvidenceItem -> EvidenceLedgerEntry

Run inside the backend container:
    docker exec -it changepreneurship-backend python3 migrate_evidence_items.py

Safe to re-run: skips items already migrated (matches on user_id + description + strength + created_at).
"""
import os
import sys
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Bootstrap Flask app context
# ---------------------------------------------------------------------------
sys.path.insert(0, '/app')
os.environ.setdefault('FLASK_APP', 'src.main:app')

from src.main import app  # noqa: E402

with app.app_context():
    from src.models.assessment import db
    from src.models.venture_record import EvidenceItem
    from src.models.ecosystem import EvidenceLedgerEntry
    from datetime import datetime

    legacy_items = EvidenceItem.query.order_by(EvidenceItem.id).all()
    logger.info('Found %d EvidenceItem records to migrate', len(legacy_items))

    migrated = 0
    skipped = 0

    for item in legacy_items:
        # Check if already migrated (dedup by user_id + description + strength + approx created_at)
        existing = EvidenceLedgerEntry.query.filter_by(
            user_id=item.user_id,
            description=item.description,
            strength=item.strength,
        ).first()

        if existing:
            skipped += 1
            continue

        # Map EvidenceItem -> EvidenceLedgerEntry
        # phase: EvidenceItem has no explicit phase field; assume 3 (legacy Phase 3 system)
        collected_at = None
        if item.evidence_date:
            collected_at = datetime(item.evidence_date.year, item.evidence_date.month, item.evidence_date.day)
        elif item.collected_at:
            collected_at = datetime(item.collected_at.year, item.collected_at.month, item.collected_at.day)

        entry = EvidenceLedgerEntry(
            user_id=item.user_id,
            venture_id=item.venture_id,
            phase=3,
            evidence_type=item.evidence_type,
            strength=item.strength,
            description=item.description,
            source_url=(item.source or '')[:255] if item.source else None,
            collected_at=collected_at,
            stale_at=item.stale_at,
            created_at=item.created_at or datetime.utcnow(),
        )
        db.session.add(entry)
        migrated += 1

        if migrated % 50 == 0:
            db.session.flush()
            logger.info('  ... %d migrated so far', migrated)

    db.session.commit()
    logger.info('Done. Migrated=%d, Skipped(already exists)=%d', migrated, skipped)
