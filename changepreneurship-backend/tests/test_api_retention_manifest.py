import json
from pathlib import Path

from werkzeug.exceptions import HTTPException


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPOSITORY_ROOT / "docs" / "API_RETENTION_MANIFEST.json"


def test_retained_api_contract_is_executable(app):
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    failures = []
    previous_propagation = app.config.get("PROPAGATE_EXCEPTIONS")
    app.config["PROPAGATE_EXCEPTIONS"] = False
    try:
        client = app.test_client()
        adapter = app.url_map.bind("localhost")
        for contract in manifest["contracts"]:
            method = contract["method"]
            acceptance = contract["acceptance"]
            concrete_path = acceptance["concrete_path"]
            expected_endpoint = contract["endpoint"]
            expected_status = acceptance["expected_statuses"]
            if contract["usage_class"] == "test_only" and {404, 405}.intersection(
                expected_status
            ):
                failures.append(
                    {
                        "method": method,
                        "declared_route": contract["path"],
                        "concrete_path": concrete_path,
                        "expected_endpoint": expected_endpoint,
                        "resolved_endpoint": None,
                        "expected_status": expected_status,
                        "actual_status": None,
                        "error": "test_only acceptance may not use 404 or 405",
                    }
                )
                continue
            matched_endpoint = None
            try:
                matched_endpoint, _ = adapter.match(concrete_path, method=method)
            except HTTPException as exc:
                failures.append(
                    {
                        "method": method,
                        "declared_route": contract["path"],
                        "concrete_path": concrete_path,
                        "expected_endpoint": expected_endpoint,
                        "resolved_endpoint": None,
                        "expected_status": expected_status,
                        "actual_status": None,
                        "error": f"route resolution failed: {exc.code}",
                    }
                )
                continue
            if matched_endpoint != expected_endpoint:
                failures.append(
                    {
                        "method": method,
                        "declared_route": contract["path"],
                        "concrete_path": concrete_path,
                        "expected_endpoint": expected_endpoint,
                        "resolved_endpoint": matched_endpoint,
                        "expected_status": expected_status,
                        "actual_status": None,
                    }
                )
                continue
            request_options = {"method": method}
            if method in {"DELETE", "PATCH", "POST", "PUT"}:
                request_options["json"] = {}
            response = client.open(concrete_path, **request_options)
            if response.status_code not in expected_status:
                failures.append(
                    {
                        "method": method,
                        "declared_route": contract["path"],
                        "concrete_path": concrete_path,
                        "expected_endpoint": expected_endpoint,
                        "resolved_endpoint": matched_endpoint,
                        "expected_status": expected_status,
                        "actual_status": response.status_code,
                    }
                )
    finally:
        app.config["PROPAGATE_EXCEPTIONS"] = previous_propagation

    assert not failures, failures


def test_unused_cockpit_and_duplicate_founder_routes_are_retired(app):
    registered_paths = {rule.rule for rule in app.url_map.iter_rules()}

    assert "/api/v1/venture/cockpit" not in registered_paths
    assert "/api/v1/venture/founder-matrix" not in registered_paths
    assert "/api/v1/venture/state" in registered_paths
    assert "/api/v1/ventures/profile" in registered_paths
