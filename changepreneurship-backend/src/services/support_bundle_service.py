"""Create metadata-only support bundles without collecting application data."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "support_debug_bundle.v1"
_SAFE_IDENTIFIER = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z")
_SAFE_APP_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,63}\Z")
_SAFE_ERROR_CODE = re.compile(r"[A-Z][A-Z0-9_]{0,63}\Z")
_SAFE_STATUSES = frozenset({"ready", "degraded", "unavailable", "unknown"})
_MAX_DEPENDENCIES = 64
_MAX_CONSENT_REFERENCE_LENGTH = 4096


def _protected_root(module_path: Path) -> Path:
    application_root = module_path.resolve().parents[2]
    repository_root = application_root.parent
    if (repository_root / "docker-compose.yml").is_file():
        return repository_root
    return application_root


_REPOSITORY_ROOT = _protected_root(Path(__file__))


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _validated_output_directory(output_directory: str | os.PathLike[str]) -> Path:
    requested = Path(output_directory)
    if not requested.is_absolute():
        raise ValueError("Support bundle output directory must be absolute.")

    lexical = Path(os.path.abspath(requested))
    try:
        resolved = requested.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ValueError("Support bundle output directory must already exist.") from exc
    if not resolved.is_dir():
        raise ValueError("Support bundle output directory must be a directory.")

    repository_lexical = Path(os.path.abspath(_REPOSITORY_ROOT))
    repository_resolved = _REPOSITORY_ROOT.resolve(strict=True)
    if _is_within(lexical, repository_lexical) or _is_within(
        resolved, repository_resolved
    ):
        raise ValueError(
            "Support bundle output directory must be outside the repository."
        )
    return resolved


def _normalized_dependency_result(value: Any) -> dict[str, str | None]:
    try:
        result = value() if callable(value) else value
    except Exception:
        return {"status": "unavailable", "error_code": "CHECK_FAILED"}

    if isinstance(result, str):
        result = {"status": result}
    if not isinstance(result, Mapping):
        return {"status": "unknown", "error_code": "INVALID_CHECK_RESULT"}

    status_value = result.get("status")
    if not isinstance(status_value, str) or status_value not in _SAFE_STATUSES:
        return {"status": "unknown", "error_code": "INVALID_CHECK_RESULT"}

    if status_value == "ready":
        return {"status": status_value, "error_code": None}

    error_code = result.get("error_code")
    if error_code is None:
        error_code = "UNSPECIFIED_FAILURE"
    elif not isinstance(error_code, str) or not _SAFE_ERROR_CODE.fullmatch(error_code):
        error_code = "INVALID_ERROR_CODE"
    return {"status": status_value, "error_code": error_code}


def _build_payload(
    *,
    consent_reference: str,
    app_version: str,
    dependency_checks: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    if not isinstance(consent_reference, str) or not (
        0 < len(consent_reference) <= _MAX_CONSENT_REFERENCE_LENGTH
    ):
        raise ValueError("A non-empty consent reference is required.")
    if not isinstance(app_version, str) or not _SAFE_APP_VERSION.fullmatch(app_version):
        raise ValueError("App version must be a safe release identifier.")
    if not isinstance(dependency_checks, Mapping):
        raise TypeError("Dependency checks must be a mapping.")
    if len(dependency_checks) > _MAX_DEPENDENCIES:
        raise ValueError("Too many dependency checks.")

    dependency_names = list(dependency_checks)
    if any(
        not isinstance(name, str) or not _SAFE_IDENTIFIER.fullmatch(name)
        for name in dependency_names
    ):
        raise ValueError("Dependency names must be safe identifiers.")

    dependencies: dict[str, dict[str, str | None]] = {}
    for name in sorted(dependency_names):
        dependencies[name] = _normalized_dependency_result(dependency_checks[name])

    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    generated_at = (
        now.astimezone(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at,
        "app_version": app_version,
        "consent_reference_sha256": hashlib.sha256(
            consent_reference.encode("utf-8")
        ).hexdigest(),
        "dependencies": dependencies,
    }


def create_support_bundle(
    *,
    consent_reference: str,
    output_directory: str | os.PathLike[str],
    app_version: str,
    dependency_checks: Mapping[str, Any],
    now: datetime | None = None,
) -> Path:
    """Write one atomic, metadata-only JSON support bundle and return its path."""

    directory = _validated_output_directory(output_directory)
    payload = _build_payload(
        consent_reference=consent_reference,
        app_version=app_version,
        dependency_checks=dependency_checks,
        now=now or datetime.now(timezone.utc),
    )
    if _validated_output_directory(directory) != directory:
        raise ValueError("Support bundle output directory changed during collection.")
    encoded = (
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        + "\n"
    ).encode("utf-8")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".support-bundle-", suffix=".tmp", dir=directory
    )
    temporary_path = Path(temporary_name)
    suffix = temporary_path.stem.removeprefix(".support-bundle-")
    target_path = directory / f"support-bundle-{suffix}.json"
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(descriptor, stat.S_IRUSR | stat.S_IWUSR)
        with os.fdopen(descriptor, "wb") as output:
            descriptor = -1
            output.write(encoded)
            output.flush()
            os.fsync(output.fileno())

        os.chmod(temporary_path, stat.S_IRUSR | stat.S_IWUSR)
        os.replace(temporary_path, target_path)
        return target_path
    except Exception:
        if descriptor >= 0:
            os.close(descriptor)
        temporary_path.unlink(missing_ok=True)
        raise
