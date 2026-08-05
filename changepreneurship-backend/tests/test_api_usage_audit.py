import json
from collections import Counter
from pathlib import Path

from flask import Flask

from src.services.api_usage_audit_service import (
    RETIRED_ENDPOINTS,
    _extract_call_sites,
    _route_pattern,
    build_api_usage_inventory,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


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
    backend_tests = tmp_path / "changepreneurship-backend" / "tests"
    backend_tests.mkdir(parents=True)
    (backend_tests / "test_negative_only.py").write_text(
        "def test_negative_only(client):\n"
        "    response = client.post('/api/v1/actions/123')\n"
        "    assert response.status_code == 404\n",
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
        "fetch('/api/v1/items', { method: selectedMethod })\n"
        "apiCache.get('/api/v1/items')\n"
        "const fakeSource = new Map()\n"
        "fakeSource.get('/api/v1/items')\n"
        "const fakeImport = \"import fake from './services/api.js'\"\n"
        "fake.get('/api/v1/fake')\n"
        "const fakeShadow = 'const fetch = local'\n"
        "const FETCH = localFetch\n"
        "fetch('/api/v1/global')\n"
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
        "const example = \"apiService.post('/api/v1/items')\"\n",
        suffix=".js",
        category="frontend",
        relative_path="changepreneurship-enhanced/src/example.js",
    )
    assert {(call.method, call.target) for call in javascript_calls} == {
        ("GET", "/api/v1/nested"),
        ("GET", "/api/v1/global"),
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
        "import requests as outbound_http\n"
        "outbound_http.post('/api/v1/items')\n",
        suffix=".py",
        category="backend_service_or_worker",
        relative_path="changepreneurship-backend/src/example.py",
    )
    assert {(call.method, call.target) for call in python_calls} == {
        ("POST", "/api/v1/items")
    }

    powershell_calls = _extract_call_sites(
        "# Invoke-RestMethod -Uri '/api/v1/ignored' -Method POST\n"
        "<# Invoke-WebRequest -Uri '/api/v1/also-ignored' #>\n"
        "$example = \"Invoke-RestMethod -Uri '/api/v1/string' -Method POST\"\n"
        "$here = @'\nInvoke-WebRequest -Uri '/api/v1/here-string' -Method PUT\n'@\n"
        "$embedded = @'\ntext '@ remains literal\n"
        "Invoke-WebRequest -Uri '/api/v1/embedded-here-string' -Method PUT\n"
        "'@\n"
        "Invoke-RestMethod -Uri '/api/v1/items' -Method POST\n",
        suffix=".ps1",
        category="operator_script",
        relative_path="scripts/example.ps1",
    )
    assert {(call.method, call.target) for call in powershell_calls} == {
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
