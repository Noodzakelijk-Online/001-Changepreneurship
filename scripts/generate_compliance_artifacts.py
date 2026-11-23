#!/usr/bin/env python3
"""Generate deterministic dependency SBOMs, notices, and a license-policy gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform as runtime_platform
import re
import shutil
import subprocess
import sys
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from fnmatch import fnmatchcase
from importlib import metadata
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from urllib.parse import quote


NOTICE_NAME = re.compile(
    r"^(?:licen[cs]e|notice|copying|copyright|authors?)(?:[._-].*)?$",
    re.IGNORECASE,
)
REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?")
LICENSE_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+-]*")
OPERATORS = {"AND", "OR", "WITH"}
MAX_NOTICE_BYTES = 512 * 1024
IMAGE_DIGEST = re.compile(r"@sha256:[0-9a-f]{64}$")
DOCKER_TAG = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
SUPPORTED_RELEASE_PLATFORM = "linux/amd64"
DOCKERFILE_FROM = re.compile(
    r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?\s*$",
    re.IGNORECASE,
)

BUILT_IMAGE_SPECS = (
    {
        "role": "backend-python-toolchain",
        "repository": "changepreneurship-backend-toolchain",
        "context": "changepreneurship-backend",
        "dockerfile": "Dockerfile",
        "target": "python-toolchain",
        "used_by": ("backend-runtime", "backend-e2e-fixtures"),
    },
    {
        "role": "backend-runtime",
        "repository": "changepreneurship-backend",
        "context": "changepreneurship-backend",
        "dockerfile": "Dockerfile",
        "target": "runtime",
    },
    {
        "role": "backend-e2e-fixtures",
        "repository": "changepreneurship-backend-e2e-fixtures",
        "context": "changepreneurship-backend",
        "dockerfile": "Dockerfile",
        "target": "e2e-fixtures",
    },
    {
        "role": "frontend-runtime",
        "repository": "changepreneurship-frontend",
        "context": "changepreneurship-enhanced",
        "dockerfile": "Dockerfile",
        "target": "",
    },
    {
        "role": "frontend-e2e",
        "repository": "changepreneurship-frontend-e2e",
        "context": "changepreneurship-enhanced",
        "dockerfile": "Dockerfile",
        "target": "",
        "build_args": {"VITE_APP_MODE": "E2E"},
    },
    {
        "role": "playwright-e2e",
        "repository": "changepreneurship-playwright",
        "context": "playwright",
        "dockerfile": "Dockerfile",
        "target": "",
    },
    {
        "role": "clamav-runtime",
        "repository": "changepreneurship-clamav",
        "context": "clamav",
        "dockerfile": "Dockerfile",
        "target": "",
    },
    {
        "role": "postgres-runtime",
        "repository": "changepreneurship-postgres",
        "context": "postgres",
        "dockerfile": "Dockerfile",
        "target": "",
    },
    {
        "role": "caddy-runtime",
        "repository": "changepreneurship-caddy",
        "context": "caddy",
        "dockerfile": "Dockerfile",
        "target": "",
    },
    {
        "role": "redisinsight-runtime",
        "repository": "changepreneurship-redisinsight",
        "context": "redisinsight",
        "dockerfile": "Dockerfile",
        "target": "",
    },
    {
        "role": "frontend-node-toolchain",
        "repository": "changepreneurship-frontend-toolchain",
        "context": "changepreneurship-enhanced",
        "dockerfile": "Dockerfile",
        "target": "frontend-toolchain",
        "used_by": ("frontend-runtime", "frontend-e2e"),
    },
    {
        "role": "playwright-node-toolchain",
        "repository": "changepreneurship-playwright-toolchain",
        "context": "playwright",
        "dockerfile": "Dockerfile",
        "target": "node-toolchain",
        "used_by": ("playwright-e2e",),
    },
)


class ComplianceError(RuntimeError):
    """Raised when dependency inventory generation cannot be trusted."""


@dataclass
class Component:
    ecosystem: str
    name: str
    version: str
    license_expression: str
    license_source: str
    homepage: str = ""
    notice_texts: list[tuple[str, str]] = field(default_factory=list)
    policy_status: str = ""
    policy_reason: str = ""

    @property
    def key(self) -> str:
        name = _canonical_name(self.name) if self.ecosystem == "python" else self.name.lower()
        return f"{self.ecosystem}:{name}@{self.version}"

    @property
    def purl(self) -> str:
        package_type = "pypi" if self.ecosystem == "python" else "npm"
        package_name = (
            _canonical_name(self.name) if package_type == "pypi" else self.name
        )
        safe_name = quote(package_name, safe="/" if package_type == "npm" else "")
        return f"pkg:{package_type}/{safe_name}@{quote(self.version, safe='')}"

    @property
    def spdx_id(self) -> str:
        digest = hashlib.sha256(self.purl.encode()).hexdigest()[:20]
        return f"SPDXRef-Package-{digest}"


def _canonical_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ComplianceError(f"Cannot read {path}: {exc}") from exc


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_text(path: Path, content: str) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


def _write_json(path: Path, value: Any) -> None:
    _write_text(path, json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def _git_value(root: Path, *args: str, fallback: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.stdout.strip() or fallback
    except (OSError, subprocess.SubprocessError):
        return fallback


def _normalized_context(value: str) -> str:
    normalized = value.strip().replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.rstrip("/") or "."


def _require_digest_pinned(reference: str, source: str) -> None:
    if "${" in reference or not IMAGE_DIGEST.search(reference):
        raise ComplianceError(
            f"Container image in {source} must use an exact sha256 digest: {reference}"
        )


def _dockerfile_source_images(path: Path, root: Path) -> list[dict[str, str]]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ComplianceError(f"Cannot read Dockerfile {path}: {exc}") from exc

    stages: set[str] = set()
    images: list[dict[str, str]] = []
    for line_number, line in enumerate(lines, start=1):
        match = DOCKERFILE_FROM.match(line)
        if not match:
            if re.match(r"^\s*FROM\b", line, re.IGNORECASE):
                raise ComplianceError(
                    f"Unsupported Dockerfile FROM syntax at {path}:{line_number}"
                )
            continue
        reference, stage = match.groups()
        if reference.lower() not in stages:
            relative = path.relative_to(root).as_posix()
            _require_digest_pinned(reference, f"{relative}:{line_number}")
            images.append(
                {
                    "reference": reference,
                    "source": f"{relative}:{line_number}",
                }
            )
        if stage:
            stages.add(stage.lower())
    if not images:
        raise ComplianceError(f"Dockerfile has no external base image: {path}")
    return images


def _parse_inline_profiles(value: str, service: str) -> list[str]:
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ComplianceError(
            f"Compose service {service} must declare profiles as an inline JSON list"
        ) from exc
    if not isinstance(parsed, list) or not all(
        isinstance(item, str) and item for item in parsed
    ):
        raise ComplianceError(f"Invalid Compose profiles for service {service}")
    return sorted(set(parsed))


def _canonical_language_base(root: Path, context: str, language: str) -> str:
    """Bind release provenance to its application Dockerfile, not test tooling.

    A glibc Node stage in Playwright must be scanned, but cannot stand in for
    the frontend's Alpine dependency inventory. Ambiguous application bases
    fail closed rather than selecting the first global image match.
    """
    images = _dockerfile_source_images(root / context / "Dockerfile", root)
    bases = sorted({image["reference"] for image in images if image["reference"].startswith(f"{language}:")})
    if len(bases) != 1:
        raise ComplianceError(f"Canonical {context} must declare exactly one {language} base image")
    return bases[0]


def _canonical_backend_python_source(root: Path) -> tuple[str, str]:
    context = "changepreneurship-backend"
    dockerfile = root / context / "Dockerfile"
    source = dockerfile.read_text(encoding="utf-8")
    stage = re.search(r"^FROM (alpine:[^\s]+) AS python-toolchain$", source, re.MULTILINE)
    if stage:
        reference = stage.group(1)
        _require_digest_pinned(reference, str(dockerfile.relative_to(root)))
        body = re.split(r"^FROM\s", source[stage.end():], maxsplit=1, flags=re.MULTILINE)[0]
        versions = re.findall(r"^ENV PYTHON_VERSION=(\d+\.\d+\.\d+)$", body, re.MULTILINE)
        if len(versions) == 1:
            return reference, versions[0]
    else:
        reference = _canonical_language_base(root, context, "python")
        version = re.match(r"python:(\d+\.\d+(?:\.\d+)?)-alpine@", reference)
        if version:
            return reference, version.group(1)
    raise ComplianceError("Backend Python must resolve to one digest-pinned Alpine base and Python version")


def _canonical_frontend_node_source(root: Path) -> tuple[str, str]:
    context = "changepreneurship-enhanced"
    dockerfile = root / context / "Dockerfile"
    source = dockerfile.read_text(encoding="utf-8")
    stage = re.search(r"^FROM (alpine:[^\s]+) AS frontend-toolchain$", source, re.MULTILINE)
    if stage:
        reference = stage.group(1)
        _require_digest_pinned(reference, str(dockerfile.relative_to(root)))
        body = re.split(r"^FROM\s", source[stage.end():], maxsplit=1, flags=re.MULTILINE)[0]
        versions = re.findall(r"^RUN apk add --no-cache nodejs-current=(\d+\.\d+\.\d+)-r\d+\b", body, re.MULTILINE)
        if len(versions) == 1:
            return reference, versions[0]
    else:
        reference = _canonical_language_base(root, context, "node")
        version = re.match(r"node:(\d+\.\d+\.\d+)-alpine@", reference)
        if version:
            return reference, version.group(1)
    raise ComplianceError("Frontend Node must resolve to one digest-pinned Alpine base and one exact Node version")


def _compose_services(path: Path) -> dict[str, dict[str, Any]]:
    """Read the small Compose subset needed for a fail-closed image inventory."""

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ComplianceError(f"Cannot read Compose file {path}: {exc}") from exc

    in_services = False
    current = ""
    in_build = False
    in_build_args = False
    services: dict[str, dict[str, Any]] = {}
    for line_number, line in enumerate(lines, start=1):
        if not in_services:
            if line.strip() == "services:":
                in_services = True
            continue
        if line and not line.startswith((" ", "\t", "#")):
            break

        service_match = re.match(r"^  ([A-Za-z0-9_.-]+):\s*(?:#.*)?$", line)
        if service_match:
            current = service_match.group(1)
            if current in services:
                raise ComplianceError(f"Duplicate Compose service: {current}")
            services[current] = {
                "profiles": [],
                "source_line": line_number,
            }
            in_build = False
            in_build_args = False
            continue
        if not current or not line.strip() or line.lstrip().startswith("#"):
            continue

        field_match = re.match(r"^    ([A-Za-z0-9_-]+):(?:\s*(.*?))?\s*$", line)
        if field_match:
            field, value = field_match.groups()
            in_build = field == "build"
            in_build_args = False
            if field == "image":
                if not value:
                    raise ComplianceError(
                        f"Compose service {current} has an empty image at line {line_number}"
                    )
                reference = value.split(" #", 1)[0].strip().strip('"\'')
                _require_digest_pinned(reference, f"{path.name}:{line_number}")
                services[current]["image"] = reference
                services[current]["image_line"] = line_number
            elif field == "profiles":
                if not value:
                    raise ComplianceError(
                        f"Compose service {current} uses unsupported multiline profiles"
                    )
                services[current]["profiles"] = _parse_inline_profiles(value, current)
            elif field == "build" and value:
                raise ComplianceError(
                    f"Compose service {current} must use mapping-form build configuration"
                )
            continue

        if in_build:
            build_match = re.match(
                r"^      (context|dockerfile|target):\s*(\S.*?)\s*$",
                line,
            )
            if build_match:
                field, value = build_match.groups()
                services[current].setdefault("build", {})[field] = (
                    value.split(" #", 1)[0].strip().strip('"\'')
                )
                in_build_args = False
                continue

            build_args_header = re.match(r"^      args:(?:\s*(.*?))?\s*$", line)
            if build_args_header:
                inline_value = (build_args_header.group(1) or "").strip()
                if inline_value and not inline_value.startswith("#"):
                    raise ComplianceError(
                        f"Compose service {current} build args must use mapping form"
                    )
                build = services[current].setdefault("build", {})
                if "args" in build:
                    raise ComplianceError(
                        f"Compose service {current} repeats the build args block"
                    )
                build["args"] = {}
                in_build_args = True
                continue

            if in_build_args:
                if not line.startswith("        "):
                    in_build_args = False
                else:
                    build_arg_match = re.match(
                        r"^        ([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$",
                        line,
                    )
                    if not build_arg_match:
                        raise ComplianceError(
                            f"Compose service {current} has an unsupported build args "
                            f"entry at line {line_number}"
                        )
                    name, value = build_arg_match.groups()
                    value = value.split(" #", 1)[0].strip().strip('"\'')
                    if not value:
                        raise ComplianceError(
                            f"Compose service {current} build arg {name} is empty"
                        )
                    args = services[current].setdefault("build", {}).setdefault(
                        "args", {}
                    )
                    if name in args:
                        raise ComplianceError(
                            f"Compose service {current} repeats build arg {name}"
                        )
                    args[name] = value
                    continue

            if line.startswith("      "):
                raise ComplianceError(
                    f"Compose service {current} has an unsupported build entry "
                    f"at line {line_number}"
                )

    if not services:
        raise ComplianceError(f"No services found in {path}")
    for name, service in services.items():
        has_image = bool(service.get("image"))
        has_build = bool(service.get("build"))
        if has_image == has_build:
            raise ComplianceError(
                f"Compose service {name} must declare exactly one image or build mapping"
            )
        if has_build and not service["build"].get("context"):
            raise ComplianceError(f"Compose service {name} build has no context")
    return services


def _built_role_for_service(service: str, build: dict[str, Any]) -> str:
    context = _normalized_context(build.get("context", ""))
    dockerfile = build.get("dockerfile", "Dockerfile").replace("\\", "/")
    target = build.get("target", "")
    build_args = build.get("args", {})
    if not isinstance(build_args, dict) or not all(
        isinstance(name, str) and isinstance(value, str)
        for name, value in build_args.items()
    ):
        raise ComplianceError(f"Compose service {service} has invalid build args")
    if context == "changepreneurship-backend" and dockerfile == "Dockerfile":
        if build_args:
            raise ComplianceError(
                f"Compose service {service} uses unmapped backend build args"
            )
        if target == "e2e-fixtures":
            return "backend-e2e-fixtures"
        if target in {"", "runtime"}:
            return "backend-runtime"
    elif (
        context == "changepreneurship-enhanced"
        and dockerfile == "Dockerfile"
        and not target
    ):
        if not build_args:
            return "frontend-runtime"
        if build_args == {"VITE_APP_MODE": "E2E"}:
            return "frontend-e2e"
    elif context == "playwright" and dockerfile == "Dockerfile" and not target:
        if build_args:
            raise ComplianceError(
                f"Compose service {service} uses unmapped Playwright build args"
            )
        return "playwright-e2e"
    elif context == "clamav" and dockerfile == "Dockerfile" and not target and not build_args:
        return "clamav-runtime"
    elif context == "postgres" and dockerfile == "Dockerfile" and not target and not build_args:
        return "postgres-runtime"
    elif service == "caddy" and context == "caddy" and dockerfile == "Dockerfile" and not target and not build_args:
        return "caddy-runtime"
    elif service == "redisinsight" and context == "redisinsight" and dockerfile == "Dockerfile" and not target and not build_args:
        return "redisinsight-runtime"
    raise ComplianceError(
        f"Compose service {service} uses an unmapped build context/Dockerfile/target: "
        f"{context!r}/{dockerfile!r}/{target!r}"
    )


def _source_role(reference: str) -> str:
    repository = reference.rsplit("@", 1)[0].rsplit("/", 1)[-1]
    repository = repository.split(":", 1)[0]
    safe = re.sub(r"[^a-z0-9]+", "-", repository.lower()).strip("-")
    return f"source-{safe}"


def _release_platform_metadata(value: str) -> dict[str, str]:
    if value != SUPPORTED_RELEASE_PLATFORM:
        raise ComplianceError(
            "Release platform must use the supported canonical value linux/amd64"
        )
    operating_system, architecture = value.split("/", 1)
    return {
        "os": operating_system,
        "architecture": architecture,
        "platform": value,
    }


def _container_image_inventory(
    root: Path,
    *,
    revision: str,
    created: str,
    release_tag: str,
    release_platform: str,
) -> dict[str, Any]:
    """Derive every release scan target from Dockerfiles and Compose."""

    root = root.resolve(strict=True)
    if not revision.strip():
        raise ComplianceError("Release revision cannot be empty")
    if not DOCKER_TAG.fullmatch(release_tag):
        raise ComplianceError(f"Invalid Docker release tag: {release_tag!r}")
    platform_metadata = _release_platform_metadata(release_platform)

    compose_path = root / "docker-compose.yml"
    services = _compose_services(compose_path)
    compose_consumers: dict[str, list[dict[str, Any]]] = {
        spec["role"]: [] for spec in BUILT_IMAGE_SPECS
    }
    source_occurrences: dict[str, list[dict[str, Any]]] = {}

    for service_name, service in sorted(services.items()):
        consumer = {
            "service": service_name,
            "profiles": service["profiles"],
        }
        if service.get("image"):
            reference = service["image"]
            source_occurrences.setdefault(reference, []).append(
                {
                    **consumer,
                    "source": f"docker-compose.yml:{service['image_line']}",
                    "type": "compose-service",
                }
            )
        else:
            role = _built_role_for_service(service_name, service["build"])
            compose_consumers[role].append(consumer)

    dockerfiles = {root / spec["context"] / spec["dockerfile"] for spec in BUILT_IMAGE_SPECS}
    for dockerfile in sorted(dockerfiles):
        for source in _dockerfile_source_images(dockerfile, root):
            source_occurrences.setdefault(source["reference"], []).append(
                {
                    "source": source["source"],
                    "type": "dockerfile-base",
                }
            )

    built_images: list[dict[str, Any]] = []
    for spec in BUILT_IMAGE_SPECS:
        role = spec["role"]
        consumers = compose_consumers[role]
        if used_by := spec.get("used_by"):
            dockerfile = root / spec["context"] / spec["dockerfile"]
            source = dockerfile.read_text(encoding="utf-8")
            target = re.escape(spec["target"])
            if not re.search(rf"^FROM \S+ AS {target}$", source, re.MULTILINE) or not re.search(
                rf"^(?:FROM {target}\s|COPY --from={target}\s)", source, re.MULTILINE
            ):
                raise ComplianceError(f"Required toolchain stage is missing or unused: {role}")
            by_service = {item["service"]: item for consumer_role in used_by for item in compose_consumers[consumer_role]}
            consumers = list(by_service.values())
        if not consumers:
            raise ComplianceError(f"Canonical built image role has no Compose consumer: {role}")
        build = {
            "context": spec["context"],
            "dockerfile": spec["dockerfile"],
            "target": spec["target"],
        }
        build_args = spec.get("build_args", {})
        if build_args:
            build["args"] = build_args
        command = [
            "docker",
            "build",
            "--platform",
            platform_metadata["platform"],
            "--file",
            f"{spec['context']}/{spec['dockerfile']}",
        ]
        if spec["target"]:
            command.extend(["--target", spec["target"]])
        for name, value in sorted(build_args.items()):
            command.extend(["--build-arg", f"{name}={value}"])
        reference = f"{spec['repository']}:{release_tag}"
        command.extend(["--tag", reference, spec["context"]])
        build["command"] = command
        build_metadata = {}
        if role == "caddy-runtime":
            go_mod = (root / "caddy/go.mod").read_text(encoding="utf-8")
            versions = re.findall(
                r"^[ \t]*(?:require[ \t]+)?github\.com/caddyserver/caddy/v2[ \t]+(v2\.\d+\.\d+)[ \t]*$",
                go_mod,
                re.MULTILINE,
            )
            if len(versions) != 1:
                raise ComplianceError("Caddy must use exactly one pinned upstream Go module version")
            build_metadata["caddy_module_version"] = versions[0]
        built_images.append(
            {
                "kind": "built",
                "role": role,
                "reference": reference,
                "scan_status": "required",
                "build": build,
                **build_metadata,
                "compose_consumers": sorted(
                    consumers, key=lambda item: item["service"]
                ),
            }
        )

    source_role_counts = Counter(_source_role(reference) for reference in source_occurrences)
    source_images = [
        {
            "kind": "source",
            # Distinct variants of one repository (e.g. Alpine runtime and
            # glibc test-toolchain Node) each need their own scan receipts.
            "role": (
                _source_role(reference)
                if source_role_counts[_source_role(reference)] == 1
                else f"{_source_role(reference)}-{hashlib.sha256(reference.encode()).hexdigest()[:16]}"
            ),
            "reference": reference,
            "scan_status": "required",
            "source_occurrences": sorted(
                occurrences,
                key=lambda item: (item["source"], item.get("service", "")),
            ),
        }
        for reference, occurrences in sorted(source_occurrences.items())
    ]
    images = built_images + source_images
    roles = [image["role"] for image in images]
    if len(roles) != len(set(roles)):
        raise ComplianceError("Container inventory contains duplicate image roles")
    inventory_inputs = [
        compose_path,
        *dockerfiles,
        root / "Caddyfile",
        root / "caddy/go.mod",
        root / "caddy/go.sum",
        root / "caddy/main.go",
        root / "changepreneurship-backend/materialize_release_wheels.py",
        root / "postgres/docker-entrypoint.sh",
        root / "postgres/docker-ensure-initdb.sh",
        root / "postgres/LICENSE.docker-library-postgres",
        root / "postgres/upstream-revision.txt",
        Path(__file__).resolve(),
    ]
    return {
        "schema_version": 1,
        "revision": revision,
        "created": created,
        "release_tag": release_tag,
        "release_platform": platform_metadata,
        "scan_status": "required",
        "required_image_count": len(images),
        "input_hashes": {
            path.relative_to(root).as_posix(): _sha256(path)
            for path in sorted(set(inventory_inputs))
        },
        "required_evidence_per_image": [
            "image-metadata",
            "cves-unfiltered",
            "cves-critical-high-gate",
            "sbom-cyclonedx",
        ],
        "images": images,
    }


def _created_timestamp(root: Path) -> str:
    raw_epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if raw_epoch is None:
        raw_epoch = _git_value(root, "show", "-s", "--format=%ct", "HEAD", fallback="0")
    try:
        created = datetime.fromtimestamp(int(raw_epoch), tz=timezone.utc)
    except (ValueError, OSError, OverflowError) as exc:
        raise ComplianceError("SOURCE_DATE_EPOCH must be a Unix timestamp") from exc
    return created.isoformat(timespec="seconds").replace("+00:00", "Z")


def _os_release() -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        lines = Path("/etc/os-release").read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        key, separator, value = line.partition("=")
        if separator and key in {"ID", "VERSION_ID"}:
            values[key.lower()] = value.strip().strip('"\'')
    return values


def _libc_identity() -> dict[str, str]:
    name, version = runtime_platform.libc_ver()
    if name.lower() in {"musl", "glibc"} and version:
        return {"name": name.lower(), "version": version}
    try:
        result = subprocess.run(
            ["ldd", "--version"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        output = f"{result.stdout}\n{result.stderr}"
    except (OSError, subprocess.SubprocessError):
        return {"name": "unknown", "version": ""}
    lowered = output.lower()
    if "musl" in lowered:
        match = re.search(r"\bVersion\s+([^\s]+)", output, re.IGNORECASE)
        return {"name": "musl", "version": match.group(1) if match else ""}
    if "glibc" in lowered or "gnu libc" in lowered:
        match = re.search(r"(?:glibc|gnu libc)[^0-9]*([0-9][^\s]*)", output, re.IGNORECASE)
        return {"name": "glibc", "version": match.group(1) if match else ""}
    return {"name": "unknown", "version": ""}


def _python_runtime_provenance(
    *,
    base_image: str = "",
    container_image: str = "",
    container_image_id: str = "",
    release_platform: str = "",
) -> dict[str, Any]:
    provenance = {
        "schema_version": 1,
        "platform": sys.platform,
        "architecture": runtime_platform.machine(),
        "libc": _libc_identity(),
        "os_release": _os_release(),
        "python_version": runtime_platform.python_version(),
        "base_image": base_image,
        "container_image": container_image,
        "container_image_id": container_image_id,
    }
    if release_platform:
        provenance["release_platform"] = _release_platform_metadata(release_platform)
    return provenance


def _validate_alpine_runtime(
    python_runtime: dict[str, Any],
    node_runtime: dict[str, Any],
    *,
    expected_python_base: str = "",
    expected_node_base: str = "",
    expected_python_runtime: str = "",
    expected_node_runtime: str = "",
    expected_python_version_prefix: str = "",
    expected_python_version: str = "",
    expected_node_version: str = "",
    expected_pnpm_version: str = "",
    expected_release_platform: str = "",
) -> None:
    python_os = python_runtime.get("os_release") or {}
    python_libc = python_runtime.get("libc") or {}
    if (
        python_runtime.get("platform") not in {"linux", "linux2"}
        or str(python_os.get("id", "")).lower() != "alpine"
    ):
        raise ComplianceError(
            "Python inventory must execute in the canonical Alpine release runtime"
        )
    if str(python_libc.get("name", "")).lower() != "musl":
        raise ComplianceError("Python inventory must resolve against Alpine musl")
    if (
        not python_runtime.get("architecture")
        or not python_runtime.get("python_version")
        or not python_os.get("version_id")
        or not python_libc.get("version")
    ):
        raise ComplianceError("Python inventory runtime provenance is incomplete")

    node_os = node_runtime.get("os_release") or {}
    node_libc = node_runtime.get("libc") or {}
    if (
        node_runtime.get("platform") != "linux"
        or str(node_os.get("id", "")).lower() != "alpine"
    ):
        raise ComplianceError("pnpm inventory must execute in the canonical Alpine image")
    if str(node_libc.get("name", "")).lower() != "musl":
        raise ComplianceError("pnpm inventory must resolve against musl")
    for field in ("architecture", "node_version", "pnpm_version", "base_image"):
        if not node_runtime.get(field):
            raise ComplianceError(f"pnpm inventory provenance is missing {field}")
    if not node_os.get("version_id") or not node_libc.get("version"):
        raise ComplianceError("pnpm inventory Alpine/musl provenance is incomplete")
    _require_digest_pinned(str(node_runtime["base_image"]), "Node provenance")

    architecture_aliases = {
        "amd64": "amd64",
        "x64": "amd64",
        "x86_64": "amd64",
        "aarch64": "arm64",
        "arm64": "arm64",
    }
    python_arch = architecture_aliases.get(
        str(python_runtime["architecture"]).lower(),
        str(python_runtime["architecture"]).lower(),
    )
    node_arch = architecture_aliases.get(
        str(node_runtime["architecture"]).lower(),
        str(node_runtime["architecture"]).lower(),
    )
    if python_arch != node_arch:
        raise ComplianceError("Python and pnpm inventories use different architectures")
    if expected_release_platform:
        expected_platform = _release_platform_metadata(expected_release_platform)
        if (
            python_arch != expected_platform["architecture"]
            or node_arch != expected_platform["architecture"]
        ):
            raise ComplianceError(
                "Python and pnpm inventory architectures do not match release platform "
                f"{expected_release_platform}"
            )
        for label, runtime in (
            ("Python", python_runtime),
            ("pnpm", node_runtime),
        ):
            if runtime.get("release_platform") != expected_platform:
                raise ComplianceError(
                    f"{label} inventory release platform provenance does not match "
                    f"{expected_release_platform}"
                )

    if expected_python_base and python_runtime.get("base_image") != expected_python_base:
        raise ComplianceError("Python inventory base image does not match the Dockerfile")
    if expected_node_base and node_runtime.get("base_image") != expected_node_base:
        raise ComplianceError("pnpm inventory base image does not match the Dockerfile")
    if expected_python_version_prefix and not str(
        python_runtime.get("python_version", "")
    ).startswith(expected_python_version_prefix):
        raise ComplianceError("Python inventory version does not match the release base")
    if expected_python_version and python_runtime.get("python_version") != expected_python_version:
        raise ComplianceError("Python inventory version does not match the pinned toolchain")
    if expected_node_version and node_runtime.get("node_version") != expected_node_version:
        raise ComplianceError("Node inventory version does not match the release base")
    if expected_pnpm_version and node_runtime.get("pnpm_version") != expected_pnpm_version:
        raise ComplianceError("pnpm inventory version does not match packageManager")
    if (
        expected_python_runtime
        and python_runtime.get("container_image") != expected_python_runtime
    ):
        raise ComplianceError(
            "Python inventory container does not match the canonical built runtime"
        )
    if expected_python_runtime and not re.fullmatch(
        r"sha256:[0-9a-f]{64}", str(python_runtime.get("container_image_id", ""))
    ):
        raise ComplianceError("Python inventory runtime image ID is missing or invalid")
    if (
        expected_node_runtime
        and node_runtime.get("container_image") != expected_node_runtime
    ):
        raise ComplianceError(
            "pnpm inventory container does not match the canonical frontend build"
        )
    if expected_node_runtime and not re.fullmatch(
        r"sha256:[0-9a-f]{64}", str(node_runtime.get("container_image_id", ""))
    ):
        raise ComplianceError("pnpm inventory build image ID is missing or invalid")


def _wheelhouse_inventory(path: Path) -> list[dict[str, str]]:
    wheels = sorted(path.glob("*.whl"), key=lambda item: item.name.lower())
    if not wheels:
        raise ComplianceError(f"Python wheelhouse contains no wheels: {path}")
    names = [wheel.name.lower() for wheel in wheels]
    if len(names) != len(set(names)):
        raise ComplianceError("Python wheelhouse contains duplicate wheel filenames")
    return [
        {"filename": wheel.name, "sha256": _sha256(wheel)}
        for wheel in wheels
    ]


def _read_notice(path: Path) -> str:
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    suffix = ""
    if len(data) > MAX_NOTICE_BYTES:
        data = data[:MAX_NOTICE_BYTES]
        suffix = "\n\n[Truncated by compliance generator at 512 KiB.]"
    return data.decode("utf-8", errors="replace").strip() + suffix


def _node_notices(package_path: Path, frontend: Path) -> list[tuple[str, str]]:
    try:
        resolved = package_path.resolve(strict=True)
        resolved.relative_to(frontend.resolve(strict=True))
    except (OSError, ValueError):
        return []

    notices = []
    try:
        children = resolved.iterdir()
    except OSError:
        return notices
    for child in children:
        if child.is_file() and NOTICE_NAME.match(child.name):
            try:
                notice_path = child.resolve(strict=True)
                notice_path.relative_to(resolved)
            except (OSError, ValueError):
                continue
            text = _read_notice(notice_path)
            if text:
                notices.append((child.name, text))
    return sorted(notices)


def _python_notices(distribution: metadata.Distribution) -> list[tuple[str, str]]:
    try:
        distribution_root = Path(distribution.locate_file("")).resolve(strict=True)
    except OSError:
        return []
    declared = {
        value.replace("\\", "/").lower()
        for value in (distribution.metadata.get_all("License-File") or [])
    }
    notices: list[tuple[str, str]] = []
    seen: set[str] = set()
    for entry in distribution.files or []:
        normalized = str(entry).replace("\\", "/")
        name = Path(normalized).name
        if normalized.lower() not in declared and name.lower() not in {
            Path(value).name for value in declared
        } and not NOTICE_NAME.match(name):
            continue
        path = Path(distribution.locate_file(entry))
        try:
            resolved = path.resolve(strict=True)
            resolved.relative_to(distribution_root)
            key = str(resolved)
        except (OSError, ValueError):
            continue
        if key in seen:
            continue
        seen.add(key)
        text = _read_notice(path)
        if text:
            notices.append((normalized, text))
    return sorted(notices)


def _policy_notices(
    ecosystem: str,
    name: str,
    version: str,
    policy: dict[str, Any],
    policy_dir: Path,
) -> list[tuple[str, str]]:
    package_name = _canonical_name(name) if ecosystem == "python" else name.lower()
    key = f"{ecosystem}:{package_name}@{version}"
    notice_overrides = policy.get("package_notice_overrides", {})
    override = notice_overrides.get(key)
    if override is None:
        matches = [
            (pattern, value)
            for pattern, value in notice_overrides.items()
            if fnmatchcase(key, pattern)
        ]
        if len(matches) > 1:
            patterns = ", ".join(sorted(pattern for pattern, _ in matches))
            raise ComplianceError(f"Ambiguous policy notice overrides for {key}: {patterns}")
        override = matches[0][1] if matches else None
    if override is None:
        override = policy.get("package_license_overrides", {}).get(key, {})
    notice_file = override.get("notice_file")
    if not notice_file:
        return []
    try:
        path = (policy_dir / notice_file).resolve(strict=True)
        path.relative_to(policy_dir.resolve(strict=True))
    except (OSError, ValueError) as exc:
        raise ComplianceError(f"Invalid policy notice path for {key}: {notice_file}") from exc
    text = _read_notice(path)
    if not text:
        raise ComplianceError(f"Policy notice file for {key} is empty: {notice_file}")
    return [(f"policy:{notice_file}", text)]


def _resolve_license(
    ecosystem: str,
    name: str,
    version: str,
    raw_license: str,
    classifiers: list[str],
    policy: dict[str, Any],
) -> tuple[str, str]:
    package_name = _canonical_name(name) if ecosystem == "python" else name.lower()
    key = f"{ecosystem}:{package_name}@{version}"
    override = policy.get("package_license_overrides", {}).get(key)
    if override:
        return override["license"], f"verified override: {override['source']}"

    aliases = policy.get("license_aliases", {})
    raw = (raw_license or "").strip()
    if raw in aliases:
        return aliases[raw], "package metadata alias"
    if raw and "\n" not in raw and len(raw) <= 200:
        return raw, "package metadata"

    expressions = {
        policy.get("classifier_aliases", {}).get(classifier, "")
        for classifier in classifiers
    }
    expressions.discard("")
    if len(expressions) == 1:
        return expressions.pop(), "package classifier"
    return "NOASSERTION", "missing or ambiguous metadata"


def _collect_node(
    frontend: Path,
    policy: dict[str, Any],
    policy_dir: Path,
    *,
    inventory_path: Path | None = None,
) -> list[Component]:
    if inventory_path is not None:
        inventory = _load_json(inventory_path)
    else:
        corepack = shutil.which("corepack")
        pnpm = shutil.which("pnpm")
        if corepack:
            command = [corepack, "pnpm", "licenses", "list", "--prod", "--json"]
        elif pnpm:
            command = [pnpm, "licenses", "list", "--prod", "--json"]
        else:
            raise ComplianceError("corepack/pnpm is required to inventory frontend packages")

        try:
            result = subprocess.run(
                command,
                cwd=frontend,
                check=True,
                capture_output=True,
                text=True,
                timeout=120,
            )
            inventory = json.loads(result.stdout)
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
            raise ComplianceError(f"pnpm license inventory failed: {exc}") from exc

    if not isinstance(inventory, dict):
        raise ComplianceError("pnpm license inventory must be a JSON object")

    components: list[Component] = []
    for grouped_license, packages in inventory.items():
        if not isinstance(grouped_license, str) or not isinstance(packages, list):
            raise ComplianceError("pnpm license inventory has an invalid license group")
        for package in packages:
            if not isinstance(package, dict) or not package.get("name"):
                raise ComplianceError("pnpm license inventory has an invalid package entry")
            versions = package.get("versions") or []
            paths = package.get("paths") or []
            if not isinstance(versions, list) or not isinstance(paths, list):
                raise ComplianceError(
                    f"pnpm license inventory paths/versions are invalid for {package['name']}"
                )
            for index, version in enumerate(versions):
                package_path = Path(paths[index]) if index < len(paths) else Path()
                expression, source = _resolve_license(
                    "npm",
                    package["name"],
                    str(version),
                    package.get("license") or grouped_license,
                    [],
                    policy,
                )
                notices = (
                    _node_notices(package_path, frontend)
                    if index < len(paths)
                    else []
                )
                notices.extend(
                    _policy_notices(
                        "npm",
                        package["name"],
                        str(version),
                        policy,
                        policy_dir,
                    )
                )
                components.append(
                    Component(
                        ecosystem="npm",
                        name=package["name"],
                        version=str(version),
                        license_expression=expression,
                        license_source=source,
                        homepage=package.get("homepage") or "",
                        notice_texts=notices,
                    )
                )
    required = {
        name.lower()
        for name in _load_json(frontend / "package.json").get("dependencies", {})
    }
    installed = {component.name.lower() for component in components}
    missing = sorted(required - installed)
    if missing:
        raise ComplianceError(
            "The frontend production inventory is incomplete; missing direct "
            "dependencies: " + ", ".join(missing)
        )
    return components


def _project_url(package_metadata: metadata.PackageMetadata) -> str:
    home_page = package_metadata.get("Home-page") or ""
    if home_page:
        return home_page
    project_urls = package_metadata.get_all("Project-URL") or []
    preferred = ("homepage", "repository", "source", "documentation")
    parsed = []
    for value in project_urls:
        label, separator, url = value.partition(",")
        if separator:
            parsed.append((label.strip().lower(), url.strip()))
    for wanted in preferred:
        for label, url in parsed:
            if label == wanted:
                return url
    return parsed[0][1] if parsed else ""


def _required_python_names(requirements: Path) -> set[str]:
    names = set()
    for line in requirements.read_text(encoding="utf-8").splitlines():
        stripped = line.split("#", 1)[0].strip()
        if not stripped:
            continue
        if stripped.startswith(("-", "http:", "https:", "git+")):
            raise ComplianceError(
                f"Unsupported requirement indirection; inventory every input explicitly: {line}"
            )
        match = REQUIREMENT_NAME.match(stripped)
        if not match:
            raise ComplianceError(f"Unsupported requirement syntax: {line}")
        names.add(_canonical_name(match.group(1)))
    return names


def _collect_python(
    requirements: Path,
    policy: dict[str, Any],
    policy_dir: Path,
) -> list[Component]:
    excluded = {
        _canonical_name(name) for name in policy.get("excluded_python_tools", [])
    }
    components: list[Component] = []
    installed: set[str] = set()
    for distribution in metadata.distributions():
        package_metadata = distribution.metadata
        name = package_metadata.get("Name") or ""
        canonical_name = _canonical_name(name)
        if not name or canonical_name in excluded:
            continue
        installed.add(canonical_name)
        classifiers = [
            value
            for value in (package_metadata.get_all("Classifier") or [])
            if value.startswith("License ::")
        ]
        raw_license = (
            package_metadata.get("License-Expression")
            or package_metadata.get("License")
            or ""
        )
        expression, source = _resolve_license(
            "python",
            name,
            distribution.version,
            raw_license,
            classifiers,
            policy,
        )
        notices = _python_notices(distribution)
        notices.extend(
            _policy_notices(
                "python",
                name,
                distribution.version,
                policy,
                policy_dir,
            )
        )
        components.append(
            Component(
                ecosystem="python",
                name=name,
                version=distribution.version,
                license_expression=expression,
                license_source=source,
                homepage=_project_url(package_metadata),
                notice_texts=notices,
            )
        )

    missing = sorted(_required_python_names(requirements) - installed)
    if missing:
        raise ComplianceError(
            "The Python environment is incomplete; missing direct requirements: "
            + ", ".join(missing)
        )
    return components


def _license_tokens(expression: str) -> set[str]:
    return {
        token
        for token in LICENSE_TOKEN.findall(expression)
        if token.upper() not in OPERATORS
    }


def _apply_policy(components: list[Component], policy: dict[str, Any]) -> list[dict[str, str]]:
    allowed = set(policy.get("allowed_license_ids", []))
    forbidden = set(policy.get("forbidden_license_ids", []))
    forbidden_prefixes = tuple(policy.get("forbidden_license_prefixes", []))
    exceptions = policy.get("reviewed_exceptions", {})
    findings: list[dict[str, str]] = []

    for component in components:
        expression = component.license_expression
        tokens = _license_tokens(expression)
        if not component.notice_texts:
            reason = "no license/notice text captured"
            component.policy_status = "failed"
            component.policy_reason = reason
            findings.append(
                {
                    "component": component.key,
                    "license": expression,
                    "reason": reason,
                    "source": component.license_source,
                }
            )
            continue
        exception = exceptions.get(component.key)
        if exception and expression == exception.get("license"):
            component.policy_status = "reviewed-exception"
            component.policy_reason = exception["decision"]
            continue

        blocked = sorted(
            token
            for token in tokens
            if token in forbidden or token.startswith(forbidden_prefixes)
        )
        unsupported = sorted(tokens - allowed)
        if expression in {"", "UNKNOWN", "Unknown", "NOASSERTION"} or not tokens:
            reason = "unresolved license metadata"
        elif blocked:
            reason = "forbidden license: " + ", ".join(blocked)
        elif unsupported:
            reason = "license is not approved: " + ", ".join(unsupported)
        else:
            component.policy_status = "allowed"
            component.policy_reason = "all declared license terms are allowlisted"
            continue

        component.policy_status = "failed"
        component.policy_reason = reason
        findings.append(
            {
                "component": component.key,
                "license": expression,
                "reason": reason,
                "source": component.license_source,
            }
        )
    return findings


def _component_inventory(components: list[Component]) -> list[dict[str, Any]]:
    return [
        {
            "ecosystem": component.ecosystem,
            "license": component.license_expression,
            "name": component.name,
            "notice_sha256": sorted(
                {
                    hashlib.sha256(text.encode()).hexdigest()
                    for _, text in component.notice_texts
                }
            ),
            "purl": component.purl,
            "version": component.version,
        }
        for component in components
    ]


def _cyclonedx(
    components: list[Component],
    revision: str,
    created: str,
    inventory_hash: str,
    input_hashes: dict[str, str],
) -> dict[str, Any]:
    serial = uuid.uuid5(
        uuid.NAMESPACE_URL,
        f"changepreneurship:{revision}:{inventory_hash}",
    )
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": f"urn:uuid:{serial}",
        "version": 1,
        "metadata": {
            "timestamp": created,
            "tools": {
                "components": [
                    {
                        "type": "application",
                        "name": "changepreneurship-compliance-generator",
                        "version": "1",
                    }
                ]
            },
            "component": {
                "type": "application",
                "bom-ref": f"changepreneurship@{revision}",
                "name": "Changepreneurship",
                "version": revision,
                "properties": [
                    {"name": f"input:{name}:sha256", "value": digest}
                    for name, digest in sorted(input_hashes.items())
                ],
            },
        },
        "components": [
            {
                "type": "library",
                "bom-ref": component.purl,
                "name": component.name,
                "version": component.version,
                "purl": component.purl,
                "licenses": [
                    {
                        "expression": component.license_expression,
                        "acknowledgement": "declared",
                    }
                ],
                "externalReferences": (
                    [{"type": "website", "url": component.homepage}]
                    if component.homepage.startswith(("http://", "https://"))
                    else []
                ),
                "properties": [
                    {"name": "changepreneurship:ecosystem", "value": component.ecosystem},
                    {"name": "changepreneurship:license-source", "value": component.license_source},
                    {"name": "changepreneurship:policy-status", "value": component.policy_status},
                ],
            }
            for component in components
        ],
    }


def _spdx(
    components: list[Component],
    revision: str,
    created: str,
    inventory_hash: str,
) -> dict[str, Any]:
    namespace = (
        "https://github.com/Noodzakelijk-Online/001-Changepreneurship/"
        f"sbom/{revision}/{inventory_hash}"
    )
    packages = []
    relationships = []
    for component in components:
        packages.append(
            {
                "SPDXID": component.spdx_id,
                "name": component.name,
                "versionInfo": component.version,
                "downloadLocation": "NOASSERTION",
                "filesAnalyzed": False,
                "licenseConcluded": "NOASSERTION",
                "licenseDeclared": component.license_expression,
                "copyrightText": "NOASSERTION",
                "externalRefs": [
                    {
                        "referenceCategory": "PACKAGE-MANAGER",
                        "referenceType": "purl",
                        "referenceLocator": component.purl,
                    }
                ],
            }
        )
        relationships.append(
            {
                "spdxElementId": "SPDXRef-DOCUMENT",
                "relationshipType": "DESCRIBES",
                "relatedSpdxElement": component.spdx_id,
            }
        )
    return {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"Changepreneurship-{revision}",
        "documentNamespace": namespace,
        "creationInfo": {
            "created": created,
            "creators": ["Tool: changepreneurship-compliance-generator-1"],
        },
        "packages": packages,
        "relationships": relationships,
    }


def _notices(
    components: list[Component],
    revision: str,
    created: str,
) -> str:
    text_index: dict[str, dict[str, Any]] = {}
    component_hashes: dict[str, list[str]] = {}
    for component in components:
        hashes = []
        for filename, text in component.notice_texts:
            digest = hashlib.sha256(text.encode()).hexdigest()
            hashes.append(digest)
            entry = text_index.setdefault(
                digest,
                {"text": text, "files": set(), "components": set()},
            )
            entry["files"].add(filename)
            entry["components"].add(component.key)
        component_hashes[component.key] = sorted(set(hashes))

    lines = [
        "# Changepreneurship Third-Party Notices",
        "",
        f"Revision: `{revision}`  ",
        f"Generated: `{created}`",
        "",
        "This artifact records declared dependency licenses and copies license/notice",
        "texts found in the installed production dependency distributions. It is an",
        "engineering compliance artifact, not legal advice or a distribution approval.",
        "",
        "## Components",
        "",
    ]
    for component in components:
        lines.extend(
            [
                f"### {component.name} {component.version} ({component.ecosystem})",
                "",
                f"- Declared license: `{component.license_expression}`",
                f"- Policy result: `{component.policy_status}`",
                f"- Package URL: `{component.purl}`",
                (
                    f"- Upstream: {component.homepage}"
                    if component.homepage
                    else "- Upstream: not declared in package metadata"
                ),
            ]
        )
        hashes = component_hashes[component.key]
        if hashes:
            lines.append(
                "- Included license/notice texts: "
                + ", ".join(f"`sha256:{digest}`" for digest in hashes)
            )
        else:
            lines.append(
                "- Included license/notice texts: none found in the installed distribution"
            )
        if component.policy_status == "reviewed-exception":
            lines.append(f"- Technical exception: {component.policy_reason}")
        lines.append("")

    lines.extend(["## Included License And Notice Texts", ""])
    for digest, entry in sorted(text_index.items()):
        lines.extend(
            [
                f"### sha256:{digest}",
                "",
                "- Components: " + ", ".join(f"`{value}`" for value in sorted(entry["components"])),
                "- Source files: " + ", ".join(f"`{value}`" for value in sorted(entry["files"])),
                "",
                "```text",
                entry["text"].replace("```", "``\u200b`"),
                "```",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def _self_test() -> None:
    policy = {
        "allowed_license_ids": ["MIT", "Apache-2.0", "BSD-3-Clause"],
        "forbidden_license_ids": ["GPL-3.0-only"],
        "forbidden_license_prefixes": ["AGPL-"],
        "reviewed_exceptions": {
            "python:limited@1.0": {
                "license": "LGPL-3.0-only",
                "decision": "exact technical exception",
            }
        },
    }
    notice = [("LICENSE", "test license text")]
    components = [
        Component("npm", "ok", "1.0", "MIT OR Apache-2.0", "test", notice_texts=notice),
        Component("python", "limited", "1.0", "LGPL-3.0-only", "test", notice_texts=notice),
    ]
    assert not _apply_policy(components, policy)
    assert components[1].policy_status == "reviewed-exception"
    blocked = [
        Component("npm", "blocked", "1.0", "AGPL-3.0-only", "test", notice_texts=notice)
    ]
    assert _apply_policy(blocked, policy)[0]["reason"].startswith("forbidden")
    unknown = [
        Component("npm", "unknown", "1.0", "NOASSERTION", "test", notice_texts=notice)
    ]
    assert _apply_policy(unknown, policy)[0]["reason"] == "unresolved license metadata"
    missing = [Component("npm", "missing", "1.0", "MIT", "test")]
    assert _apply_policy(missing, policy)[0]["reason"] == "no license/notice text captured"
    exception_missing = [
        Component("python", "limited", "1.0", "LGPL-3.0-only", "test")
    ]
    assert (
        _apply_policy(exception_missing, policy)[0]["reason"]
        == "no license/notice text captured"
    )
    assert exception_missing[0].policy_status == "failed"
    with TemporaryDirectory() as directory:
        notice_path = Path(directory) / "LICENSE"
        notice_path.write_text("verified upstream license text", encoding="utf-8")
        override_policy = {
            **policy,
            "package_notice_overrides": {
                "npm:@esbuild/*@0.25.12": {"notice_file": "LICENSE"}
            },
        }
        overridden = Component(
            "npm",
            "@esbuild/linux-x64",
            "0.25.12",
            "MIT",
            "test",
            notice_texts=_policy_notices(
                "npm", "@esbuild/linux-x64", "0.25.12", override_policy, Path(directory)
            ),
        )
        assert not _apply_policy([overridden], override_policy)
        assert overridden.policy_status == "allowed"
    assert _canonical_name("Flask_SQLAlchemy") == "flask-sqlalchemy"
    assert (
        Component("python", "Flask_SQLAlchemy", "1.0", "MIT", "test").purl
        == "pkg:pypi/flask-sqlalchemy@1.0"
    )
    python_runtime = {
        "platform": "linux",
        "architecture": "x86_64",
        "libc": {"name": "musl", "version": "1.2.6"},
        "os_release": {"id": "alpine", "version_id": "3.24.2"},
        "python_version": "3.15.0",
        "base_image": "python:3.15-alpine@sha256:" + "1" * 64,
        "container_image": "changepreneurship-backend:release-test",
        "container_image_id": "sha256:" + "2" * 64,
        "release_platform": _release_platform_metadata("linux/amd64"),
    }
    node_runtime = {
        "platform": "linux",
        "architecture": "x64",
        "libc": {"name": "musl", "version": "1.2.6"},
        "os_release": {"id": "alpine", "version_id": "3.24.2"},
        "node_version": "v26.12.0",
        "pnpm_version": "12.13.0",
        "base_image": "node:26.12.0-alpine@sha256:" + "6" * 64,
        "container_image": "changepreneurship-frontend-build:release-test",
        "container_image_id": "sha256:" + "4" * 64,
        "release_platform": _release_platform_metadata("linux/amd64"),
    }
    runtime_expectations = {
        "expected_python_base": python_runtime["base_image"],
        "expected_node_base": node_runtime["base_image"],
        "expected_python_runtime": python_runtime["container_image"],
        "expected_node_runtime": node_runtime["container_image"],
        "expected_python_version_prefix": "3.15.",
        "expected_node_version": "v26.12.0",
        "expected_pnpm_version": "12.13.0",
        "expected_release_platform": "linux/amd64",
    }
    _validate_alpine_runtime(
        python_runtime,
        node_runtime,
        **runtime_expectations,
    )
    for field, invalid_value in (
        ("container_image", ""),
        ("container_image", "changepreneurship-frontend-build:wrong-release"),
        ("container_image_id", ""),
        ("container_image_id", "sha256:not-an-image-id"),
    ):
        invalid_node_runtime = {**node_runtime, field: invalid_value}
        try:
            _validate_alpine_runtime(
                python_runtime,
                invalid_node_runtime,
                **runtime_expectations,
            )
        except ComplianceError:
            pass
        else:
            raise AssertionError(
                f"invalid Node build provenance accepted: {field}={invalid_value!r}"
            )
    print("compliance generator self-test passed")


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--container-inventory-only", action="store_true")
    parser.add_argument(
        "--revision",
        help="Release source revision (defaults to the checked-out Git revision)",
    )
    parser.add_argument(
        "--release-tag",
        help="Local candidate image tag used by the generated scan plan",
    )
    parser.add_argument(
        "--release-platform",
        default=SUPPORTED_RELEASE_PLATFORM,
        help="Canonical image platform (currently only linux/amd64)",
    )
    parser.add_argument(
        "--node-license-inventory",
        type=Path,
        help="Precomputed pnpm licenses JSON from the release Node Alpine image",
    )
    parser.add_argument(
        "--node-runtime-provenance",
        type=Path,
        help="Runtime provenance JSON produced with the pnpm inventory",
    )
    parser.add_argument(
        "--python-wheelhouse",
        type=Path,
        help="Wheelhouse copied from the canonical backend wheels build stage",
    )
    parser.add_argument(
        "--require-alpine-runtime",
        action="store_true",
        help="Fail unless Python and pnpm inventories came from canonical Alpine inputs",
    )
    parser.add_argument(
        "--frontend",
        type=Path,
        default=root / "changepreneurship-enhanced",
    )
    parser.add_argument(
        "--requirements",
        type=Path,
        default=root / "changepreneurship-backend" / "requirements.txt",
    )
    parser.add_argument(
        "--constraints",
        type=Path,
        default=root / "changepreneurship-backend" / "constraints-py315.txt",
    )
    parser.add_argument(
        "--policy",
        type=Path,
        default=root / "compliance" / "license-policy.json",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=root / "graphify-out" / "compliance",
    )
    args = parser.parse_args()
    _release_platform_metadata(args.release_platform)
    if args.self_test:
        _self_test()
        return 0

    revision = args.revision or _git_value(
        root, "rev-parse", "HEAD", fallback="unknown"
    )
    release_tag = args.release_tag or (
        revision if DOCKER_TAG.fullmatch(revision) else "uncommitted"
    )
    created = _created_timestamp(root)
    container_inventory = _container_image_inventory(
        root,
        revision=revision,
        created=created,
        release_tag=release_tag,
        release_platform=args.release_platform,
    )
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    container_inventory_path = output / "container-images.json"
    _write_json(container_inventory_path, container_inventory)
    if args.container_inventory_only:
        _write_text(
            output / "SHA256SUMS",
            f"{_sha256(container_inventory_path)}  {container_inventory_path.name}\n",
        )
        print(
            f"container scan plan: {container_inventory['required_image_count']} "
            f"required image(s); artifacts: {output}"
        )
        return 0

    frontend = args.frontend.resolve(strict=True)
    requirements = args.requirements.resolve(strict=True)
    constraints = args.constraints.resolve(strict=True)
    policy_path = args.policy.resolve(strict=True)
    policy = _load_json(policy_path)
    node_inventory_path = (
        args.node_license_inventory.resolve(strict=True)
        if args.node_license_inventory
        else None
    )
    node_runtime_path = (
        args.node_runtime_provenance.resolve(strict=True)
        if args.node_runtime_provenance
        else None
    )
    wheelhouse_path = (
        args.python_wheelhouse.resolve(strict=True)
        if args.python_wheelhouse
        else None
    )
    if args.require_alpine_runtime:
        missing = [
            flag
            for flag, value in (
                ("--node-license-inventory", node_inventory_path),
                ("--node-runtime-provenance", node_runtime_path),
                ("--python-wheelhouse", wheelhouse_path),
            )
            if value is None
        ]
        if missing:
            raise ComplianceError(
                "Alpine release inventory requires " + ", ".join(missing)
            )

    components = _collect_node(
        frontend,
        policy,
        policy_path.parent,
        inventory_path=node_inventory_path,
    ) + _collect_python(
        requirements, policy, policy_path.parent
    )
    components.sort(key=lambda item: (item.ecosystem, item.name.lower(), item.version))
    unique: dict[str, Component] = {}
    for component in components:
        unique[component.key] = component
    components = list(unique.values())
    findings = _apply_policy(components, policy)

    input_hashes = {
        "frontend-package-json": _sha256(frontend / "package.json"),
        "frontend-pnpm-lock": _sha256(frontend / "pnpm-lock.yaml"),
        "backend-constraints-py315": _sha256(constraints),
        "backend-requirements": _sha256(requirements),
        "compliance-generator": _sha256(Path(__file__).resolve()),
        "license-policy": _sha256(policy_path),
    }
    if node_inventory_path:
        input_hashes["node-license-inventory"] = _sha256(node_inventory_path)
    if node_runtime_path:
        input_hashes["node-runtime-provenance"] = _sha256(node_runtime_path)

    source_images = {
        image["reference"]
        for image in container_inventory["images"]
        if image["kind"] == "source"
    }
    python_base, python_version = _canonical_backend_python_source(root)
    node_base, node_version = _canonical_frontend_node_source(root)
    if python_base not in source_images or node_base not in source_images:
        raise ComplianceError("Canonical language bases are missing from the required image scan plan")
    package_manager = str(_load_json(frontend / "package.json").get("packageManager", ""))
    pnpm_version_match = re.fullmatch(r"pnpm@([^+\s]+)(?:\+.*)?", package_manager)
    if not pnpm_version_match:
        raise ComplianceError(
            "Release Python, Node, and pnpm versions must be explicit in source"
        )
    expected_python_runtime = next(
        image["reference"]
        for image in container_inventory["images"]
        if image["kind"] == "built" and image["role"] == "backend-runtime"
    )
    expected_node_runtime = f"changepreneurship-frontend-build:{release_tag}"
    python_runtime = _python_runtime_provenance(
        base_image=python_base if args.require_alpine_runtime else "",
        container_image=os.environ.get("COMPLIANCE_RUNTIME_IMAGE", ""),
        container_image_id=os.environ.get("COMPLIANCE_RUNTIME_IMAGE_ID", ""),
        release_platform=args.release_platform,
    )
    node_runtime: dict[str, Any] = (
        _load_json(node_runtime_path)
        if node_runtime_path
        else {"status": "not-recorded"}
    )
    if not isinstance(node_runtime, dict):
        raise ComplianceError("Node runtime provenance must be a JSON object")
    wheels = _wheelhouse_inventory(wheelhouse_path) if wheelhouse_path else []
    if wheels:
        wheel_manifest = json.dumps(
            wheels, sort_keys=True, separators=(",", ":")
        ).encode()
        input_hashes["python-wheelhouse-manifest"] = hashlib.sha256(
            wheel_manifest
        ).hexdigest()
    if args.require_alpine_runtime:
        _validate_alpine_runtime(
            python_runtime,
            node_runtime,
            expected_python_base=python_base,
            expected_node_base=node_base,
            expected_python_runtime=expected_python_runtime,
            expected_node_runtime=expected_node_runtime,
            expected_python_version_prefix=f"{python_version}." if python_version.count(".") == 1 else "",
            expected_python_version=python_version if python_version.count(".") == 2 else "",
            expected_node_version=f"v{node_version}",
            expected_pnpm_version=pnpm_version_match.group(1),
            expected_release_platform=args.release_platform,
        )

    inventory = _component_inventory(components)
    inventory_hash = hashlib.sha256(
        json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()

    report_path = output / "license-report.json"
    cyclonedx_path = output / "changepreneurship.cdx.json"
    spdx_path = output / "changepreneurship.spdx.json"
    notices_path = output / "THIRD_PARTY_NOTICES.md"
    provenance_path = output / "dependency-provenance.json"

    provenance = {
        "schema_version": 1,
        "revision": revision,
        "created": created,
        "resolution_mode": (
            "canonical-alpine-release" if args.require_alpine_runtime else "host-unverified"
        ),
        "python_runtime": python_runtime,
        "node_runtime": node_runtime,
        "python_wheels": wheels,
    }

    report = {
        "schema_version": 1,
        "status": "fail" if findings else "pass",
        "revision": revision,
        "created": created,
        "resolution_mode": provenance["resolution_mode"],
        "inventory_sha256": inventory_hash,
        "input_hashes": input_hashes,
        "component_count": len(components),
        "components_by_ecosystem": dict(
            sorted(Counter(item.ecosystem for item in components).items())
        ),
        "components_by_license": dict(
            sorted(Counter(item.license_expression for item in components).items())
        ),
        "reviewed_exceptions": [
            {
                "component": item.key,
                "license": item.license_expression,
                "decision": item.policy_reason,
            }
            for item in components
            if item.policy_status == "reviewed-exception"
        ],
        "findings": findings,
    }
    _write_json(report_path, report)
    _write_json(
        cyclonedx_path,
        _cyclonedx(components, revision, created, inventory_hash, input_hashes),
    )
    _write_json(spdx_path, _spdx(components, revision, created, inventory_hash))
    _write_text(notices_path, _notices(components, revision, created))
    _write_json(provenance_path, provenance)

    checksum_targets = [
        container_inventory_path,
        cyclonedx_path,
        spdx_path,
        notices_path,
        report_path,
        provenance_path,
    ]
    checksums = "".join(
        f"{_sha256(path)}  {path.name}\n" for path in sorted(checksum_targets)
    )
    _write_text(output / "SHA256SUMS", checksums)

    print(
        f"license gate {report['status']}: {len(components)} components, "
        f"{len(findings)} finding(s); artifacts: {output}"
    )
    if findings:
        for finding in findings:
            print(
                f"ERROR {finding['component']}: {finding['reason']} "
                f"({finding['license']})",
                file=sys.stderr,
            )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
