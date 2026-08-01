import hashlib
import json
import os
import stat
from datetime import datetime, timezone
from pathlib import Path

import pytest

from src import main as main_module
from src.services import support_bundle_service as support_bundle_module
from src.services.support_bundle_service import (
    SCHEMA_VERSION,
    create_support_bundle,
)

FIXED_TIME = datetime(2026, 7, 28, 12, 30, tzinfo=timezone.utc)


def _read_bundle(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    return json.loads(text), text


def test_support_bundle_has_a_deterministic_metadata_only_schema(tmp_path):
    consent_reference = "approved-support-case-1042"
    path = create_support_bundle(
        consent_reference=consent_reference,
        output_directory=tmp_path,
        app_version="2.1.0+phase116",
        dependency_checks={
            "redis": {"status": "degraded", "error_code": "CACHE_TIMEOUT"},
            "database": lambda: {"status": "ready"},
        },
        now=FIXED_TIME,
    )

    payload, serialized = _read_bundle(path)
    assert payload == {
        "schema_version": SCHEMA_VERSION,
        "generated_at": "2026-07-28T12:30:00Z",
        "app_version": "2.1.0+phase116",
        "consent_reference_sha256": hashlib.sha256(
            consent_reference.encode("utf-8")
        ).hexdigest(),
        "dependencies": {
            "database": {"status": "ready", "error_code": None},
            "redis": {"status": "degraded", "error_code": "CACHE_TIMEOUT"},
        },
    }
    assert path.parent == tmp_path.resolve()
    assert path.suffix == ".json"

    second_path = create_support_bundle(
        consent_reference=consent_reference,
        output_directory=tmp_path,
        app_version="2.1.0+phase116",
        dependency_checks={
            "database": {"status": "ready"},
            "redis": {"status": "degraded", "error_code": "CACHE_TIMEOUT"},
        },
        now=FIXED_TIME,
    )
    assert second_path.read_text(encoding="utf-8") == serialized


def test_support_bundle_discards_unapproved_fields_and_raw_failures(tmp_path):
    secret = "Bearer founder@example.test https://internal.example.test/token"
    consent_reference = f"consent:{secret}"

    def failed_check():
        raise RuntimeError(secret)

    path = create_support_bundle(
        consent_reference=consent_reference,
        output_directory=tmp_path,
        app_version="2.1.0",
        dependency_checks={
            "database": {
                "status": "ready",
                "token": secret,
                "url": secret,
                "raw_exception": secret,
                "records": [{"email": secret}],
            },
            "provider": failed_check,
            "redis": {
                "status": "unavailable",
                "error_code": secret,
                "logs": secret,
            },
        },
        now=FIXED_TIME,
    )

    payload, serialized = _read_bundle(path)
    assert secret not in serialized
    assert consent_reference not in serialized
    assert payload["dependencies"] == {
        "database": {"status": "ready", "error_code": None},
        "provider": {"status": "unavailable", "error_code": "CHECK_FAILED"},
        "redis": {"status": "unavailable", "error_code": "INVALID_ERROR_CODE"},
    }


def test_support_bundle_normalizes_invalid_and_missing_failure_codes(tmp_path):
    path = create_support_bundle(
        consent_reference="consent-2000",
        output_directory=tmp_path,
        app_version="2.1.0",
        dependency_checks={
            "cache": {"status": "degraded"},
            "database": object(),
            "provider": "not-a-safe-status",
        },
        now=FIXED_TIME,
    )

    payload, _ = _read_bundle(path)
    assert payload["dependencies"] == {
        "cache": {"status": "degraded", "error_code": "UNSPECIFIED_FAILURE"},
        "database": {"status": "unknown", "error_code": "INVALID_CHECK_RESULT"},
        "provider": {"status": "unknown", "error_code": "INVALID_CHECK_RESULT"},
    }


@pytest.mark.parametrize(
    "repository_directory",
    [
        Path(__file__).resolve().parents[2],
        Path(__file__).resolve().parents[1],
    ],
)
def test_support_bundle_rejects_repository_output_paths(repository_directory):
    with pytest.raises(ValueError, match="outside the repository"):
        create_support_bundle(
            consent_reference="consent-3000",
            output_directory=repository_directory,
            app_version="2.1.0",
            dependency_checks={},
            now=FIXED_TIME,
        )


def test_support_bundle_protects_packaged_app_root_and_allows_external_output(
    tmp_path, monkeypatch
):
    checkout = tmp_path / "checkout"
    checkout_module = (
        checkout
        / "changepreneurship-backend"
        / "src"
        / "services"
        / "support_bundle_service.py"
    )
    checkout_module.parent.mkdir(parents=True)
    (checkout / "docker-compose.yml").touch()
    assert support_bundle_module._protected_root(checkout_module) == checkout.resolve()

    image_root = tmp_path / "image"
    packaged_module = image_root / "app" / "src" / "services" / checkout_module.name
    packaged_module.parent.mkdir(parents=True)
    external_output = image_root / "tmp"
    external_output.mkdir()
    protected_root = support_bundle_module._protected_root(packaged_module)
    assert protected_root == (image_root / "app").resolve()
    monkeypatch.setattr(support_bundle_module, "_REPOSITORY_ROOT", protected_root)

    with pytest.raises(ValueError, match="outside the repository"):
        create_support_bundle(
            consent_reference="consent-packaged-root",
            output_directory=protected_root,
            app_version="2.1.0",
            dependency_checks={},
            now=FIXED_TIME,
        )

    path = create_support_bundle(
        consent_reference="consent-packaged-output",
        output_directory=external_output,
        app_version="2.1.0",
        dependency_checks={},
        now=FIXED_TIME,
    )
    assert path.parent == external_output.resolve()


def test_support_bundle_rejects_symlink_into_repository(tmp_path):
    repository = Path(__file__).resolve().parents[2]
    link = tmp_path / "repository-link"
    try:
        link.symlink_to(repository, target_is_directory=True)
    except (NotImplementedError, OSError):
        pytest.skip("Directory symlinks are unavailable on this host.")

    with pytest.raises(ValueError, match="outside the repository"):
        create_support_bundle(
            consent_reference="consent-4000",
            output_directory=link,
            app_version="2.1.0",
            dependency_checks={},
            now=FIXED_TIME,
        )


def test_support_bundle_file_is_not_group_or_world_accessible(tmp_path):
    path = create_support_bundle(
        consent_reference="consent-5000",
        output_directory=tmp_path,
        app_version="2.1.0",
        dependency_checks={},
        now=FIXED_TIME,
    )

    assert path.exists()
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


class _ReadyRedis:
    @staticmethod
    def ping():
        return True


def _created_path(output: str) -> Path:
    line = next(
        line for line in output.splitlines() if line.startswith("support_bundle: ")
    )
    return Path(line.removeprefix("support_bundle: "))


def test_support_bundle_cli_prompts_for_consent_and_writes_safe_statuses(
    app, tmp_path, monkeypatch
):
    consent_reference = "approved-support-case-6000"
    monkeypatch.setattr(main_module, "get_redis_client", lambda: _ReadyRedis())
    help_result = app.test_cli_runner().invoke(args=["support-bundle", "--help"])

    result = app.test_cli_runner().invoke(
        args=[
            "support-bundle",
            "--output-directory",
            str(tmp_path),
            "--app-version",
            "2.1.0",
        ],
        input=f"{consent_reference}\n",
    )

    assert result.exit_code == 0
    assert "--consent-reference" not in help_result.output
    assert consent_reference not in result.output
    payload, serialized = _read_bundle(_created_path(result.output))
    assert consent_reference not in serialized
    assert (
        payload["consent_reference_sha256"]
        == hashlib.sha256(consent_reference.encode("utf-8")).hexdigest()
    )
    assert payload["dependencies"] == {
        "database": {"status": "ready", "error_code": None},
        "redis": {"status": "ready", "error_code": None},
    }


def test_support_bundle_cli_redacts_dependency_failure_details(
    app, tmp_path, monkeypatch
):
    secret = "redis://operator:secret@private.example.test"

    def unavailable_redis():
        raise RuntimeError(secret)

    monkeypatch.setattr(main_module, "get_redis_client", unavailable_redis)
    result = app.test_cli_runner().invoke(
        args=[
            "support-bundle",
            "--output-directory",
            str(tmp_path),
            "--app-version",
            "2.1.0",
        ],
        input="approved-support-case-7000\n",
    )

    assert result.exit_code == 0
    payload, serialized = _read_bundle(_created_path(result.output))
    assert secret not in result.output
    assert secret not in serialized
    assert payload["dependencies"]["redis"] == {
        "status": "unavailable",
        "error_code": "REDIS_UNAVAILABLE",
    }


def test_support_bundle_cli_hides_unexpected_failure_details(
    app, tmp_path, monkeypatch
):
    secret = "founder@example.test raw database exception"

    def failed_generation(**_kwargs):
        raise RuntimeError(secret)

    monkeypatch.setattr(
        support_bundle_module, "create_support_bundle", failed_generation
    )
    result = app.test_cli_runner().invoke(
        args=[
            "support-bundle",
            "--output-directory",
            str(tmp_path),
            "--app-version",
            "2.1.0",
        ],
        input="approved-support-case-7500\n",
    )

    assert result.exit_code != 0
    assert "Support bundle generation failed." in result.output
    assert secret not in result.output


def test_support_bundle_cli_rejects_repository_output_without_writing(app):
    repository = Path(__file__).resolve().parents[2]
    before = set(repository.glob("support-bundle-*.json"))

    result = app.test_cli_runner().invoke(
        args=[
            "support-bundle",
            "--output-directory",
            str(repository),
            "--app-version",
            "2.1.0",
        ],
        input="approved-support-case-8000\n",
    )

    assert result.exit_code != 0
    assert "outside the repository" in result.output
    assert set(repository.glob("support-bundle-*.json")) == before
