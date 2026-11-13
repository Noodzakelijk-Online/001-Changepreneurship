"""System Diagnostics, Self-Check, Self-Heal, and Self-Improve API Blueprint."""

from __future__ import annotations

import os
import shutil

from flask import Blueprint, current_app, jsonify, request

from src.services.scanner_engine.ai_evaluation import (
    get_ai_evaluation_matrix,
    get_ai_routing_strategy,
)
from src.services.scanner_engine.orchestrator import ScannerOrchestrator
from src.services.scanner_engine.speed_profilers import run_gopsutil_monitor
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.operator_access import is_operator_user
from src.utils.production_config import is_production_environment

system_diagnostics_bp = Blueprint("system_diagnostics", __name__)

FULL_TOOLCHAIN_CATALOG = {
    "code_quality_and_hygiene": {
        "go": [
            "golangci-lint",
            "deadcode",
            "gofumpt",
            "goimports",
            "nilaway",
            "go test -race",
            "gotestsum",
        ],
        "frontend": [
            "ESLint",
            "angular-eslint",
            "Prettier",
            "TypeScript strict (tsc)",
            "stylelint",
            "knip",
        ],
        "python": ["ruff", "mypy", "pytest-cov"],
        "database": ["squawk"],
        "scripts_and_config": [
            "shellcheck",
            "PSScriptAnalyzer",
            "hadolint",
            "actionlint",
            "yamllint",
        ],
        "whole_repo": [
            "jscpd",
            "dependency-cruiser",
            "typos",
            "markdownlint",
            "lychee",
            "Renovate",
        ],
    },
    "speed_and_responsiveness": {
        "backend": [
            "pprof",
            "fgprof",
            "benchstat",
            "Go PGO",
            "OpenTelemetry",
            "Jaeger",
        ],
        "load_and_browser": [
            "k6",
            "Playwright",
            "Lighthouse CI",
            "web-vitals",
            "source-map-explorer",
        ],
        "database": [
            "pg_stat_statements",
            "auto_explain",
            "pgBadger",
            "HypoPG",
            "pgbench",
        ],
    },
    "resource_usage_and_cost": {
        "hardware": [
            "gopsutil",
            "ghw",
            "Windows Performance Recorder/Analyzer",
            "PerfMon",
        ],
        "containers": ["docker stats", "cAdvisor", "dive"],
        "code": ["goleak", "py-spy", "Scalene", "memray"],
        "monitoring": [
            "Prometheus",
            "Grafana",
            "windows_exporter",
            "postgres_exporter",
        ],
        "local_ai_and_routing": [
            "Ollama",
            "llama.cpp",
            "llama-bench",
            "ONNX Runtime",
            "Windows ML",
            "LiteLLM",
            "RouteLLM",
            "OpenRouter model list",
        ],
    },
    "safety_security_and_privacy": {
        "code": ["gosec", "Semgrep", "bandit"],
        "secrets": ["gitleaks", "trufflehog"],
        "dependencies": [
            "govulncheck",
            "OSV-Scanner",
            "npm audit",
            "pip-audit",
            "Trivy",
            "syft",
        ],
        "containers": ["Trivy", "Dockle"],
        "web": ["OWASP ZAP", "Nuclei"],
        "ai_safety": ["promptfoo", "garak", "PyRIT"],
        "licenses": ["go-licenses", "license-checker"],
    },
}


@system_diagnostics_bp.before_request
def _require_valid_session_when_enforced():
    if request.endpoint == "system_diagnostics.record_public_funnel_event":
        return None
    enforce_session = (
        not current_app.testing
        or bool(request.headers.get("Authorization"))
        or bool(request.cookies.get("session_token"))
        or bool(current_app.config.get("ENFORCE_ANONYMOUS_API_BOUNDARY_IN_TESTS"))
        or bool(current_app.config.get("ENFORCE_OPERATOR_BOUNDARY_IN_TESTS"))
    )
    if enforce_session:
        user, _session, error, code = verify_session_token()
        if error:
            return jsonify(error), code
        enforce_operator = (
            not current_app.testing
            or bool(current_app.config.get("ENFORCE_OPERATOR_BOUNDARY_IN_TESTS"))
        )
        if enforce_operator and (not user or not is_operator_user(user.id)):
            return jsonify({"error": "Operator access is required"}), 403


def _self_heal_forbidden_in_production():
    if is_production_environment() or str(
        current_app.config.get("FLASK_ENV", "")
    ).strip().lower() == "production":
        return jsonify({
            "error": "Automated self-heal source mutation is disabled in production"
        }), 403
    return None


@system_diagnostics_bp.route("/system/diagnostics/status", methods=["GET"])
def get_diagnostics_status():
    """Return presence and status of installed scanners, profilers, and runner binaries."""
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    bin_dir = os.path.join(root, "tools", "bin")

    binaries = {
        "actionlint": os.path.exists(os.path.join(bin_dir, "actionlint.exe")),
        "dive": os.path.exists(os.path.join(bin_dir, "dive.exe")),
        "gitleaks": os.path.exists(os.path.join(bin_dir, "gitleaks.exe")),
        "gofumpt": os.path.exists(os.path.join(bin_dir, "gofumpt.exe")),
        "golangci_lint": os.path.exists(os.path.join(bin_dir, "golangci-lint.exe")),
        "gosec": os.path.exists(os.path.join(bin_dir, "gosec.exe")),
        "hadolint": os.path.exists(os.path.join(bin_dir, "hadolint.exe")),
        "k6": os.path.exists(os.path.join(bin_dir, "k6.exe")),
        "osv_scanner": os.path.exists(os.path.join(bin_dir, "osv-scanner.exe")),
        "trivy": os.path.exists(os.path.join(bin_dir, "trivy.exe")),
        "npx": bool(shutil.which("npx") or shutil.which("npx.cmd")),
        "uvx": bool(shutil.which("uvx") or shutil.which("uvx.cmd")),
    }

    return jsonify(
        {
            "status": "ready",
            "engine": "Changepreneurship Autonomous Self-Check & Self-Heal Engine",
            "capabilities": {
                "code_scanners_count": 22,
                "speed_profilers_count": 10,
                "ai_evaluated_count": 5,
                "self_heal_supported": True,
                "self_improve_supported": True,
            },
            "binaries": binaries,
            "full_toolchain_catalog": FULL_TOOLCHAIN_CATALOG,
        }
    )


@system_diagnostics_bp.route("/system/diagnostics/run", methods=["POST"])
def run_diagnostics():
    """Trigger an on-demand self-check, self-heal, or self-improve run."""
    payload = request.get_json(silent=True) or {}
    mode = payload.get("mode", "self_check")  # self_check, self_heal, self_improve
    if mode not in {"self_check", "self_heal", "self_improve"}:
        return jsonify(
            {
                "error": f"Invalid mode '{mode}'. Expected: self_check, self_heal, self_improve"
            }
        ), 400
    if mode == "self_heal":
        blocked = _self_heal_forbidden_in_production()
        if blocked is not None:
            return blocked

    report = ScannerOrchestrator.execute_diagnostics(mode=mode)
    return jsonify(report.to_dict())


@system_diagnostics_bp.route("/system/diagnostics/latest", methods=["GET"])
def get_latest_diagnostics():
    """Retrieve the most recent diagnostic report, or generate if none exists."""
    report = ScannerOrchestrator.get_latest_report()
    if not report:
        new_report = ScannerOrchestrator.execute_diagnostics(mode="self_check")
        return jsonify(new_report.to_dict())
    return jsonify(report)


@system_diagnostics_bp.route("/system/diagnostics/history", methods=["GET"])
def get_diagnostics_history():
    """Retrieve historical quality, security, and performance trends."""
    history = ScannerOrchestrator.get_history()
    return jsonify({"history": history, "count": len(history)})


@system_diagnostics_bp.route("/system/diagnostics/self-heal", methods=["POST"])
def trigger_self_heal():
    """Shorthand endpoint to execute automated self-healing."""
    blocked = _self_heal_forbidden_in_production()
    if blocked is not None:
        return blocked
    report = ScannerOrchestrator.execute_diagnostics(mode="self_heal")
    return jsonify(
        {
            "status": "healed",
            "actions_taken": [a.to_dict() for a in report.self_heal_actions],
            "health_score": report.health_score,
            "report": report.to_dict(),
        }
    )


@system_diagnostics_bp.route("/system/ai-evaluation", methods=["GET"])
def get_ai_evaluation():
    """Return comparative evaluation and benchmark matrix for AI engines."""
    matrix = get_ai_evaluation_matrix()
    routing = get_ai_routing_strategy()
    return jsonify(
        {
            "models": [item.to_dict() for item in matrix],
            "routing_strategy": routing,
        }
    )


@system_diagnostics_bp.route("/system/resources", methods=["GET"])
def get_system_resources():
    """Return real-time host and process performance telemetry via gopsutil/psutil."""
    metrics = run_gopsutil_monitor()
    return jsonify(
        {
            "metrics": [m.to_dict() for m in metrics],
        }
    )


_ALLOWED_FUNNEL_EVENTS = frozenset({
    "landing_view",
    "snapshot_preview_completed",
    "register_submitted",
    "email_verified",
    "onboarding_completed",
})


@system_diagnostics_bp.route("/public/funnel-event", methods=["POST"])
@limiter.limit("120 per hour")
def record_public_funnel_event():
    """Record a zero-PII daily aggregate funnel counter event."""
    from datetime import date
    from sqlalchemy.exc import IntegrityError
    from src.models.assessment import db
    from src.models.startup_growth import FunnelDailyMetric

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    event_name = (data.get("event_name") or "").strip()
    if event_name not in _ALLOWED_FUNNEL_EVENTS:
        return jsonify({"error": "Unsupported funnel event_name"}), 400

    locale = (data.get("locale") or "en").strip().lower()
    if locale not in {"en", "nl"}:
        locale = "en"

    today = date.today()
    row = FunnelDailyMetric.query.filter_by(
        metric_date=today,
        event_name=event_name,
        locale=locale,
    ).first()
    if row is None:
        try:
            row = FunnelDailyMetric(
                metric_date=today,
                event_name=event_name,
                locale=locale,
                event_count=1,
            )
            db.session.add(row)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            row = FunnelDailyMetric.query.filter_by(
                metric_date=today,
                event_name=event_name,
                locale=locale,
            ).first()
            if row is not None:
                row.event_count = (row.event_count or 0) + 1
                db.session.commit()
    else:
        row.event_count = (row.event_count or 0) + 1
        db.session.commit()

    return jsonify({"recorded": True}), 202


@system_diagnostics_bp.route("/system/funnel-metrics", methods=["GET"])
def get_system_funnel_metrics():
    """Return 30-day zero-PII aggregate startup funnel metrics for operators."""
    from datetime import date, timedelta
    from src.models.startup_growth import FunnelDailyMetric

    cutoff = date.today() - timedelta(days=30)
    rows = (
        FunnelDailyMetric.query
        .filter(FunnelDailyMetric.metric_date >= cutoff)
        .order_by(FunnelDailyMetric.metric_date.asc(), FunnelDailyMetric.event_name.asc())
        .all()
    )
    totals = {event_name: 0 for event_name in sorted(_ALLOWED_FUNNEL_EVENTS)}
    daily_map = {}
    for row in rows:
        count = int(row.event_count or 0)
        totals[row.event_name] = totals.get(row.event_name, 0) + count
        day_key = row.metric_date.isoformat()
        bucket = daily_map.setdefault(day_key, {"date": day_key})
        bucket[row.event_name] = bucket.get(row.event_name, 0) + count

    return jsonify({
        "days": 30,
        "totals": totals,
        "daily": list(daily_map.values()),
    }), 200
