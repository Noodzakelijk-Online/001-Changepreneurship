import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from verify_github_governance import (
    evaluate_branch_protection,
    load_policy,
)

BOOLEAN_PROTECTION_CONTROLS = (
    "enforce_admins",
    "required_conversation_resolution",
    "allow_force_pushes",
    "allow_deletions",
)


def _compliant_protection(policy):
    return {
        "required_status_checks": {
            "strict": True,
            "contexts": policy["required_status_checks"]["contexts"],
            "checks": [],
        },
        "required_pull_request_reviews": {
            **policy["required_pull_request_reviews"],
        },
        "enforce_admins": {"enabled": True},
        "required_conversation_resolution": {"enabled": True},
        "allow_force_pushes": {"enabled": False},
        "allow_deletions": {"enabled": False},
    }


def test_repository_governance_policy_names_real_fail_closed_checks():
    policy = load_policy()
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    compliance = (ROOT / ".github" / "workflows" / "compliance.yml").read_text(
        encoding="utf-8"
    )
    mvp = (ROOT / ".github" / "workflows" / "mvp-infra-checks.yml").read_text(
        encoding="utf-8"
    )

    assert policy["required_status_checks"]["contexts"] == [
        "Repository CI gate",
        "License policy and SBOM",
        "Backend import check",
        "Frontend build check",
    ]
    assert "name: Repository CI gate" in ci
    required_job = ci.split("  required-check:", 1)[1]
    assert "if: ${{ always() }}" in required_job
    for job in ("secret-scan", "backend", "frontend", "compose-config", "e2e-smoke"):
        assert f"      - {job}" in required_job
        assert f"needs.{job}.result" in required_job
    assert "name: License policy and SBOM" in compliance
    assert "name: Backend import check" in mvp
    assert "name: Frontend build check" in mvp


def test_repository_ci_gate_executes_fail_closed_for_every_non_success_result():
    workflow = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"
        )
    )
    gate_step = workflow["jobs"]["required-check"]["steps"][0]
    gate_script = gate_step["run"]
    result_names = (
        "SECRET_SCAN_RESULT",
        "BACKEND_RESULT",
        "FRONTEND_RESULT",
        "COMPOSE_CONFIG_RESULT",
        "E2E_SMOKE_RESULT",
    )
    bash = shutil.which("bash")
    if os.name == "nt":
        git_bash = Path(os.environ.get("ProgramFiles", "")) / "Git" / "bin" / "bash.exe"
        if git_bash.is_file():
            bash = str(git_bash)
    assert bash, "bash is required to execute the repository CI gate contract"

    def execute(overrides=None):
        environment = os.environ.copy()
        environment.update({name: "success" for name in result_names})
        environment.update(overrides or {})
        return subprocess.run(
            [bash, "-c", gate_script],
            cwd=ROOT,
            env=environment,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

    assert execute().returncode == 0
    for unsafe_result in ("failure", "cancelled", "skipped", "", "unknown"):
        result = execute({"BACKEND_RESULT": unsafe_result})
        assert result.returncode != 0, (
            f"Repository CI gate accepted BACKEND_RESULT={unsafe_result!r}: "
            f"{result.stdout}{result.stderr}"
        )


def test_branch_protection_evaluation_accepts_exact_or_stronger_policy():
    policy = load_policy()
    protection = _compliant_protection(policy)
    protection["required_status_checks"]["checks"].append(
        {"context": "Additional owner-required check", "app_id": 123}
    )
    protection["required_pull_request_reviews"][
        "required_approving_review_count"
    ] = 2

    assert evaluate_branch_protection(policy, protection) == []


@pytest.mark.parametrize("key", BOOLEAN_PROTECTION_CONTROLS)
def test_branch_protection_evaluation_rejects_raw_boolean_control(key):
    policy = load_policy()
    protection = _compliant_protection(policy)
    protection[key] = policy[key]

    findings = evaluate_branch_protection(policy, protection)

    assert f"{key} is missing or malformed" in findings


@pytest.mark.parametrize("key", BOOLEAN_PROTECTION_CONTROLS)
def test_branch_protection_evaluation_rejects_omitted_boolean_control(key):
    policy = load_policy()
    protection = _compliant_protection(policy)
    protection.pop(key)

    findings = evaluate_branch_protection(policy, protection)

    assert f"{key} is missing or malformed" in findings


@pytest.mark.parametrize("key", BOOLEAN_PROTECTION_CONTROLS)
@pytest.mark.parametrize(
    "malformed",
    (
        None,
        0,
        "false",
        {},
        {"enabled": None},
        {"enabled": 0},
        {"enabled": "false"},
    ),
)
def test_branch_protection_evaluation_rejects_malformed_boolean_control(
    key,
    malformed,
):
    policy = load_policy()
    protection = _compliant_protection(policy)
    protection[key] = malformed

    findings = evaluate_branch_protection(policy, protection)

    assert f"{key} is missing or malformed" in findings


def test_branch_protection_evaluation_reports_every_release_control_gap():
    policy = load_policy()
    protection = _compliant_protection(policy)
    protection["required_status_checks"] = {
        "strict": False,
        "checks": [{"context": "Repository CI gate"}],
    }
    protection["required_pull_request_reviews"] = None
    protection["enforce_admins"] = {"enabled": False}
    protection["required_conversation_resolution"] = {"enabled": False}
    protection["allow_force_pushes"] = {"enabled": True}
    protection["allow_deletions"] = {"enabled": True}

    findings = evaluate_branch_protection(policy, protection)

    assert "required status checks are not strict/up-to-date" in findings
    assert any("License policy and SBOM" in finding for finding in findings)
    assert "required pull-request reviews are not enabled" in findings
    assert "enforce_admins does not match policy" in findings
    assert "required_conversation_resolution does not match policy" in findings
    assert "allow_force_pushes does not match policy" in findings
    assert "allow_deletions does not match policy" in findings


def test_governance_cli_validates_snapshot_without_contacting_github(tmp_path):
    policy = load_policy()
    snapshot = tmp_path / "protection.json"
    snapshot.write_text(
        json.dumps(_compliant_protection(policy)),
        encoding="utf-8",
    )

    completed = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "verify_github_governance.py"),
            "--snapshot",
            str(snapshot),
        ],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result == {
        "branch": "main",
        "compliant": True,
        "findings": [],
        "source": "snapshot",
    }


@pytest.mark.parametrize("key", ("allow_force_pushes", "allow_deletions"))
@pytest.mark.parametrize("case", ("omitted", "malformed"))
def test_governance_cli_snapshot_fails_closed_for_invalid_destructive_control(
    tmp_path,
    key,
    case,
):
    policy = load_policy()
    protection = _compliant_protection(policy)
    if case == "omitted":
        protection.pop(key)
    else:
        protection[key] = {"enabled": "false"}
    snapshot = tmp_path / "protection.json"
    snapshot.write_text(json.dumps(protection), encoding="utf-8")

    completed = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "verify_github_governance.py"),
            "--snapshot",
            str(snapshot),
        ],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert completed.returncode == 1, completed.stderr
    result = json.loads(completed.stdout)
    assert result["compliant"] is False
    assert f"{key} is missing or malformed" in result["findings"]
