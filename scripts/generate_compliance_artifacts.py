#!/usr/bin/env python3
"""Generate deterministic dependency SBOMs, notices, and a license-policy gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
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


def _created_timestamp(root: Path) -> str:
    raw_epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if raw_epoch is None:
        raw_epoch = _git_value(root, "show", "-s", "--format=%ct", "HEAD", fallback="0")
    try:
        created = datetime.fromtimestamp(int(raw_epoch), tz=timezone.utc)
    except (ValueError, OSError, OverflowError) as exc:
        raise ComplianceError("SOURCE_DATE_EPOCH must be a Unix timestamp") from exc
    return created.isoformat(timespec="seconds").replace("+00:00", "Z")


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
) -> list[Component]:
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

    components: list[Component] = []
    for grouped_license, packages in inventory.items():
        for package in packages:
            versions = package.get("versions") or []
            paths = package.get("paths") or []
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
    print("compliance generator self-test passed")


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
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
        default=root / "changepreneurship-backend" / "constraints-py312.txt",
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
    if args.self_test:
        _self_test()
        return 0

    frontend = args.frontend.resolve(strict=True)
    requirements = args.requirements.resolve(strict=True)
    constraints = args.constraints.resolve(strict=True)
    policy_path = args.policy.resolve(strict=True)
    policy = _load_json(policy_path)

    components = _collect_node(frontend, policy, policy_path.parent) + _collect_python(
        requirements,
        policy,
        policy_path.parent,
    )
    components.sort(key=lambda item: (item.ecosystem, item.name.lower(), item.version))
    unique: dict[str, Component] = {}
    for component in components:
        unique[component.key] = component
    components = list(unique.values())
    findings = _apply_policy(components, policy)

    revision = _git_value(root, "rev-parse", "HEAD", fallback="unknown")
    created = _created_timestamp(root)
    input_hashes = {
        "frontend-package-json": _sha256(frontend / "package.json"),
        "frontend-pnpm-lock": _sha256(frontend / "pnpm-lock.yaml"),
        "backend-constraints-py312": _sha256(constraints),
        "backend-requirements": _sha256(requirements),
        "license-policy": _sha256(policy_path),
    }
    inventory = _component_inventory(components)
    inventory_hash = hashlib.sha256(
        json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / "license-report.json"
    cyclonedx_path = output / "changepreneurship.cdx.json"
    spdx_path = output / "changepreneurship.spdx.json"
    notices_path = output / "THIRD_PARTY_NOTICES.md"

    report = {
        "schema_version": 1,
        "status": "fail" if findings else "pass",
        "revision": revision,
        "created": created,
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

    checksum_targets = [cyclonedx_path, spdx_path, notices_path, report_path]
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
