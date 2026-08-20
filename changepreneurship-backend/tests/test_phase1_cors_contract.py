def test_phase1_preflight_allows_authenticated_idempotent_submission(client):
    response = client.options(
        '/api/v1/phase1/submit',
        headers={
            'Origin': 'http://localhost:5173',
            'Access-Control-Request-Method': 'POST',
            'Access-Control-Request-Headers': (
                'Authorization, Content-Type, Idempotency-Key'
            ),
        },
    )

    assert response.status_code == 200
    assert response.headers['Access-Control-Allow-Origin'] == (
        'http://localhost:5173'
    )
    allowed_headers = {
        value.strip().lower()
        for value in response.headers['Access-Control-Allow-Headers'].split(',')
    }
    assert {
        'authorization',
        'content-type',
        'idempotency-key',
    }.issubset(allowed_headers)
