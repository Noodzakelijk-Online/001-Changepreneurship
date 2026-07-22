"""Coverage for the AssumptionRecord consolidation onto src.models.vos_records.

src.models.mvp_logic.AssumptionRecord and src.models.vos_records.AssumptionRecord
used to both map the 'assumption_record' table (a merge-branch collision that
crashed on import). The mvp_logic side was retired; these tests cover the
/api/mvp/logic/assumptions routes against the surviving vos_records model.
"""
from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.venture import Venture
from src.models.vos_records import AssumptionRecord


def _user_with_session(token):
    """Returns the new user's id (not the ORM object, which would be detached
    once this app-context block exits — see test_assessment.py's same convention)."""
    user = User(username=f"tester-{token}", email=f"{token}@example.com", password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    db.session.add(UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=datetime.utcnow() + timedelta(days=1),
        is_active=True,
    ))
    db.session.commit()
    return user.id


def test_create_assumption_persists_category_and_risk_level(app, client):
    with app.app_context():
        user_id = _user_with_session("assume-create")
    headers = {"Authorization": "Bearer assume-create"}

    response = client.post(
        "/api/mvp/logic/assumptions",
        json={"assumption_text": "Users will pay for this", "category": "market", "risk_level": "high"},
        headers=headers,
    )
    assert response.status_code == 201
    body = response.get_json()["assumption"]
    assert body["category"] == "market"
    assert body["risk_level"] == "high"
    assert body["status"] == "UNTESTED"

    with app.app_context():
        record = AssumptionRecord.query.filter_by(user_id=user_id).one()
        assert record.category == "market"
        assert record.risk_level == "high"


def test_create_assumption_with_venture_resolves_to_venture_record_id(app, client):
    with app.app_context():
        user_id = _user_with_session("assume-venture")
        venture = Venture(user_id=user_id, venture_name="Test Co", venture_record_id=None)
        db.session.add(venture)
        db.session.commit()
        venture_id = venture.id
    headers = {"Authorization": "Bearer assume-venture"}

    response = client.post(
        "/api/mvp/logic/assumptions",
        json={"assumption_text": "Pre-Phase-2 belief", "venture_id": venture_id},
        headers=headers,
    )
    assert response.status_code == 201
    # Venture has no venture_record yet (pre-Phase-2) -> AssumptionRecord.venture_id
    # (which FKs to venture_record.id, not venture.id) is None, not the raw venture_id.
    assert response.get_json()["assumption"]["venture_id"] is None


def test_list_assumptions_returns_only_current_user(app, client):
    with app.app_context():
        _user_with_session("assume-list-a")
        user_b_id = _user_with_session("assume-list-b")
        db.session.add(AssumptionRecord(user_id=user_b_id, assumption_text="not mine", category="general"))
        db.session.commit()
    headers = {"Authorization": "Bearer assume-list-a"}

    response = client.get("/api/mvp/logic/assumptions", headers=headers)
    assert response.status_code == 200
    assert response.get_json()["assumptions"] == []
