import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from src.models.assessment import User, db
from src.models.sandbox_execution_log import SandboxExecutionLog
from src.models.sandbox_receipt import SandboxReceipt
from src.models.user_action import UserAction
from src.services.sandbox_webhook_executor import SandboxWebhookExecutor
from src.utils.sandbox_signing import (
    SIGNATURE_HEADER,
    SandboxSigningConfigurationError,
    sign_sandbox_body,
)


def _pending_delivery():
    user = User(
        username="sandbox-callback-owner",
        email="sandbox-callback-owner@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    action = UserAction(
        user_id=user.id,
        action_type="SANDBOX_OUTREACH",
        action_data={"message": "Validate this callback"},
        approval_status="EXECUTING",
    )
    db.session.add(action)
    db.session.flush()
    payload = {
        "request_id": "c78555d4-0591-4306-a7fb-f8d2c06c2f47",
        "action_id": action.id,
        "action_type": action.action_type,
        "user_id": user.id,
        "venture_id": None,
        "phase_id": action.phase_id,
        "source_version": action.source_version,
        "action_data": action.action_data,
        "sent_at": datetime.now(UTC).replace(tzinfo=None).isoformat(),
    }
    log = SandboxExecutionLog(
        user_id=user.id,
        action_id=action.id,
        executor_type="SANDBOX_WEBHOOK",
        execution_mode="LIVE_EXTERNAL_SEND",
        content_hash=SandboxExecutionLog.payload_hash({
            key: payload[key]
            for key in (
                "action_id",
                "action_type",
                "user_id",
                "venture_id",
                "phase_id",
                "source_version",
                "action_data",
            )
        }),
        outbound_payload=payload,
        external_request_id=payload["request_id"],
        approval_id=action.id,
        approval_status=action.approval_status,
        status="PENDING",
    )
    db.session.add(log)
    db.session.commit()
    return action, payload


def _signed_body(payload):
    body = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return body, {
        "Content-Type": "application/json",
        SIGNATURE_HEADER: sign_sandbox_body(body),
    }


@pytest.mark.parametrize("signature", [None, "sha256=" + ("0" * 64)])
def test_sandbox_receive_rejects_unsigned_and_forged_callbacks(
    app,
    client,
    signature,
):
    with app.app_context():
        _action, payload = _pending_delivery()
        body, headers = _signed_body(payload)
        if signature is None:
            headers.pop(SIGNATURE_HEADER)
        else:
            headers[SIGNATURE_HEADER] = signature

        response = client.post(
            "/api/v1/sandbox/receive",
            data=body,
            headers=headers,
        )

        assert response.status_code == 401
        assert SandboxReceipt.query.count() == 0


def test_sandbox_receive_derives_identity_and_binds_duplicate_payload(app, client):
    with app.app_context():
        action, payload = _pending_delivery()
        body, headers = _signed_body(payload)

        first = client.post("/api/v1/sandbox/receive", data=body, headers=headers)
        duplicate = client.post(
            "/api/v1/sandbox/receive",
            data=body,
            headers=headers,
        )
        forged_payload = {
            **payload,
            "user_id": action.user_id + 1,
            "action_data": {"message": "Substituted payload"},
        }
        forged_body, forged_headers = _signed_body(forged_payload)
        mismatch = client.post(
            "/api/v1/sandbox/receive",
            data=forged_body,
            headers=forged_headers,
        )

        assert first.status_code == duplicate.status_code == 200
        assert first.json["receipt_id"] == duplicate.json["receipt_id"]
        assert mismatch.status_code == 409
        receipt = SandboxReceipt.query.one()
        assert receipt.action_id == action.id
        assert receipt.user_id == action.user_id
        assert receipt.action_type == action.action_type
        assert receipt.payload == payload


def test_sandbox_receive_redacts_persistence_errors(
    app,
    client,
    monkeypatch,
    caplog,
):
    with app.app_context():
        _action, payload = _pending_delivery()
        body, headers = _signed_body(payload)
        private_detail = "private-founder-sandbox-payload"

        def fail_commit():
            raise RuntimeError(private_detail)

        monkeypatch.setattr(db.session(), "commit", fail_commit)
        caplog.set_level("ERROR", logger="src.routes.sandbox")

        response = client.post(
            "/api/v1/sandbox/receive",
            data=body,
            headers=headers,
        )

        assert response.status_code == 503
        assert response.get_json()["error"] == (
            "Sandbox receipt could not be recorded"
        )
        assert private_detail not in response.get_data(as_text=True)
        assert private_detail not in caplog.text
        assert "RuntimeError" in caplog.text


def test_sandbox_dispatch_fails_closed_without_signing_secret(monkeypatch):
    monkeypatch.delenv("SANDBOX_WEBHOOK_SECRET", raising=False)

    with pytest.raises(SandboxSigningConfigurationError):
        SandboxWebhookExecutor()


def test_sandbox_enabled_startup_fails_without_signing_secret():
    backend_root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env.update({
        "ENABLE_TEST_HELPERS": "true",
        "FLASK_ENV": "testing",
        "SANDBOX_EXECUTOR_ENABLED": "false",
    })
    env.pop("SANDBOX_WEBHOOK_SECRET", None)

    result = subprocess.run(
        [sys.executable, "-c", "import src.main"],
        cwd=backend_root,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode != 0
    assert "SANDBOX_WEBHOOK_SECRET must contain at least 32 bytes" in (
        result.stdout + result.stderr
    )
