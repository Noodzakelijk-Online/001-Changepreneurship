"""Data models for Changepreneurship Self-Check, Self-Heal, and Self-Improve engine."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class ScannerStatus(str, Enum):
    PASSED = "PASSED"
    WARNING = "WARNING"
    FAILED = "FAILED"
    HEALED = "HEALED"
    SKIPPED = "SKIPPED"
    UNAVAILABLE = "UNAVAILABLE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ScannerCategory(str, Enum):
    CODE_QUALITY = "code_quality"
    SECURITY = "security"
    ARCHITECTURE = "architecture"
    INFRASTRUCTURE = "infrastructure"
    SPEED = "speed"
    RESOURCES = "resources"


@dataclass
class Finding:
    file: str
    line: int | None = None
    column: int | None = None
    severity: str = "warning"  # info, low, medium, high, critical
    message: str = ""
    rule_id: str = ""
    suggested_fix: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "line": self.line,
            "column": self.column,
            "severity": self.severity,
            "message": self.message,
            "rule_id": self.rule_id,
            "suggested_fix": self.suggested_fix,
        }


@dataclass
class ScannerResult:
    id: str
    name: str
    category: ScannerCategory
    status: ScannerStatus
    duration_ms: int
    summary: str
    issues_count: int | None = 0
    findings: list[Finding] = field(default_factory=list)
    raw_output: str = ""
    healed: bool = False
    heal_description: str = ""
    executed_at: str | None = None
    exit_code: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category.value if hasattr(self.category, "value") else str(self.category),
            "status": self.status.value if hasattr(self.status, "value") else str(self.status),
            "duration_ms": self.duration_ms,
            "summary": self.summary,
            "issues_count": self.issues_count,
            "findings": [f.to_dict() if hasattr(f, "to_dict") else f for f in self.findings],
            "raw_output": self.raw_output,
            "healed": self.healed,
            "heal_description": self.heal_description,
            "executed_at": self.executed_at,
            "exit_code": self.exit_code,
        }


@dataclass
class SpeedMetric:
    id: str
    name: str
    metric: str
    value: float | None
    unit: str
    threshold: float | None = None
    status: ScannerStatus = ScannerStatus.UNAVAILABLE
    details: str = ""
    source: str = ""
    measured_at: str | None = None
    evidence_kind: str = "unavailable"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "metric": self.metric,
            "value": self.value,
            "unit": self.unit,
            "threshold": self.threshold,
            "status": self.status.value if hasattr(self.status, "value") else str(self.status),
            "details": self.details,
            "source": self.source,
            "measured_at": self.measured_at,
            "evidence_kind": self.evidence_kind,
        }


@dataclass
class SelfHealAction:
    tool: str
    target: str
    action_type: str  # reformat, autofix, prune, config_patch
    description: str
    status: str  # applied, skipped, failed
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool": self.tool,
            "target": self.target,
            "action_type": self.action_type,
            "description": self.description,
            "status": self.status,
            "timestamp": self.timestamp,
        }


@dataclass
class AIEvaluationItem:
    id: str
    name: str
    tier: str  # local, edge, routed, cloud
    latency_p50_ms: int | None
    latency_p95_ms: int | None
    memory_footprint_mb: int | None
    token_cost_per_m_in: float | None
    token_cost_per_m_out: float | None
    windows_acceleration: str  # DirectML, Vulkan, CPU, CUDA
    privacy_score: int | None
    founder_readiness_score: int | None
    recommendation: str
    best_for: str
    assessment_status: str = "not_benchmarked"
    source: str = "Architecture candidate catalog; no measurement"
    measured_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "tier": self.tier,
            "latency_p50_ms": self.latency_p50_ms,
            "latency_p95_ms": self.latency_p95_ms,
            "memory_footprint_mb": self.memory_footprint_mb,
            "token_cost_per_m_in": self.token_cost_per_m_in,
            "token_cost_per_m_out": self.token_cost_per_m_out,
            "windows_acceleration": self.windows_acceleration,
            "privacy_score": self.privacy_score,
            "founder_readiness_score": self.founder_readiness_score,
            "recommendation": self.recommendation,
            "best_for": self.best_for,
            "assessment_status": self.assessment_status,
            "source": self.source,
            "measured_at": self.measured_at,
        }


@dataclass
class DiagnosticReport:
    run_id: str
    timestamp: str
    duration_total_ms: int
    health_score: int | None
    score_breakdown: dict[str, int | None]
    scanners: list[ScannerResult]
    speed_metrics: list[SpeedMetric]
    self_heal_actions: list[SelfHealAction]
    ai_evaluation: list[AIEvaluationItem]
    recommendations: list[str]
    evidence_version: int = 2

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "evidence_version": self.evidence_version,
            "timestamp": self.timestamp,
            "duration_total_ms": self.duration_total_ms,
            "health_score": self.health_score,
            "score_breakdown": self.score_breakdown,
            "scanners": [s.to_dict() for s in self.scanners],
            "speed_metrics": [m.to_dict() for m in self.speed_metrics],
            "self_heal_actions": [a.to_dict() for a in self.self_heal_actions],
            "ai_evaluation": [ai.to_dict() for ai in self.ai_evaluation],
            "recommendations": self.recommendations,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)
