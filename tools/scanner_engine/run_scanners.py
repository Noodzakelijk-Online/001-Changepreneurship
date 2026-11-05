#!/usr/bin/env python3
"""Standalone CLI runner for Changepreneurship Autonomous Operations.

Runs Self-Check, Self-Heal, and Self-Improve suites:
- 22 Code Scanners
- 10 Speed & Resource Profilers
- 5 AI Evaluation targets
"""
from __future__ import annotations

import argparse
import os
import sys

# Ensure backend source is in sys.path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
BACKEND_DIR = os.path.join(REPO_ROOT, "changepreneurship-backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from src.services.scanner_engine.orchestrator import ScannerOrchestrator


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Changepreneurship Quality & Performance Scanner Engine")
    parser.add_argument(
        "--mode",
        choices=["self_check", "self_heal", "self_improve"],
        default="self_check",
        help="Execution mode (default: self_check)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output raw JSON report",
    )
    args = parser.parse_args()

    print(f"\n=======================================================")
    print(f" Changepreneurship Autonomous VA Engine [{args.mode.upper()}]")
    print(f"=======================================================\n")

    report = ScannerOrchestrator.execute_diagnostics(mode=args.mode)

    if args.json:
        print(report.to_json())
        return 0

    print(f"Run ID:            {report.run_id}")
    print(f"Timestamp:         {report.timestamp}")
    print(f"Duration:          {report.duration_total_ms}ms")
    print(f"Overall Health:    {report.health_score}/100")
    print(f"Score Breakdown:   {report.score_breakdown}")
    print(f"Scanners Audited:  {len(report.scanners)} tools")
    print(f"Speed Metrics:     {len(report.speed_metrics)} metrics")
    print(f"AI Models Matrix:  {len(report.ai_evaluation)} models evaluated")
    print(f"Self-Heal Actions: {len(report.self_heal_actions)} applied\n")

    print("--- 22 Code Scanners Summary ---")
    for s in report.scanners:
        mark = "OK" if s.status == "PASSED" else "WARN"
        print(f" [{mark:^4}] {s.name:<32} {s.status.value:<8} ({s.duration_ms}ms) -> {s.summary}")

    print("\n--- 10 Speed & Resource Profilers ---")
    for m in report.speed_metrics:
        mark = "OK" if m.status == "PASSED" else "WARN"
        print(f" [{mark:^4}] {m.name:<34} {m.value:>6} {m.unit:<5} -> {m.details}")

    print("\n--- Evaluated AI Models (5 Targets) ---")
    for ai in report.ai_evaluation:
        print(f" * {ai.name:<26} [Tier: {ai.tier:<16}] Latency: {ai.latency_p50_ms}ms | Cost: ${ai.token_cost_per_m_in}/1M | Acceleration: {ai.windows_acceleration}")

    print("\n--- Continuous Improvement Recommendations ---")
    for idx, rec in enumerate(report.recommendations, 1):
        print(f" {idx}. {rec}")

    print("\nReport saved to: .benchmarks/latest_diagnostic_report.json")
    print("Quality trends updated: .benchmarks/quality_trends.json\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
