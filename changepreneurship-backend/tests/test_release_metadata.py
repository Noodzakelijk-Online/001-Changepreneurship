"""Focused tests for repository release metadata."""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
CHECKER_PATH = REPO_ROOT / "scripts" / "check_release_metadata.py"
SPEC = importlib.util.spec_from_file_location("check_release_metadata", CHECKER_PATH)
assert SPEC and SPEC.loader
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


def _write_metadata_fixture(
    root: Path,
    *,
    version: str,
    package_version: str,
    changelog_version: str,
) -> None:
    frontend = root / "changepreneurship-enhanced"
    frontend.mkdir()
    (root / "VERSION").write_text(f"{version}\n", encoding="utf-8")
    (frontend / "package.json").write_text(
        json.dumps({"version": package_version}),
        encoding="utf-8",
    )
    (root / "CHANGELOG.md").write_text(
        "# Changelog\n\n"
        "## [Unreleased]\n\n"
        f"## [{changelog_version}] - 2026-08-08\n\n"
        "### Added\n\n"
        "- Candidate release change.\n",
        encoding="utf-8",
    )


def test_release_metadata_checker_uses_only_standard_library_imports():
    tree = ast.parse(CHECKER_PATH.read_text(encoding="utf-8"))
    imported_roots = {
        alias.name.partition(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    imported_roots.update(
        node.module.partition(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    )

    assert imported_roots <= set(sys.stdlib_module_names) | {"__future__"}


def test_repository_release_metadata_is_valid_and_synchronized():
    assert CHECKER.validate_release_metadata(REPO_ROOT) == []


def test_release_metadata_accepts_release_please_heading_format():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _write_metadata_fixture(
            root,
            version="0.2.0",
            package_version="0.2.0",
            changelog_version="0.2.0",
        )
        changelog = root / "CHANGELOG.md"
        changelog.write_text(
            "# Changelog\n\n"
            "## [Unreleased]\n\n"
            "## 0.2.0 (2026-10-17)\n\n"
            "### Added\n\n"
            "- Generated release note.\n",
            encoding="utf-8",
        )

        errors = CHECKER.validate_release_metadata(root)

    assert errors == []


def test_release_please_configuration_matches_repository_release_contract():
    config = json.loads(
        (REPO_ROOT / "release-please-config.json").read_text(encoding="utf-8")
    )
    manifest = json.loads(
        (REPO_ROOT / ".release-please-manifest.json").read_text(encoding="utf-8")
    )
    workflow = (REPO_ROOT / ".github/workflows/release-please.yml").read_text(
        encoding="utf-8"
    )
    package = config["packages"]["."]
    version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()

    assert manifest == {".": version}
    assert re.fullmatch(r"[0-9a-f]{40}", config["bootstrap-sha"])
    assert config["release-type"] == package["release-type"] == "simple"
    assert config["skip-github-release"] is True
    assert config["skip-labeling"] is True
    assert config["draft-pull-request"] is True
    assert package["version-file"] == "VERSION"
    assert package["changelog-path"] == "CHANGELOG.md"
    assert package["extra-files"] == [
        {
            "type": "json",
            "path": "changepreneurship-enhanced/package.json",
            "jsonpath": "$.version",
        }
    ]
    assert "branches: [main]" in workflow
    assert re.search(
        r"uses: googleapis/release-please-action@[0-9a-f]{40}", workflow
    )
    assert "secrets.RELEASE_PLEASE_TOKEN" in workflow

    guide_link = re.search(r"See ([a-zA-Z0-9_./-]+\.md)#([a-z0-9-]+)\.", workflow)
    assert guide_link, "The missing-token notice must point to the setup instructions"
    guide, anchor = guide_link.groups()
    headings = re.findall(r"^## (.+)$", (REPO_ROOT / guide).read_text(encoding="utf-8"), re.MULTILINE)
    assert anchor in {heading.lower().replace(" ", "-") for heading in headings}


def test_release_metadata_checker_rejects_invalid_semver():
    invalid_versions = ("v0.1.0", "0.1", "01.0.0", "0.1.0-rc.01")
    for invalid_version in invalid_versions:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _write_metadata_fixture(
                root,
                version=invalid_version,
                package_version=invalid_version,
                changelog_version=invalid_version,
            )

            errors = CHECKER.validate_release_metadata(root)

        assert any("not valid SemVer" in error for error in errors)


def test_release_metadata_checker_rejects_version_or_changelog_drift():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _write_metadata_fixture(
            root,
            version="0.1.0-rc.1",
            package_version="0.1.0-rc.2",
            changelog_version="0.1.0-rc.2",
        )

        errors = CHECKER.validate_release_metadata(root)

    assert any("does not match VERSION" in error for error in errors)
    assert any("dated release heading" in error for error in errors)


def test_release_metadata_checker_rejects_non_object_package_metadata():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _write_metadata_fixture(
            root,
            version="0.1.0-rc.1",
            package_version="0.1.0-rc.1",
            changelog_version="0.1.0-rc.1",
        )
        (root / "changepreneurship-enhanced" / "package.json").write_text(
            "[]\n",
            encoding="utf-8",
        )

        errors = CHECKER.validate_release_metadata(root)

    assert "Frontend package metadata must be a JSON object" in errors


def test_release_metadata_checker_rejects_empty_current_release_section():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        _write_metadata_fixture(
            root,
            version="0.1.0-rc.2",
            package_version="0.1.0-rc.2",
            changelog_version="0.1.0-rc.2",
        )
        (root / "CHANGELOG.md").write_text(
            "# Changelog\n\n"
            "## [Unreleased]\n\n"
            "## [0.1.0-rc.2] - 2026-08-08\n\n"
            "## [0.1.0-rc.1] - 2026-08-08\n\n"
            "### Added\n\n"
            "- Prior release change.\n",
            encoding="utf-8",
        )

        errors = CHECKER.validate_release_metadata(root)

    assert any("categorized change entry" in error for error in errors)
