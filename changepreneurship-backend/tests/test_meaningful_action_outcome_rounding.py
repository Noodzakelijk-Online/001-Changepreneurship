"""Exercise real aggregate arithmetic with synthetic repository query results.

These tests replace query I/O, not the service's cohort/evidence/report logic.
They do not establish SQL filtering, persistence or real delivery acceptance.
"""
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from src.services import meaningful_action_outcome_metrics as metrics


class _Rows:
    def __init__(self, rows):
        self.rows = rows

    def filter(self, *_predicates):
        return self

    def with_entities(self, *_columns):
        return self

    def all(self):
        return self.rows


def _entity(rows, *columns):
    return SimpleNamespace(query=_Rows(rows), **{name: MagicMock() for name in columns})


@pytest.mark.parametrize('activated,observed,lower_bound,assessment', [
    (4003, 1601, 0.3999, 'INDETERMINATE_UNVERIFIED_OR_UNOBSERVED_OUTCOMES'),
    (10001, 4000, 0.3999, 'INDETERMINATE_UNVERIFIED_OR_UNOBSERVED_OUTCOMES'),
    (5, 2, 0.4, 'LOWER_BOUND_MEETS_TARGET'),
    (9999, 4000, 0.4, 'LOWER_BOUND_MEETS_TARGET'),
    (6, 4, 0.6666, 'LOWER_BOUND_MEETS_TARGET'),
])
def test_report_does_not_promote_rounded_rates_or_overstate_lower_bound(
    monkeypatch, activated, observed, lower_bound, assessment,
):
    owners = set(range(1, activated + 1))
    actions = [SimpleNamespace(
        id=owner, user_id=owner, source_version='synthetic-server-version',
        action_data={'derived_from_venture_state': True, 'venture_id': owner},
        audit_trail=[{'event': 'APPROVED', 'by': f'user:{owner}'}],
        approval_status='OUTCOME_RECORDED', executed_at=True,
        outcome_recorded_at=True, execution_is_mock=False, executor_type='EMAIL_SMTP',
    ) for owner in owners]
    receipts = [SimpleNamespace(action_id=owner, source_action_id=owner,
        venture_id=owner, user_id=owner) for owner in range(1, observed + 1)]
    monkeypatch.setattr(metrics.MeaningfulActionOutcomeMetricsService,
        '_consented_user_ids', staticmethod(lambda: owners))
    monkeypatch.setattr(metrics, 'UserAction', _entity(actions,
        'user_id', 'approved_at', 'source_version'))
    monkeypatch.setattr(metrics, 'EmailSendLog', _entity(receipts,
        'action_id', 'status', 'sent_at'))
    monkeypatch.setattr(metrics, 'OutreachRecord', _entity(receipts,
        'source_action_id', 'status', 'outcome_type', 'sent_at'))
    monkeypatch.setattr(metrics, 'VentureRecord', _entity(
        [(owner, owner) for owner in owners], 'id', 'user_id'))

    report = metrics.MeaningfulActionOutcomeMetricsService().calculate()

    assert report['target_rate'] == 0.4
    assert report['activated_consented_users'] == activated
    assert report['users_with_platform_observed_mao'] == observed
    assert report['target_assessment'] == assessment
    assert report['platform_observed_mao_rate_lower_bound'] == lower_bound
    assert report['platform_observed_mao_rate_upper_bound'] == 1.0
    assert 'user_ids' not in report
