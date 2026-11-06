"""Offline diagnostics regressions: real logic with controlled tool results."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

from src.services.scanner_engine import code_scanners as scanners
from src.services.scanner_engine import speed_profilers as profilers
from src.services.scanner_engine.layout import source_root, report_directory
from src.services.scanner_engine.models import ScannerStatus as Status


@pytest.fixture
def source(tmp_path, monkeypatch):
    for name in ("changepreneurship-backend", "changepreneurship-enhanced"):
        (tmp_path / name / "src").mkdir(parents=True)
    (tmp_path / ".semgrep.yml").write_text("rules: []")
    monkeypatch.setenv("DIAGNOSTICS_SOURCE_ROOT", str(tmp_path))
    monkeypatch.setattr(scanners, "_executable", lambda *args: "/controlled/tool")
    return tmp_path


@pytest.mark.parametrize("code,output", [(-2, ""), (-1, ""), (2, "failure"), (0, "invalid JSON")])
def test_failed_or_unparseable_tools_cannot_pass(source, monkeypatch, code, output):
    monkeypatch.setattr(scanners, "_run_cmd", lambda *args, **kwargs: (code, output, "error"))
    for function in (scanners.scan_trivy, scanners.scan_semgrep):
        result = function()
        assert result.status != Status.PASSED
        assert result.issues_count is None
    assert scanners.scan_gitleaks()[0].status != Status.PASSED
    assert scanners.scan_hadolint()[0].status != Status.PASSED


@pytest.mark.parametrize("code", [-2, -1, 1, 2])
def test_every_adapter_propagates_runner_failure(source, monkeypatch, code):
    monkeypatch.setattr(scanners, "_run_cmd", lambda *args, **kwargs: (code, "", "failure"))
    results, actions = scanners.run_all_code_scanners()
    assert len(results) == 22
    assert len({result.id for result in results}) == 22
    assert all(result.status != Status.PASSED for result in results)
    assert actions == []


def test_mypy_success_requires_zero_exit(source, monkeypatch):
    monkeypatch.setattr(scanners, "_run_cmd", lambda *args, **kwargs: (2, "", "startup error"))
    assert scanners.scan_mypy().status == Status.FAILED
    monkeypatch.setattr(scanners, "_run_cmd", lambda *args, **kwargs: (0, "", ""))
    result = scanners.scan_mypy()
    assert result.status == Status.PASSED
    assert result.exit_code == 0
    assert result.executed_at


@pytest.mark.parametrize("report,count", [
    ({"SchemaVersion": 2, "Results": [{"Target": "requirements.txt"}]}, 0),
    ({"SchemaVersion": 2, "Results": [{"Target": "requirements.txt", "Vulnerabilities": [{"Severity": "HIGH"}]}]}, 1),
    ({"SchemaVersion": 2, "Results": [{"Target": "requirements.txt", "Secrets": [{"Severity": "HIGH"}]}]}, 1),
])
def test_trivy_counts_real_vulnerabilities_and_secrets(source, monkeypatch, report, count):
    report.update(ArtifactName="checkout", ArtifactType="filesystem")
    monkeypatch.setattr(scanners, "_run_cmd", lambda *args, **kwargs: (0, json.dumps(report), ""))
    result = scanners.scan_trivy()
    assert result.issues_count == count
    assert result.status == (Status.FAILED if count else Status.PASSED)
    assert result.raw_output == ""  # Secret/source content must not leave worker.


@pytest.mark.parametrize("report", [{}, {"SchemaVersion": 2, "Results": {}},
    {"SchemaVersion": 2, "Results": [{"Secrets": "bad"}]}])
def test_trivy_rejects_invalid_schema(source, monkeypatch, report):
    monkeypatch.setattr(scanners, "_run_cmd", lambda *args, **kwargs: (0, json.dumps(report), ""))
    assert scanners.scan_trivy().status == Status.FAILED


@pytest.mark.parametrize("findings", [[], [{"RuleID": "secret", "Secret": "sensitive"}]])
def test_gitleaks_only_trusts_current_report(source, monkeypatch, findings):
    def runner(command, **kwargs):
        assert "--exit-code" in command and "--redact" in command
        path = Path(command[command.index("--report-path") + 1])
        assert source not in path.parents
        path.write_text(json.dumps(findings))
        return (1 if findings else 0), "", ""
    monkeypatch.setattr(scanners, "_run_cmd", runner)
    result, _action = scanners.scan_gitleaks()
    assert result.issues_count == len(findings)
    assert result.status == (Status.FAILED if findings else Status.PASSED)
    assert "sensitive" not in json.dumps(result.to_dict())


def test_absent_tools_and_go_sources_are_not_success(source, monkeypatch):
    monkeypatch.setattr(scanners, "_executable", lambda *args: None)
    results, _ = scanners.run_all_code_scanners()
    assert all(result.status in {Status.UNAVAILABLE, Status.NOT_APPLICABLE} for result in results)
    assert scanners.scan_gosec().status == Status.NOT_APPLICABLE
    (source / "main.go").write_text("package main")
    assert scanners.scan_gosec().status == Status.UNAVAILABLE


def test_scanners_do_not_write_source_or_apply_repairs(source, monkeypatch):
    before = {str(path.relative_to(source)): path.read_bytes() for path in source.rglob("*") if path.is_file()}
    calls = []
    def runner(command, **kwargs):
        calls.append(command)
        assert not any(value in command for value in ("--fix", "--write", "npx", "uvx"))
        return 0, "[]", ""
    monkeypatch.setattr(scanners, "_run_cmd", runner)
    results, actions = scanners.run_all_code_scanners(auto_heal=True)
    after = {str(path.relative_to(source)): path.read_bytes() for path in source.rglob("*") if path.is_file()}
    assert before == after
    assert all(action.status == "requires_review" for action in actions)
    assert all(not result.healed for result in results)
    assert calls


def test_optional_profiler_absence_is_unavailable_not_zero(monkeypatch):
    monkeypatch.setitem(sys.modules, "psutil", None)
    metrics = profilers.run_gopsutil_monitor()
    assert len(metrics) == 1
    assert metrics[0].status == Status.UNAVAILABLE
    assert metrics[0].value is None


def test_runtime_layout_never_scans_filesystem_root(monkeypatch, tmp_path):
    monkeypatch.setenv("DIAGNOSTICS_SOURCE_ROOT", "/")
    assert source_root() is None
    monkeypatch.setenv("DIAGNOSTICS_SOURCE_ROOT", str(tmp_path))
    assert source_root() is None
    monkeypatch.setenv("DIAGNOSTICS_SOURCE_ROOT", "relative/path")
    assert source_root() is None


def test_reports_require_separate_writable_location(source, monkeypatch):
    monkeypatch.setenv("DIAGNOSTICS_REPORT_DIR", str(source / ".benchmarks"))
    with pytest.raises(ValueError):
        report_directory()
    monkeypatch.setenv("DIAGNOSTICS_REPORT_DIR", "relative")
    with pytest.raises(ValueError):
        report_directory()


def test_unimplemented_profilers_have_no_numeric_measurement(monkeypatch):
    monkeypatch.setitem(sys.modules, "psutil", None)
    metrics = profilers.collect_all_speed_metrics()
    assert len(metrics) >= 10
    for metric in metrics:
        assert metric.status == Status.UNAVAILABLE
        assert metric.value is None
        assert metric.measured_at is None
        assert metric.evidence_kind == "unavailable"
        assert metric.source


def test_real_psutil_values_have_source_time_and_units(monkeypatch):
    from types import SimpleNamespace
    fake = SimpleNamespace(
        cpu_percent=lambda **kwargs: 12.5, cpu_count=lambda **kwargs: 4,
        virtual_memory=lambda: SimpleNamespace(percent=25, used=1024, total=4096),
        disk_usage=lambda path: SimpleNamespace(percent=30, free=3072, total=4096),
        Process=lambda: SimpleNamespace(memory_info=lambda: SimpleNamespace(rss=1024 * 1024), num_threads=lambda: 2),
    )
    monkeypatch.setitem(sys.modules, "psutil", fake)
    metrics = profilers.run_gopsutil_monitor()
    assert [metric.value for metric in metrics] == [12.5, 25, 30, 1]
    assert all(metric.source == "psutil" and metric.measured_at and metric.unit for metric in metrics)
    assert all(metric.evidence_kind == "measured" for metric in metrics)


def test_ai_catalog_has_no_invented_measurements_or_prices():
    from src.services.scanner_engine.ai_evaluation import get_ai_evaluation_matrix, get_ai_routing_strategy
    items = get_ai_evaluation_matrix()
    assert len(items) == 5
    for item in items:
        for field in ("latency_p50_ms", "latency_p95_ms", "memory_footprint_mb", "token_cost_per_m_in",
                      "token_cost_per_m_out", "privacy_score", "founder_readiness_score"):
            assert getattr(item, field) is None
        assert item.to_dict()["assessment_status"] == "not_benchmarked"
    strategy = get_ai_routing_strategy()
    assert strategy["status"] == "proposal_only"
    assert strategy["curated_openrouter_models"] == []


def test_reports_keep_unknowns_and_persist_outside_source(tmp_path, monkeypatch):
    from src.services.scanner_engine import orchestrator
    monkeypatch.setenv("DIAGNOSTICS_SOURCE_ROOT", str(tmp_path / "no-checkout"))
    directory = tmp_path / "reports"
    monkeypatch.setenv("DIAGNOSTICS_REPORT_DIR", str(directory))
    monkeypatch.setattr(orchestrator, "run_all_code_scanners", lambda **kwargs: ([], []))
    monkeypatch.setattr(orchestrator, "collect_all_speed_metrics", lambda: [])
    report = orchestrator.ScannerOrchestrator.execute_diagnostics()
    assert report.health_score is None
    assert all(value is None for value in report.score_breakdown.values())
    assert report.self_heal_actions == []
    assert orchestrator.ScannerOrchestrator.get_latest_report()["run_id"] == report.run_id
    assert len(orchestrator.ScannerOrchestrator.get_history()) == 1
    latest = directory / "latest_diagnostic_report.json"
    latest.write_text('{"health_score": 100}')
    assert orchestrator.ScannerOrchestrator.get_latest_report() is None
    latest.write_text('{broken')
    assert orchestrator.ScannerOrchestrator.get_latest_report() is None


@pytest.mark.parametrize("mode", ["self_heal", "self_improve", "arbitrary"])
def test_unsupported_modes_do_not_run_tools_or_write(tmp_path, monkeypatch, mode):
    from src.services.scanner_engine import orchestrator
    def unexpected(**kwargs):
        pytest.fail("Unsupported mode ran tools")
    monkeypatch.setattr(orchestrator, "run_all_code_scanners", unexpected)
    monkeypatch.setenv("DIAGNOSTICS_REPORT_DIR", str(tmp_path / "not-created"))
    with pytest.raises(orchestrator.UnsupportedDiagnosticsMode):
        orchestrator.ScannerOrchestrator.execute_diagnostics(mode)
    assert not (tmp_path / "not-created").exists()


def test_scoring_does_not_hide_unknown_or_unavailable_checks():
    from types import SimpleNamespace
    from src.services.scanner_engine.orchestrator import _score
    items = lambda *statuses: [SimpleNamespace(status=status) for status in statuses]
    assert _score([]) is None
    assert _score(items(Status.NOT_APPLICABLE)) is None
    assert _score(items(Status.PASSED, Status.UNAVAILABLE)) is None
    assert _score(items(Status.PASSED, Status.NOT_APPLICABLE)) == 100
    assert _score(items(Status.PASSED, Status.FAILED)) == 50


@pytest.mark.parametrize("findings", [{}, "", 0, False])
def test_trivy_rejects_falsey_nonlist_findings(source, monkeypatch, findings):
    report = {"SchemaVersion": 2, "ArtifactName": "repo", "ArtifactType": "filesystem",
              "Results": [{"Target": "requirements.txt", "Vulnerabilities": findings}]}
    monkeypatch.setattr(scanners, "_run_cmd", lambda *args, **kwargs: (0, json.dumps(report), ""))
    assert scanners.scan_trivy().status == Status.FAILED


def test_trivy_no_targets_is_not_a_pass(source, monkeypatch):
    report = {"SchemaVersion": 2, "ArtifactName": "repo", "ArtifactType": "filesystem", "Results": []}
    monkeypatch.setattr(scanners, "_run_cmd", lambda *args, **kwargs: (0, json.dumps(report), ""))
    assert scanners.scan_trivy().status == Status.NOT_APPLICABLE


def test_shared_or_symlink_report_directories_are_rejected(tmp_path, monkeypatch):
    directory = tmp_path / "shared"
    directory.mkdir(mode=0o755)
    monkeypatch.setenv("DIAGNOSTICS_REPORT_DIR", str(directory))
    with pytest.raises(PermissionError):
        report_directory()
    link = tmp_path / "link"
    link.symlink_to(directory)
    monkeypatch.setenv("DIAGNOSTICS_REPORT_DIR", str(link))
    with pytest.raises(PermissionError):
        report_directory()


def test_stale_cached_telemetry_cannot_look_live(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from src.services.scanner_engine.orchestrator import ScannerOrchestrator
    monkeypatch.setenv("DIAGNOSTICS_SOURCE_ROOT", str(tmp_path / "absent"))
    monkeypatch.setenv("DIAGNOSTICS_REPORT_DIR", str(tmp_path))
    (tmp_path / "latest_diagnostic_report.json").write_text(json.dumps({
        "evidence_version": 2, "timestamp": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
        "health_score": 100, "score_breakdown": {"security": 100},
        "speed_metrics": [{"value": 100, "status": "PASSED"}],
    }))
    report = ScannerOrchestrator.get_latest_report()
    assert report["stale"] is True
    assert report["health_score"] is None
    assert report["score_breakdown"]["security"] is None
    assert report["speed_metrics"][0]["value"] is None


@pytest.mark.parametrize("script,expected", [
    ("print('clean')", 0),
    ("import sys; sys.exit(2)", 2),
    ("import time; time.sleep(3)", -1),
    ("print('x' * 100000)", -3),
])
def test_bounded_runner_real_subprocess(script, expected):
    code, output, error = scanners._run_cmd([sys.executable, "-c", script], timeout=.5)
    assert code == expected
    if expected == 0:
        assert output.strip() == "clean"
    else:
        assert len(output) <= 65536


def test_expired_aggregate_deadline_does_not_start_process(monkeypatch):
    import time
    def unexpected(*args, **kwargs):
        pytest.fail("Expired run started a process")
    monkeypatch.setattr(scanners.subprocess, "Popen", unexpected)
    token = scanners._RUN_DEADLINE.set(time.monotonic() - 1)
    try:
        assert scanners._run_cmd(["anything"])[0] == -1
    finally:
        scanners._RUN_DEADLINE.reset(token)


def test_only_one_run_can_own_report_directory(tmp_path, monkeypatch):
    from src.services.scanner_engine.orchestrator import _exclusive_run, DiagnosticsBusy
    monkeypatch.setenv("DIAGNOSTICS_REPORT_DIR", str(tmp_path))
    monkeypatch.setenv("DIAGNOSTICS_SOURCE_ROOT", str(tmp_path / "absent"))
    with _exclusive_run():
        with pytest.raises(DiagnosticsBusy):
            with _exclusive_run():
                pytest.fail("Second diagnostic run acquired lock")
