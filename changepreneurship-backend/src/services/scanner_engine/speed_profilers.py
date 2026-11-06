"""Optional host telemetry. Unimplemented profilers explicitly have no measurement.

No benchmark server, browser, database, container socket or model is contacted.
The historical gopsutil-* IDs remain for API compatibility; the source is psutil.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

from .models import ScannerStatus, SpeedMetric


def run_gopsutil_monitor() -> list[SpeedMetric]:
    """Capture bounded, genuine psutil host/process readings when installed."""
    metrics = []
    try:
        # Profiling is optional; a runtime-only API image need not install it.
        # Never make application import/startup depend on host telemetry tools.
        import psutil

        cpu_pct = psutil.cpu_percent(interval=0.1)
        vmem = psutil.virtual_memory()
        disk = psutil.disk_usage(os.path.abspath(os.sep))
        proc = psutil.Process()
        proc_mem_mb = proc.memory_info().rss / (1024 * 1024)

        metrics.append(
            SpeedMetric(
                id="gopsutil-cpu",
                name="psutil CPU Utilization",
                metric="cpu_percent",
                value=float(cpu_pct),
                unit="%",
                threshold=80.0,
                status=ScannerStatus.PASSED
                if cpu_pct < 80.0
                else ScannerStatus.WARNING,
                details=f"Current CPU load: {cpu_pct:.1f}% across {psutil.cpu_count(logical=True)} logical cores",
            )
        )
        metrics.append(
            SpeedMetric(
                id="gopsutil-memory",
                name="psutil System RAM",
                metric="memory_percent",
                value=float(vmem.percent),
                unit="%",
                threshold=85.0,
                status=ScannerStatus.PASSED
                if vmem.percent < 85.0
                else ScannerStatus.WARNING,
                details=f"Used {vmem.used / (1024**3):.2f} GB of {vmem.total / (1024**3):.2f} GB ({vmem.percent}%)",
            )
        )
        metrics.append(
            SpeedMetric(
                id="gopsutil-disk",
                name="psutil Disk Usage",
                metric="disk_percent",
                value=float(disk.percent),
                unit="%",
                threshold=90.0,
                status=ScannerStatus.PASSED
                if disk.percent < 90.0
                else ScannerStatus.WARNING,
                details=f"Free disk space: {disk.free / (1024**3):.2f} GB of {disk.total / (1024**3):.2f} GB",
            )
        )
        metrics.append(
            SpeedMetric(
                id="gopsutil-proc-rss",
                name="psutil Process Memory",
                metric="process_rss_mb",
                value=round(proc_mem_mb, 2),
                unit="MB",
                threshold=512.0,
                status=ScannerStatus.PASSED
                if proc_mem_mb < 512.0
                else ScannerStatus.WARNING,
                details=f"Active process memory footprint: {proc_mem_mb:.1f} MB (threads: {proc.num_threads()})",
            )
        )
    except Exception as exc:
        metrics.append(
            SpeedMetric(
                id="gopsutil-err",
                name="psutil Telemetry",
                metric="error",
                value=None,
                unit="error",
                status=ScannerStatus.UNAVAILABLE,
                details=f"Optional telemetry unavailable ({type(exc).__name__}).",
            )
        )
    for metric in metrics:
        metric.source = "psutil"
        metric.evidence_kind = "measured" if metric.value is not None else "unavailable"
        metric.measured_at = datetime.now(timezone.utc).isoformat() if metric.value is not None else None
    return metrics



def _unmeasured(metric_id, name, metric, unit):
    return SpeedMetric(
        id=metric_id, name=name, metric=metric, value=None, unit=unit,
        status=ScannerStatus.UNAVAILABLE, source=name, evidence_kind="unavailable",
        details="No verified measurement adapter is configured; this check was not run.",
    )


def run_k6_benchmark():
    return _unmeasured("k6-load", "k6 Load Testing", "http_req_duration_p95", "ms")


def run_playwright_profiling():
    return _unmeasured("playwright-perf", "Playwright UI Speed", "ui_interaction_latency", "ms")


def run_lighthouse_ci():
    return [
        _unmeasured("lhci-score", "Lighthouse Performance", "performance_score", "pts"),
        _unmeasured("lhci-lcp", "Lighthouse LCP", "lcp_ms", "ms"),
        _unmeasured("lhci-cls", "Lighthouse CLS", "cls_score", "score"),
    ]


def run_pprof_profiler():
    return _unmeasured("pprof-profiling", "pprof", "heap_alloc_rate_mb_s", "MB/s")


def run_opentelemetry_telemetry():
    return _unmeasured("otel-tracing", "OpenTelemetry", "span_export_success_rate", "%")


def run_pg_stat_statements():
    return _unmeasured("pg-stat-statements", "pg_stat_statements", "mean_exec_time_ms", "ms")


def run_docker_stats():
    return _unmeasured("docker-stats", "docker stats", "container_ram_utilization_pct", "%")


def run_dive_image_efficiency():
    return _unmeasured("dive-efficiency", "dive", "image_efficiency_score", "%")


def run_py_spy_sampling():
    return _unmeasured("py-spy-sampling", "py-spy", "flamegraph_overhead_pct", "%")


def collect_all_speed_metrics():
    return [run_k6_benchmark(), run_playwright_profiling(), *run_lighthouse_ci(),
            run_pprof_profiler(), run_opentelemetry_telemetry(), run_pg_stat_statements(),
            run_docker_stats(), run_dive_image_efficiency(), run_py_spy_sampling(),
            *run_gopsutil_monitor()]
