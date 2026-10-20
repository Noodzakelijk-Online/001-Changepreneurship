from pathlib import Path


def test_subscription_access_service_is_retired_but_legacy_record_is_preserved():
    backend_root = Path(__file__).resolve().parents[1]

    assert not (backend_root / 'src' / 'services' / 'subscription_service.py').exists()
    model_source = (backend_root / 'src' / 'models' / 'subscription.py').read_text(
        encoding='utf-8',
    )
    assert 'class UserSubscription' in model_source
    assert "stripe_subscription_id" in model_source
    assert "def is_active" in model_source
    assert '_FEATURE_TIERS' not in model_source
    assert 'def effective_tier' not in model_source
