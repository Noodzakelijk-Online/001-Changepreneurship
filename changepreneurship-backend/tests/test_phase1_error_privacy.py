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
        lambda _data, **_kwargs: (_ for _ in ()).throw(RuntimeError(private_detail)),
    )
    monkeypatch.setattr(phase1, 'lock_user_rows_for_update', lambda *_args: None)
    monkeypatch.setattr(
        phase1,
        '_find_phase1_replay',
        lambda *_args: (None, None, None),
    )

    with caplog.at_level(logging.ERROR, logger='src.routes.phase1'):
        response = client.post(
            '/api/v1/phase1/submit',
            headers={'Idempotency-Key': 'phase1-private-error-test'},
            json={
            'idea_description': 'A sufficiently detailed business idea',
            'motivation_raw': 'A durable reason to solve this problem',
            'target_user_description': 'Independent retail operators',
            'primary_fear': 'Failing to validate demand before investing',
            'weekly_available_hours': 20,
            'financial_runway_months': 8,
            'stress_level': 2,
            'energy_level': 4,
            'income_stable': True,
            'has_non_compete': False,
            'employer_ip_risk': False,
            'immigration_restriction': False,
            'illegal_venture': False,
            'target_user_specific': True,
            'problem_defined': True,
            'paying_customers_exist': False,
            'has_spoken_to_users': 'yes_multiple',
            'motivation_type': 'MISSION',
            'burnout_signals': [],
                'life_chaos_signals': [],
            },
        )

    assert response.status_code == 500
    assert response.json['error'] == 'Rule engine evaluation failed'
    assert 'detail' not in response.json
    assert private_detail not in response.get_data(as_text=True)
    assert private_detail not in caplog.text
    assert 'RuntimeError' in caplog.text
