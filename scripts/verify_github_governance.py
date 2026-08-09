"""Read-only verification of GitHub branch protection against repository policy."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_POLICY = ROOT / ".github" / "repository-governance.json"
REPOSITORY_PATTERN = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$"
)
BRANCH_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,254}$")


class GovernanceError(ValueError):
    """Raised for invalid policy, snapshot, or command input."""


def _object(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise GovernanceError(f"{label} must be an object")
    return value


def _enabled(value: object) -> bool | None:
    """Decode a GitHub boolean control without treating invalid input as false."""
    if isinstance(value, Mapping):
        enabled = value.get("enabled")
        if isinstance(enabled, bool):
            return enabled
    return None


def load_policy(path: Path = DEFAULT_POLICY) -> dict[str, object]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GovernanceError(f"cannot load governance policy: {exc}") from exc

    policy = dict(_object(raw, "governance policy"))
    if policy.get("schema_version") != 1:
        raise GovernanceError("governance policy schema_version must be 1")
    branch = policy.get("branch")
    if not isinstance(branch, str) or not BRANCH_PATTERN.fullmatch(branch):
        raise GovernanceError("governance policy branch is invalid")

    status = _object(policy.get("required_status_checks"), "required_status_checks")
    contexts = status.get("contexts")
    if (
        not isinstance(contexts, list)
        or not contexts
        or any(not isinstance(item, str) or not item.strip() for item in contexts)
        or len(contexts) != len(set(contexts))
    ):
        raise GovernanceError(
            "required_status_checks.contexts must be a non-empty unique string list"
        )
    if status.get("strict") is not True:
        raise GovernanceError("required_status_checks.strict must be true")

    reviews = _object(
        policy.get("required_pull_request_reviews"),
        "required_pull_request_reviews",
    )
    count = reviews.get("required_approving_review_count")
    if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 6:
        raise GovernanceError(
            "required_approving_review_count must be an integer from 1 through 6"
        )
    for key in ("dismiss_stale_reviews", "require_code_owner_reviews"):
        if not isinstance(reviews.get(key), bool):
            raise GovernanceError(f"{key} must be boolean")
    for key in (
        "enforce_admins",
        "required_conversation_resolution",
        "allow_force_pushes",
        "allow_deletions",
    ):
        if not isinstance(policy.get(key), bool):
            raise GovernanceError(f"{key} must be boolean")
    return policy


def evaluate_branch_protection(
    policy: Mapping[str, object],
    protection: Mapping[str, object],
) -> list[str]:
    """Return deterministic unmet-policy descriptions for one API snapshot."""
    findings: list[str] = []
    expected_status = _object(
        policy.get("required_status_checks"), "required_status_checks"
    )
    actual_status = protection.get("required_status_checks")
    if not isinstance(actual_status, Mapping):
        findings.append("required status checks are not enabled")
    else:
        if actual_status.get("strict") is not True:
            findings.append("required status checks are not strict/up-to-date")
        raw_contexts = actual_status.get("contexts")
        raw_checks = actual_status.get("checks")
        actual_contexts = {
            item
            for item in (raw_contexts if isinstance(raw_contexts, list) else [])
            if isinstance(item, str)
        }
        for item in raw_checks if isinstance(raw_checks, list) else []:
            if isinstance(item, Mapping) and isinstance(item.get("context"), str):
                actual_contexts.add(item["context"])
        missing = sorted(set(expected_status["contexts"]) - actual_contexts)
        if missing:
            findings.append("missing required check contexts: " + ", ".join(missing))

    expected_reviews = _object(
        policy.get("required_pull_request_reviews"),
        "required_pull_request_reviews",
    )
    actual_reviews = protection.get("required_pull_request_reviews")
    if not isinstance(actual_reviews, Mapping):
        findings.append("required pull-request reviews are not enabled")
    else:
        actual_count = actual_reviews.get("required_approving_review_count")
        if (
            not isinstance(actual_count, int)
            or isinstance(actual_count, bool)
            or actual_count < expected_reviews["required_approving_review_count"]
        ):
            findings.append("required approving review count is below policy")
        for key in ("dismiss_stale_reviews", "require_code_owner_reviews"):
            if expected_reviews[key] is True and actual_reviews.get(key) is not True:
                findings.append(f"{key} is not enabled")

    for key in (
        "enforce_admins",
        "required_conversation_resolution",
        "allow_force_pushes",
        "allow_deletions",
    ):
        actual_enabled = _enabled(protection.get(key))
        if actual_enabled is None:
            findings.append(f"{key} is missing or malformed")
        elif actual_enabled is not policy[key]:
            findings.append(f"{key} does not match policy")
    return findings


def fetch_branch_protection(repository: str, branch: str) -> dict[str, object]:
    if not REPOSITORY_PATTERN.fullmatch(repository):
        raise GovernanceError("--repo must use the explicit OWNER/REPO form")
    if not BRANCH_PATTERN.fullmatch(branch) or ".." in branch.split("/"):
        raise GovernanceError("branch name is invalid")

    endpoint = f"repos/{repository}/branches/{branch}/protection"
    try:
        completed = subprocess.run(
            [
                "gh",
                "api",
                "--method",
                "GET",
                "--header",
                "Accept: application/vnd.github+json",
                endpoint,
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            shell=False,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GovernanceError("GitHub branch-protection query could not complete") from exc
    if completed.returncode != 0:
        raise GovernanceError(
            "GitHub did not return branch protection; it may be unavailable or unconfigured"
        )
    try:
        response = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise GovernanceError("GitHub returned invalid branch-protection JSON") from exc
    return dict(_object(response, "GitHub branch protection response"))


def _load_snapshot(path: Path) -> dict[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GovernanceError(f"cannot load branch-protection snapshot: {exc}") from exc
    return dict(_object(value, "branch-protection snapshot"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", help="GitHub repository in explicit OWNER/REPO form")
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument(
        "--snapshot",
        type=Path,
        help="Validate an exported API response instead of contacting GitHub",
    )
    args = parser.parse_args(argv)

    try:
        policy = load_policy(args.policy)
        if args.snapshot is not None:
            if args.repo is not None:
                raise GovernanceError("--repo and --snapshot are mutually exclusive")
            protection = _load_snapshot(args.snapshot)
            source = "snapshot"
        else:
            if args.repo is None:
                raise GovernanceError("--repo is required without --snapshot")
            protection = fetch_branch_protection(args.repo, str(policy["branch"]))
            source = args.repo
        findings = evaluate_branch_protection(policy, protection)
    except GovernanceError as exc:
        print(f"governance verification unavailable: {exc}", file=sys.stderr)
        return 2

    result = {
        "branch": policy["branch"],
        "compliant": not findings,
        "findings": findings,
        "source": source,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
