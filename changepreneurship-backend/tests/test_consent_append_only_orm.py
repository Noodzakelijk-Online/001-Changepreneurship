import pytest

from src.models.assessment import User, db
from src.models.data_consent_log import (
    CATEGORY_OUTREACH,
    DataConsentLog,
    record_consent,
)


def test_consent_mapper_rejects_instance_update_and_delete(app):
    with app.app_context():
        user = User(
            username="consent-append-only-orm",
            email="consent-append-only-orm@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        record = record_consent(user.id, CATEGORY_OUTREACH, True)
        db.session.commit()
        record_id = record.id

        record.consent_given = False
        with pytest.raises(RuntimeError, match="append-only"):
            db.session.commit()
        db.session.rollback()

        persisted = db.session.get(DataConsentLog, record_id)
        assert persisted.consent_given is True
        db.session.delete(persisted)
        with pytest.raises(RuntimeError, match="account erasure"):
            db.session.commit()
        db.session.rollback()

        assert db.session.get(DataConsentLog, record_id) is not None
