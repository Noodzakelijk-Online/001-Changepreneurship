"""
Sprint E1 backfill script
=========================
Sets deliverable_status = 'APPROVED' for all existing records for the demo_full user
(user_id=5) so existing data doesn't appear as DRAFT/broken after the migration.

Uses raw SQL so it works even when the container has an older version of the model code.

Run once after `flask db upgrade` completes:
    docker exec changepreneurship-backend python backfill_ecosystem_e1.py

Safe to run multiple times (idempotent).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))

from src.main import app
from src.models.assessment import db
from sqlalchemy import text

DEMO_FULL_USER_ID = 5
BACKFILL_STATUS = 'APPROVED'

DELIVERABLE_TABLES = [
    'venture_record',
    'founder_readiness_profile',
    'market_validity_report',
    'business_pillars_blueprint',
    'concept_test_result',
    'venture_environment',
    'prototype_test_result',
]


def backfill():
    with app.app_context():
        updated_total = 0
        with db.engine.begin() as conn:
            for table in DELIVERABLE_TABLES:
                result = conn.execute(
                    text(
                        f"UPDATE {table} "
                        f"SET deliverable_status = :status "
                        f"WHERE user_id = :uid AND deliverable_status = 'DRAFT'"
                    ),
                    {"status": BACKFILL_STATUS, "uid": DEMO_FULL_USER_ID},
                )
                count = result.rowcount
                status = "updated" if count else "already OK"
                print(f"  {table}: {count} row(s) {status}")
                updated_total += count

        print(f"\nBackfill complete — {updated_total} row(s) updated.")


if __name__ == '__main__':
    backfill()
