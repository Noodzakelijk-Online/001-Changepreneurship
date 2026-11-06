#!/usr/bin/env python3
"""Standalone CLI runner for Changepreneurship Autonomous Operations.

Runs read-only self-check; repairs and self-improvement are unsupported:
- 22 Code Scanners
- 10 Speed & Resource Profilers
- 5 unbenchmarked AI architecture candidates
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
        choices=["self_check"],
        default="self_check",
        help="Execution mode (default: self_check)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output raw JSON report",
    )
    args = parser.parse_args()

    report = ScannerOrchestrator.execute_diagnostics(mode=args.mode)
    unavailable = any(item.status in {"UNAVAILABLE", "SKIPPED"}
                      for item in [*report.scanners, *report.speed_metrics])
    failed = any(item.status == "FAILED" for item in report.scanners)
    exit_code = 1 if failed else (2 if unavailable else 0)
    if args.json:
        print(report.to_json())
        return exit_code

    print(f"Run ID:            {report.run_id}")
    print(f"Timestamp:         {report.timestamp}")
    print(f"Duration:          {report.duration_total_ms}ms")
    print(f"Overall Health:    {report.health_score if report.health_score is not None else 'unavailable'}")
    print(f"Score Breakdown:   {report.score_breakdown}")
    print(f"Scanners Audited:  {len(report.scanners)} tools")
    print(f"Speed Metrics:     {len(report.speed_metrics)} metrics")
    print(f"AI Models Matrix:  {len(report.ai_evaluation)} unbenchmarked candidates")
    print(f"Self-Heal Actions: {sum(action.status == 'applied' for action in report.self_heal_actions)} applied\n")

    print("--- 22 Code Scanners Summary ---")
    for s in report.scanners:
        mark = "OK" if s.status == "PASSED" else "WARN"
        print(f" [{mark:^4}] {s.name:<32} {s.status.value:<8} ({s.duration_ms}ms) -> {s.summary}")

    print("\n--- 10 Speed & Resource Profilers ---")
    for m in report.speed_metrics:
        mark = "OK" if m.status == "PASSED" else "WARN"
        value = f"{m.value} {m.unit}" if m.value is not None else "unavailable"
        print(f" [{mark:^4}] {m.name:<34} {value} [{m.evidence_kind}] -> {m.details}")

    print("\n--- Unbenchmarked AI Architecture Candidates ---")
    for ai in report.ai_evaluation:
        print(f" * {ai.name:<26} [Tier: {ai.tier:<16}] {ai.assessment_status}: performance and prices unknown")

    print("\n--- Continuous Improvement Recommendations ---")
    for idx, rec in enumerate(report.recommendations, 1):
        print(f" {idx}. {rec}")

    from src.services.scanner_engine.layout import report_directory
    print(f"\nReports stored outside source: {report_directory()}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
