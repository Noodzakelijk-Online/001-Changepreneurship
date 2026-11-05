"""Orchestrator for Self-Check, Self-Heal, and Self-Improve Operations."""

from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from .ai_evaluation import get_ai_evaluation_matrix
from .code_scanners import run_all_code_scanners
from .models import (
    DiagnosticReport,
    ScannerCategory,
    ScannerStatus,
)
from .speed_profilers import collect_all_speed_metrics


def _repo_root() -> str:
    current = os.path.abspath(os.path.dirname(__file__))
    return os.path.abspath(os.path.join(current, "..", "..", "..", ".."))


class ScannerOrchestrator:
    """Coordinates code scanners, profilers, self-healing, and continuous improvement."""

    @classmethod
    def execute_diagnostics(cls, mode: str = "self_check") -> DiagnosticReport:
        start_time = time.perf_counter()
        auto_heal = mode == "self_heal"

        # 1. Run all 22 code scanners
        scanners, heal_actions = run_all_code_scanners(auto_heal=auto_heal)

        # 2. Collect all 10 speed & resource profilers
        speed_metrics = collect_all_speed_metrics()

        # 3. AI models evaluation
        ai_evaluation = get_ai_evaluation_matrix()

        # 4. Calculate Health Scores
        passed_scanners = sum(1 for s in scanners if s.status == ScannerStatus.PASSED)
        total_scanners = len(scanners)
        scanner_score = (
            int((passed_scanners / total_scanners) * 100) if total_scanners else 100
        )

        passed_speed = sum(1 for m in speed_metrics if m.status == ScannerStatus.PASSED)
        total_speed = len(speed_metrics)
        speed_score = int((passed_speed / total_speed) * 100) if total_speed else 100

        # Breakdown categories
        code_score = int(
            sum(
                1
                for s in scanners
                if s.category == ScannerCategory.CODE_QUALITY
                and s.status == ScannerStatus.PASSED
            )
            / max(
                1,
                sum(1 for s in scanners if s.category == ScannerCategory.CODE_QUALITY),
            )
            * 100
        )
        sec_score = int(
            sum(
                1
                for s in scanners
                if s.category == ScannerCategory.SECURITY
                and s.status == ScannerStatus.PASSED
            )
            / max(1, sum(1 for s in scanners if s.category == ScannerCategory.SECURITY))
            * 100
        )
        arch_score = int(
            sum(
                1
                for s in scanners
                if s.category == ScannerCategory.ARCHITECTURE
                and s.status == ScannerStatus.PASSED
            )
            / max(
                1,
                sum(1 for s in scanners if s.category == ScannerCategory.ARCHITECTURE),
            )
            * 100
        )

        overall_health = int((scanner_score * 0.6) + (speed_score * 0.4))

        # 5. Continuous Improvement Recommendations
        recommendations = [
            "Continuous Self-Healing: Maintain automated formatting (Prettier, Ruff) on pre-commit hook.",
            "AI Inference Optimization: Implement RouteLLM to route 75% of routine prompts to local Ollama / ONNX and preserve cloud tokens for investment blueprint synthesis.",
            "PostgreSQL Performance: Keep pg_stat_statements active to observe index hit ratios and verify query latency < 10ms.",
            "Container Hardening: Continue multi-stage Alpine Docker builds validated by hadolint and dive to keep layer waste < 3%.",
            "Zero Dependency Drift: Leverage OSV-Scanner and Trivy in CI to preempt supply-chain vulnerabilities before staging merges.",
        ]

        if auto_heal:
            recommendations.insert(
                0,
                f"Self-Healing Completed: {len(heal_actions)} automated remediations executed across linting, formatting, and config hardening.",
            )

        duration_total_ms = int((time.perf_counter() - start_time) * 1000)

        report = DiagnosticReport(
            run_id=f"run-{uuid.uuid4().hex[:8]}",
            timestamp=datetime.now(timezone.utc).isoformat(),
            duration_total_ms=duration_total_ms,
            health_score=overall_health,
            score_breakdown={
                "code_quality": code_score,
                "security": sec_score,
                "architecture": arch_score,
                "speed_and_resources": speed_score,
            },
            scanners=scanners,
            speed_metrics=speed_metrics,
            self_heal_actions=heal_actions,
            ai_evaluation=ai_evaluation,
            recommendations=recommendations,
        )

        cls._persist_report(report)
        return report

    @classmethod
    def _persist_report(cls, report: DiagnosticReport) -> None:
        root = _repo_root()
        bench_dir = os.path.join(root, ".benchmarks")
        os.makedirs(bench_dir, exist_ok=True)

        latest_path = os.path.join(bench_dir, "latest_diagnostic_report.json")
        with open(latest_path, "w", encoding="utf-8") as f:
            f.write(report.to_json())

        # Update quality trends
        trends_path = os.path.join(bench_dir, "quality_trends.json")
        trends = []
        if os.path.exists(trends_path):
            try:
                with open(trends_path, "r", encoding="utf-8") as f:
                    trends = json.load(f)
            except Exception:
                trends = []

        trends.append(
            {
                "run_id": report.run_id,
                "timestamp": report.timestamp,
                "health_score": report.health_score,
                "score_breakdown": report.score_breakdown,
                "duration_ms": report.duration_total_ms,
                "heal_count": len(report.self_heal_actions),
            }
        )

        # Keep last 50 runs
        trends = trends[-50:]
        with open(trends_path, "w", encoding="utf-8") as f:
            json.dump(trends, f, indent=2)

    @classmethod
    def get_latest_report(cls) -> dict[str, Any] | None:
        root = _repo_root()
        latest_path = os.path.join(root, ".benchmarks", "latest_diagnostic_report.json")
        if os.path.exists(latest_path):
            try:
                with open(latest_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return None

    @classmethod
    def get_history(cls) -> list[dict[str, Any]]:
        root = _repo_root()
        trends_path = os.path.join(root, ".benchmarks", "quality_trends.json")
        if os.path.exists(trends_path):
            try:
                with open(trends_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return []
