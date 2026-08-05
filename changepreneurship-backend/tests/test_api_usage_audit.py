import re
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPOSITORY_ROOT / "changepreneurship-backend"
SCAN_ROOTS = (
    REPOSITORY_ROOT / "changepreneurship-enhanced" / "src",
    BACKEND_ROOT / "tests",
    REPOSITORY_ROOT / "playwright",
    REPOSITORY_ROOT / "scripts",
    BACKEND_ROOT / "src",
)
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


def _iter_caller_files(root):
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if EXCLUDED_PARTS.intersection(path.parts):
            continue
        if root == BACKEND_ROOT / "src" and "routes" in path.parts:
            continue
        if path == BACKEND_ROOT / "src" / "main.py":
            continue
        yield path


def _route_pattern(rule):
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


def test_every_registered_api_endpoint_has_a_concrete_caller_or_acceptance_probe(app):
    caller_sources = [
        path.read_text(encoding="utf-8", errors="ignore")
        for root in SCAN_ROOTS
        for path in _iter_caller_files(root)
    ]
    registered_paths = set()
    unreferenced = []

    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith("/api"):
            continue
        if not (set(rule.methods) - {"HEAD", "OPTIONS"}):
            continue
        registered_paths.add(rule.rule)
        matcher = _route_pattern(rule.rule)
        if not any(matcher.search(source) for source in caller_sources):
            unreferenced.append(f"{','.join(sorted(rule.methods))} {rule.rule}")

    assert not unreferenced, (
        "Registered API endpoints must be wired to the frontend, a worker or "
        "operator script, or an executable acceptance probe. Retire routes "
        f"that have no caller: {unreferenced}"
    )
    assert RETIRED_ENDPOINTS.isdisjoint(registered_paths)
