import json
from collections import Counter
from pathlib import Path

from src.services.api_usage_audit_service import (
    RETIRED_ENDPOINTS,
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
    assert not inventory["retired_endpoints_still_registered"]
    assert all(route["retention_reason"] for route in inventory["routes"])
    assert all(route["caller_categories"] for route in inventory["routes"])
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
