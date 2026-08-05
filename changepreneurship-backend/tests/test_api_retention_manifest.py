import json
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPOSITORY_ROOT / "docs" / "API_RETENTION_MANIFEST.json"


def test_retained_api_contract_is_executable(app):
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    failures = []
    previous_propagation = app.config.get("PROPAGATE_EXCEPTIONS")
    app.config["PROPAGATE_EXCEPTIONS"] = False
    try:
        client = app.test_client()
        for contract in manifest["contracts"]:
            method = contract["method"]
            acceptance = contract["acceptance"]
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
