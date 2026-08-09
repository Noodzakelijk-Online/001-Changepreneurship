from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_product_bundle_has_no_third_party_analytics_sdk_or_endpoint():
    frontend = '\n'.join(
        path.read_text(encoding='utf-8')
        for path in (ROOT / 'changepreneurship-enhanced' / 'src').rglob('*')
        if path.suffix in {'.js', '.jsx'}
    ).lower()

    for marker in ('google-analytics', 'googletagmanager', 'api.segment.io', 'mixpanel', 'posthog', 'amplitude'):
        assert marker not in frontend


def test_analytics_routes_filter_metrics_to_the_authenticated_owner():
    analytics = (ROOT / 'changepreneurship-backend' / 'src' / 'routes' / 'analytics.py').read_text(encoding='utf-8')

    assert analytics.count('verify_session_token()') == 4
    assert analytics.count('Assessment.user_id == user_id') == 3
    assert "@analytics_bp.route('/dashboard/assessment-stats'" not in analytics
