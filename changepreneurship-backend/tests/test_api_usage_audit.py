import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

from flask import Blueprint, Flask

from src.services.api_usage_audit_service import (
    RETIRED_ENDPOINTS,
    _api_route_map,
    _extract_call_sites,
    _load_retention_manifest,
    _route_pattern,
    _test_only_route_map_errors,
    build_api_usage_inventory,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPOSITORY_ROOT / "changepreneurship-backend"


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
    assert not inventory["unresolved_orphans"], (
        "Registered API endpoints must be wired to the frontend, a worker or "
        "operator script, or an executable acceptance probe. Retire routes "
        f"that have no caller: {inventory['unresolved_orphans']}"
    )
    assert not inventory["manifest_errors"]
    assert not inventory["unregistered_manifest_entries"]
    assert not inventory["redundant_manifest_entries"]
    assert not inventory["retired_endpoints_still_registered"]
    assert inventory["route_method_count"] == len(inventory["routes"])
    assert all(route["retention_reason"] for route in inventory["routes"])
    assert all(route["caller_categories"] for route in inventory["routes"])
    assert all(route["method"] for route in inventory["routes"])
    assert all(
        max(Counter(ref["category"] for ref in route["references"]).values()) <= 3
        for route in inventory["routes"]
    )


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
        ("GET", "/v1/actions/123"),
        ("POST", "/v1/actions/123/approve"),
        ("POST", "/v1/actions/not-an-int"),
    }

    matcher = _route_pattern("/api/v1/actions/<int:action_id>")
    assert matcher.fullmatch("/api/v1/actions/123")
    assert matcher.fullmatch("/v1/actions/<dynamic>")
    assert not matcher.fullmatch("/v1/actions/123/approve")
    assert not matcher.fullmatch("/v1/actions/not-an-int")

    float_matcher = _route_pattern("/api/v1/scores/<float:value>")
    assert float_matcher.fullmatch("/v1/scores/1.5")
    assert not float_matcher.fullmatch("/v1/scores/1")

    uuid_matcher = _route_pattern("/api/v1/items/<uuid:item_id>")
    assert uuid_matcher.fullmatch(
        "/v1/items/00000000-0000-0000-0000-000000000000"
    )

    path_matcher = _route_pattern("/api/v1/files/<path:filename>")
    assert path_matcher.fullmatch("/v1/files/one/two.txt")
    assert not path_matcher.fullmatch("/v1/files//two.txt")

    frontend = tmp_path / "changepreneurship-enhanced" / "src"
    frontend.mkdir(parents=True)
    (frontend / "example.js").write_text(source, encoding="utf-8")
    (frontend / "example.test.js").write_text(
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
        "for (fetch of []) { fetch('/api/v1/assigned-loop-fetch') }\n"
        "fetch('/api/v1/after-assigned-loop-fetch')\n"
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
        "fetch('/api/v1/nested', {body: JSON.stringify({method: 'POST'})})\n"
        "apiService.request('/api/v1/created', {method: 'POST'})\n"
        "apiService.request('/api/v1/spread-only', {...options})\n"
        "apiService.request('/api/v1/shorthand', {method})\n"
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
        "const dynamicTransport = axios.create({baseURL})\n"
        "dynamicTransport.get('/api/v1/dynamic-factory')\n"
        "const localTransport = axios.create("
        "{baseURL: 'http://localhost:5000'})\n"
        "localTransport.get('/api/v1/local-factory')\n"
        "transport.get('https://evil.example/api/v1/external')\n"
        "transport.get('http://localhost:5000/api/v1/local')\n"
        "const example = \"apiService.post('/api/v1/items')\"\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert {(call.method, call.target) for call in javascript_calls} == {
        ("GET", "/api/v1/before-shadow"),
        ("GET", "/api/v1/reassigned-before"),
        ("GET", "/api/v1/after-shadow"),
        ("GET", "/api/v1/after-loop-shadow"),
        ("GET", "/api/v1/after-loop-fetch-shadow"),
        ("GET", "/api/v1/after-assigned-loop-fetch"),
        ("GET", "/api/v1/nested"),
        ("GET", "/api/v1/global"),
        ("GET", "/api/v1/after-recoverable-jsx-error"),
        ("GET", "/api/v1/local"),
        ("GET", "/api/v1/local-factory"),
        ("POST", "/api/v1/created"),
        ("POST", "/api/v1/duplicate"),
        ("POST", "/api/v1/transport"),
        ("PATCH", "/api/v1/late-method"),
        ("GET", "/api/v1/uppercase-key"),
    }

    fake_service_calls = _extract_call_sites(
        "const docs = 'class ApiService {}'\n"
        "this.get('/api/v1/fake-service')\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/services/api.js",
    )
    assert fake_service_calls == []

    python_calls = _extract_call_sites(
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
        "def global_shadow():\n"
        "    global outbound_http\n"
        "    outbound_http = object()\n"
        "    outbound_http.post('/api/v1/global-shadow')\n"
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
        "outbound_http.get('https://evil.example/api/v1/external')\n"
        "outbound_http.get('http://127.0.0.1:5000/api/v1/local')\n",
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
        ("GET", "/api/v1/local"),
    }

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
        "Invoke-WebRequest -Uri 'https://evil.example/api/v1/external' -Method GET\n"
        "Invoke-RestMethod; Write-Host -Uri '/api/v1/later-command' -Method POST\n"
        "Invoke-RestMethod -Uri '/api/v1/items' -Method POST\n",
        suffix=".ps1",
        category="operator_script",
        relative_path="scripts/example.ps1",
    )
    assert {(call.method, call.target) for call in powershell_calls} == {
        ("POST", "/api/v1/continued"),
        ("PATCH", "/api/v1/quoted-method"),
        ("POST", "/api/v1/items")
    }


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

    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert len(inventory["unresolved_orphans"]) == 1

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
                        "consumer": "Versioned compatibility clients.",
                        "retention_reason": "Retain the versioned compatibility contract.",
                        "retirement_condition": "Remove after all clients migrate.",
                        "acceptance": {
                            "test": "tests/test_api_retention_manifest.py",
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

    (tmp_path / "tests" / "test_api_retention_manifest.py").write_text(
        '"""def test_retained_api_contract_is_executable():\n    pass\n"""\n',
        encoding="utf-8",
    )
    invalid_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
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

    invalid_manifest["contracts"][0]["acceptance"]["test"] = (
        "tests/test_api_retention_manifest.py::test_missing_selector"
    )
    manifest_path.write_text(json.dumps(invalid_manifest), encoding="utf-8")
    inventory = build_api_usage_inventory(fake_app, tmp_path)
    assert inventory["manifest_errors"] == [
        "GET /api/v1/compatibility/<uuid:item_id> acceptance selector does not "
        "exist: tests/test_api_retention_manifest.py::test_missing_selector"
    ]

    invalid_manifest["contracts"][0]["acceptance"]["test"] = "../outside.py"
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
        "consumer": "Deterministic E2E setup.",
        "retention_reason": "Retain the guarded helper contract.",
        "retirement_condition": "Remove with the dependent E2E scenario.",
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
    assert inventory["unregistered_manifest_entries"] == [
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
