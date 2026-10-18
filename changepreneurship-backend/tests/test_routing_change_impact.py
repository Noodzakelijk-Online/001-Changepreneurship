from src.models.assessment import db, User
from src.services.change_impact_analyzer import (
    OUTPUT_PROBLEM_STATEMENT,
    OUTPUT_VENTURE_CONCEPT,
)


def test_change_impact_route_exposes_upstream_and_downstream_dependencies(
    client, monkeypatch,
):
    user = User(
        username='change-impact-test',
        email='change-impact-test@example.com',
        password_hash='test-only-hash',
    )
    db.session.add(user)
    db.session.commit()
    monkeypatch.setattr(
        'src.routes.routing.verify_session_token',
        lambda: (user, None, None, 200),
    )

    response = client.post('/api/v1/routing/change-impact', json={
        'field': 'target_user_description',
        'old_value': 'small retailers',
        'new_value': 'independent restaurants',
        'current_outputs': [OUTPUT_PROBLEM_STATEMENT, OUTPUT_VENTURE_CONCEPT],
    })

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['upstream_impact'] == [OUTPUT_PROBLEM_STATEMENT]
    assert OUTPUT_VENTURE_CONCEPT in payload['downstream_impact']
