from datetime import datetime, timezone
import json

import pytest

from src.services.legacy_action_migration import (
    LegacyActionMappingError,
    convert_legacy_action,
)


@pytest.fixture
def legacy_action():
    return {
        'id': 17,
        'user_id': 42,
        'venture_id': 8,
        'action_type': 'mentor_outreach',
        'status': 'approved',
        'title': 'Prepare mentor outreach',
        'description': 'Draft a message for founder review.',
        'proposed_content': '{"message": "draft"}',
        'approved_content': '{"message": "reviewed draft"}',
        'approval_required': True,
        'external_platform': 'micromentor',
        'external_account_id': 5,
        'estimated_cost': 1.25,
        'actual_cost': None,
        'audit_log': '[{"event": "proposed", "payload": {"source": "legacy"}}]',
        'created_at': datetime(2026, 1, 2, tzinfo=timezone.utc),
        'proposed_at': datetime(2026, 1, 2, tzinfo=timezone.utc),
        'approved_at': datetime(2026, 1, 3, tzinfo=timezone.utc),
        'executed_at': None,
        'updated_at': datetime(2026, 1, 3, tzinfo=timezone.utc),
    }


@pytest.mark.parametrize(
    ('legacy_status', 'canonical_status'),
    [
        ('proposed', 'PROPOSED'),
        ('edited', 'PROPOSED'),
        ('approved', 'APPROVED'),
        ('completed', 'EXECUTED'),
        ('failed', 'FAILED'),
        ('rejected', 'CANCELLED'),
        ('cancelled', 'CANCELLED'),
    ],
)
def test_mapping_preserves_owner_payload_costs_and_audit(
    legacy_action, legacy_status, canonical_status,
):
    legacy_action['status'] = legacy_status
    converted = convert_legacy_action(legacy_action)

    assert converted['user_id'] == legacy_action['user_id']
    assert converted['approval_status'] == canonical_status
    assert converted['action_type'] == 'LEGACY_MVP_MENTOR_OUTREACH'
    assert converted['source'] == 'legacy_mvp_migration'
    historical = converted['action_data']['legacy_mvp_action']
    assert converted['action_data']['mvp_venture_id'] == legacy_action['venture_id']
    assert historical['legacy_id'] == legacy_action['id']
    assert historical['venture_id'] == legacy_action['venture_id']
    assert historical['estimated_cost'] == legacy_action['estimated_cost']
    assert historical['approved_content'] == {'message': 'reviewed draft'}
    assert historical['audit_log'] == [
        {'event': 'proposed', 'payload': {'source': 'legacy'}}
    ]
    assert converted['cost_credits'] == 0
    json.dumps(converted['action_data'])
    assert converted['action_data']['founder_review_content'] == (
        historical['approved_content']
    )


def test_in_progress_legacy_action_is_quarantined_not_replayed(legacy_action):
    legacy_action['status'] = 'executing'
    converted = convert_legacy_action(legacy_action)

    assert converted['approval_status'] == 'FAILED'
    assert converted['result_data'] == {
        'requires_manual_resolution': True,
        'delivery_status': 'AMBIGUOUS',
        'legacy_execution_state': 'executing',
    }
    assert converted['execution_is_mock'] is False


def test_mapping_preserves_permission_policy_as_non_authorizing_history(legacy_action):
    legacy_action['permission_policies'] = [{
        'id': 3,
        'action_id': legacy_action['id'],
        'user_id': legacy_action['user_id'],
        'permission_scope': 'send',
        'execution_mode': 'manual',
        'requires_external_effect': True,
        'requires_explicit_approval': True,
        'allowed_operations_json': '["review", "send"]',
        'created_at': datetime(2026, 1, 2, tzinfo=timezone.utc),
        'updated_at': datetime(2026, 1, 3, tzinfo=timezone.utc),
    }]

    converted = convert_legacy_action(legacy_action)
    snapshots = converted['action_data']['legacy_mvp_action']['permission_policies']

    assert snapshots == [{
        'legacy_permission_policy_id': 3,
        'action_id': legacy_action['id'],
        'user_id': legacy_action['user_id'],
        'permission_scope': 'send',
        'execution_mode': 'manual',
        'requires_external_effect': True,
        'requires_explicit_approval': True,
        'allowed_operations': ['review', 'send'],
        'created_at': '2026-01-02T00:00:00+00:00',
        'updated_at': '2026-01-03T00:00:00+00:00',
        'record_type': 'historical_source_snapshot_not_active_authorization',
    }]


@pytest.mark.parametrize('invalid_value', [
    {'action_id': 18, 'user_id': 42},
    {'action_id': 17, 'user_id': 43},
])
def test_mapping_rejects_permission_policy_from_another_action_or_owner(
    legacy_action, invalid_value,
):
    legacy_action['permission_policies'] = [{
        'id': 3,
        **invalid_value,
        'permission_scope': 'prepare',
        'execution_mode': 'manual',
        'requires_external_effect': False,
        'requires_explicit_approval': True,
        'allowed_operations_json': '[]',
    }]

    with pytest.raises(LegacyActionMappingError):
        convert_legacy_action(legacy_action)


@pytest.mark.parametrize(
    ('field', 'value'),
    [
        ('status', 'queued'),
        ('proposed_content', '{broken'),
        ('approved_content', '[]'),
        ('audit_log', '{"event": "not-an-array"}'),
        ('proposed_at', 'not-a-date'),
    ],
)
def test_unknown_or_malformed_source_fails_closed(legacy_action, field, value):
    legacy_action[field] = value
    with pytest.raises(LegacyActionMappingError):
        convert_legacy_action(legacy_action)


@pytest.mark.parametrize('field', ['id', 'user_id'])
def test_owner_and_source_ids_must_be_positive_non_boolean_integers(legacy_action, field):
    legacy_action[field] = True
    with pytest.raises(LegacyActionMappingError):
        convert_legacy_action(legacy_action)
