"""System Diagnostics, Self-Check, Self-Heal, and Self-Improve API Blueprint."""

from __future__ import annotations

import os
import shutil

from flask import Blueprint, current_app, jsonify, request

from src.utils.auth import verify_session_token

from src.services.scanner_engine.ai_evaluation import (
    get_ai_evaluation_matrix,
    get_ai_routing_strategy,
)
from src.services.scanner_engine.orchestrator import DiagnosticsBusy, ScannerOrchestrator
from src.services.scanner_engine.layout import source_root
from src.services.scanner_engine.speed_profilers import run_gopsutil_monitor

system_diagnostics_bp = Blueprint("system_diagnostics", __name__)


@system_diagnostics_bp.before_request
def require_diagnostics_operator():
    """Require a verified session and explicit deployment-managed operator access."""
    if request.method == "OPTIONS":
        return None
    user, _session, error, status = verify_session_token()
    if error:
        return jsonify(error), status
    configured = current_app.config.get("DIAGNOSTICS_OPERATOR_USER_IDS")
    if configured is None:
        configured = os.getenv("DIAGNOSTICS_OPERATOR_USER_IDS", "")
    values = configured if isinstance(configured, (list, tuple, set, frozenset)) else str(configured).split(",")
    # No general admin role exists. Workspace and metric-reader roles grant
    # no host access; booleans, floats and invalid IDs cannot grant it either.
    allowed = {
        int(str(value).strip()) for value in values
        if str(value).strip().isascii() and str(value).strip().isdigit()
        and 0 < len(str(value).strip()) <= 10
        and 0 < int(str(value).strip()) <= 2_147_483_647
    }
    if user.id not in allowed:
        return jsonify({
            "error": "System diagnostics require explicitly configured operator access.",
            "error_code": "DIAGNOSTICS_OPERATOR_REQUIRED",
        }), 403
    return None


@system_diagnostics_bp.route("/system/diagnostics/status", methods=["GET"])
def get_diagnostics_status():
    """Return presence and status of installed scanners, profilers, and runner binaries."""
    root = source_root()
    binaries = {}
    for tool in ("actionlint", "gitleaks", "hadolint", "trivy", "semgrep", "ruff", "mypy"):
        local = root / "tools" / "bin" / (tool + (".exe" if os.name == "nt" else "")) if root else None
        binaries[tool] = bool(shutil.which(tool) or (local and local.is_file() and os.access(local, os.X_OK)))
    return jsonify({
        "status": "source_available" if root else "source_unavailable",
        "engine": "Read-only operator diagnostics",
        "capabilities": {
            "code_scanners_count": 22, "speed_profilers_count": 10,
            "ai_evaluated_count": 0, "ai_candidates_count": 5,
            "self_heal_supported": False, "self_improve_supported": False,
            "read_only": True,
        },
        "binaries": binaries,
    })


@system_diagnostics_bp.route("/system/diagnostics/run", methods=["POST"])
def run_diagnostics():
    """Trigger an on-demand self-check, self-heal, or self-improve run."""
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object."}), 400
    mode = payload.get("mode", "self_check")
    if not isinstance(mode, str) or mode not in {"self_check", "self_heal", "self_improve"}:
        return jsonify(
            {
                "error": "Invalid mode. Expected: self_check, self_heal, self_improve"
            }
        ), 400

    if mode != "self_check":
        return _unsupported_repair()
    try:
        report = ScannerOrchestrator.execute_diagnostics(mode=mode)
    except DiagnosticsBusy:
        return jsonify({"error": "A diagnostics run is already in progress."}), 409
    return jsonify(report.to_dict())


@system_diagnostics_bp.route("/system/diagnostics/latest", methods=["GET"])
def get_latest_diagnostics():
    """Read cached evidence only. A GET must never start processes."""
    report = ScannerOrchestrator.get_latest_report()
    if not report:
        return jsonify({"error": "No current diagnostic report is available."}), 404
    return jsonify(report)


@system_diagnostics_bp.route("/system/diagnostics/history", methods=["GET"])
def get_diagnostics_history():
    """Retrieve historical quality, security, and performance trends."""
    history = ScannerOrchestrator.get_history()
    return jsonify({"history": history, "count": len(history)})


@system_diagnostics_bp.route("/system/diagnostics/self-heal", methods=["POST"])
def trigger_self_heal():
    """Repairs are not implemented by this read-only operator API."""
    return _unsupported_repair()


def _unsupported_repair():
    return jsonify({
        "error": "Source repair and self-improvement require a separate reviewed operator workflow.",
        "error_code": "DIAGNOSTICS_MUTATION_UNSUPPORTED",
        "status": "not_applied",
        "actions_taken": [],
    }), 501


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
