"""Deterministic registered-route to concrete-caller inventory."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path


TEXT_SUFFIXES = {
    ".cjs",
    ".js",
    ".jsx",
    ".md",
    ".mjs",
    ".ps1",
    ".py",
    ".ts",
    ".tsx",
    ".yaml",
    ".yml",
}
EXCLUDED_PARTS = {
    ".git",
    "__pycache__",
    "dist",
    "graphify-out",
    "node_modules",
}
RETIRED_ENDPOINTS = {
    "/api/ai/health",
    "/api/analytics/dashboard/recommendations",
    "/api/dashboard/insights",
    "/api/dashboard/metrics",
    "/api/mvp/mentor-sources/sources",
    "/api/v1/growth-strategy/evaluate",
    "/api/v1/llm/status",
    "/api/v1/progress/dashboard",
}
_EXTERNAL_BOUNDARY_PARTS = ("/callback", "/health", "/readiness", "/webhook")


def _scan_roots(repository_root: Path) -> tuple[tuple[str, Path], ...]:
    backend_root = repository_root / "changepreneurship-backend"
    return (
        ("frontend", repository_root / "changepreneurship-enhanced" / "src"),
        ("backend_test", backend_root / "tests"),
        ("browser_test", repository_root / "playwright"),
        ("operator_script", repository_root / "scripts"),
        ("backend_service_or_worker", backend_root / "src"),
    )


def _iter_caller_files(category: str, root: Path):
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if EXCLUDED_PARTS.intersection(path.parts):
            continue
        if category == "backend_service_or_worker" and "routes" in path.parts:
            continue
        if path == root / "main.py":
            continue
        yield path


def _route_pattern(rule: str) -> re.Pattern[str]:
    parts = re.split(r"(<[^>]+>)", rule)
    pattern = []
    for part in parts:
        if not part:
            continue
        if part.startswith("<"):
            pattern.append(r"(?:\$\{[^}]+\}|\{[^}]+\}|[^'\"`\s/]+)")
        else:
            pattern.append(re.escape(part))
    full = "".join(pattern)
    without_api_prefix = full.removeprefix(re.escape("/api"))
    return re.compile(rf"(?:{full}|{without_api_prefix})")


def _usage_class(path: str, categories: set[str]) -> tuple[str, str]:
    if "/test-helpers" in path:
        return (
            "test_only",
            "Registered only when test helpers are enabled and retained for executable test setup.",
        )
    if any(part in path for part in _EXTERNAL_BOUNDARY_PARTS):
        return (
            "external_boundary",
            "Intentionally invoked by an external probe or signed callback and acceptance-probed locally.",
        )
    if "frontend" in categories:
        return "frontend", "Called by the first-party frontend."
    if "backend_service_or_worker" in categories:
        return "internal", "Called by a backend service or worker."
    if "operator_script" in categories:
        return "operator", "Called by repository operator automation."
    return (
        "acceptance_only",
        "Retained as an explicit API/compatibility contract with executable backend or browser acceptance coverage and no first-party runtime caller.",
    )


def build_api_usage_inventory(app, repository_root: Path) -> dict:
    """Return a deterministic inventory of every registered API method group."""
    repository_root = repository_root.resolve()
    sources = []
    for category, root in _scan_roots(repository_root):
        for path in _iter_caller_files(category, root):
            sources.append(
                (
                    category,
                    path.relative_to(repository_root).as_posix(),
                    path.read_text(encoding="utf-8", errors="ignore"),
                )
            )

    routes = []
    unresolved_orphans = []
    registered_paths = set()
    for rule in sorted(app.url_map.iter_rules(), key=lambda item: (item.rule, item.endpoint)):
        methods = sorted(set(rule.methods) - {"HEAD", "OPTIONS"})
        if not rule.rule.startswith("/api") or not methods:
            continue
        registered_paths.add(rule.rule)
        matcher = _route_pattern(rule.rule)
        references = []
        seen = set()
        reference_counts = Counter()
        for category, relative_path, source in sources:
            if reference_counts[category] >= 3:
                continue
            for match in matcher.finditer(source):
                reference = (
                    category,
                    relative_path,
                    source.count("\n", 0, match.start()) + 1,
                )
                if reference in seen:
                    continue
                seen.add(reference)
                references.append(
                    {
                        "category": category,
                        "path": relative_path,
                        "line": reference[2],
                    }
                )
                reference_counts[category] += 1
                if reference_counts[category] >= 3:
                    break

        categories = {reference["category"] for reference in references}
        usage_class, retention_reason = _usage_class(rule.rule, categories)
        if not references:
            unresolved_orphans.append(
                {"endpoint": rule.endpoint, "path": rule.rule, "methods": methods}
            )
        routes.append(
            {
                "endpoint": rule.endpoint,
                "path": rule.rule,
                "methods": methods,
                "usage_class": usage_class,
                "caller_categories": sorted(categories),
                "retention_reason": retention_reason,
                "references": sorted(
                    references,
                    key=lambda item: (item["category"], item["path"], item["line"]),
                ),
            }
        )

    class_counts = Counter(route["usage_class"] for route in routes)
    return {
        "schema_version": 1,
        "route_count": len(routes),
        "usage_class_counts": dict(sorted(class_counts.items())),
        "retired_endpoints": sorted(RETIRED_ENDPOINTS),
        "retired_endpoints_still_registered": sorted(
            RETIRED_ENDPOINTS.intersection(registered_paths)
        ),
        "unresolved_orphans": unresolved_orphans,
        "routes": routes,
    }
