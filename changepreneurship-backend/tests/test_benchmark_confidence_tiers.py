from types import SimpleNamespace
from unittest.mock import patch

from src.services.benchmark_intelligence_service import BenchmarkIntelligenceService


def test_confidence_labels_follow_maturity_boundaries():
    label = BenchmarkIntelligenceService._confidence_label

    assert label(0) == 'Insufficient'
    assert label(9) == 'Insufficient'
    assert label(10) == 'Insufficient'
    assert label(19) == 'Insufficient'
    assert label(20) == 'Directional'
    assert label(99) == 'Directional'
    assert label(100) == 'Moderate'
    assert label(499) == 'Moderate'
    assert label(500) == 'Strong'
    assert label(20, general_cohort=True) == 'General'


def test_cohort_benchmark_preserves_minimum_sample_gate_and_exposes_label():
    service = BenchmarkIntelligenceService()
    row = SimpleNamespace(
        cohort_label='FOUNDER:FORPROFIT:PHASE1',
        metric_value={'completion_rate_pct': 75},
        sample_size=9,
        last_updated=None,
    )
    with patch('src.services.benchmark_intelligence_service.BenchmarkData') as benchmark_data:
        benchmark_data.query.filter_by.return_value.first.return_value = row
        assert service.get_cohort_benchmark('FORPROFIT', 'phase1', 'PHASE_COMPLETION') is None

        row.sample_size = 10
        insufficient = service.get_cohort_benchmark(
            'FORPROFIT', 'phase1', 'PHASE_COMPLETION'
        )
        row.sample_size = 20
        result = service.get_cohort_benchmark(
            'FORPROFIT', 'phase1', 'PHASE_COMPLETION'
        )

    assert insufficient['sample_size'] == 10
    assert insufficient['confidence_label'] == 'Insufficient'
    assert insufficient['metric_value'] is None
    assert result['sample_size'] == 20
    assert result['confidence_label'] == 'General'
    assert result['metric_value'] == {'completion_rate_pct': 75}


def test_specific_cohort_is_insufficient_until_twenty_and_hides_peer_values():
    service = BenchmarkIntelligenceService()
    row = SimpleNamespace(
        cohort_label='FOUNDER_A:FORPROFIT:PHASE1',
        metric_value={'completion_rate_pct': 75},
        sample_size=19,
        last_updated=None,
    )
    with patch('src.services.benchmark_intelligence_service.BenchmarkData') as benchmark_data:
        benchmark_data.query.filter_by.return_value.first.return_value = row
        result = service.get_cohort_benchmark(
            'FORPROFIT', 'phase1', 'PHASE_COMPLETION', 'FOUNDER_A'
        )

    assert result['confidence_label'] == 'Insufficient'
    assert result['metric_value'] is None


def test_specific_cohort_reveals_peer_values_at_directional_threshold():
    service = BenchmarkIntelligenceService()
    row = SimpleNamespace(
        cohort_label='FOUNDER_A:FORPROFIT:PHASE1',
        metric_value={'completion_rate_pct': 75},
        sample_size=20,
        last_updated=None,
    )
    with patch('src.services.benchmark_intelligence_service.BenchmarkData') as benchmark_data:
        benchmark_data.query.filter_by.return_value.first.return_value = row
        result = service.get_cohort_benchmark(
            'FORPROFIT', 'phase1', 'PHASE_COMPLETION', 'FOUNDER_A'
        )

    assert result['confidence_label'] == 'Directional'
    assert result['metric_value'] == {'completion_rate_pct': 75}


def test_personalized_benchmark_message_displays_confidence_tier():
    service = BenchmarkIntelligenceService()
    with patch.object(service, 'get_cohort_benchmark', return_value={
        'sample_size': 25,
        'metric_value': {'completion_rate_pct': 80},
        'confidence_label': 'General',
    }):
        message = service.get_personalized_benchmark_message(
            user_id=1,
            metric_type='PHASE_COMPLETION',
            venture_type='FORPROFIT',
            phase_id='phase1',
        )

    assert 'Based on 25 similar founders' in message
    assert 'Sample-size maturity: General.' in message


def test_insufficient_cohort_message_does_not_disclose_peer_metric():
    service = BenchmarkIntelligenceService()
    with patch.object(service, 'get_cohort_benchmark', return_value={
        'sample_size': 19,
        'metric_value': None,
        'confidence_label': 'Insufficient',
    }):
        message = service.get_personalized_benchmark_message(
            user_id=1,
            metric_type='PHASE_COMPLETION',
            founder_type='FOUNDER_A',
            venture_type='FORPROFIT',
            phase_id='phase1',
        )

    assert 'No peer result is shown' in message
    assert '75%' not in message
