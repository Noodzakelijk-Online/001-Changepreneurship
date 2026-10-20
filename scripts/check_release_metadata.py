"""Validate repository-controlled release metadata using only the stdlib."""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SEMVER_PATTERN = re.compile(
    r"^(?:0|[1-9]\d*)\."
    r"(?:0|[1-9]\d*)\."
    r"(?:0|[1-9]\d*)"
    r"(?:-(?:"
    r"(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*"
    r"))?"
    r"(?:\+(?:[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)


def is_valid_semver(value: str) -> bool:
    """Return whether *value* is a strict SemVer 2.0.0 string."""
    return SEMVER_PATTERN.fullmatch(value) is not None


def validate_release_metadata(repo_root: Path) -> list[str]:
    """Return release metadata validation errors for *repo_root*."""
    errors: list[str] = []
    version_path = repo_root / "VERSION"
    package_path = repo_root / "changepreneurship-enhanced" / "package.json"
    changelog_path = repo_root / "CHANGELOG.md"

    try:
        version_text = version_path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"Unable to read VERSION: {exc}")
        version = ""
    else:
        version = version_text.strip()
        if (
            len(version_text.splitlines()) != 1
            or version != version_text.splitlines()[0]
        ):
            errors.append("VERSION must contain exactly one unpadded line")
        if not is_valid_semver(version):
            errors.append(f"VERSION is not valid SemVer 2.0.0: {version!r}")

    try:
        package_data = json.loads(package_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Unable to read frontend package metadata: {exc}")
    else:
        if not isinstance(package_data, dict):
            errors.append("Frontend package metadata must be a JSON object")
        else:
            package_version = package_data.get("version")
            if package_version != version:
                errors.append(
                    "Frontend package version "
                    f"{package_version!r} does not match VERSION {version!r}"
                )

    try:
        changelog = changelog_path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"Unable to read CHANGELOG.md: {exc}")
    else:
        unreleased_match = re.search(r"^## \[Unreleased\]$", changelog, re.MULTILINE)
        release_matches = list(
            re.finditer(
                rf"^## (?:\[{re.escape(version)}\] - |{re.escape(version)} \()"
                rf"(\d{{4}}-\d{{2}}-\d{{2}})\)?$",
                changelog,
                re.MULTILINE,
            )
        )
        if unreleased_match is None:
            errors.append("CHANGELOG.md must contain an ## [Unreleased] heading")
        if len(release_matches) != 1:
            errors.append(
                "CHANGELOG.md must contain exactly one dated release heading "
                f"for VERSION {version!r}"
            )
        else:
            release_match = release_matches[0]
            if unreleased_match and unreleased_match.start() > release_match.start():
                errors.append(
                    "CHANGELOG.md must reopen ## [Unreleased] before the current release"
                )
            try:
                date.fromisoformat(release_match.group(1))
            except ValueError:
                errors.append(
                    "CHANGELOG.md release heading has an invalid calendar date: "
                    f"{release_match.group(1)!r}"
                )
            next_release = re.search(
                r"^## \[",
                changelog[release_match.end() :],
                re.MULTILINE,
            )
            release_end = (
                release_match.end() + next_release.start()
                if next_release
                else len(changelog)
            )
            release_body = changelog[release_match.end() : release_end]
            has_category = re.search(
                r"^### (?:Added|Changed|Deprecated|Removed|Fixed|Security)$",
                release_body,
                re.MULTILINE,
            )
            has_entry = re.search(r"^- \S", release_body, re.MULTILINE)
            if not has_category or not has_entry:
                errors.append(
                    "CHANGELOG.md current release section must contain at least "
                    "one categorized change entry"
                )

    return errors


def main() -> int:
    """Run the repository release metadata check."""
    errors = validate_release_metadata(REPO_ROOT)
    if errors:
        print("Release metadata check failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    print(f"Release metadata OK: {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
