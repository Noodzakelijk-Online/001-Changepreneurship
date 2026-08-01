import logging
from types import SimpleNamespace

from src.routes import phase1


def test_phase1_rule_failure_does_not_leak_response_or_log_detail(
    client,
    monkeypatch,
    caplog,
):
    private_detail = 'founder-plan=private provider-token=private'
    monkeypatch.setattr(
        phase1,
        'verify_session_token',
        lambda: (SimpleNamespace(id=42), object(), None, 200),
    )
    monkeypatch.setattr(
        phase1._rule_engine,
        'evaluate_all',
        lambda _data: (_ for _ in ()).throw(RuntimeError(private_detail)),
    )

    with caplog.at_level(logging.ERROR, logger='src.routes.phase1'):
        response = client.post('/api/v1/phase1/submit', json={'answer': 'value'})

    assert response.status_code == 500
    assert response.json['error'] == 'Rule engine evaluation failed'
    assert 'detail' not in response.json
    assert private_detail not in response.get_data(as_text=True)
    assert private_detail not in caplog.text
    assert 'RuntimeError' in caplog.text
