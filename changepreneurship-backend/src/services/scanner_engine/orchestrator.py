"""Read-only diagnostics with separate source/report locations and honest coverage."""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from .ai_evaluation import get_ai_evaluation_matrix
from .code_scanners import run_all_code_scanners
from .layout import report_directory
from .models import DiagnosticReport, ScannerCategory, ScannerStatus
from .speed_profilers import collect_all_speed_metrics


class UnsupportedDiagnosticsMode(ValueError):
    """Mutations require a separate reviewed operator workflow, not this API."""


class DiagnosticsBusy(RuntimeError):
    """A diagnostics run already owns the shared operator report directory."""


@contextmanager
def _exclusive_run():
    # POSIX APIs have cross-process exclusion, including multiple gunicorn workers.
    # Non-POSIX tool execution is unavailable in the bounded runner.
    directory = report_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory = report_directory()
    descriptor = os.open(directory / ".run.lock", os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        if os.name == "posix":
            import fcntl
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise DiagnosticsBusy("A diagnostics run is already in progress.") from exc
        yield
    finally:
        os.close(descriptor)


def _score(items):
    applicable = [item for item in items if item.status != ScannerStatus.NOT_APPLICABLE]
    measured = {ScannerStatus.PASSED, ScannerStatus.WARNING, ScannerStatus.FAILED}
    if not applicable or any(item.status not in measured for item in applicable):
        return None
    return int(100 * sum(item.status == ScannerStatus.PASSED for item in applicable) / len(applicable))


def _read_report(path):
    try:
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
        # Historical fabricated reports are not accepted as current evidence.
        if isinstance(data, dict) and data.get("evidence_version") == 2:
            try:
                timestamp = datetime.fromisoformat(data["timestamp"])
                age = (datetime.now(timezone.utc) - timestamp).total_seconds()
                stale = age < -30 or age > 300
            except (KeyError, ValueError, TypeError):
                age, stale = None, True
            data["age_seconds"], data["stale"] = age, stale
            if stale:
                data["health_score"] = None
                data["score_breakdown"] = {key: None for key in data.get("score_breakdown", {})}
                for metric in data.get("speed_metrics", []):
                    metric.update(stale=True, value=None, status="UNAVAILABLE")
                data["recommendations"] = ["Cached diagnostics are stale; explicitly request a new read-only check."]
            return data
    except (OSError, ValueError):
        pass
    return None


def _atomic_write(path: Path, content: str):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".diagnostic-", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class ScannerOrchestrator:
    """Only self_check is implemented; unsupported modes do no work."""

    @classmethod
    def execute_diagnostics(cls, mode="self_check"):
        if mode != "self_check":
            raise UnsupportedDiagnosticsMode("Only read-only self_check is supported; no repairs were applied.")
        with _exclusive_run():
            return cls._execute_read_only()

    @classmethod
    def _execute_read_only(cls):
        started = time.perf_counter()
        scanners, actions = run_all_code_scanners(auto_heal=False)
        metrics = collect_all_speed_metrics()
        scanner_score, speed_score = _score(scanners), _score(metrics)
        breakdown = {
            "code_quality": _score([item for item in scanners if item.category == ScannerCategory.CODE_QUALITY]),
            "security": _score([item for item in scanners if item.category == ScannerCategory.SECURITY]),
            "architecture": _score([item for item in scanners if item.category == ScannerCategory.ARCHITECTURE]),
            "speed_and_resources": speed_score,
        }
        unknown = sum(item.status in {ScannerStatus.UNAVAILABLE, ScannerStatus.SKIPPED}
                      for item in [*scanners, *metrics])
        failed = sum(item.status == ScannerStatus.FAILED for item in scanners)
        report = DiagnosticReport(
            run_id=f"run-{uuid.uuid4().hex}", timestamp=datetime.now(timezone.utc).isoformat(),
            duration_total_ms=int((time.perf_counter() - started) * 1000),
            health_score=(int(scanner_score * .6 + speed_score * .4)
                          if scanner_score is not None and speed_score is not None else None),
            score_breakdown=breakdown, scanners=scanners, speed_metrics=metrics,
            self_heal_actions=actions, ai_evaluation=get_ai_evaluation_matrix(),
            recommendations=[
                f"{unknown} checks are unavailable or unmeasured; no overall readiness is established.",
                f"{failed} scanner checks failed; review their tool status before making source changes.",
                "AI engine entries are unbenchmarked architecture candidates, not configured product routes.",
            ],
        )
        cls._persist_report(report)
        return report

    @classmethod
    def _persist_report(cls, report):
        directory = report_directory()
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory = report_directory()  # Verify ownership/mode after creation, too.
        # One immutable filename per run avoids a read/append/write history race.
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        _atomic_write(directory / f"report-{stamp}-{report.run_id}.json", report.to_json())
        _atomic_write(directory / "latest_diagnostic_report.json", report.to_json())
        # Only prune this worker's versioned reports, never source or old archives.
        for old in sorted(directory.glob("report-*.json"), reverse=True)[50:]:
            old.unlink(missing_ok=True)

    @classmethod
    def get_latest_report(cls):
        return _read_report(report_directory() / "latest_diagnostic_report.json")

    @classmethod
    def get_history(cls):
        directory = report_directory()
        history = []
        for path in sorted(directory.glob("report-*.json"), reverse=True)[:50]:
            report = _read_report(path)
            if report:
                history.append({key: report.get(key) for key in (
                    "run_id", "timestamp", "health_score", "score_breakdown", "duration_total_ms",
                )})
        return history
