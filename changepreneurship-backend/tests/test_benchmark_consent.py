from unittest.mock import patch

from src.models.assessment import User, db
from src.models.benchmark_data import BenchmarkData, METRIC_PHASE_COMPLETION
from src.models.data_consent_log import CATEGORY_BENCHMARK, record_consent
from src.services.benchmark_intelligence_service import BenchmarkIntelligenceService


def test_record_outcome_skips_aggregate_write_without_consent():
    service = BenchmarkIntelligenceService()
    with patch('src.models.data_consent_log.has_consent', return_value=False):
        recorded = service.record_outcome(
            user_id=44,
            metric_type=METRIC_PHASE_COMPLETION,
            metric_value={'completion_rate_pct': 80},
            founder_type='A',
            venture_type='FORPROFIT',
            phase_id='phase1',
        )

    assert recorded is False


def test_real_opt_out_never_enters_benchmark_cohort(app):
    service = BenchmarkIntelligenceService()

    with app.app_context():
        user = User(
            username='benchmark-opt-out',
            email='benchmark-opt-out@example.com',
            password_hash='test-only-hash',
        )
        db.session.add(user)
        db.session.flush()
        record_consent(user.id, CATEGORY_BENCHMARK, False)
        db.session.commit()

        recorded = service.record_outcome(
            user_id=user.id,
            metric_type=METRIC_PHASE_COMPLETION,
            metric_value={'completion_rate_pct': 80},
            founder_type='A',
            venture_type='FORPROFIT',
            phase_id='phase1',
        )

        assert recorded is False
        assert BenchmarkData.query.count() == 0


def test_benchmark_contribution_requires_explicit_sharing_consent():
    with patch('src.models.data_consent_log.has_consent', return_value=False) as consent:
        assert BenchmarkIntelligenceService._is_opted_out(41) is True

    consent.assert_called_once_with(41, 'BENCHMARK_SHARING')


def test_active_benchmark_sharing_consent_allows_contribution():
    with patch('src.models.data_consent_log.has_consent', return_value=True) as consent:
        assert BenchmarkIntelligenceService._is_opted_out(42) is False

    consent.assert_called_once_with(42, 'BENCHMARK_SHARING')


def test_benchmark_contribution_fails_closed_when_consent_cannot_be_checked():
    with patch(
        'src.models.data_consent_log.has_consent',
        side_effect=RuntimeError('consent store unavailable'),
    ):
        assert BenchmarkIntelligenceService._is_opted_out(43) is True
