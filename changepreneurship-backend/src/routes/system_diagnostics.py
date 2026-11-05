"""System Diagnostics, Self-Check, Self-Heal, and Self-Improve API Blueprint."""

from __future__ import annotations

import os
import shutil

from flask import Blueprint, jsonify, request

from src.services.scanner_engine.ai_evaluation import (
    get_ai_evaluation_matrix,
    get_ai_routing_strategy,
)
from src.services.scanner_engine.orchestrator import ScannerOrchestrator
from src.services.scanner_engine.speed_profilers import run_gopsutil_monitor

system_diagnostics_bp = Blueprint("system_diagnostics", __name__)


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
