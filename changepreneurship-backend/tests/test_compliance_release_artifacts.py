import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
GENERATOR_PATH = ROOT / "scripts" / "generate_compliance_artifacts.py"
SPEC = importlib.util.spec_from_file_location("compliance_generator", GENERATOR_PATH)
assert SPEC and SPEC.loader
generator = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = generator
SPEC.loader.exec_module(generator)


def test_container_inventory_covers_every_built_base_and_service_image():
    inventory = generator._container_image_inventory(
        ROOT,
        revision="a" * 40,
        created="2026-08-01T00:00:00Z",
        release_tag="candidate-a",
        release_platform="linux/amd64",
    )

    assert inventory["scan_status"] == "required"
    assert inventory["required_image_count"] == 17
    assert inventory["release_platform"] == {
        "os": "linux",
        "architecture": "amd64",
        "platform": "linux/amd64",
    }
    assert "image-metadata" in inventory["required_evidence_per_image"]
    assert {image["role"] for image in inventory["images"] if image["kind"] == "built"} == {
        "backend-runtime",
        "backend-e2e-fixtures",
        "frontend-runtime",
        "frontend-e2e",
        "playwright-e2e",
    }
    source_images = {
        image["reference"]
        for image in inventory["images"]
        if image["kind"] == "source"
    }
    assert source_images == {
        "alpine:3.24.2@sha256:294b683cb724975bec92580e1e685676bd4b50bda910ddb8c51d4cabeaec77e6",
        "caddy:2.11.7-alpine@sha256:d8542f48d34a9cf4e4c11a478865229840e87e4c96ea3f439101f31a5d35f75f",
        "clamav/clamav:1.5.4-debian13-slim@sha256:d7ede3cefeaf3b8a72ebcdee849d13f504bbca3f3b3cfade5bc7b6ee06a4f62c",
        "mailhog/mailhog:v1.0.1@sha256:8d76a3d4ffa32a3661311944007a415332c4bb855657f4f6c57996405c009bea",
        "mcr.microsoft.com/playwright:v1.64.1-noble@sha256:7852dc5a7d72f5fe458a597d690f6c42fbc8e9e26ddfa95f8e6ef552558d9bbf",
        "nginx:1.30.6-alpine3.24-slim@sha256:3028fc1419f99b95c1c69f844bbaf49dc1b881750c51b497fc721ac4f02a14e6",
        "node:26.12.0-alpine@sha256:6f08a523443ddedf52941874c203475b0ad503e859ad70cb26ab8be9a517dbd5",
        "node:26.12.0-bookworm-slim@sha256:298992629d69bbd5b2b03ad57094d8e4fcb3a8eeb7c4e25d29de656519568913",
        "postgres:18.6-alpine@sha256:77f585114c32fbca283dc835b0596f4e52b51b4c6662d7810b2f4084f60a1873",
        "python:3.15-alpine@sha256:2699b90f4d562a22e2dd076c82f964032f64814204bff36d271a54ba4cc2c7e2",
        "redis/redisinsight:3.8.0@sha256:b5e19ee240abef6edb435871b90ff8a210995422e8e018ab61c0339d318a1f84",
        "redis:8.10.2-alpine@sha256:3811787313eba226a2ef38658c6ccb91cd5e110edc89c37767de373120a0e5a0",
    }
    assert all(
        re.search(r"@sha256:[0-9a-f]{64}$", reference)
        for reference in source_images
    )
    fixture_image = next(
        image for image in inventory["images"]
        if image["role"] == "backend-e2e-fixtures"
    )
    assert fixture_image["build"]["target"] == "e2e-fixtures"
    frontend_image = next(
        image for image in inventory["images"]
        if image["role"] == "frontend-runtime"
    )
    frontend_e2e_image = next(
        image for image in inventory["images"]
        if image["role"] == "frontend-e2e"
    )
    assert frontend_image["compose_consumers"] == [
        {"service": "frontend", "profiles": []},
    ]
    assert "args" not in frontend_image["build"]
    assert frontend_e2e_image["compose_consumers"] == [
        {"service": "frontend-e2e", "profiles": ["e2e"]},
    ]
    assert frontend_e2e_image["build"]["args"] == {"VITE_APP_MODE": "E2E"}
    e2e_command = frontend_e2e_image["build"]["command"]
    build_arg_index = e2e_command.index("--build-arg")
    assert e2e_command[build_arg_index + 1] == "VITE_APP_MODE=E2E"
    assert e2e_command.count("--build-arg") == 1
    assert frontend_e2e_image["reference"] == (
        "changepreneurship-frontend-e2e:candidate-a"
    )
    assert all(image["scan_status"] == "required" for image in inventory["images"])
    node_images = [image for image in inventory["images"] if image["reference"].startswith('node:')]
    assert len(node_images) == 2
    assert len({image['role'] for image in node_images}) == 2
    for image in inventory["images"]:
        if image["kind"] != "built":
            continue
        command = image["build"]["command"]
        platform_index = command.index("--platform")
        assert command[platform_index + 1] == "linux/amd64"
        assert command.count("--platform") == 1

    profiled_consumers = set()
    for image in inventory["images"]:
        occurrences = image.get("compose_consumers", []) + image.get(
            "source_occurrences", []
        )
        profiled_consumers.update(
            occurrence["service"]
            for occurrence in occurrences
            if occurrence.get("profiles")
        )
    assert profiled_consumers == {
        "action-worker-e2e",
        "backend-e2e",
        "e2e-config-guard",
        "fixture-seed",
        "frontend-e2e",
        "mailhog",
        "playwright",
        "postgres-e2e",
        "redis-e2e",
    }


def test_canonical_application_bases_do_not_resolve_to_playwright_tooling():
    assert '-alpine@sha256:' in generator._canonical_language_base(ROOT, 'changepreneurship-enhanced', 'node')
    assert '-alpine@sha256:' in generator._canonical_language_base(ROOT, 'changepreneurship-backend', 'python')
    assert '-bookworm-slim@sha256:' in generator._canonical_language_base(ROOT, 'playwright', 'node')


@pytest.mark.parametrize('extra_base', ['', 'FROM node:26.12.0-bookworm-slim@sha256:' + '2' * 64])
def test_canonical_language_base_rejects_missing_or_ambiguous_application_source(tmp_path, extra_base):
    frontend = tmp_path / 'frontend'
    frontend.mkdir()
    source = 'FROM nginx:1.31-alpine-slim@sha256:' + '1' * 64 + '\n'
    if extra_base:
        source += 'FROM node:26.12.0-alpine@sha256:' + '3' * 64 + '\n' + extra_base + '\n'
    (frontend / 'Dockerfile').write_text(source, encoding='utf-8')
    with pytest.raises(generator.ComplianceError, match='exactly one node base'):
        generator._canonical_language_base(tmp_path, 'frontend', 'node')


def test_compose_inventory_rejects_unpinned_service_images(tmp_path):
    compose = tmp_path / "docker-compose.yml"
    compose.write_text(
        "services:\n  database:\n    image: postgres:16-alpine\n",
        encoding="utf-8",
    )

    with pytest.raises(generator.ComplianceError, match="exact sha256 digest"):
        generator._compose_services(compose)

    with pytest.raises(generator.ComplianceError, match="unmapped build"):
        generator._built_role_for_service(
            "alternate-backend",
            {
                "context": "./changepreneurship-backend",
                "dockerfile": "Dockerfile.alternate",
            },
        )

    with pytest.raises(generator.ComplianceError, match="unmapped build"):
        generator._built_role_for_service(
            "frontend-preview",
            {
                "context": "./changepreneurship-enhanced",
                "dockerfile": "Dockerfile",
                "args": {"VITE_APP_MODE": "PREVIEW"},
            },
        )


def test_compose_inventory_rejects_list_form_build_args(tmp_path):
    compose = tmp_path / "docker-compose.yml"
    compose.write_text(
        "services:\n"
        "  frontend-e2e:\n"
        "    build:\n"
        "      context: ./changepreneurship-enhanced\n"
        "      dockerfile: Dockerfile\n"
        "      args:\n"
        "        - VITE_APP_MODE=E2E\n",
        encoding="utf-8",
    )

    with pytest.raises(generator.ComplianceError, match="unsupported build args entry"):
        generator._compose_services(compose)


def test_compose_inventory_rejects_unknown_build_fields(tmp_path):
    compose = tmp_path / "docker-compose.yml"
    compose.write_text(
        "services:\n"
        "  frontend:\n"
        "    build:\n"
        "      context: ./changepreneurship-enhanced\n"
        "      dockerfile: Dockerfile\n"
        "      platform: linux/arm64\n",
        encoding="utf-8",
    )

    with pytest.raises(generator.ComplianceError, match="unsupported build entry"):
        generator._compose_services(compose)


def test_container_inventory_rejects_noncanonical_release_platform():
    with pytest.raises(generator.ComplianceError, match="canonical value linux/amd64"):
        generator._container_image_inventory(
            ROOT,
            revision="a" * 40,
            created="2026-08-01T00:00:00Z",
            release_tag="candidate-a",
            release_platform="linux/arm64",
        )


def test_container_inventory_only_cli_writes_a_required_plan(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            str(GENERATOR_PATH),
            "--container-inventory-only",
            "--release-tag",
            "candidate-a",
            "--release-platform",
            "linux/amd64",
            "--revision",
            "a" * 40,
            "--output",
            str(tmp_path),
        ],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert "17 required image(s)" in result.stdout
    plan = json.loads((tmp_path / "container-images.json").read_text(encoding="utf-8"))
    assert plan["scan_status"] == "required"
    assert plan["required_image_count"] == 17
    assert plan["release_platform"]["platform"] == "linux/amd64"
    assert (tmp_path / "SHA256SUMS").read_text(encoding="utf-8").endswith(
        "  container-images.json\n"
    )


def test_alpine_runtime_provenance_fails_closed_for_host_resolution():
    python_runtime = {
        "platform": "linux",
        "architecture": "x86_64",
        "libc": {"name": "musl", "version": "1.2.6"},
        "os_release": {"id": "alpine", "version_id": "3.24.2"},
        "python_version": "3.15.0",
        "release_platform": {
            "os": "linux",
            "architecture": "amd64",
            "platform": "linux/amd64",
        },
    }
    node_runtime = {
        "schema_version": 1,
        "platform": "linux",
        "architecture": "x64",
        "libc": {"name": "musl", "version": "1.2.6"},
        "os_release": {"id": "alpine", "version_id": "3.24.2"},
        "node_version": "v26.12.0",
        "pnpm_version": "12.13.0",
        "base_image": (
            "node:26.12.0-alpine@sha256:"
            "6f08a523443ddedf52941874c203475b0ad503e859ad70cb26ab8be9a517dbd5"
        ),
        "release_platform": {
            "os": "linux",
            "architecture": "amd64",
            "platform": "linux/amd64",
        },
    }

    generator._validate_alpine_runtime(python_runtime, node_runtime)

    ubuntu_python = {
        **python_runtime,
        "libc": {"name": "glibc", "version": "2.39"},
        "os_release": {"id": "ubuntu", "version_id": "24.04"},
    }
    with pytest.raises(generator.ComplianceError, match="Python inventory.*Alpine"):
        generator._validate_alpine_runtime(ubuntu_python, node_runtime)

    glibc_node = {**node_runtime, "libc": {"name": "glibc", "version": "2.39"}}
    with pytest.raises(generator.ComplianceError, match="pnpm inventory.*musl"):
        generator._validate_alpine_runtime(python_runtime, glibc_node)

    release_python = {
        **python_runtime,
        "base_image": (
            "python:3.15-alpine@sha256:"
            "2699b90f4d562a22e2dd076c82f964032f64814204bff36d271a54ba4cc2c7e2"
        ),
        "container_image": "changepreneurship-backend:candidate-a",
        "container_image_id": "sha256:" + "b" * 64,
    }
    generator._validate_alpine_runtime(
        release_python,
        node_runtime,
        expected_python_base=release_python["base_image"],
        expected_python_runtime="changepreneurship-backend:candidate-a",
        expected_python_version_prefix="3.15.",
        expected_node_version="v26.12.0",
        expected_pnpm_version="12.13.0",
        expected_release_platform="linux/amd64",
    )
    with pytest.raises(generator.ComplianceError, match="runtime image ID"):
        generator._validate_alpine_runtime(
            {**release_python, "container_image_id": ""},
            node_runtime,
            expected_python_runtime="changepreneurship-backend:candidate-a",
        )

    arm_python_runtime = {**python_runtime, "architecture": "aarch64"}
    arm_node_runtime = {**node_runtime, "architecture": "arm64"}
    with pytest.raises(generator.ComplianceError, match="do not match release platform"):
        generator._validate_alpine_runtime(
            arm_python_runtime,
            arm_node_runtime,
            expected_release_platform="linux/amd64",
        )

    arm_release_platform = {
        "os": "linux",
        "architecture": "arm64",
        "platform": "linux/arm64",
    }
    with pytest.raises(
        generator.ComplianceError,
        match="pnpm inventory release platform provenance",
    ):
        generator._validate_alpine_runtime(
            python_runtime,
            {**node_runtime, "release_platform": arm_release_platform},
            expected_release_platform="linux/amd64",
        )


def test_precomputed_pnpm_inventory_uses_materialized_package_notices(tmp_path):
    frontend = tmp_path / "frontend"
    package = frontend / "node_modules" / "example-package"
    package.mkdir(parents=True)
    (frontend / "package.json").write_text(
        json.dumps({"dependencies": {"example-package": "1.0.0"}}),
        encoding="utf-8",
    )
    (package / "LICENSE").write_text("example MIT license", encoding="utf-8")
    inventory_path = frontend / "pnpm-licenses.json"
    inventory_path.write_text(
        json.dumps({
            "MIT": [{
                "name": "example-package",
                "versions": ["1.0.0"],
                "paths": [str(package)],
                "license": "MIT",
            }],
        }),
        encoding="utf-8",
    )
    policy = {
        "allowed_license_ids": ["MIT"],
        "forbidden_license_ids": [],
        "forbidden_license_prefixes": [],
    }

    components = generator._collect_node(
        frontend,
        policy,
        tmp_path,
        inventory_path=inventory_path,
    )

    assert [(item.name, item.version) for item in components] == [
        ("example-package", "1.0.0"),
    ]
    assert components[0].notice_texts == [("LICENSE", "example MIT license")]


def test_compliance_workflow_materializes_and_records_alpine_release_inputs():
    workflow = (ROOT / ".github" / "workflows" / "compliance.yml").read_text(
        encoding="utf-8",
    )

    assert "persist-credentials: false" in workflow
    assert "RELEASE_PLATFORM: linux/amd64" in workflow
    assert "docker build --target wheels" in workflow
    assert "docker build --target runtime" in workflow
    assert workflow.count('--platform "$RELEASE_PLATFORM"') >= 8
    assert "{{.Os}} {{.Architecture}}" in workflow
    assert '"$image_os/$image_architecture" != "$RELEASE_PLATFORM"' in workflow
    assert (
        "node:26.12.0-alpine@sha256:"
        "6f08a523443ddedf52941874c203475b0ad503e859ad70cb26ab8be9a517dbd5"
    ) in workflow
    assert "pnpm licenses list --prod --json" in workflow
    assert "--node-license-inventory" in workflow
    assert "--node-runtime-provenance" in workflow
    assert "--python-wheelhouse" in workflow
    assert "--require-alpine-runtime" in workflow
    assert "COMPLIANCE_RUNTIME_IMAGE_ID" in workflow
    assert "--release-tag \"$GITHUB_SHA\"" in workflow
    assert "--release-platform \"$RELEASE_PLATFORM\"" in workflow
    assert "--revision \"$GITHUB_SHA\"" in workflow
    assert "release_platform:" in workflow


def test_release_docs_require_generated_image_plan_and_per_image_sboms():
    supply_chain = (ROOT / "docs" / "SUPPLY_CHAIN_REVIEW.md").read_text(
        encoding="utf-8",
    )
    license_review = (ROOT / "docs" / "LICENSE_AND_SERVICE_REVIEW.md").read_text(
        encoding="utf-8",
    )

    assert "--container-inventory-only" in supply_chain
    assert "container-images.json" in supply_chain
    assert "docker scout sbom" in supply_chain
    assert "backend-e2e-fixtures" in supply_chain
    assert "frontend-e2e" in supply_chain
    assert "--release-platform $releasePlatform" in supply_chain
    assert "docker pull --platform $releasePlatform" in supply_chain
    assert "-image-metadata.json" in supply_chain
    assert "architecture = $actualArchitecture" in supply_chain
    assert "platform = $actualPlatform" in supply_chain
    assert "Unexpected local image platform" in supply_chain
    assert "PLAYWRIGHT_CVE_2025_3887_REVIEWED_REVISION" in supply_chain
    assert "2026-08-30T23:59:59Z" in supply_chain
    assert "$exceptionGateTimestampUtc -le $playwrightExceptionDeadlineUtc" in supply_chain
    assert "$exactException = $matchesKnownException -and" in supply_chain
    assert "-exception-decision.json" in supply_chain
    assert "reviewed_revision_matches" in supply_chain
    assert "gate_timestamp_utc" in supply_chain
    assert supply_chain.index("$playwrightExceptionDeadlineUtc") < supply_chain.index(
        "$exactException ="
    )
    assert "scan_status" in supply_chain
    assert (
        "git status --porcelain=v1 --untracked-files=all --ignored=matching "
        "--ignore-submodules=none"
    ) in supply_chain
    assert (
        "Refusing release evidence from a dirty, untracked, or ignored working tree"
        in supply_chain
    )
    assert supply_chain.index("git status --porcelain=v1") < supply_chain.index(
        "python scripts/generate_compliance_artifacts.py"
    )
    assert "Alpine" in license_review
    assert "--require-alpine-runtime" in license_review
    assert "python-wheelhouse" in license_review
    assert "node-runtime-provenance" in license_review
    assert "complete 17-image" in license_review
    assert "image metadata containing the ID" in license_review
    assert "OS, architecture, actual platform, and target platform" in license_review
