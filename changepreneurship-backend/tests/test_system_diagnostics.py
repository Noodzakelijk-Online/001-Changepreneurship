"""Tests for System Diagnostics, Self-Check, Self-Heal, and AI Evaluation API endpoints."""

import json
import shutil
import sys

import pytest

from src.main import app
from src.services.scanner_engine import code_scanners, orchestrator, speed_profilers
from src.services.scanner_engine.models import ScannerStatus

VALID_SCANNER_STATUSES = {status.value for status in ScannerStatus}


@pytest.fixture(autouse=True)
def isolate_diagnostics_writes(tmp_path, monkeypatch):
    """Isolate benchmark and profiler writes so tests never dirty the repo."""
    monkeypatch.setattr(orchestrator, "_repo_root", lambda: str(tmp_path))
    monkeypatch.setattr(speed_profilers, "_repo_root", lambda: str(tmp_path))
    return tmp_path


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def _build_temp_repo(tmp_path):
    (tmp_path / "caddy").mkdir(parents=True, exist_ok=True)
    (tmp_path / "caddy" / "main.go").write_text("package main\nfunc main() {}\n", encoding="utf-8")
    (tmp_path / "caddy" / "go.mod").write_text("module caddy\n\ngo 1.23\n", encoding="utf-8")
    (tmp_path / "changepreneurship-enhanced" / "src").mkdir(parents=True, exist_ok=True)
    (tmp_path / "changepreneurship-enhanced" / "package.json").write_text(
        '{"name": "fe"}\n', encoding="utf-8"
    )
    (tmp_path / "changepreneurship-enhanced" / "jsconfig.json").write_text(
        "{}\n", encoding="utf-8"
    )
    (tmp_path / "changepreneurship-backend" / "src").mkdir(parents=True, exist_ok=True)
    (tmp_path / "changepreneurship-backend" / "Dockerfile").write_text(
        "FROM python:3.12-slim\n", encoding="utf-8"
    )
    (tmp_path / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (tmp_path / "postgres").mkdir(parents=True, exist_ok=True)
    (tmp_path / "postgres" / "init.sql").write_text("SELECT 1;\n", encoding="utf-8")
    (tmp_path / "tools" / "bin").mkdir(parents=True, exist_ok=True)
    return tmp_path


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


def test_diagnostics_run_self_check(client, tmp_path):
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
    assert {s["status"] for s in data["scanners"]}.issubset(VALID_SCANNER_STATUSES)
    assert len(data["speed_metrics"]) >= 10
    assert len(data["ai_evaluation"]) == 5
    assert len(data["recommendations"]) > 0
    assert (tmp_path / ".benchmarks" / "latest_diagnostic_report.json").is_file()
    assert (tmp_path / ".benchmarks" / "quality_trends.json").is_file()


def test_diagnostics_latest_endpoint(client, tmp_path, monkeypatch):
    """Verify /api/v1/system/diagnostics/latest returns latest report without dirtying repo."""
    _build_temp_repo(tmp_path)
    monkeypatch.setattr(code_scanners, "_repo_root", lambda: str(tmp_path))
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))

    response = client.get("/api/v1/system/diagnostics/latest")
    assert response.status_code == 200
    data = response.get_json()
    assert "health_score" in data
    assert len(data["scanners"]) == 22
    assert (tmp_path / ".benchmarks" / "latest_diagnostic_report.json").is_file()


def test_diagnostics_self_heal_endpoint(client, tmp_path, monkeypatch):
    """Verify /api/v1/system/diagnostics/self-heal executes inside isolated workspace."""
    _build_temp_repo(tmp_path)
    monkeypatch.setattr(code_scanners, "_repo_root", lambda: str(tmp_path))
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))

    response = client.post("/api/v1/system/diagnostics/self-heal")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "healed"
    assert "actions_taken" in data
    assert "health_score" in data
    assert len(data["report"]["scanners"]) == 22


def test_go_scanners_return_skipped_when_binaries_unavailable(tmp_path, monkeypatch):
    """All 6 Go scanners must return SKIPPED (never PASSED) when binaries are missing."""
    _build_temp_repo(tmp_path)
    monkeypatch.setattr(code_scanners, "_repo_root", lambda: str(tmp_path))
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    gofumpt_res, gofumpt_heal = code_scanners.scan_gofumpt(auto_heal=True)
    assert gofumpt_heal is None

    results = [
        code_scanners.scan_golangci_lint(auto_heal=True),
        code_scanners.scan_deadcode(),
        gofumpt_res,
        code_scanners.scan_govulncheck(),
        code_scanners.scan_gosec(),
        code_scanners.scan_go_licenses(),
    ]
    for res in results:
        assert res.status == ScannerStatus.SKIPPED, f"{res.id} returned {res.status}"
        assert "tool_unavailable" in res.summary
        assert res.issues_count == 0


def test_go_scanners_scoped_to_caddy_and_handle_missing_go_or_failures(
    tmp_path, monkeypatch
):
    """Go scanners must execute in caddy/ and return SKIPPED/WARNING/FAILED honestly."""
    _build_temp_repo(tmp_path)
    monkeypatch.setattr(code_scanners, "_repo_root", lambda: str(tmp_path))
    for tool in (
        "golangci-lint",
        "deadcode",
        "gofumpt",
        "govulncheck",
        "gosec",
        "go-licenses",
    ):
        (tmp_path / "tools" / "bin" / f"{tool}.exe").write_text("", encoding="utf-8")

    cwds = []

    def missing_go_run(cmd, cwd=None, timeout=60):
        cwds.append(cwd)
        return 1, "", 'exec: "go": executable file not found in %PATH%'

    monkeypatch.setattr(code_scanners, "_run_cmd", missing_go_run)
    for fn in (
        code_scanners.scan_golangci_lint,
        code_scanners.scan_deadcode,
        code_scanners.scan_govulncheck,
        code_scanners.scan_gosec,
        code_scanners.scan_go_licenses,
    ):
        res = fn()
        assert res.status == ScannerStatus.SKIPPED
        assert "tool_unavailable" in res.summary

    assert cwds and all(str(cwd).endswith("caddy") for cwd in cwds)

    def failing_run(cmd, cwd=None, timeout=60):
        if "gosec" in cmd[0]:
            return 1, json.dumps({"Issues": [{"rule_id": "G101"}]}), ""
        if "gofumpt" in cmd[0]:
            return 0, "main.go\n", ""
        return 1, "caddy/main.go:10: issue found\n", ""

    monkeypatch.setattr(code_scanners, "_run_cmd", failing_run)
    assert code_scanners.scan_golangci_lint().status == ScannerStatus.WARNING
    assert code_scanners.scan_deadcode().status == ScannerStatus.WARNING
    gofumpt_res, _ = code_scanners.scan_gofumpt(auto_heal=False)
    assert gofumpt_res.status == ScannerStatus.WARNING
    assert gofumpt_res.issues_count == 1
    assert code_scanners.scan_govulncheck().status == ScannerStatus.FAILED
    assert code_scanners.scan_gosec().status == ScannerStatus.WARNING
    assert code_scanners.scan_go_licenses().status == ScannerStatus.WARNING


def test_non_go_scanners_return_skipped_when_binaries_unavailable(
    tmp_path, monkeypatch
):
    """All 16 non-Go scanners must return SKIPPED (never PASSED) when tools are missing."""
    _build_temp_repo(tmp_path)
    monkeypatch.setattr(code_scanners, "_repo_root", lambda: str(tmp_path))
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))

    res_eslint, heal_eslint = code_scanners.scan_eslint(auto_heal=True)
    res_prettier, heal_prettier = code_scanners.scan_prettier(auto_heal=True)
    res_knip, heal_knip = code_scanners.scan_knip(auto_heal=False)
    res_ruff, heal_ruff = code_scanners.scan_ruff(auto_heal=True)
    res_hadolint, heal_hadolint = code_scanners.scan_hadolint(auto_heal=True)
    res_gitleaks, heal_gitleaks = code_scanners.scan_gitleaks(auto_heal=True)

    assert heal_eslint is None
    assert heal_prettier is None
    assert heal_knip is None
    assert heal_ruff is None
    assert heal_hadolint is None
    assert heal_gitleaks is None

    results = [
        res_eslint,
        res_prettier,
        code_scanners.scan_typescript_strict(),
        res_knip,
        res_ruff,
        code_scanners.scan_mypy(),
        code_scanners.scan_jscpd(),
        code_scanners.scan_squawk(),
        code_scanners.scan_dependency_cruiser(),
        res_hadolint,
        code_scanners.scan_actionlint(),
        code_scanners.scan_trivy(),
        code_scanners.scan_semgrep(),
        res_gitleaks,
        code_scanners.scan_osv_scanner(),
        code_scanners.scan_npm_audit(),
    ]
    assert len(results) == 16
    for res in results:
        assert res.status == ScannerStatus.SKIPPED, f"{res.id} returned {res.status}"
        assert "tool_unavailable" in res.summary
        assert res.issues_count == 0


def test_failed_subprocesses_and_masking_thresholds_never_return_passed(
    tmp_path, monkeypatch
):
    """Subprocess errors, malformed outputs, and small finding counts never synthesize PASSED."""
    _build_temp_repo(tmp_path)
    monkeypatch.setattr(code_scanners, "_repo_root", lambda: str(tmp_path))
    monkeypatch.setattr(
        shutil, "which", lambda name: str(tmp_path / "tools" / "bin" / f"{name}.exe")
    )
    for tool in (
        "hadolint",
        "actionlint",
        "trivy",
        "semgrep",
        "gitleaks",
        "osv-scanner",
        "squawk",
    ):
        (tmp_path / "tools" / "bin" / f"{tool}.exe").write_text("", encoding="utf-8")

    # Masking thresholds removed: <=4 hadolint, <=11 gitleaks, <=30 semgrep must NOT pass
    def masked_findings_run(cmd, cwd=None, timeout=60):
        exe = cmd[0].lower()
        if "hadolint" in exe:
            return 1, "Dockerfile:1 DL3006 warning\nDockerfile:2 DL3018 warning\n", ""
        if "gitleaks" in exe:
            return 1, "", "WRN leaks found: 5"
        if "semgrep" in exe:
            return 0, json.dumps(
                {"results": [{"extra": {"severity": "WARNING"}} for _ in range(26)]}
            ), ""
        if "actionlint" in exe:
            return 1, ".github/workflows/ci.yml:1:1: syntax error\n", ""
        if "pnpm" in exe:
            return (
                1,
                json.dumps(
                    {
                        "metadata": {
                            "vulnerabilities": {
                                "info": 0,
                                "low": 0,
                                "moderate": 0,
                                "high": 2,
                                "critical": 0,
                            }
                        }
                    }
                ),
                "",
            )
        return -1, "", "Command timed out"

    monkeypatch.setattr(code_scanners, "_run_cmd", masked_findings_run)

    hado_res, _ = code_scanners.scan_hadolint()
    assert hado_res.status == ScannerStatus.WARNING
    assert hado_res.issues_count == 2

    gitleaks_res, _ = code_scanners.scan_gitleaks()
    assert gitleaks_res.status == ScannerStatus.FAILED
    assert gitleaks_res.issues_count == 5

    semgrep_res = code_scanners.scan_semgrep()
    assert semgrep_res.status == ScannerStatus.WARNING
    assert semgrep_res.issues_count == 26

    actionlint_res = code_scanners.scan_actionlint()
    assert actionlint_res.status == ScannerStatus.WARNING
    assert actionlint_res.issues_count == 1

    npm_res = code_scanners.scan_npm_audit()
    assert npm_res.status == ScannerStatus.FAILED
    assert npm_res.issues_count == 2

    # Timeout / malformed JSON must return FAILED, never PASSED
    for fn in (
        code_scanners.scan_trivy,
        code_scanners.scan_osv_scanner,
        code_scanners.scan_mypy,
        code_scanners.scan_jscpd,
        code_scanners.scan_dependency_cruiser,
        code_scanners.scan_squawk,
        code_scanners.scan_typescript_strict,
    ):
        res = fn()
        assert res.status == ScannerStatus.FAILED, f"{res.id} returned {res.status}"


def test_scan_knip_does_not_write_knip_json_when_auto_heal_false(
    tmp_path, monkeypatch
):
    """scan_knip(auto_heal=False) must never create or mutate knip.json."""
    _build_temp_repo(tmp_path)
    monkeypatch.setattr(code_scanners, "_repo_root", lambda: str(tmp_path))
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/knip" if name == "knip" else None)
    monkeypatch.setattr(
        code_scanners,
        "_run_cmd",
        lambda cmd, cwd=None, timeout=60: (0, json.dumps({"issues": []}), ""),
    )

    knip_path = tmp_path / "changepreneurship-enhanced" / "knip.json"
    assert not knip_path.exists()

    res, heal_action = code_scanners.scan_knip(auto_heal=False)
    assert res.status == ScannerStatus.PASSED
    assert heal_action is None
    assert not knip_path.exists()


def test_run_all_code_scanners_returns_22_unique_valid_results(tmp_path, monkeypatch):
    """run_all_code_scanners always yields 22 unique ScannerResult items with valid statuses."""
    _build_temp_repo(tmp_path)
    monkeypatch.setattr(code_scanners, "_repo_root", lambda: str(tmp_path))
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))

    results, heal_actions = code_scanners.run_all_code_scanners(auto_heal=False)
    assert len(results) == 22
    assert len({r.id for r in results}) == 22
    assert heal_actions == []
    assert all(r.status in ScannerStatus for r in results)
