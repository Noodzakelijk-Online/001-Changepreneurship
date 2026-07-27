import json

from src import main
from src.utils.llm_audit_logger import LLMAuditLogger


def test_sensitive_request_audit_log_does_not_include_bearer_token(app, caplog):
    token = 'very-secret-session-token'
    with app.test_request_context('/api/auth/verify', headers={'Authorization': f'Bearer {token}'}):
        with caplog.at_level('INFO'):
            main.audit_log()

    assert token not in caplog.text
    assert 'token=present' in caplog.text


def test_llm_audit_log_stores_metadata_without_founder_content(tmp_path):
    logger = LLMAuditLogger(log_dir=str(tmp_path))
    prompt = 'Founder private strategy: secret-market-name'
    response = 'Provider response: founder-private-answer'
    logger.log_request('mock', 'test-model', prompt, 'private system directions', options={'api_key': 'secret'})
    logger.log_response('request-1', response_text=response, error='provider returned private details')

    entries = [json.loads(line) for line in next(tmp_path.glob('llm-audit-*.jsonl')).read_text().splitlines()]
    serialized = json.dumps(entries)
    assert prompt not in serialized
    assert response not in serialized
    assert 'private system directions' not in serialized
    assert 'secret' not in serialized
    assert entries[0]['option_keys'] == ['api_key']
    assert entries[1]['error'] is True
