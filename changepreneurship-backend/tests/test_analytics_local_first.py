from pathlib import Path
import ast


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
    analytics_path = ROOT / 'changepreneurship-backend' / 'src' / 'routes' / 'analytics.py'
    analytics = analytics_path.read_text(encoding='utf-8')
    tree = ast.parse(analytics)

    route_handlers = [
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and any(
            isinstance(decorator, ast.Call)
            and isinstance(decorator.func, ast.Attribute)
            and isinstance(decorator.func.value, ast.Name)
            and decorator.func.value.id == 'analytics_bp'
            and decorator.func.attr == 'route'
            for decorator in node.decorator_list
        )
    ]
    assert route_handlers
    assert all(
        any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == 'verify_session_token'
            for node in ast.walk(handler)
        )
        for handler in route_handlers
    )

    assert analytics.count('Assessment.user_id == user_id') == 3
    assert "@analytics_bp.route('/dashboard/assessment-stats'" not in analytics
