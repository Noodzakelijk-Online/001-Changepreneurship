import re
from pathlib import Path

import pytest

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

    for constraint_file in ("constraints-py315.txt",):
        constraints = _requirement_lines(BACKEND / constraint_file)
        assert constraints
        assert all(PINNED_CONSTRAINT.fullmatch(line) for line in constraints)
        assert all("--hash" not in line and "@" not in line for line in constraints)

        constrained_names = {
            _canonical_name(line.split("==", 1)[0]) for line in constraints
        }
        assert declared_names <= constrained_names
        assert {"flask", "pytest", "pip-audit"} <= constrained_names


def test_exact_direct_pins_match_each_supported_python_constraint():
    for constraint_file in ("constraints-py315.txt",):
        constraints = {}
        for line in _requirement_lines(BACKEND / constraint_file):
            match = re.match(r"^([A-Za-z0-9_.-]+)==([^\s;]+)", line)
            if match:
                constraints[_canonical_name(match.group(1))] = match.group(2)

        for filename in ("requirements.txt", "requirements-test.txt"):
            for requirement in _requirement_lines(BACKEND / filename):
                match = re.match(
                    r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==([^\s;]+)", requirement
                )
                if match:
                    name = _canonical_name(match.group(1))
                    assert constraints.get(name) == match.group(2), (
                        f"{filename} pins {name}=={match.group(2)}, but "
                        f"{constraint_file} pins {constraints.get(name)!r}"
                    )


def test_idna_is_a_direct_pinned_runtime_dependency():
    runtime_requirements = _requirement_lines(BACKEND / "requirements.txt")
    constraints = _requirement_lines(BACKEND / "constraints-py315.txt")

    assert "idna==3.22" in runtime_requirements
    assert "idna==3.22" in constraints


def test_security_pins_cover_pdf_runtime_and_offline_container_install():
    from importlib.metadata import version

    assert version('pypdf') == '7.4.0'
    assert 'pypdf==7.4.0' in _requirement_lines(BACKEND / 'requirements.txt')
    for constraint_file in ('constraints-py315.txt',):
        assert 'pypdf==7.4.0' in _requirement_lines(BACKEND / constraint_file)
        assert 'weasyprint==70.0' in _requirement_lines(BACKEND / constraint_file)
    assert 'WeasyPrint==70.0' in _requirement_lines(BACKEND / 'requirements.txt')
    assert 'pip==26.3.1' in _requirement_lines(BACKEND / 'constraints-py315.txt')
    dockerfile = (BACKEND / 'Dockerfile').read_text(encoding='utf-8')
    builder, runtime = dockerfile.split(' AS app-runtime', 1)
    for architecture in ('amd64', 'arm64'):
        assert re.search(
            r'ADD --checksum=sha256:[a-f0-9]{64} '
            r'https://files\.pythonhosted\.org/\S+/uv-0\.13\.15-\S+\.whl '
            rf'/bootstrap/wheels/uv-{architecture}\.whl',
            builder,
        )
    assert '/uv pip compile' in builder
    assert '--format pylock.toml --no-build' in builder
    assert 'materialize_release_wheels.py' in builder
    assert '/uv pip sync --system --offline --no-index --no-build' in runtime
    assert '--find-links /wheels --require-hashes /tmp/requirements.release.txt' in runtime
    assert 'pip-26.3.1-py3-none-any.whl' not in dockerfile
    assert 'so:libpango-1.0.so.0' in runtime
    assert 'so:libfontconfig.so.1' in runtime


@pytest.mark.parametrize('package,expected', [
    ('openai', '3.69.1'),
    ('anthropic', '2.21.0'),
    ('gunicorn', '27.0.1'),
    ('sqlalchemy', '2.1.10'),
    ('redis', '8.2.1'),
    ('stripe', '17.1.0'),
    ('httpx', '0.29.0'),
    ('httpx2', '2.18.1'),
    ('httpcore2', '2.18.1'),
    ('flask-cors', '6.0.5'),
    ('flask-migrate', '4.1.0'),
    ('click', '8.5.1'),
    ('idna', '3.22'),
    ('brotli', '1.2.1'),
    ('pypdf', '7.4.0'),
    ('python-dotenv', '1.2.4'),
    ('requests', '2.34.2'),
    ('rich', '15.0.0'),
])
def test_refreshed_packages_match_installed_runtime_and_both_locks(package, expected):
    from importlib.metadata import version

    assert version(package) == expected
    for filename in ('constraints-py315.txt', 'constraints-py312.txt'):
        pins = {
            line.split(';', 1)[0].strip()
            for line in _requirement_lines(BACKEND / filename)
        }
        assert f'{package}=={expected}' in pins


def test_brotli_security_fix_covers_both_interpreter_markers():
    for filename in ('constraints-py315.txt', 'constraints-py312.txt'):
        pins = _requirement_lines(BACKEND / filename)
        assert "brotli==1.2.1 ; platform_python_implementation == 'CPython'" in pins
        assert "brotlicffi==1.2.1.0 ; platform_python_implementation != 'CPython'" in pins


def test_backend_install_consumers_use_matching_python_constraints():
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
    assert "--constraint constraints-py315.txt" in dockerfile
    assert "pip install -r requirements.txt -c constraints-py315.txt" in render
    assert (
        "pip install -r requirements.txt -r requirements-test.txt "
        "-c constraints-py315.txt"
    ) in readme
    assert compliance.count("-c changepreneurship-backend/constraints-py315.txt") >= 3
    assert "python-version: '3.15.3'" in ci
    assert "python-version: '3.15.3'" in mvp_ci
    assert "python-version: '3.15.3'" in compliance


def test_backend_runtime_image_excludes_test_and_build_dependencies():
    dockerfile = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    dockerignore = (BACKEND / ".dockerignore").read_text(encoding="utf-8")

    assert "FROM python-toolchain AS uv-tool" in dockerfile
    assert "FROM python-toolchain AS wheels" in dockerfile
    assert "FROM python-toolchain AS app-runtime" in dockerfile
    assert "ENV PYTHON_VERSION=3.15.3" in dockerfile
    assert "--with-ensurepip=no" in dockerfile
    assert " AS wheels" in dockerfile
    assert " AS runtime" in dockerfile
    assert "FROM app-runtime AS e2e-fixtures" in dockerfile
    assert "RUN --network=none --mount=type=bind,from=wheels,source=/wheels,target=/wheels" in dockerfile
    assert "--format pylock.toml --no-build" in dockerfile
    assert "adduser -D -u 1000 appuser" in dockerfile
    assert "requirements-test.txt" not in dockerfile
    runtime = dockerfile.split("FROM app-runtime AS runtime", 1)[0]
    app_runtime = runtime.split("FROM app-runtime AS e2e-fixtures", 1)[0]
    runtime_stage = app_runtime.split("FROM python-toolchain AS app-runtime", 1)[1]
    assert not any(package in runtime_stage for package in ("gcc", "libpq-dev", "postgresql-client"))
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
