from uuid import uuid4


def test_phase6_document_modules_are_available_and_actionable(client):
    suffix = uuid4().hex[:12]
    registration = client.post('/api/auth/register', json={
        'username': f'workspace-{suffix}',
        'email': f'workspace-{suffix}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert registration.status_code == 201

    response = client.get(
        '/api/v1/venture-environment/workspace',
        headers={
            'Authorization': f"Bearer {registration.json['session_token']}",
        },
    )

    assert response.status_code == 200
    data = response.json
    modules = {module['id']: module for module in data['components']}
    for module_id in ('pitch_materials', 'financial_model', 'sops_workflows'):
        module = modules[module_id]
        assert module['status'] == 'MISSING'
        assert module['exists'] is False
        assert module['action']['type'] == 'COMPLETE_PHASE'
        assert 'submit phase 6' in module['missing_because'].lower()

    assert data['planned_count'] == 0
    assert data['actionable_total'] == data['total']
