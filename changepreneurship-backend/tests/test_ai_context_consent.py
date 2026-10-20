import pytest

from src.models import data_consent_log
from src.services.ai_context_builder import (
    AIContextBuilder,
    SensitiveDataConsentRequired,
)


def test_ai_context_builder_checks_locked_sensitive_consent_before_reads(
    app,
    monkeypatch,
):
    events = []
    builder = AIContextBuilder()

    def consent_status(user_id, *, for_update=False):
        events.append(("consent", user_id, for_update))
        return {data_consent_log.CATEGORY_SENSITIVE: False}

    def unexpected_context_read(_user_id):
        pytest.fail("founder AI context must not be read without active consent")

    monkeypatch.setattr(data_consent_log, "get_user_consent_status", consent_status)
    monkeypatch.setattr(builder, "_get_venture_state", unexpected_context_read)
    monkeypatch.setattr(builder, "_get_evidence", unexpected_context_read)
    monkeypatch.setattr(builder, "_get_action_history", unexpected_context_read)
    monkeypatch.setattr(builder, "_get_vos_summary", unexpected_context_read)

    with app.app_context(), pytest.raises(SensitiveDataConsentRequired):
        builder.build_venture_context(73)

    assert events == [("consent", 73, True)]


def test_ai_context_builder_reads_founder_context_after_locked_consent(
    app,
    monkeypatch,
):
    events = []
    builder = AIContextBuilder()

    def consent_status(user_id, *, for_update=False):
        events.append(("consent", user_id, for_update))
        return {data_consent_log.CATEGORY_SENSITIVE: True}

    monkeypatch.setattr(data_consent_log, "get_user_consent_status", consent_status)
    monkeypatch.setattr(
        builder,
        "_get_venture_state",
        lambda user_id: events.append(("context", user_id)) or {
            "source_version": {"inputs_hash": "test-source"},
        },
    )
    monkeypatch.setattr(builder, "_get_evidence", lambda _user_id: {})
    monkeypatch.setattr(builder, "_get_action_history", lambda _user_id: {})
    monkeypatch.setattr(builder, "_get_vos_summary", lambda _user_id: {})

    with app.app_context():
        context = builder.build_venture_context(74)

    assert context["source_version"] == "test-source"
    assert events == [("consent", 74, True), ("context", 74)]
