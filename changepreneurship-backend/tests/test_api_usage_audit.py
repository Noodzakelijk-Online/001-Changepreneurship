import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

from flask import Blueprint, Flask
from werkzeug.routing import BaseConverter

from src.services.api_usage_audit_service import (
    RETIRED_ENDPOINTS,
    _api_route_map,
    _extract_call_sites,
    _iter_caller_files,
    _load_retention_manifest,
    _route_pattern,
    _scan_roots,
    _test_only_route_map_errors,
    build_api_usage_inventory,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPOSITORY_ROOT / "changepreneurship-backend"


def _extract_local_python_call_sites(source: str, **kwargs):
    """Keep parser-control tests executable under real Python HTTP semantics."""

    executable_source = source.replace(
        "'/api/", "'http://localhost:5000/api/"
    ).replace('"/api/', '"http://localhost:5000/api/')
    return _extract_call_sites(executable_source, **kwargs)


def _application_route_map(*, helpers_enabled: bool) -> dict[tuple[str, str], str]:
    environment = os.environ.copy()
    environment.update(
        {
            "AUTO_CREATE_SQLITE_SCHEMA": "false",
            "ENABLE_TEST_HELPERS": "true" if helpers_enabled else "false",
            "FLASK_ENV": "testing",
            "FLASK_SKIP_DOTENV": "1",
            "RATELIMIT_ENABLED": "false",
            "SANDBOX_EXECUTOR_ENABLED": "false",
            "SANDBOX_WEBHOOK_SECRET": "route-map-test-only-sandbox-secret",
            "SECRET_KEY": "route-map-test-only-secret-key",
        }
    )
    environment.pop("DATABASE_URL", None)
    script = (
        "import json\n"
        "from src.main import app\n"
        "routes = sorted((method, rule.rule, rule.endpoint) "
        "for rule in app.url_map.iter_rules() "
        "for method in (set(rule.methods) - {'HEAD', 'OPTIONS'}) "
        "if rule.rule.startswith('/api'))\n"
        "print('ROUTE_MAP=' + json.dumps(routes))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=BACKEND_ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )
    payload = next(
        line.removeprefix("ROUTE_MAP=")
        for line in result.stdout.splitlines()
        if line.startswith("ROUTE_MAP=")
    )
    return {(method, path): endpoint for method, path, endpoint in json.loads(payload)}


def test_every_registered_api_endpoint_has_a_concrete_caller_or_acceptance_probe(app):
    inventory = build_api_usage_inventory(app, REPOSITORY_ROOT)
    manifest, manifest_errors = _load_retention_manifest(REPOSITORY_ROOT)
    assert not inventory["unresolved_orphans"], (
        "Registered API endpoints must be wired to the frontend, a worker or "
        "operator script, or an executable acceptance probe. Retire routes "
        f"that have no caller: {inventory['unresolved_orphans']}"
    )
    assert not inventory["manifest_errors"]
    assert not inventory["unregistered_manifest_entries"]
    assert not inventory["redundant_manifest_entries"]
    assert not inventory["retired_endpoints_still_registered"]
    assert not manifest_errors
    assert inventory["retention_manifest_entry_count"] == len(manifest)
    assert inventory["retention_manifest_usage_class_counts"] == dict(
        sorted(Counter(entry["usage_class"] for entry in manifest.values()).items())
    )
    assert inventory["test_only_manifest_entry_count"] == sum(
        entry["usage_class"] == "test_only" for entry in manifest.values()
    )
    assert set(inventory["runtime_caller_counts_by_category"]) <= {
        "backend_service_or_worker",
        "frontend",
        "operator_script",
    }
    assert inventory["route_method_count"] == len(inventory["routes"])
    assert all(route["retention_reason"] for route in inventory["routes"])
    assert all(route["caller_categories"] for route in inventory["routes"])
    assert all(route["method"] for route in inventory["routes"])
    assert all(
        max(Counter(ref["category"] for ref in route["references"]).values()) <= 3
        for route in inventory["routes"]
    )


def test_platform_impact_reports_are_registered_acceptance_contracts(app):
    inventory = build_api_usage_inventory(app, REPOSITORY_ROOT)
    routes_by_endpoint = {route["endpoint"]: route for route in inventory["routes"]}
    expected_probes = {
        "metrics.get_platform_mao": (
            "changepreneurship-backend/tests/test_operator_diagnostics.py::"
            "test_platform_mao_report_fails_closed_without_allowlisted_owner"
        ),
        "metrics.get_platform_longitudinal_outcomes": (
            "changepreneurship-backend/tests/test_operator_diagnostics.py::"
            "test_longitudinal_outcome_report_is_allowlisted_and_suppresses_small_cells"
        ),
    }

    for endpoint, expected_probe in expected_probes.items():
        route = routes_by_endpoint[endpoint]
        assert route["usage_class"] == "acceptance_only"
        assert route["caller_categories"] == ["retention_manifest"]
        assert route["retention"]["acceptance"]["test"] == expected_probe


def test_api_usage_cli_matches_live_inventory(app):
    result = app.test_cli_runner().invoke(args=["api-usage-audit"])
    assert result.exit_code == 0, result.output
    cli_inventory = json.loads(result.output.strip().splitlines()[-1])
    expected = build_api_usage_inventory(app, REPOSITORY_ROOT)
    assert cli_inventory == expected
    assert set(cli_inventory["retired_endpoints"]) == RETIRED_ENDPOINTS


def test_test_only_routes_are_separated_between_real_application_modes():
    manifest, manifest_errors = _load_retention_manifest(REPOSITORY_ROOT)
    assert not manifest_errors
    production_routes = _application_route_map(helpers_enabled=False)
    helper_routes = _application_route_map(helpers_enabled=True)
    assert not _test_only_route_map_errors(
        manifest,
        production_routes,
        helper_routes,
    )


def test_route_matching_is_method_boundary_comment_and_converter_safe(tmp_path):
    source = """
import apiService from './services/api.js'
// apiService.post('/v1/actions/123')
apiService.get('/v1/actions/123')
apiService.post('/v1/actions/123/approve', {})
apiService.post('/v1/actions/not-an-int', {})
"""
    calls = _extract_call_sites(
        source,
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert {(call.method, call.target) for call in calls} == {
        ("GET", "/api/v1/actions/123"),
        ("POST", "/api/v1/actions/123/approve"),
        ("POST", "/api/v1/actions/not-an-int"),
    }

    matcher = _route_pattern("/api/v1/actions/<int:action_id>")
    assert matcher.fullmatch("/api/v1/actions/123")
    dynamic_calls = _extract_call_sites(
        "const actionId = selectActionId()\n"
        "fetch(`/api/v1/actions/${actionId}`)\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/dynamic.js",
    )
    assert len(dynamic_calls) == 1
    assert matcher.fullmatch(dynamic_calls[0].target)
    assert not matcher.fullmatch("/api/v1/actions/<dynamic>")

    static_numeric_calls = _extract_call_sites(
        "fetch(`/api/v1/actions/${-1}`)\n"
        "fetch(`/api/v1/actions/${+1e2}`)\n"
        "fetch(`/api/v1/actions/${1e309}`)\n"
        "fetch(`/api/v1/actions/${9007199254740993}`)\n"
        "fetch(`/api/v1/actions/${0x20000000000001}`)\n"
        "fetch(`/api/v1/actions/${9007199254740993n}`)\n"
        "fetch(`/api/v1/actions/${NaN}`)\n"
        "fetch(`/api/v1/actions/${Infinity}`)\n"
        "fetch(`/api/v1/actions/${-Infinity}`)\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/static-numeric.js",
    )
    assert [call.target for call in static_numeric_calls] == [
        "/api/v1/actions/-1",
        "/api/v1/actions/100",
        "/api/v1/actions/Infinity",
        "/api/v1/actions/9007199254740992",
        "/api/v1/actions/9007199254740992",
        "/api/v1/actions/9007199254740993",
        "/api/v1/actions/NaN",
        "/api/v1/actions/Infinity",
        "/api/v1/actions/-Infinity",
    ]
    assert not matcher.fullmatch(static_numeric_calls[0].target)
    assert matcher.fullmatch(static_numeric_calls[1].target)
    assert not matcher.fullmatch(static_numeric_calls[2].target)
    assert matcher.fullmatch(static_numeric_calls[3].target)
    assert matcher.fullmatch(static_numeric_calls[4].target)
    assert matcher.fullmatch(static_numeric_calls[5].target)
    assert all(
        not matcher.fullmatch(call.target) for call in static_numeric_calls[6:]
    )

    shadowed_nonfinite_calls = _extract_call_sites(
        "function load(Infinity, NaN) {\n"
        "  fetch(`/api/v1/actions/${Infinity}`)\n"
        "  fetch(`/api/v1/actions/${NaN}`)\n"
        "}\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/shadowed-nonfinite.js",
    )
    assert len(shadowed_nonfinite_calls) == 2
    assert all(matcher.fullmatch(call.target) for call in shadowed_nonfinite_calls)

    unsupported_static_calls = _extract_call_sites(
        "fetch(`/api/v1/actions/${1 + 2}`)\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/unsupported-static.js",
    )
    assert unsupported_static_calls == []

    line_continuation_source = (
        "if ('"
        + "\\"
        + "\n"
        + "') fetch('/api/v1/actions/123')\n"
        + "fetch('/api/v1/actions/"
        + "\\"
        + "\n"
        + "123')\n"
    )
    line_continuation_calls = _extract_call_sites(
        line_continuation_source,
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/line-continuation.js",
    )
    assert [call.target for call in line_continuation_calls] == [
        "/api/v1/actions/123"
    ]

    string_matcher = _route_pattern("/api/v1/items/<item>")
    assert not string_matcher.fullmatch("/api/v1/items/a%2Fb")
    assert not string_matcher.fullmatch("/api/v1/items/a%2fb?ignored=yes")
    assert string_matcher.fullmatch("/api/v1/items/a%5Cb#ignored")
    assert string_matcher.fullmatch(r"/api/v1/items/a\b")
    assert string_matcher.fullmatch("/api/v1/items/value?ignored=yes#fragment")
    assert not _route_pattern("/api/v1/items/a%3Fb").fullmatch(
        "/api/v1/items/a%3Fb"
    )
    assert _route_pattern("/api/v1/items/a?b").fullmatch("/api/v1/items/a%3Fb")
    assert _route_pattern("/api/v1/items/a#b").fullmatch("/api/v1/items/a%23b")
    assert _route_pattern("/api/v1/items/a%b").fullmatch("/api/v1/items/a%25b")
    assert _route_pattern("/api/v1/items/a%25b").fullmatch(
        "/api/v1/items/a%2525b"
    )
    assert _route_pattern("/api/v1/items/€").fullmatch(
        "/api/v1/items/%E2%82%AC"
    )

    transport_semantics_calls = _extract_call_sites(
        "fetch('/v1/actions/123')\n"
        "fetch(`${API_BASE_URL}/v1/actions/123`)\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/transport-semantics.js",
    )
    assert [call.target for call in transport_semantics_calls] == [
        "/v1/actions/123",
        "/api/v1/actions/123",
    ]
    assert not matcher.fullmatch(transport_semantics_calls[0].target)
    assert matcher.fullmatch(transport_semantics_calls[1].target)

    literal_interpolation_calls = _extract_call_sites(
        "fetch('/api/v1/actions/${actionId}')\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/literal-interpolation.js",
    )
    assert len(literal_interpolation_calls) == 1
    assert not matcher.fullmatch(literal_interpolation_calls[0].target)

    literal_sentinel_calls = _extract_local_python_call_sites(
        "import requests\n"
        "requests.get('/api/v1/actions/\\x00api-audit-dynamic\\x00')\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/literal-sentinel.py",
    )
    assert len(literal_sentinel_calls) == 1
    assert not matcher.fullmatch(literal_sentinel_calls[0].target)

    composed_literal_sentinel_calls = _extract_local_python_call_sites(
        "import requests\n"
        "requests.get('/api/v1/actions/' + "
        "'\\x00api-audit-' + 'dynamic\\x00')\n"
        "requests.get(f\"/api/v1/actions/"
        "\\x00api-audit-{'dynamic'}\\x00\")\n"
        "requests.get('/api/v1/actions/{}{}'.format("
        "'\\x00api-audit-', 'dynamic\\x00'))\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/composed-literal-sentinel.py",
    )
    assert len(composed_literal_sentinel_calls) == 3
    assert all(
        not matcher.fullmatch(call.target)
        for call in composed_literal_sentinel_calls
    )

    joined_literal_sentinel_calls = _extract_local_python_call_sites(
        "import requests\n"
        "requests.get(''.join(["
        "'/api/v1/actions/\\x00api-audit-', 'dynamic\\x00']))\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/joined-literal-sentinel.py",
    )
    assert not joined_literal_sentinel_calls

    complex_format_calls = _extract_local_python_call_sites(
        "import requests\n"
        "width = select_width()\n"
        "requests.get('/api/v1/actions/{:{}}'.format(12, width))\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/complex-format.py",
    )
    assert not complex_format_calls

    nested_dynamic_calls = _extract_local_python_call_sites(
        "import requests\n"
        "runtime_id = select_runtime_id()\n"
        "segment = f'{runtime_id}'\n"
        "requests.get(f'/api/v1/actions/{segment}')\n"
        "requests.get('/api/v1/actions/{}'.format(segment))\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/nested-dynamic.py",
    )
    assert len(nested_dynamic_calls) == 2
    assert all(matcher.fullmatch(call.target) for call in nested_dynamic_calls)
    assert not matcher.fullmatch("/api/v1/actions/123/approve")
    assert not matcher.fullmatch("/api/v1/actions/not-an-int")

    escaped_child_calls = _extract_call_sites(
        r"fetch('/api/v1/actions/123\u002Fapprove', {method: 'POST'})" "\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/escaped-child.js",
    )
    assert [(call.method, call.target) for call in escaped_child_calls] == [
        ("POST", "/api/v1/actions/123/approve")
    ]
    assert not matcher.fullmatch(escaped_child_calls[0].target)

    float_matcher = _route_pattern("/api/v1/scores/<float:value>")
    assert float_matcher.fullmatch("/api/v1/scores/1.5")
    assert not float_matcher.fullmatch("/api/v1/scores/1")

    uuid_matcher = _route_pattern("/api/v1/items/<uuid:item_id>")
    assert uuid_matcher.fullmatch(
        "/api/v1/items/00000000-0000-0000-0000-000000000000"
    )

    path_matcher = _route_pattern("/api/v1/files/<path:filename>")
    assert path_matcher.fullmatch("/api/v1/files/one/two.txt")
    assert not path_matcher.fullmatch("/api/v1/files//two.txt")

    bounded_int_matcher = _route_pattern(
        "/api/v1/bounded/<int(min=10,max=20):item_id>"
    )
    assert bounded_int_matcher.fullmatch("/api/v1/bounded/10")
    assert bounded_int_matcher.fullmatch("/api/v1/bounded/20")
    assert not bounded_int_matcher.fullmatch("/api/v1/bounded/9")
    assert not bounded_int_matcher.fullmatch("/api/v1/bounded/21")

    class EvenIntConverter(BaseConverter):
        regex = r"\d+"

        def to_python(self, value):
            parsed = int(value)
            if parsed % 2:
                raise ValueError("odd values are outside this route contract")
            return parsed

    custom_app = Flask("custom-converter")
    custom_app.url_map.converters["even_int"] = EvenIntConverter

    @custom_app.get("/api/v1/custom/<even_int:item_id>")
    def custom_converter_route(item_id):
        return {"item_id": item_id}

    custom_rule = next(
        rule
        for rule in custom_app.url_map.iter_rules()
        if rule.rule.startswith("/api/v1/custom/")
    )
    custom_matcher = _route_pattern(custom_rule)
    assert custom_matcher.fullmatch("/api/v1/custom/12")
    assert not custom_matcher.fullmatch("/api/v1/custom/11")

    frontend = tmp_path / "changepreneurship-enhanced" / "src"
    frontend.mkdir(parents=True)
    (frontend / "example.js").write_text(source, encoding="utf-8")
    (frontend / "custom.js").write_text(
        "import apiService from './services/api.js'\n"
        "apiService.get('/v1/custom/12')\n",
        encoding="utf-8",
    )
    (frontend / "example.test.js").write_text(
        "apiService.post('/v1/actions/123', {})\n",
        encoding="utf-8",
    )
    for test_name in (
        "example_test.js",
        "example-test.js",
        "test-example.js",
    ):
        (frontend / test_name).write_text(
            "import apiService from './services/api.js'\n"
            "apiService.post('/v1/actions/123', {})\n",
            encoding="utf-8",
        )
    frontend_tests = frontend / "tests"
    frontend_tests.mkdir()
    (frontend_tests / "negative.js").write_text(
        "import apiService from '../services/api.js'\n"
        "apiService.post('/v1/actions/123', {})\n",
        encoding="utf-8",
    )
    backend_tests = tmp_path / "changepreneurship-backend" / "tests"
    backend_tests.mkdir(parents=True)
    (backend_tests / "test_negative_only.py").write_text(
        "def test_negative_only(client):\n"
        "    response = client.post('/api/v1/actions/123')\n"
        "    assert response.status_code == 404\n",
        encoding="utf-8",
    )
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "test_negative_only.py").write_text(
        "import requests\nrequests.post('/api/v1/actions/123')\n",
        encoding="utf-8",
    )
    (scripts / "negative_only_test.py").write_text(
        "import requests\nrequests.post('/api/v1/actions/123')\n",
        encoding="utf-8",
    )
    (scripts / "negative.Tests.ps1").write_text(
        "Invoke-RestMethod -Uri '/api/v1/actions/123' -Method POST\n",
        encoding="utf-8",
    )
    backend_src_tests = tmp_path / "changepreneurship-backend" / "src" / "tests"
    backend_src_tests.mkdir(parents=True)
    (backend_src_tests / "test_client.py").write_text(
        "import requests\nrequests.post('/api/v1/actions/123')\n",
        encoding="utf-8",
    )
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "API_RETENTION_MANIFEST.json").write_text(
        json.dumps({"schema_version": 1, "contracts": []}),
        encoding="utf-8",
    )
    custom_inventory = build_api_usage_inventory(custom_app, tmp_path)
    assert not custom_inventory["unresolved_orphans"]
    assert custom_inventory["routes"][0]["usage_class"] == "frontend"

    fake_app = Flask(__name__)

    @fake_app.post("/api/v1/actions/<int:action_id>")
    def action_parent(action_id):
        return {"action_id": action_id}

    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["unresolved_orphans"] == [
        {
            "endpoint": "action_parent",
            "method": "POST",
            "path": "/api/v1/actions/<int:action_id>",
        }
    ]


def test_api_service_wrapper_requires_a_runtime_consumer(tmp_path):
    frontend = tmp_path / "changepreneurship-enhanced" / "src"
    services = frontend / "services"
    services.mkdir(parents=True)
    (services / "api.js").write_text(
        "class ApiService {\n"
        "  getWrapperOnlyResource() {\n"
        "    return this.get('/v1/wrapper-only')\n"
        "  }\n"
        "  checkApiHealth() {\n"
        "    return fetch(`${API_BASE_URL}/health`)\n"
        "  }\n"
        "}\n"
        "export default new ApiService()\n",
        encoding="utf-8",
    )
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "API_RETENTION_MANIFEST.json").write_text(
        json.dumps({"schema_version": 1, "contracts": []}),
        encoding="utf-8",
    )
    app = Flask("wrapper-reachability")

    @app.get("/api/v1/wrapper-only")
    def wrapper_only_resource():
        return {"resource": []}

    @app.get("/api/health")
    def api_health():
        return {"status": "healthy"}

    inventory = build_api_usage_inventory(app, tmp_path)
    assert inventory["unresolved_orphans"] == [
        {"endpoint": "api_health", "method": "GET", "path": "/api/health"},
        {
            "endpoint": "wrapper_only_resource",
            "method": "GET",
            "path": "/api/v1/wrapper-only",
        },
    ]

    (frontend / "consumer.js").write_text(
        "import apiService from './services/api.js'\n"
        "apiService.getWrapperOnlyResource()\n",
        encoding="utf-8",
    )
    inventory = build_api_usage_inventory(app, tmp_path)
    assert inventory["unresolved_orphans"] == [
        {"endpoint": "api_health", "method": "GET", "path": "/api/health"}
    ]
    wrapper_route = next(
        route
        for route in inventory["routes"]
        if route["path"] == "/api/v1/wrapper-only"
    )
    assert wrapper_route["usage_class"] == "frontend"
    assert wrapper_route["references"] == [
        {
            "category": "frontend",
            "path": "changepreneurship-enhanced/src/services/api.js",
            "line": 3,
        }
    ]

    (frontend / "health-consumer.js").write_text(
        "import apiService from './services/api.js'\n"
        "apiService.checkApiHealth()\n",
        encoding="utf-8",
    )
    inventory = build_api_usage_inventory(app, tmp_path)
    assert not inventory["unresolved_orphans"]
    health_route = next(
        route for route in inventory["routes"] if route["path"] == "/api/health"
    )
    assert health_route["references"] == [
        {
            "category": "frontend",
            "path": "changepreneurship-enhanced/src/services/api.js",
            "line": 6,
        }
    ]


def test_call_extractors_ignore_ambiguous_or_non_http_calls():
    javascript_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "apiService.get('/api/v1/before-shadow')\n"
        "let reassigned = apiService\n"
        "reassigned.get('/api/v1/reassigned-before')\n"
        "{ reassigned = apiCache }\n"
        "reassigned.get('/api/v1/reassigned-after')\n"
        "function shadowed(apiService, fetch) {\n"
        "  apiService.post('/api/v1/parameter-shadow')\n"
        "  fetch('/api/v1/fetch-parameter-shadow')\n"
        "}\n"
        "for (let apiService = apiCache; false; ) {\n"
        "  apiService.get('/api/v1/loop-shadow')\n"
        "}\n"
        "apiService.get('/api/v1/after-loop-shadow')\n"
        "for (const fetch of []) { fetch('/api/v1/loop-fetch-shadow') }\n"
        "fetch('/api/v1/after-loop-fetch-shadow')\n"
        "{ const apiService = apiCache; "
        "apiService.get('/api/v1/block-shadow') }\n"
        "apiService.get('/api/v1/after-shadow')\n"
        "fetch('/api/v1/items', { method: selectedMethod })\n"
        "apiCache.get('/api/v1/items')\n"
        "const fakeSource = new Map()\n"
        "fakeSource.get('/api/v1/items')\n"
        "const fakeImport = \"import fake from './services/api.js'\"\n"
        "fake.get('/api/v1/fake')\n"
        "const fakeShadow = 'const fetch = local'\n"
        "const FETCH = localFetch\n"
        "fetch('/api/v1/global')\n"
        "const regex = /apiService\\.post\\('\\/api\\/v1\\/regex'\\)/\n"
        "const jsx = <code>apiService.post('/api/v1/jsx-text')</code>\n"
        "const recoverableJsx = <h1>Privacy & Consent</h1>\n"
        "apiService.get('/api/v1/after-recoverable-jsx-error')\n"
        "apiService.request('/mvp/actions?per_page=20')\n"
        "fetch('/api/v1/nested', {body: JSON.stringify({method: 'POST'})})\n"
        "apiService.request('/api/v1/created', {method: 'POST'})\n"
        "apiService.request('/api/v1/spread-only', {...options})\n"
        "apiService.request('/api/v1/shorthand', {method})\n"
        "apiService.request('/api/v1/computed-method', "
        "{['method']: 'POST'})\n"
        "apiService.request('/api/v1/getter-method', "
        "{get method() { return 'POST' }})\n"
        "apiService.request('/api/v1/duplicate', "
        "{method: 'GET', method: 'POST'})\n"
        "apiService.request('/api/v1/late-spread', "
        "{method: 'POST', ...options})\n"
        "apiService.request('/api/v1/late-method', "
        "{...options, method: 'PATCH'})\n"
        "apiService.request('/api/v1/uppercase-key', {METHOD: 'POST'})\n"
        "import axios from 'axios'\n"
        "const transport = axios.create({})\n"
        "transport.post('/api/v1/transport')\n"
        "const externalTransport = axios.create("
        "{baseURL: 'https://evil.example'})\n"
        "externalTransport.get('/api/v1/external-factory')\n"
        "const protocolRelativeTransport = axios.create("
        "{baseURL: '//evil.example'})\n"
        "protocolRelativeTransport.get('/api/v1/protocol-relative-factory')\n"
        "const deceptiveLocalTransport = axios.create("
        "{baseURL: 'https://evil.example\\\\@localhost'})\n"
        "deceptiveLocalTransport.get('/api/v1/deceptive-local-factory')\n"
        "const dynamicTransport = axios.create({baseURL})\n"
        "dynamicTransport.get('/api/v1/dynamic-factory')\n"
        "const localTransport = axios.create("
        "{baseURL: 'http://localhost:5000'})\n"
        "localTransport.get('/api/v1/local-factory')\n"
        "const prefixedTransport = axios.create("
        "{baseURL: 'http://localhost:5000/prefix'})\n"
        "prefixedTransport.get('/api/v1/prefixed-factory')\n"
        "prefixedTransport.get('../api/v1/dot-segment-factory')\n"
        "prefixedTransport.get('%2e%2e/api/v1/encoded-dot-factory')\n"
        "const relativePrefixedTransport = axios.create("
        "{baseURL: '/relative-prefix'})\n"
        "relativePrefixedTransport.get('/api/v1/relative-prefixed-factory')\n"
        "const wrongPortTransport = axios.create("
        "{baseURL: 'http://localhost:5999'})\n"
        "wrongPortTransport.get('/api/v1/wrong-port-factory')\n"
        "const wrongSchemeTransport = axios.create("
        "{baseURL: 'https://localhost:5000'})\n"
        "wrongSchemeTransport.get('/api/v1/wrong-scheme-factory')\n"
        "const commonjsAxios = require('axios')\n"
        "commonjsAxios.get('/api/v1/commonjs')\n"
        "function shadowedRequire(require) {\n"
        "  const client = require('axios')\n"
        "  client.get('/api/v1/shadowed-require')\n"
        "}\n"
        "const { defaults } = axios\n"
        "defaults.get('/api/v1/destructured-axios')\n"
        "let destructuredClient = apiService\n"
        ";[destructuredClient] = [apiCache]\n"
        "destructuredClient.get('/api/v1/destructured-assignment')\n"
        "let logicalClient = apiService\n"
        "logicalClient ||= apiCache\n"
        "logicalClient.get('/api/v1/logical-assignment')\n"
        "let updatedClient = apiService\n"
        "updatedClient++\n"
        "updatedClient.get('/api/v1/update-expression')\n"
        "let conditionalClient = apiCache\n"
        "if (selectedClient) { conditionalClient = apiCache } "
        "else { conditionalClient = apiService }\n"
        "conditionalClient.get('/api/v1/conditional-client')\n"
        "let branchClient = apiCache\n"
        "if (selectedClient) { branchClient = apiService } "
        "else { branchClient.get('/api/v1/branch-alternative') }\n"
        "let catchClient = apiService\n"
        "try { catchClient = apiCache; mayThrow(); "
        "catchClient = apiService } "
        "catch { catchClient.get('/api/v1/catch-intermediate') }\n"
        "let finallyClient = apiService\n"
        "try { finallyClient = apiCache; mayThrow(); "
        "finallyClient = apiService } "
        "finally { finallyClient.get('/api/v1/finally-intermediate') }\n"
        "let ternaryClient = apiCache\n"
        "selectedClient ? (ternaryClient = apiService) : "
        "ternaryClient.get('/api/v1/ternary-alternative')\n"
        "let switchClient = apiCache\n"
        "switch (selectedClient) { "
        "case 'service': switchClient = apiService; break; "
        "case 'cache': switchClient.get('/api/v1/switch-alternative') }\n"
        "let repeatedClient = apiService\n"
        "for (const item of items) { "
        "repeatedClient.get('/api/v1/loop-reentry'); "
        "repeatedClient = apiCache }\n"
        "let repeatedDeferred = apiService\n"
        "function useThenShadow() {\n"
        "  repeatedDeferred.get('/api/v1/function-reentry')\n"
        "  repeatedDeferred = apiCache\n"
        "}\n"
        "let loopClient = apiCache\n"
        "for (const item of items) { loopClient = apiService }\n"
        "loopClient.get('/api/v1/conditional-loop-client')\n"
        "let shortClient = apiCache\n"
        "selectedClient && (shortClient = apiService)\n"
        "shortClient.get('/api/v1/conditional-short-client')\n"
        "let deferredClient = apiCache\n"
        "function configureDeferredClient() {\n"
        "  deferredClient = apiService\n"
        "  deferredClient.get('/api/v1/deferred-inside')\n"
        "}\n"
        "deferredClient.get('/api/v1/deferred-after')\n"
        "let conciseDeferredClient = apiCache\n"
        "const configureConciseDeferred = () => "
        "conciseDeferredClient = apiService\n"
        "conciseDeferredClient.get('/api/v1/concise-deferred-after')\n"
        "transport.get('https://evil.example/api/v1/external')\n"
        "transport.get('//evil.example/api/v1/protocol-relative')\n"
        "transport.get('https://evil.example\\\\@localhost/api/v1/deceptive-local')\n"
        "transport.get('http://localhost:5000/api/v1/local')\n"
        "transport.get('http://localhost:5999/api/v1/wrong-port')\n"
        "transport.get('https://localhost:5000/api/v1/wrong-scheme')\n"
        "fetch(`/api/v1/static-template/${'not-an-int'}`)\n"
        "fetch(`/api/v1/static-template/${123}`)\n"
        "const example = \"apiService.post('/api/v1/items')\"\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert {(call.method, call.target) for call in javascript_calls} == {
        ("GET", "/api/api/v1/before-shadow"),
        ("GET", "/api/api/v1/reassigned-before"),
        ("GET", "/api/api/v1/after-shadow"),
        ("GET", "/api/api/v1/after-loop-shadow"),
        ("GET", "/api/v1/after-loop-fetch-shadow"),
        ("GET", "/api/v1/nested"),
        ("GET", "/api/v1/global"),
        ("GET", "/api/api/v1/after-recoverable-jsx-error"),
        ("GET", "/api/mvp/actions"),
        ("GET", "/api/v1/local"),
        ("GET", "/api/v1/local-factory"),
        ("GET", "/prefix/api/v1/prefixed-factory"),
        ("GET", "/api/v1/dot-segment-factory"),
        ("GET", "/api/v1/encoded-dot-factory"),
        ("GET", "/relative-prefix/api/v1/relative-prefixed-factory"),
        ("GET", "/api/v1/commonjs"),
        ("GET", "/api/api/v1/deferred-inside"),
        ("GET", "/api/v1/static-template/not-an-int"),
        ("GET", "/api/v1/static-template/123"),
        ("POST", "/api/api/v1/created"),
        ("POST", "/api/api/v1/duplicate"),
        ("POST", "/api/v1/transport"),
        ("PATCH", "/api/api/v1/late-method"),
        ("GET", "/api/api/v1/uppercase-key"),
    }

    reassigned_global_calls = _extract_call_sites(
        "fetch('/api/v1/before-direct-reassignment')\n"
        "fetch = localFetch\n"
        "fetch('/api/v1/after-direct-reassignment')\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert {(call.method, call.target) for call in reassigned_global_calls} == {
        ("GET", "/api/v1/before-direct-reassignment"),
    }

    loop_reassigned_global_calls = _extract_call_sites(
        "fetch('/api/v1/before-loop-reassignment')\n"
        "for (fetch of values) { fetch('/api/v1/inside-loop-reassignment') }\n"
        "fetch('/api/v1/after-loop-reassignment')\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert {(call.method, call.target) for call in loop_reassigned_global_calls} == {
        ("GET", "/api/v1/before-loop-reassignment"),
    }

    deferred_late_reassignment_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "function deferredRequest() {\n"
        "  apiService.get('/api/v1/deferred-late-reassignment')\n"
        "}\n"
        "apiService = fakeClient\n"
        "deferredRequest()\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert deferred_late_reassignment_calls == []

    nested_deferred_reassignment_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "function makeDeferredRequest() {\n"
        "  return () => apiService.get('/api/v1/nested-deferred-reassignment')\n"
        "}\n"
        "const deferredRequest = makeDeferredRequest()\n"
        "apiService = fakeClient\n"
        "deferredRequest()\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert nested_deferred_reassignment_calls == []

    do_condition_reassignment_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "let client = apiService\n"
        "do { client.get('/api/v1/do-condition') } "
        "while ((client = fakeClient))\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert do_condition_reassignment_calls == []

    while_condition_reentry_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "let client = apiService\n"
        "while (client.get('/api/v1/while-condition')) { client = fakeClient }\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert while_condition_reentry_calls == []

    for_update_reentry_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "let client = fakeClient\n"
        "for (; keepGoing; client = apiService) { "
        "client.get('/api/v1/for-update-reentry') }\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert for_update_reentry_calls == []

    fake_service_calls = _extract_call_sites(
        "const docs = 'class ApiService {}'\n"
        "this.get('/api/v1/fake-service')\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/services/api.js",
    )
    assert fake_service_calls == []

    python_transport_semantics_calls = _extract_call_sites(
        "import httpx\n"
        "import requests\n"
        "requests.get('/api/v1/requests-relative')\n"
        "requests.get('http://localhost:5000/api/v1/requests-absolute')\n"
        "requests.get(' http://localhost:5000/api/v1/requests-leading')\n"
        "requests.get('http://localhost:5000/api/v1/requests-trailing ')\n"
        "requests.Session().get('/api/v1/session-relative')\n"
        "requests.Session().get("
        "'http://localhost:5000/api/v1/session-absolute')\n"
        "httpx.get('/api/v1/httpx-relative')\n"
        "httpx.get('http://localhost:5000/api/v1/httpx-absolute')\n"
        "httpx.get(' http://localhost:5000/api/v1/httpx-leading')\n"
        "httpx.get('http://localhost:5000/api/v1/httpx-trailing ')\n"
        "no_base = httpx.Client()\n"
        "no_base.get('/api/v1/no-base-relative')\n"
        "no_base.get('http://localhost:5000/api/v1/no-base-absolute')\n"
        "prefixed = httpx.Client("
        "base_url='http://localhost:5000/prefix')\n"
        "prefixed.get('/api/v1/prefixed')\n"
        "prefixed.get('../api/v1/httpx-dot-segment')\n"
        "prefixed.get(' /api/v1/httpx-leading-relative')\n"
        "prefixed.get('/api/v1/httpx-trailing-relative ')\n"
        "prefixed.get('ftp://localhost:5000/api/v1/unsupported-scheme')\n"
        "external = httpx.Client(base_url='https://evil.example/prefix')\n"
        "external.get('/api/v1/external')\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/transport-semantics.py",
    )
    assert {
        (call.method, call.target) for call in python_transport_semantics_calls
    } == {
        ("GET", "/api/v1/requests-absolute"),
        ("GET", "/api/v1/requests-leading"),
        ("GET", "/api/v1/requests-trailing "),
        ("GET", "/api/v1/session-absolute"),
        ("GET", "/api/v1/httpx-absolute"),
        ("GET", "/api/v1/httpx-trailing "),
        ("GET", "/api/v1/no-base-absolute"),
        ("GET", "/prefix/api/v1/prefixed"),
        ("GET", "/api/v1/httpx-dot-segment"),
        ("GET", "/prefix/ /api/v1/httpx-leading-relative"),
        ("GET", "/prefix/api/v1/httpx-trailing-relative "),
    }

    python_calls = _extract_local_python_call_sites(
        "mapping.get('/api/v1/items')\n"
        "cache_client.get('/api/v1/items')\n"
        "import httpx\n"
        "import requests as outbound_http\n"
        "outbound_http.post('/api/v1/before-shadow')\n"
        "def shadowed(outbound_http):\n"
        "    outbound_http.post('/api/v1/parameter-shadow')\n"
        "class ShadowedClient:\n"
        "    outbound_http = object()\n"
        "    outbound_http.post('/api/v1/class-shadow')\n"
        "outbound_http.post('/api/v1/after-class')\n"
        "holder.client = outbound_http\n"
        "def deleted_attribute():\n"
        "    del holder.client\n"
        "    holder.client.get('/api/v1/deleted-attribute')\n"
        "def global_shadow():\n"
        "    global outbound_http\n"
        "    outbound_http = object()\n"
        "    outbound_http.post('/api/v1/global-shadow')\n"
        "def deleted_global():\n"
        "    global outbound_http\n"
        "    del outbound_http\n"
        "    outbound_http.get('/api/v1/deleted-global')\n"
        "def conditional_import(flag):\n"
        "    if flag:\n"
        "        conditional_http = object()\n"
        "    else:\n"
        "        import requests as conditional_http\n"
        "    conditional_http.get('/api/v1/conditional-import')\n"
        "def consistent_import(flag):\n"
        "    if flag:\n"
        "        import requests as consistent_http\n"
        "    else:\n"
        "        import httpx as consistent_http\n"
        "    consistent_http.get('/api/v1/consistent-import')\n"
        "def loop_binding(items):\n"
        "    loop_http = object()\n"
        "    for item in items:\n"
        "        loop_http = outbound_http\n"
        "        loop_http.get('/api/v1/loop-inside')\n"
        "    loop_http.get('/api/v1/loop-after')\n"
        "def loop_reentry_binding(items):\n"
        "    reentry_http = outbound_http\n"
        "    for item in items:\n"
        "        reentry_http.get('/api/v1/python-loop-reentry')\n"
        "        reentry_http = object()\n"
        "def while_binding(flag):\n"
        "    while_http = object()\n"
        "    while flag:\n"
        "        while_http = outbound_http\n"
        "    while_http.get('/api/v1/while-after')\n"
        "def try_binding():\n"
        "    try_http = object()\n"
        "    try:\n"
        "        try_http = outbound_http\n"
        "        try_http.get('/api/v1/try-inside')\n"
        "    except Exception:\n"
        "        pass\n"
        "    try_http.get('/api/v1/try-after')\n"
        "def try_intermediate_binding(flag):\n"
        "    intermediate_http = outbound_http\n"
        "    try:\n"
        "        if flag:\n"
        "            intermediate_http = object()\n"
        "            may_raise()\n"
        "            intermediate_http = outbound_http\n"
        "    except Exception:\n"
        "        intermediate_http.get('/api/v1/try-intermediate-handler')\n"
        "def try_star_binding():\n"
        "    star_http = outbound_http\n"
        "    try:\n"
        "        may_raise_group()\n"
        "    except* ValueError:\n"
        "        star_http = object()\n"
        "    except* TypeError:\n"
        "        star_http.get('/api/v1/try-star-handler')\n"
        "def short_binding(flag):\n"
        "    short_http = object()\n"
        "    flag and (short_http := outbound_http)\n"
        "    short_http.get('/api/v1/short-after')\n"
        "def match_shadow(value):\n"
        "    outbound_http.get('/api/v1/before-match-shadow')\n"
        "    match value:\n"
        "        case {'client': outbound_http}:\n"
        "            outbound_http.get('/api/v1/match-shadow')\n"
        "outbound_http.post('/api/v1/after-global-function-definition')\n"
        "outbound_http.post('/api/v1/after-shadow')\n"
        "[outbound_http.get('/api/v1/comprehension-shadow') "
        "for outbound_http in clients]\n"
        "[item for item in outbound_http.get('/api/v1/comprehension-source')]\n"
        "outbound_http.get('/api/v1/after-comprehension')\n"
        "url = '/api/v1/old-binding'\n"
        "outbound_http.get(url)\n"
        "url = '/api/v1/new-binding'\n"
        "outbound_http.get(url)\n"
        "outbound_http.request('PATCH', '/api/v1/request-positional')\n"
        "outbound_http.request(method='DELETE', url='/api/v1/request-keyword')\n"
        "outbound_http.get(url='/api/v1/url-keyword')\n"
        "outbound_http.request(selected_method, '/api/v1/dynamic-method')\n"
        "httpx.Headers().get('/api/v1/not-a-client')\n"
        "external_client = httpx.Client(base_url='https://evil.example')\n"
        "external_client.get('/api/v1/external-client')\n"
        "local_client = httpx.Client(base_url='http://localhost:5000')\n"
        "local_client.get('/api/v1/local-client')\n"
        "session_client = outbound_http.Session()\n"
        "session_client.post('/api/v1/session-client')\n"
        "with httpx.Client(base_url='http://localhost:5000') as scoped_client:\n"
        "    scoped_client.put('/api/v1/scoped-client')\n"
        "async def use_async_client():\n"
        "    async with httpx.AsyncClient() as async_client:\n"
        "        await async_client.delete('/api/v1/async-client')\n"
        "outbound_http.get('https://evil.example/api/v1/external')\n"
        "outbound_http.get('http://127.0.0.1:5000/api/v1/local')\n"
        "outbound_http.get(f\"/api/v1/static-f/{'not-an-int'}\")\n"
        "outbound_http.get('/api/v1/static-format/{}'.format('not-an-int'))\n"
        "outbound_http.get(f'/api/v1/static-f/{123}')\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert {(call.method, call.target) for call in python_calls} == {
        ("POST", "/api/v1/before-shadow"),
        ("POST", "/api/v1/after-class"),
        ("POST", "/api/v1/after-global-function-definition"),
        ("POST", "/api/v1/after-shadow"),
        ("GET", "/api/v1/comprehension-source"),
        ("GET", "/api/v1/after-comprehension"),
        ("GET", "/api/v1/old-binding"),
        ("GET", "/api/v1/new-binding"),
        ("PATCH", "/api/v1/request-positional"),
        ("DELETE", "/api/v1/request-keyword"),
        ("GET", "/api/v1/url-keyword"),
        ("GET", "/api/v1/local-client"),
        ("POST", "/api/v1/session-client"),
        ("PUT", "/api/v1/scoped-client"),
        ("DELETE", "/api/v1/async-client"),
        ("GET", "/api/v1/local"),
        ("GET", "/api/v1/static-f/not-an-int"),
        ("GET", "/api/v1/static-format/not-an-int"),
        ("GET", "/api/v1/static-f/123"),
        ("GET", "/api/v1/consistent-import"),
        ("GET", "/api/v1/loop-inside"),
        ("GET", "/api/v1/try-inside"),
    }

    deferred_python_reassignment_calls = _extract_local_python_call_sites(
        "import requests as outbound_http\n"
        "def deferred_request():\n"
        "    outbound_http.get('/api/v1/python-deferred-late-reassignment')\n"
        "outbound_http = object()\n"
        "deferred_request()\n",
        suffix=".py",
        category="backend",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert deferred_python_reassignment_calls == []

    deferred_generator_reassignment_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "gen = (client.get('/api/v1/generator-late') for _ in [1])\n"
        "client = object()\n"
        "list(gen)\n",
        suffix=".py",
        category="backend",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert deferred_generator_reassignment_calls == []

    failed_match_guard_capture_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "value = {'client': object()}\n"
        "match value:\n"
        "    case {'client': client} if False:\n"
        "        pass\n"
        "    case _:\n"
        "        client.get('/api/v1/match-guard-late')\n",
        suffix=".py",
        category="backend",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert failed_match_guard_capture_calls == []

    try_finally_reassignment_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "try:\n"
        "    client = object()\n"
        "    may_raise()\n"
        "    import requests as client\n"
        "finally:\n"
        "    client.get('/api/v1/python-finally-intermediate')\n",
        suffix=".py",
        category="backend",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert try_finally_reassignment_calls == []

    stable_try_finally_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "try:\n"
        "    may_raise()\n"
        "finally:\n"
        "    client.get('/api/v1/python-finally-stable')\n",
        suffix=".py",
        category="backend",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert {(call.method, call.target) for call in stable_try_finally_calls} == {
        ("GET", "/api/v1/python-finally-stable"),
    }

    convergent_try_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "try:\n"
        "    client = object()\n"
        "    may_raise()\n"
        "    import requests as client\n"
        "except Exception:\n"
        "    import requests as client\n"
        "client.get('/api/v1/python-try-convergent')\n",
        suffix=".py",
        category="backend",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert {(call.method, call.target) for call in convergent_try_calls} == {
        ("GET", "/api/v1/python-try-convergent"),
    }

    else_finally_reassignment_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "try:\n"
        "    pass\n"
        "else:\n"
        "    client = object()\n"
        "    may_raise()\n"
        "    import requests as client\n"
        "finally:\n"
        "    client.get('/api/v1/python-else-finally-intermediate')\n",
        suffix=".py",
        category="backend",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert else_finally_reassignment_calls == []

    handler_finally_reassignment_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "try:\n"
        "    may_raise()\n"
        "except Exception:\n"
        "    client = object()\n"
        "    may_raise_again()\n"
        "    import requests as client\n"
        "finally:\n"
        "    client.get('/api/v1/python-handler-finally-intermediate')\n",
        suffix=".py",
        category="backend",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert handler_finally_reassignment_calls == []

    try_star_finally_reassignment_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "try:\n"
        "    may_raise_group()\n"
        "except* ValueError:\n"
        "    client = object()\n"
        "    may_raise_again()\n"
        "    import requests as client\n"
        "finally:\n"
        "    client.get('/api/v1/python-try-star-finally-intermediate')\n",
        suffix=".py",
        category="backend",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert try_star_finally_reassignment_calls == []

    while_condition_reentry_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "while client.get('/api/v1/python-while-condition'):\n"
        "    client = object()\n",
        suffix=".py",
        category="backend",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert while_condition_reentry_calls == []

    powershell_calls = _extract_call_sites(
        "# Invoke-RestMethod -Uri '/api/v1/ignored' -Method POST\n"
        "<# Invoke-WebRequest -Uri '/api/v1/also-ignored' #>\n"
        "$example = \"Invoke-RestMethod -Uri '/api/v1/string' -Method POST\"\n"
        "$here = @'\nInvoke-WebRequest -Uri '/api/v1/here-string' -Method PUT\n'@\n"
        "$embedded = @'\ntext '@ remains literal\n"
        "<# still literal inside the here-string #>\n"
        "Invoke-WebRequest -Uri '/api/v1/embedded-here-string' -Method PUT\n"
        "'@\n"
        "$quoted = 'text '' Invoke-RestMethod -Uri \"/api/v1/quoted\" -Method POST'\n"
        "Invoke-RestMethod `\n"
        "  -Uri '/api/v1/continued' `\n"
        "  -Method POST\n"
        "Invoke-WebRequest -Uri '/api/v1/quoted-method' -Method 'PATCH'\n"
        "Invoke-WebRequest -Uri '/api/v1/dynamic-method' -Method $method\n"
        "Invoke-WebRequest -Uri $uri -Method POST\n"
        "Invoke-WebRequest -Uri 'https://evil.example/api/v1/external' -Method GET\n"
        "Invoke-WebRequest -Uri http://localhost:5000/api/v1/unquoted -Method PUT\n"
        "Invoke-RestMethod; Write-Host -Uri '/api/v1/later-command' -Method POST\n"
        "Invoke-RestMethod -Uri '/api/v1/items' -Method POST\n",
        suffix=".ps1",
        category="operator_script",
        relative_path="scripts/example.ps1",
    )
    assert {(call.method, call.target) for call in powershell_calls} == {
        ("POST", "/api/v1/continued"),
        ("PATCH", "/api/v1/quoted-method"),
        ("PUT", "/api/v1/unquoted"),
        ("POST", "/api/v1/items")
    }


def _extract_powershell_test_pairs(source):
    calls = _extract_call_sites(
        source,
        suffix=".ps1",
        category="operator_script",
        relative_path="scripts/example.ps1",
    )
    return [(call.method, call.target) for call in calls]


def test_powershell_extractor_honors_here_string_terminators():
    calls = _extract_powershell_test_pairs(
        "$single = @'\n"
        "  '@\n"
        "Invoke-RestMethod -Uri '/api/v1/still-single-here' -Method POST\n"
        "'@\n"
        '$double = @"\n'
        '  "@\n'
        "Invoke-WebRequest -Uri '/api/v1/still-double-here' -Method PUT\n"
        '"@\n'
        "$single_trailing = @'\n"
        "content\n"
        "'@; Invoke-RestMethod -Uri '/api/v1/after-single-here' -Method POST\n"
        '$double_trailing = @"\n'
        "content\n"
        '"@; Invoke-WebRequest -Uri \'/api/v1/after-double-here\' -Method PUT\n'
    )

    assert calls == [
        ("POST", "/api/v1/after-single-here"),
        ("PUT", "/api/v1/after-double-here"),
    ]


def test_powershell_extractor_respects_command_boundaries():
    calls = _extract_powershell_test_pairs(
        "Invoke-RestMethod -Uri '/api/v1/first' -Method GET && "
        "Invoke-WebRequest -Uri '/api/v1/second' -Method POST\n"
        "Invoke-RestMethod -Uri '/api/v1/default' && Send-Thing -Method POST\n"
        "$grouped = (Invoke-RestMethod -Uri '/api/v1/grouped') -and "
        "(Send-Thing -Method PATCH)\n"
        "Invoke-RestMethod -Uri '/api/v1/background' & Send-Thing -Method PUT\n"
        "MyInvoke-WebRequest -Uri '/api/v1/prefixed' -Method DELETE\n"
    )

    assert calls == [
        ("GET", "/api/v1/first"),
        ("POST", "/api/v1/second"),
        ("GET", "/api/v1/default"),
        ("GET", "/api/v1/grouped"),
        ("GET", "/api/v1/background"),
    ]


def test_powershell_extractor_supports_real_invocation_forms():
    calls = _extract_powershell_test_pairs(
        ". Invoke-RestMethod -Uri '/api/v1/dot-invoke' -Method PATCH\n"
        "return Invoke-WebRequest -Uri '/api/v1/returned' -Method DELETE\n"
        "Microsoft.PowerShell.Utility\\Invoke-WebRequest "
        "-Uri '/api/v1/qualified' -Method POST\n"
    )

    assert calls == [
        ("PATCH", "/api/v1/dot-invoke"),
        ("DELETE", "/api/v1/returned"),
        ("POST", "/api/v1/qualified"),
    ]


def test_powershell_extractor_supports_colon_parameters_without_get_fallback():
    calls = _extract_powershell_test_pairs(
        "Invoke-WebRequest -Uri '/api/v1/dynamic-colon' -Method:$method\n"
        "Invoke-WebRequest -Uri:'/api/v1/literal-colon' -Method:POST\n"
        "Invoke-RestMethod -Url:'/api/v1/url-colon' -Method:'PATCH'\n"
        "Invoke-RestMethod -Uri:<# target\n"
        "gap #>'/api/v1/colon-commented' -Method:<# method\n"
        "gap #>POST\n"
    )

    assert calls == [
        ("POST", "/api/v1/literal-colon"),
        ("PATCH", "/api/v1/url-colon"),
        ("POST", "/api/v1/colon-commented"),
    ]


def test_powershell_extractor_supports_option_value_line_continuations():
    calls = _extract_powershell_test_pairs(
        "Invoke-RestMethod -Uri `\n"
        "  '/api/v1/continued-value' -Method `\n"
        "  POST\n"
    )

    assert calls == [("POST", "/api/v1/continued-value")]


def test_powershell_extractor_handles_multiline_comments_and_code_escapes():
    calls = _extract_powershell_test_pairs(
        "Invoke-RestMethod <#\n"
        "comment\n"
        "#> -Uri '/api/v1/after-block' -Method POST\n"
        "Invoke-RestMethod -Uri <# target gap\n"
        "still target gap #> '/api/v1/comment-separated' "
        "-Method <# method gap #> POST\n"
        "Write-Host foo`#bar; "
        "Invoke-RestMethod -Uri '/api/v1/after-hash' -Method PATCH\n"
        "Write-Host `\"text`\"; "
        "Invoke-WebRequest -Uri '/api/v1/after-quote' -Method PUT\n"
    )

    assert calls == [
        ("POST", "/api/v1/after-block"),
        ("POST", "/api/v1/comment-separated"),
        ("PATCH", "/api/v1/after-hash"),
        ("PUT", "/api/v1/after-quote"),
    ]


def test_powershell_extractor_rejects_incomplete_and_embedded_options():
    calls = _extract_powershell_test_pairs(
        "Invoke-RestMethod -Uri '/api/v1/missing-method-value' -Method\n"
        "Invoke-RestMethod -Uri '/api/v1/dynamic-comment-method' "
        "-Method <# unresolved #> $verb\n"
        "Invoke-RestMethod -OtherUri '/api/v1/not-a-uri-option' -Method POST\n"
        "Invoke-RestMethod -Uri '/api/v1/default-get' -Fake-Method POST\n"
        "$Invoke-RestMethod -Uri '/api/v1/variable-name' -Method DELETE\n"
        "Some.Invoke-WebRequest -Uri '/api/v1/member-suffix' -Method POST\n"
        ".\\Invoke-RestMethod -Uri '/api/v1/path-suffix' -Method POST\n"
        "Write-Host Invoke-WebRequest -Uri '/api/v1/argument-command' "
        "-Method POST\n"
        "Write-Host foo`#Invoke-RestMethod -Uri '/api/v1/false-hash' "
        "-Method POST\n"
        "Write-Host `\"Invoke-WebRequest -Uri '/api/v1/false-quote' "
        "-Method POST `\"\n"
        "Invoke-RestMethod -Uri '/api/v1/nested-method' "
        "(Send-Thing -Method POST)\n"
        "Invoke-RestMethod -Uri '/api/v1/nested-brace-method' "
        "{ Send-Thing -Method PUT }\n"
    )

    assert calls == [
        ("GET", "/api/v1/default-get"),
        ("GET", "/api/v1/nested-method"),
        ("GET", "/api/v1/nested-brace-method"),
    ]


def test_call_extractors_ignore_statically_unreachable_calls():
    python_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "def return_case():\n"
        "    return\n"
        "    client.get('/api/v1/unreachable-return')\n"
        "def raise_case():\n"
        "    raise RuntimeError()\n"
        "    client.get('/api/v1/unreachable-raise')\n"
        "for item in [1]:\n"
        "    break\n"
        "    client.get('/api/v1/unreachable-break')\n"
        "for item in [1]:\n"
        "    continue\n"
        "    client.get('/api/v1/unreachable-continue')\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert python_calls == []

    javascript_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "function returnCase() {\n"
        "  return\n"
        "  apiService.get('/api/v1/unreachable-return')\n"
        "}\n"
        "function throwCase() {\n"
        "  throw new Error()\n"
        "  apiService.get('/api/v1/unreachable-throw')\n"
        "}\n"
        "for (const item of items) {\n"
        "  break\n"
        "  apiService.get('/api/v1/unreachable-break')\n"
        "}\n"
        "for (const item of items) {\n"
        "  continue\n"
        "  apiService.get('/api/v1/unreachable-continue')\n"
        "}\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert javascript_calls == []

    python_constant_dead_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "if False:\n"
        "    client.get('/api/v1/dead-if')\n"
        "while False:\n"
        "    client.get('/api/v1/dead-while')\n"
        "False and client.get('/api/v1/dead-and')\n"
        "True or client.get('/api/v1/dead-or')\n"
        "client.get('/api/v1/dead-ifexp') if False else None\n"
        "if 0:\n"
        "    client.get('/api/v1/dead-zero-if')\n"
        "if None:\n"
        "    client.get('/api/v1/dead-none-if')\n"
        "if '':\n"
        "    client.get('/api/v1/dead-empty-string-if')\n"
        "0 and client.get('/api/v1/dead-zero-and')\n"
        "for item in []:\n"
        "    client.get('/api/v1/dead-empty-loop')\n"
        "def dead_after_constant_if():\n"
        "    if True:\n"
        "        return\n"
        "    client.get('/api/v1/dead-after-if')\n"
        "def dead_after_both_arms(flag):\n"
        "    if flag:\n"
        "        return\n"
        "    else:\n"
        "        raise RuntimeError()\n"
        "    client.get('/api/v1/dead-after-both-arms')\n"
        "def dead_after_try():\n"
        "    try:\n"
        "        return\n"
        "    finally:\n"
        "        pass\n"
        "    client.get('/api/v1/dead-after-try')\n"
        "while True:\n"
        "    break\n"
        "else:\n"
        "    client.get('/api/v1/dead-loop-else')\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert python_constant_dead_calls == []

    javascript_constant_dead_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "if (false) { apiService.get('/api/v1/dead-if') }\n"
        "while (false) { apiService.get('/api/v1/dead-while') }\n"
        "false && apiService.get('/api/v1/dead-and')\n"
        "true || apiService.get('/api/v1/dead-or')\n"
        "false ? apiService.get('/api/v1/dead-ternary') : null\n"
        "if (0) { apiService.get('/api/v1/dead-zero-if') }\n"
        "if (null) { apiService.get('/api/v1/dead-null-if') }\n"
        "if ('') { apiService.get('/api/v1/dead-empty-string-if') }\n"
        "0 && apiService.get('/api/v1/dead-zero-and')\n"
        "for (const item of []) { "
        "apiService.get('/api/v1/dead-empty-loop') }\n"
        "function deadAfterConstantIf() {\n"
        "  if (true) { return }\n"
        "  apiService.get('/api/v1/dead-after-if')\n"
        "}\n"
        "function deadAfterBothArms(flag) {\n"
        "  if (flag) { return } else { throw new Error() }\n"
        "  apiService.get('/api/v1/dead-after-both-arms')\n"
        "}\n"
        "function deadAfterTry() {\n"
        "  try { return } finally {}\n"
        "  apiService.get('/api/v1/dead-after-try')\n"
        "}\n"
        "for (let index = 0; false; "
        "apiService.get('/api/v1/dead-for-increment')) {}\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert javascript_constant_dead_calls == []

    python_live_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "def maybe(flag):\n"
        "    if flag:\n"
        "        return\n"
        "    client.get('/api/v1/live-maybe')\n"
        "def finally_case():\n"
        "    try:\n"
        "        return\n"
        "    finally:\n"
        "        client.get('/api/v1/live-finally')\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert {(call.method, call.target) for call in python_live_calls} == {
        ("GET", "/api/v1/live-maybe"),
        ("GET", "/api/v1/live-finally"),
    }

    javascript_live_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "if (true) { apiService.get('/v1/live-if') }\n"
        "false || apiService.get('/v1/live-or')\n"
        "true && apiService.get('/v1/live-and')\n"
        "true ? apiService.get('/v1/live-ternary') : null\n"
        "function outer() {\n"
        "  return\n"
        "  function inner() { apiService.get('/v1/live-inner') }\n"
        "}\n"
        "function maybe(flag) {\n"
        "  if (flag) { return }\n"
        "  apiService.get('/v1/live-maybe')\n"
        "}\n"
        "function finallyCase() {\n"
        "  try { return } finally { apiService.get('/v1/live-finally') }\n"
        "}\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert {(call.method, call.target) for call in javascript_live_calls} == {
        ("GET", "/api/v1/live-if"),
        ("GET", "/api/v1/live-or"),
        ("GET", "/api/v1/live-and"),
        ("GET", "/api/v1/live-ternary"),
        ("GET", "/api/v1/live-inner"),
        ("GET", "/api/v1/live-maybe"),
        ("GET", "/api/v1/live-finally"),
    }

    python_live_after_dead_write_calls = _extract_local_python_call_sites(
        "import requests as client\n"
        "if False:\n"
        "    client = object()\n"
        "client.get('/api/v1/live-after-dead-if')\n"
        "while False:\n"
        "    client = object()\n"
        "client.get('/api/v1/live-after-dead-while')\n"
        "False and (client := object())\n"
        "client.get('/api/v1/live-after-dead-and')\n"
        "True or (client := object())\n"
        "client.get('/api/v1/live-after-dead-or')\n"
        "(client := object()) if False else None\n"
        "client.get('/api/v1/live-after-dead-ifexp')\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert {(call.method, call.target) for call in python_live_after_dead_write_calls} == {
        ("GET", "/api/v1/live-after-dead-if"),
        ("GET", "/api/v1/live-after-dead-while"),
        ("GET", "/api/v1/live-after-dead-and"),
        ("GET", "/api/v1/live-after-dead-or"),
        ("GET", "/api/v1/live-after-dead-ifexp"),
    }

    javascript_live_after_dead_write_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "let client = apiService\n"
        "if (false) { client = {} }\n"
        "client.get('/v1/live-after-dead-if')\n"
        "while (false) { client = {} }\n"
        "client.get('/v1/live-after-dead-while')\n"
        "false && (client = {})\n"
        "client.get('/v1/live-after-dead-and')\n"
        "true || (client = {})\n"
        "client.get('/v1/live-after-dead-or')\n"
        "false ? (client = {}) : null\n"
        "client.get('/v1/live-after-dead-ternary')\n"
        "for (let index = 0; false; client = {}) {}\n"
        "client.get('/v1/live-after-dead-for')\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert {
        (call.method, call.target) for call in javascript_live_after_dead_write_calls
    } == {
        ("GET", "/api/v1/live-after-dead-if"),
        ("GET", "/api/v1/live-after-dead-while"),
        ("GET", "/api/v1/live-after-dead-and"),
        ("GET", "/api/v1/live-after-dead-or"),
        ("GET", "/api/v1/live-after-dead-ternary"),
        ("GET", "/api/v1/live-after-dead-for"),
    }

    python_live_after_terminating_branch_calls = _extract_local_python_call_sites(
        "import requests\n"
        "def request_if_reachable(flag):\n"
        "    client = requests\n"
        "    if flag:\n"
        "        client = object()\n"
        "        return\n"
        "    client.get('/api/v1/live-after-terminating-branch')\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert {
        (call.method, call.target)
        for call in python_live_after_terminating_branch_calls
    } == {("GET", "/api/v1/live-after-terminating-branch")}

    javascript_live_after_terminating_branch_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "function requestIfReachable(flag) {\n"
        "  let client = apiService\n"
        "  if (flag) { client = {}; return }\n"
        "  client.get('/v1/live-after-terminating-branch')\n"
        "}\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert {
        (call.method, call.target)
        for call in javascript_live_after_terminating_branch_calls
    } == {("GET", "/api/v1/live-after-terminating-branch")}

    python_loop_control_write_calls = _extract_local_python_call_sites(
        "import requests\n"
        "def break_case(items, flag):\n"
        "    client = requests\n"
        "    for item in items:\n"
        "        if flag:\n"
        "            client = object()\n"
        "            break\n"
        "    client.get('/api/v1/ambiguous-after-break')\n"
        "def continue_case(items, flag):\n"
        "    client = requests\n"
        "    for item in items:\n"
        "        if flag:\n"
        "            client = object()\n"
        "            continue\n"
        "    client.get('/api/v1/ambiguous-after-continue')\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert python_loop_control_write_calls == []

    javascript_loop_control_write_calls = _extract_call_sites(
        "import apiService from './services/api.js'\n"
        "function breakCase(items, flag) {\n"
        "  let client = apiService\n"
        "  for (const item of items) {\n"
        "    if (flag) { client = {}; break }\n"
        "  }\n"
        "  client.get('/api/v1/ambiguous-after-break')\n"
        "}\n"
        "function continueCase(items, flag) {\n"
        "  let client = apiService\n"
        "  for (const item of items) {\n"
        "    if (flag) { client = {}; continue }\n"
        "  }\n"
        "  client.get('/api/v1/ambiguous-after-continue')\n"
        "}\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert javascript_loop_control_write_calls == []


def test_acceptance_only_route_requires_an_explicit_retention_manifest(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_api_retention_manifest.py").write_text(
        "def test_retained_api_contract_is_executable():\n    pass\n",
        encoding="utf-8",
    )
    manifest_path = tmp_path / "docs" / "API_RETENTION_MANIFEST.json"
    manifest_path.write_text(
        json.dumps({"schema_version": 1, "contracts": []}),
        encoding="utf-8",
    )
    fake_app = Flask(__name__)

    @fake_app.get("/api/v1/compatibility/<uuid:item_id>")
    def compatibility_contract(item_id):
        return {"item_id": str(item_id)}

    frontend_root = tmp_path / "changepreneurship-enhanced" / "src"
    frontend_root.mkdir(parents=True)
    concrete_uuid = "00000000-0000-4000-8000-000000000000"
    frontend_source = (
        "import axios from 'axios'\n"
        "fetch(`/api/v1/compatibility/${1e309}`)\n"
        "fetch(`/api/v1/compatibility/${NaN}`)\n"
        f"fetch('/api/v1/compatibility/{concrete_uuid}%2Fchild')\n"
        f"fetch('/api/v1/compatibility/{concrete_uuid}%3Fchild')\n"
        "const prefixed = axios.create("
        "{baseURL: 'http://localhost:5000/prefix'})\n"
        f"prefixed.get('/api/v1/compatibility/{concrete_uuid}')\n"
        + "if ('"
        + "\\"
        + "\n"
        + f"') fetch('/api/v1/compatibility/{concrete_uuid}')\n"
    )
    (frontend_root / "false-evidence.js").write_text(
        frontend_source,
        encoding="utf-8",
    )
    backend_root = tmp_path / "changepreneurship-backend" / "src" / "services"
    backend_root.mkdir(parents=True)
    (backend_root / "false_evidence.py").write_text(
        "import httpx\n"
        "import requests\n"
        f"requests.get('/api/v1/compatibility/{concrete_uuid}')\n"
        f"requests.Session().get('/api/v1/compatibility/{concrete_uuid}')\n"
        f"requests.get('http://localhost:5000/api/v1/compatibility/{concrete_uuid} ')\n"
        f"httpx.get(' http://localhost:5000/api/v1/compatibility/{concrete_uuid}')\n"
        "client = httpx.Client()\n"
        f"client.get('/api/v1/compatibility/{concrete_uuid}')\n",
        encoding="utf-8",
    )

    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert len(inventory["unresolved_orphans"]) == 1
    assert inventory["routes"][0]["references"] == []

    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "contracts": [
                    {
                        "method": "GET",
                        "path": "/api/v1/compatibility/<uuid:item_id>",
                        "endpoint": "compatibility_contract",
                        "usage_class": "acceptance_only",
                        "owner": "compatibility",
                        "consumer": (
                            "Versioned compatibility clients that still read "
                            "owner-scoped item details during migration."
                        ),
                        "retention_reason": (
                            "The compatibility contract preserves validated UUID "
                            "routing and owner-scoped item lookup behavior."
                        ),
                        "retirement_condition": (
                            "Remove it after every compatibility client uses the "
                            "versioned replacement and the migration report confirms "
                            "no requests for this UUID route."
                        ),
                        "acceptance": {
                            "test": (
                                "tests/test_api_retention_manifest.py::"
                                "test_retained_api_contract_is_executable"
                            ),
                            "concrete_path": (
                                "/api/v1/compatibility/"
                                "00000000-0000-4000-8000-000000000000"
                            ),
                            "expected_statuses": [200],
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert not inventory["manifest_errors"]
    assert not inventory["unresolved_orphans"]
    route = inventory["routes"][0]
    assert route["usage_class"] == "acceptance_only"
    assert route["retention"]["owner"] == "compatibility"

    invalid_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    invalid_manifest["contracts"][0]["acceptance"]["test"] = (
        "tests/test_api_retention_manifest.py"
    )
    manifest_path.write_text(json.dumps(invalid_manifest), encoding="utf-8")
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "GET /api/v1/compatibility/<uuid:item_id> acceptance test must include "
        "a pytest selector: tests/test_api_retention_manifest.py"
    ]

    (tmp_path / "tests" / "test_api_retention_manifest.py").write_text(
        "def helper_contract():\n    pass\n",
        encoding="utf-8",
    )
    invalid_manifest["contracts"][0]["acceptance"]["test"] = (
        "tests/test_api_retention_manifest.py::helper_contract"
    )
    manifest_path.write_text(json.dumps(invalid_manifest), encoding="utf-8")
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "GET /api/v1/compatibility/<uuid:item_id> acceptance selector does not "
        "exist: tests/test_api_retention_manifest.py::helper_contract"
    ]

    (tmp_path / "tests" / "test_api_retention_manifest.py").write_text(
        '"""def test_retained_api_contract_is_executable():\n    pass\n"""\n',
        encoding="utf-8",
    )
    invalid_manifest["contracts"][0]["acceptance"]["test"] = (
        "tests/test_api_retention_manifest.py::"
        "test_retained_api_contract_is_executable"
    )
    manifest_path.write_text(json.dumps(invalid_manifest), encoding="utf-8")
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "GET /api/v1/compatibility/<uuid:item_id> acceptance selector does not "
        "exist: tests/test_api_retention_manifest.py::"
        "test_retained_api_contract_is_executable"
    ]

    (tmp_path / "tests" / "test_api_retention_manifest.py").write_text(
        "async def test_retained_api_contract_is_executable():\n    pass\n",
        encoding="utf-8",
    )
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert not inventory["manifest_errors"]

    (tmp_path / "tests" / "test_api_retention_manifest.py").write_text(
        "class TestRetainedApiContract:\n"
        "    def test_retained_api_contract_is_executable(self):\n"
        "        pass\n",
        encoding="utf-8",
    )
    invalid_manifest["contracts"][0]["acceptance"]["test"] = (
        "tests/test_api_retention_manifest.py::TestRetainedApiContract::"
        "test_retained_api_contract_is_executable"
    )
    manifest_path.write_text(json.dumps(invalid_manifest), encoding="utf-8")
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert not inventory["manifest_errors"]

    (tmp_path / "tests" / "test_api_retention_manifest.py").write_text(
        "class HelperContract:\n"
        "    def test_retained_api_contract_is_executable(self):\n"
        "        pass\n",
        encoding="utf-8",
    )
    invalid_manifest["contracts"][0]["acceptance"]["test"] = (
        "tests/test_api_retention_manifest.py::HelperContract::"
        "test_retained_api_contract_is_executable"
    )
    manifest_path.write_text(json.dumps(invalid_manifest), encoding="utf-8")
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "GET /api/v1/compatibility/<uuid:item_id> acceptance selector does not "
        "exist: tests/test_api_retention_manifest.py::HelperContract::"
        "test_retained_api_contract_is_executable"
    ]

    invalid_manifest["contracts"][0]["acceptance"]["test"] = (
        "tests/test_api_retention_manifest.py::test_missing_selector"
    )
    manifest_path.write_text(json.dumps(invalid_manifest), encoding="utf-8")
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "GET /api/v1/compatibility/<uuid:item_id> acceptance selector does not "
        "exist: tests/test_api_retention_manifest.py::test_missing_selector"
    ]

    invalid_manifest["contracts"][0]["acceptance"]["test"] = (
        "../outside.py::test_outside"
    )
    manifest_path.write_text(json.dumps(invalid_manifest), encoding="utf-8")
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "GET /api/v1/compatibility/<uuid:item_id> acceptance test does not "
        "exist: ../outside.py"
    ]


def test_retention_manifest_shape_validation_fails_closed(tmp_path):
    (tmp_path / "docs").mkdir()
    manifest_path = tmp_path / "docs" / "API_RETENTION_MANIFEST.json"
    fake_app = Flask(__name__)

    @fake_app.get("/api/v1/retained")
    def retained_contract():
        return {"success": True}

    manifest_path.write_text("[]", encoding="utf-8")
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "Retention manifest root must be an object."
    ]

    manifest_path.write_text(
        json.dumps({"schema_version": 1, "contracts": {}}),
        encoding="utf-8",
    )
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "Retention manifest contracts must be a list."
    ]

    manifest_path.write_text(
        json.dumps({"schema_version": 1, "contracts": ["invalid"]}),
        encoding="utf-8",
    )
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "Retention manifest contract 0 must be an object."
    ]


def test_retention_manifest_decisions_must_be_route_specific_and_unique(tmp_path):
    (tmp_path / "docs").mkdir()
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_compatibility_contract.py").write_text(
        "def test_compatibility_contract():\n    pass\n",
        encoding="utf-8",
    )
    manifest_path = tmp_path / "docs" / "API_RETENTION_MANIFEST.json"
    contract = {
        "method": "GET",
        "path": "/api/v1/compatibility",
        "endpoint": "compatibility.read_contract",
        "usage_class": "acceptance_only",
        "owner": "compatibility",
        "consumer": (
            "Versioned compatibility readers that load owner-scoped migration "
            "details for saved legacy links."
        ),
        "retention_reason": (
            "The compatibility read preserves UUID validation, owner isolation, "
            "and the legacy response shape during migration."
        ),
        "retirement_condition": (
            "Remove it after every compatibility reader uses the versioned item "
            "registry and telemetry confirms no legacy-link requests for one "
            "deprecation window."
        ),
        "acceptance": {
            "test": (
                "tests/test_compatibility_contract.py::"
                "test_compatibility_contract"
            ),
            "concrete_path": "/api/v1/compatibility",
            "expected_statuses": [401],
        },
    }

    manifest_path.write_text(
        json.dumps({"schema_version": 1, "contracts": [contract]}),
        encoding="utf-8",
    )
    manifest, errors = _load_retention_manifest(tmp_path)
    assert not errors
    assert set(manifest) == {("GET", "/api/v1/compatibility")}

    terse = dict(contract)
    terse.update(
        {
            "consumer": "Any client.",
            "retention_reason": "Retain this endpoint.",
            "retirement_condition": "Remove when unused.",
        }
    )
    manifest_path.write_text(
        json.dumps({"schema_version": 1, "contracts": [terse]}),
        encoding="utf-8",
    )
    manifest, errors = _load_retention_manifest(tmp_path)
    assert not manifest
    assert any("consumer must contain at least" in error for error in errors)
    assert any("retention_reason must contain at least" in error for error in errors)
    assert any(
        "retirement_condition must contain at least" in error for error in errors
    )

    padded = dict(contract)
    padded.update(
        {
            "consumer": (
                "Authenticated compatibility clients call this endpoint to use "
                "its fully documented behavior during normal application operation."
            ),
            "retention_reason": (
                "Retain this compatibility endpoint because it provides the "
                "documented behavior required by current authenticated clients."
            ),
            "retirement_condition": (
                "Remove this compatibility endpoint after every current client has "
                "migrated to a documented replacement and normal operations no "
                "longer require it."
            ),
        }
    )
    manifest_path.write_text(
        json.dumps({"schema_version": 1, "contracts": [padded]}),
        encoding="utf-8",
    )
    manifest, errors = _load_retention_manifest(tmp_path)
    assert not manifest
    assert any(
        "must include at least 5 concrete domain or dependency terms beyond "
        "its route identifiers" in error
        for error in errors
    )

    invalid_decisions = (
        (
            "retirement_condition",
            (
                "Retire this compatibility endpoint after every reader adopts "
                "the UUID registry and telemetry confirms owner-isolated migration."
            ),
            "must begin with an explicit removal action",
        ),
        (
            "retirement_condition",
            (
                "Remove this compatibility endpoint with UUID registry parity, "
                "owner isolation, migration telemetry, archived links, and "
                "validated pagination evidence recorded."
            ),
            "must name a conditional retirement trigger",
        ),
        (
            "all",
            {
                "consumer": (
                    "Billing reconciliation operators inspect webhook ledger "
                    "settlement receipts during incident recovery."
                ),
                "retention_reason": (
                    "The billing ledger preserves webhook identity, settlement "
                    "totals, refund evidence, and recovery timestamps."
                ),
                "retirement_condition": (
                    "Remove the billing ledger after webhook settlement migration "
                    "confirms refund evidence and recovery tooling no longer reads "
                    "these receipts."
                ),
            },
            "must reference a route, endpoint, or owner-specific identifier",
        ),
        (
            "all",
            {
                "consumer": (
                    "Compatibility readers inspect UUID aliases, pagination "
                    "cursors, ownership claims, and archived links."
                ),
                "retention_reason": (
                    "Billing reconciliation preserves webhook signatures, "
                    "settlement amounts, refund receipts, and dispute chronology."
                ),
                "retirement_condition": (
                    "Remove this mapping after telemetry confirms adoption across "
                    "dashboard widgets, export bundles, and mentor portals."
                ),
            },
            "must share a concrete domain or dependency term",
        ),
    )
    for field, replacement, expected_error in invalid_decisions:
        invalid = dict(contract)
        if field == "all":
            invalid.update(replacement)
        else:
            invalid[field] = replacement
        manifest_path.write_text(
            json.dumps({"schema_version": 1, "contracts": [invalid]}),
            encoding="utf-8",
        )
        manifest, errors = _load_retention_manifest(tmp_path)
        assert not manifest
        assert any(expected_error in error for error in errors)

    duplicate = dict(contract)
    duplicate.update(
        {
            "path": "/api/v1/compatibility-alias",
            "endpoint": "compatibility.read_alias_contract",
            "consumer": f"{contract['consumer'].upper()}!!!",
            "retention_reason": f"{contract['retention_reason'].upper()}!!!",
            "retirement_condition": (
                f"{contract['retirement_condition'].upper()}!!!"
            ),
            "acceptance": {
                **contract["acceptance"],
                "concrete_path": "/api/v1/compatibility-alias",
            },
        }
    )
    manifest_path.write_text(
        json.dumps(
            {"schema_version": 1, "contracts": [contract, duplicate]}
        ),
        encoding="utf-8",
    )
    manifest, errors = _load_retention_manifest(tmp_path)
    assert set(manifest) == {("GET", "/api/v1/compatibility")}
    assert errors == [
        "GET /api/v1/compatibility-alias duplicates consumer decision text "
        "from GET /api/v1/compatibility.",
        "GET /api/v1/compatibility-alias duplicates retention_reason decision "
        "text from GET /api/v1/compatibility.",
        "GET /api/v1/compatibility-alias duplicates retirement_condition "
        "decision text from GET /api/v1/compatibility.",
    ]


def test_test_only_contract_requires_helper_route_and_non_missing_probe(tmp_path):
    (tmp_path / "docs").mkdir()
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_helper_contract.py").write_text(
        "def test_helper_contract():\n    pass\n",
        encoding="utf-8",
    )
    manifest_path = tmp_path / "docs" / "API_RETENTION_MANIFEST.json"
    contract = {
        "method": "POST",
        "path": "/api/v1/test/helper",
        "endpoint": "test_helpers.helper",
        "usage_class": "test_only",
        "owner": "e2e",
        "consumer": (
            "Guarded E2E setup clients that create deterministic helper state "
            "for the sandbox lifecycle."
        ),
        "retention_reason": (
            "The helper preserves authenticated fixture setup behind the "
            "non-production route gate for lifecycle tests."
        ),
        "retirement_condition": (
            "Remove it after the sandbox lifecycle tests replace this helper and "
            "CI proves no suite invokes the test-only route."
        ),
        "acceptance": {
            "test": "tests/test_helper_contract.py::test_helper_contract",
            "concrete_path": "/api/v1/test/helper",
            "expected_statuses": [401],
        },
    }
    manifest_path.write_text(
        json.dumps({"schema_version": 1, "contracts": [contract]}),
        encoding="utf-8",
    )

    helper_app = Flask(__name__)
    helper_blueprint = Blueprint("test_helpers", __name__)

    @helper_blueprint.post("/helper")
    def helper():
        return {"error": "authentication_required"}, 401

    helper_app.register_blueprint(helper_blueprint, url_prefix="/api/v1/test")
    inventory = build_api_usage_inventory(helper_app, tmp_path)
    assert not inventory["manifest_errors"]
    assert not inventory["unregistered_manifest_entries"]
    assert inventory["test_only_manifest_entry_count"] == 1
    assert not inventory["test_only_entries_not_in_current_route_map"]
    manifest, manifest_errors = _load_retention_manifest(tmp_path)
    assert not manifest_errors
    helper_routes = _api_route_map(helper_app)
    assert not _test_only_route_map_errors(manifest, {}, helper_routes)
    assert _test_only_route_map_errors(manifest, {}, {}) == [
        "POST /api/v1/test/helper test_only route is absent from the "
        "helper-enabled route map."
    ]
    assert _test_only_route_map_errors(
        manifest,
        {},
        {("POST", "/api/v1/test/helper"): "wrong.helper"},
    ) == [
        "POST /api/v1/test/helper helper-enabled endpoint mismatch: "
        "wrong.helper != test_helpers.helper"
    ]
    assert _test_only_route_map_errors(
        manifest,
        {},
        {
            **helper_routes,
            ("GET", "/api/v1/test/unmanifested"): "test_helpers.unmanifested",
        },
    ) == [
        "GET /api/v1/test/unmanifested helper-only route is missing a "
        "test_only manifest entry."
    ]
    stale_app = Flask(__name__)
    inventory = build_api_usage_inventory(stale_app, tmp_path)
    assert not inventory["unregistered_manifest_entries"]
    assert inventory["test_only_entries_not_in_current_route_map"] == [
        {"method": "POST", "path": "/api/v1/test/helper"}
    ]

    production_app = Flask(__name__)

    @production_app.post("/api/v1/test/helper")
    def helper_leak():
        return {"error": "authentication_required"}, 401

    inventory = build_api_usage_inventory(production_app, tmp_path)
    route_errors = _test_only_route_map_errors(
        manifest,
        _api_route_map(production_app),
        helper_routes,
    )
    assert any(
        "test_only route is present in the production-like route map" in error
        for error in route_errors
    )

    contract["acceptance"]["expected_statuses"] = [404]
    manifest_path.write_text(
        json.dumps({"schema_version": 1, "contracts": [contract]}),
        encoding="utf-8",
    )
    inventory = build_api_usage_inventory(helper_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "POST /api/v1/test/helper test_only acceptance may not use 404 or 405."
    ]
