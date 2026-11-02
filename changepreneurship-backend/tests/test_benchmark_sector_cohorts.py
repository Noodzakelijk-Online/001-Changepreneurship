from types import SimpleNamespace
from unittest.mock import patch

from src.models.benchmark_data import BenchmarkData
from src.services.benchmark_intelligence_service import BenchmarkIntelligenceService


def test_sector_cohort_hash_separates_sectors_and_preserves_legacy_key_without_one():
    service = BenchmarkIntelligenceService()

    local = service._build_cohort_key('A', 'FORPROFIT', 'phase1', 'local_services_trades')
    climate = service._build_cohort_key('A', 'FORPROFIT', 'phase1', 'climate_sustainability')
    legacy = service._build_cohort_key('A', 'FORPROFIT', 'phase1')

    assert local != climate
    assert local != legacy
    assert service._build_cohort_label(
        'A', 'FORPROFIT', 'phase1', 'local_services_trades'
    ) == 'LOCAL_SERVICES_TRADES:A:FORPROFIT:PHASE1'
    assert service._build_cohort_label('A', 'FORPROFIT', 'phase1') == 'A:FORPROFIT:PHASE1'


def test_recorded_sector_cohort_keeps_user_id_out_of_aggregate(monkeypatch):
    service = BenchmarkIntelligenceService()
    monkeypatch.setattr(service, '_is_opted_out', lambda _user_id: False)

    with patch('src.services.benchmark_intelligence_service.BenchmarkData') as model, \
         patch('src.services.benchmark_intelligence_service.db.session.add') as add_row, \
         patch('src.services.benchmark_intelligence_service.db.session.commit'):
        model.query.filter_by.return_value.first.return_value = None
        assert service.record_outcome(
            user_id=41,
            metric_type='PHASE_COMPLETION',
            metric_value={'completion_rate_pct': 80},
            founder_type='A',
            venture_type='FORPROFIT',
            phase_id='phase1',
            sector='local_services_trades',
        ) is True

    assert add_row.call_args.args[0] is model.return_value
    assert model.call_args.kwargs['cohort_label'] == 'LOCAL_SERVICES_TRADES:A:FORPROFIT:PHASE1'
    assert model.call_args.kwargs['is_anonymized'] is True
    assert 'user_id' not in model.call_args.kwargs
    assert not hasattr(BenchmarkData, 'user_id')


def test_benchmark_submission_uses_saved_profile_not_client_cohort_fields(app, monkeypatch):
    from src.routes import progress

    monkeypatch.setattr(
        progress, 'verify_session_token',
        lambda: (SimpleNamespace(id=41), None, None, None),
    )
    monkeypatch.setattr(progress, '_benchmark_profile_context', lambda _user_id: {
        'founder_type': 'C',
        'venture_type': 'SOCIAL',
        'sector': 'climate_sustainability',
    })
    with patch.object(progress._benchmark_svc, 'record_outcome', return_value=True) as record:
        with app.test_request_context('/api/v1/benchmark/outcome', method='POST', json={
            'metric_type': 'PHASE_COMPLETION',
            'metric_value': {'completion_rate_pct': 80},
            'founder_type': 'FORGED',
            'venture_type': 'FORGED',
            'sector': 'forged',
            'phase_id': 'phase2',
        }):
            response, status = progress.record_benchmark_outcome()

    assert status == 201
    assert response.get_json()['recorded'] is True
    assert record.call_args.kwargs['founder_type'] == 'C'
    assert record.call_args.kwargs['venture_type'] == 'SOCIAL'
    assert record.call_args.kwargs['sector'] == 'climate_sustainability'
