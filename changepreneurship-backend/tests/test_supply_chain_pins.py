"""Regression guards for immutable CI and container dependencies."""

import fnmatch
import os
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_ROOT = ROOT / ".github" / "workflows"
SHA_ACTION_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
SHA256_IMAGE_RE = re.compile(r"^[^@\s]+@sha256:[0-9a-f]{64}$")
USES_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*(\S+)")
IMAGE_RE = re.compile(r"^\s*image:\s*(\S+)")
CONTAINER_RE = re.compile(r"^\s*container:\s*(\S+)")
FROM_RE = re.compile(
    r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)"
    r"(?:\s+AS\s+(\S+))?\s*$",
    re.IGNORECASE,
)
IGNORED_PATH_PARTS = frozenset({
    ".git",
    ".planning",
    "graphify-out",
    "node_modules",
    "playwright-report",
    "test-results",
    "tools",
    "recovery",
})


def _source_files(patterns):
    discovered = []
    for directory, child_directories, filenames in os.walk(ROOT):
        child_directories[:] = [
            name for name in child_directories
            if name not in IGNORED_PATH_PARTS
        ]
        for filename in filenames:
            if any(fnmatch.fnmatch(filename, pattern) for pattern in patterns):
                discovered.append(Path(directory) / filename)
    return sorted(set(discovered))


def _reference(match):
    return match.group(1).strip("'\"")


def test_container_publish_scans_and_pushes_the_same_built_images():
    workflow = (WORKFLOW_ROOT / "docker-publish.yml").read_text(encoding="utf-8")
    publish_job = workflow.split("\n  publish:\n", maxsplit=1)[1]

    assert "if: github.event_name == 'push' && github.ref == 'refs/heads/main'" in publish_job
    assert "needs: [scan-backend, scan-frontend]" in publish_job
    assert publish_job.count("uses: docker/build-push-action@") == 1
    assert "load: true" in publish_job
    assert "push: false" in publish_job
    assert "push: true" not in publish_job

    build_at = publish_job.index("- name: Build image for final scan")
    scan_at = publish_job.index("- name: Scan image for critical vulnerabilities")
    login_at = publish_job.index("- name: Authenticate to GitHub Container Registry")
    publish_at = publish_job.index("- name: Publish SHA and latest tags")
    assert build_at < scan_at < login_at < publish_at

    publish_step = publish_job[publish_at:]
    assert 'docker image tag "$source_image" "${target_image}:${GITHUB_SHA}"' in publish_step
    assert 'docker image tag "$source_image" "${target_image}:latest"' in publish_step
    assert 'docker image push "${target_image}:${GITHUB_SHA}"' in publish_step
    assert 'docker image push "${target_image}:latest"' in publish_step
    assert "docker/build-push-action@" not in publish_step
    assert "image: backend" in publish_job
    assert "image: frontend" in publish_job


def test_all_github_actions_use_immutable_commit_shas():
    workflow_files = sorted({
        *WORKFLOW_ROOT.glob("*.yml"),
        *WORKFLOW_ROOT.glob("*.yaml"),
    })
    assert workflow_files, "No GitHub Actions workflows were found"

    references = []
    violations = []
    for path in workflow_files:
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(),
            start=1,
        ):
            match = USES_RE.match(line)
            if not match:
                continue
            reference = _reference(match)
            references.append(reference)
            if not SHA_ACTION_RE.fullmatch(reference):
                violations.append(
                    f"{path.relative_to(ROOT)}:{line_number}: {reference}"
                )

    assert references, "No GitHub Actions uses: references were found"
    assert violations == [], (
        "GitHub Actions must use a full lowercase 40-hex commit SHA:\n"
        + "\n".join(violations)
    )


def test_all_container_images_use_immutable_sha256_digests():
    references = []
    violations = []

    for path in _source_files(("Dockerfile", "Dockerfile.*")):
        stage_aliases = set()
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(),
            start=1,
        ):
            match = FROM_RE.match(line)
            if not match:
                continue
            reference = _reference(match)
            if reference.lower() not in stage_aliases:
                if reference.lower() != "scratch":
                    references.append(reference)
                    if not SHA256_IMAGE_RE.fullmatch(reference):
                        violations.append(
                            f"{path.relative_to(ROOT)}:{line_number}: {reference}"
                        )
            if match.group(2):
                stage_aliases.add(match.group(2).lower())

    compose_files = _source_files((
        "docker-compose*.yml",
        "docker-compose*.yaml",
        "compose*.yml",
        "compose*.yaml",
    ))
    workflow_files = sorted({
        *WORKFLOW_ROOT.glob("*.yml"),
        *WORKFLOW_ROOT.glob("*.yaml"),
    })
    for path in [*compose_files, *workflow_files]:
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(),
            start=1,
        ):
            match = IMAGE_RE.match(line) or CONTAINER_RE.match(line)
            if not match:
                continue
            reference = _reference(match)
            # A mapping-form `container:` key has no scalar image on its line;
            # its nested `image:` line is checked separately above.
            if not reference or reference == "{}":
                continue
            references.append(reference)
            if not SHA256_IMAGE_RE.fullmatch(reference):
                violations.append(
                    f"{path.relative_to(ROOT)}:{line_number}: {reference}"
                )

    assert references, "No container image references were found"
    assert violations == [], (
        "Container images must use a full lowercase sha256 digest:\n"
        + "\n".join(violations)
    )

    image_names = {reference.split("@", 1)[0] for reference in references}
    assert {
        "redis/redisinsight:3.8.0",
        "mailhog/mailhog:v1.0.1",
    }.issubset(image_names)
