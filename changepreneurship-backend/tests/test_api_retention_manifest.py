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
            if contract["usage_class"] == "test_only" and {404, 405}.intersection(
                acceptance["expected_statuses"]
            ):
                failures.append(
                    {
                        "method": method,
                        "path": contract["path"],
                        "error": "test_only acceptance may not use 404 or 405",
                    }
                )
                continue
            try:
                matched_endpoint, _ = adapter.match(
                    acceptance["concrete_path"], method=method
                )
            except HTTPException as exc:
                failures.append(
                    {
                        "method": method,
                        "path": contract["path"],
                        "error": f"route resolution failed: {exc.code}",
                    }
                )
                continue
            if matched_endpoint != contract["endpoint"]:
                failures.append(
                    {
                        "method": method,
                        "path": contract["path"],
                        "expected_endpoint": contract["endpoint"],
                        "actual_endpoint": matched_endpoint,
                    }
                )
                continue
            request_options = {"method": method}
            if method in {"DELETE", "PATCH", "POST", "PUT"}:
                request_options["json"] = {}
            response = client.open(acceptance["concrete_path"], **request_options)
            if response.status_code not in acceptance["expected_statuses"]:
                failures.append(
                    {
                        "method": method,
                        "path": contract["path"],
                        "expected": acceptance["expected_statuses"],
                        "actual": response.status_code,
                    }
                )
    finally:
        app.config["PROPAGATE_EXCEPTIONS"] = previous_propagation

    assert not failures, failures
