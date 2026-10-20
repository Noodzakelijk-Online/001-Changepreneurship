import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "changepreneurship-backend"
PINNED_CONSTRAINT = re.compile(
    r"^[A-Za-z0-9_.-]+==[A-Za-z0-9][A-Za-z0-9_.+!-]*"
    r"(?:\s*;\s*.+)?$"
)
REQUIREMENT_NAME = re.compile(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?")


def _requirement_lines(path: Path) -> list[str]:
    return [
        line.split("#", 1)[0].strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.split("#", 1)[0].strip()
    ]


def _canonical_name(value: str) -> str:
    return re.sub(r"[-_.]+", "-", value).lower()


def test_python315_constraints_pin_every_runtime_and_test_requirement():
    constraints = _requirement_lines(BACKEND / "constraints-py315.txt")

    assert constraints
    assert all(PINNED_CONSTRAINT.fullmatch(line) for line in constraints)
    assert all("--hash" not in line and "@" not in line for line in constraints)

    constrained_names = {
        _canonical_name(line.split("==", 1)[0]) for line in constraints
    }
    declared_names = set()
    for filename in ("requirements.txt", "requirements-test.txt"):
        for requirement in _requirement_lines(BACKEND / filename):
            match = REQUIREMENT_NAME.match(requirement)
            assert match, f"Unsupported direct requirement: {requirement}"
            declared_names.add(_canonical_name(match.group(1)))

    assert declared_names <= constrained_names
    assert {"flask", "pytest", "pip-audit"} <= constrained_names


def test_idna_is_a_direct_pinned_runtime_dependency():
    runtime_requirements = _requirement_lines(BACKEND / "requirements.txt")
    constraints = _requirement_lines(BACKEND / "constraints-py315.txt")

    assert "idna==3.20" in runtime_requirements
    assert "idna==3.20" in constraints


def test_every_backend_install_consumer_uses_python315_constraints():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    mvp_ci = (
        ROOT / ".github" / "workflows" / "mvp-infra-checks.yml"
    ).read_text(encoding="utf-8")
    compliance = (
        ROOT / ".github" / "workflows" / "compliance.yml"
    ).read_text(encoding="utf-8")
    dockerfile = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    render = (BACKEND / "render.yaml").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert (
        "pip install -r requirements.txt -r requirements-test.txt "
        "-c constraints-py315.txt"
    ) in ci
    assert "pip_audit --strict --no-deps -r constraints-py315.txt" in ci
    assert "pip install -r requirements.txt -c constraints-py315.txt" in mvp_ci
    assert "COPY requirements.txt constraints-py315.txt ./" in dockerfile
    assert "pip install -r requirements.txt -c constraints-py315.txt" in dockerfile
    assert "pip install -r requirements.txt -c constraints-py315.txt" in render
    assert (
        "pip install -r requirements.txt -r requirements-test.txt "
        "-c constraints-py315.txt"
    ) in readme
    assert compliance.count("-c changepreneurship-backend/constraints-py315.txt") >= 3
    assert "python-version: '3.15'" in ci
    assert "python-version: '3.15'" in mvp_ci
    assert "python-version: '3.15'" in compliance


def test_backend_runtime_image_excludes_test_and_build_dependencies():
    dockerfile = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    dockerignore = (BACKEND / ".dockerignore").read_text(encoding="utf-8")

    assert dockerfile.count("FROM python:3.15-alpine@sha256:") == 2
    assert " AS wheels" in dockerfile
    assert " AS runtime" in dockerfile
    assert "FROM app-runtime AS e2e-fixtures" in dockerfile
    assert "COPY --from=wheels /wheels /wheels" in dockerfile
    assert "--only-binary=:all:" in dockerfile
    assert "adduser -D -u 1000 appuser" in dockerfile
    assert "requirements-test.txt" not in dockerfile
    assert "gcc" not in dockerfile
    assert "libpq-dev" not in dockerfile
    assert "postgresql-client" not in dockerfile
    runtime = dockerfile.split("FROM app-runtime AS runtime", 1)[0]
    app_runtime = runtime.split("FROM app-runtime AS e2e-fixtures", 1)[0]
    assert "seed_demo_full.py" not in app_runtime
    assert "seed_draft_phase3.py" not in app_runtime
    assert "seed_action_lifecycle.py" not in app_runtime
    assert "tests/" in dockerignore
    assert "requirements-test.txt" in dockerignore


def test_compliance_artifacts_hash_the_python_constraints_input():
    generator = (
        ROOT / "scripts" / "generate_compliance_artifacts.py"
    ).read_text(encoding="utf-8")

    assert '"--constraints"' in generator
    assert '"backend-constraints-py315": _sha256(constraints)' in generator
