"""Unbenchmarked architecture candidates, not live model evaluations or prices."""
from __future__ import annotations

from .models import AIEvaluationItem


def get_ai_evaluation_matrix():
    candidates = (
        ("ollama-win", "Ollama", "local_daemon"),
        ("onnx-runtime", "ONNX Runtime", "edge_client"),
        ("llama-cpp", "llama.cpp", "local_embedded"),
        ("routellm", "RouteLLM", "hybrid_orchestrator"),
        ("openrouter-catalog", "OpenRouter", "cloud_gateway"),
    )
    return [AIEvaluationItem(
        id=identity, name=name, tier=tier,
        latency_p50_ms=None, latency_p95_ms=None, memory_footprint_mb=None,
        token_cost_per_m_in=None, token_cost_per_m_out=None,
        windows_acceleration="Not verified", privacy_score=None, founder_readiness_score=None,
        recommendation="Architecture candidate only; no benchmark or product integration verified.",
        best_for="Requires a separately reviewed compatibility, privacy, cost and performance assessment.",
    ) for identity, name, tier in candidates]


def get_ai_routing_strategy():
    return {
        "strategy": "Proposed tiered routing (not implemented or benchmarked here)",
        "status": "proposal_only",
        "source": "docs/AI_MODEL_ROUTING_DESIGN.md",
        "routing_policy": {
            "tier_0_edge": {"engine": "ONNX Runtime", "status": "unverified_candidate"},
            "tier_1_local": {"engine": "Ollama / llama.cpp", "status": "unverified_candidate"},
            "tier_2_routed": {"engine": "RouteLLM", "status": "unverified_candidate"},
            "tier_3_cloud": {"engine": "OpenRouter", "status": "unverified_candidate"},
        },
        "curated_openrouter_models": [],
    }
