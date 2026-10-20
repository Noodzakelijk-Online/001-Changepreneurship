import json

from src import main
from src.utils import llm_audit_logger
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


def test_llm_audit_directory_failure_is_nonfatal_and_redacted(
    tmp_path, monkeypatch, caplog,
):
    monkeypatch.setenv('LLM_AUDIT_LOGGING', 'true')

    def deny_directory(*_args, **_kwargs):
        raise PermissionError('private filesystem detail must not be logged')

    monkeypatch.setattr(llm_audit_logger.os, 'makedirs', deny_directory)
    with caplog.at_level('WARNING'):
        audit = LLMAuditLogger(log_dir=str(tmp_path / 'unavailable'))
        assert audit.log_request(
            'mock', 'test-model', 'private founder prompt', request_id='request-1',
        ) == 'request-1'
        audit.log_response('request-1', response_text='private founder response')

    assert 'error_type=PermissionError' in caplog.text
    assert 'private filesystem detail' not in caplog.text
    assert 'private founder' not in caplog.text
    assert str(tmp_path) not in caplog.text


def test_disabled_llm_audit_logging_never_creates_a_directory(
    tmp_path, monkeypatch,
):
    monkeypatch.setenv('LLM_AUDIT_LOGGING', 'false')

    def forbidden_directory(*_args, **_kwargs):
        raise AssertionError('Disabled audit logging must not touch the filesystem')

    monkeypatch.setattr(llm_audit_logger.os, 'makedirs', forbidden_directory)
    audit = LLMAuditLogger(log_dir=str(tmp_path / 'not-created'))
    assert audit.enabled is False
    assert audit.log_request('mock', 'test-model', '', request_id='request-2') == 'request-2'
    audit.log_response('request-2')
