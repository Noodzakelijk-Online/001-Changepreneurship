"""Tests for System Diagnostics, Self-Check, Self-Heal, and AI Evaluation API endpoints."""
import pytest
from src.main import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_diagnostics_status(client):
    """Verify /api/v1/system/diagnostics/status endpoint returns capabilities and binary map."""
    response = client.get("/api/v1/system/diagnostics/status")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ready"
    assert data["capabilities"]["code_scanners_count"] == 22
    assert data["capabilities"]["speed_profilers_count"] == 10
    assert data["capabilities"]["ai_evaluated_count"] == 5
    assert data["capabilities"]["self_heal_supported"] is True


def test_ai_evaluation_endpoint(client):
    """Verify /api/v1/system/ai-evaluation returns all 5 evaluated AI models and routing strategy."""
    response = client.get("/api/v1/system/ai-evaluation")
    assert response.status_code == 200
    data = response.get_json()
    models = data["models"]
    assert len(models) == 5

    model_ids = {m["id"] for m in models}
    assert "ollama-win" in model_ids
    assert "onnx-runtime" in model_ids
    assert "llama-cpp" in model_ids
    assert "routellm" in model_ids
    assert "openrouter-catalog" in model_ids

    assert "routing_strategy" in data
    assert "tier_0_edge" in data["routing_strategy"]["routing_policy"]
    assert "tier_1_local" in data["routing_strategy"]["routing_policy"]
    assert "tier_2_routed" in data["routing_strategy"]["routing_policy"]
    assert "tier_3_cloud" in data["routing_strategy"]["routing_policy"]


def test_system_resources_endpoint(client):
    """Verify /api/v1/system/resources returns live gopsutil/psutil performance metrics."""
    response = client.get("/api/v1/system/resources")
    assert response.status_code == 200
    data = response.get_json()
    assert "metrics" in data
    assert len(data["metrics"]) >= 4

    metrics_by_id = {m["id"]: m for m in data["metrics"]}
    assert "gopsutil-cpu" in metrics_by_id
    assert "gopsutil-memory" in metrics_by_id
    assert "gopsutil-disk" in metrics_by_id
    assert "gopsutil-proc-rss" in metrics_by_id


def test_diagnostics_run_self_check(client):
    """Verify /api/v1/system/diagnostics/run with self_check mode executes cleanly."""
    response = client.post(
        "/api/v1/system/diagnostics/run",
        json={"mode": "self_check"},
    )
    assert response.status_code == 200
    data = response.get_json()
    assert "run_id" in data
    assert "health_score" in data
    assert len(data["scanners"]) == 22
    assert len(data["speed_metrics"]) >= 10
    assert len(data["ai_evaluation"]) == 5
    assert len(data["recommendations"]) > 0


def test_diagnostics_latest_endpoint(client):
    """Verify /api/v1/system/diagnostics/latest returns latest report."""
    response = client.get("/api/v1/system/diagnostics/latest")
    assert response.status_code == 200
    data = response.get_json()
    assert "health_score" in data
    assert "scanners" in data


def test_diagnostics_self_heal_endpoint(client):
    """Verify /api/v1/system/diagnostics/self-heal triggers automated healing."""
    response = client.post("/api/v1/system/diagnostics/self-heal")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "healed"
    assert "actions_taken" in data
    assert "health_score" in data
