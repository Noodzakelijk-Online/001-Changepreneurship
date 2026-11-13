"""Phase A startup-trust tests: operator boundary, email-verified credits, recovery, invite email, billing, GDPR."""

from __future__ import annotations

import re
import uuid

from src.models.assessment import User, UserSession, db
from src.models.credits import INTRODUCTORY_CREDITS, CreditAccount
from src.models.startup_growth import UserAuthToken
from src.services import credit_service
from src.services.data_privacy_service import DataPrivacyService
from src.services.platform_email_service import PlatformEmailService


def _register(client, username, email, *, accept_terms=True):
    return client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": "FounderPass123!",
            "accept_terms": accept_terms,
        },
    )


def _extract_token(text_body: str) -> str:
    match = re.search(r"token=([A-Za-z0-9_\-]+)", text_body)
    assert match is not None, f"No token found in email body: {text_body}"
    return match.group(1)


def test_operator_boundary_blocks_anonymous_and_non_operator_users_and_prod_self_heal(app, client):
    PlatformEmailService.clear_outbox()
    non_op = _register(client, "nonop_founder", "nonop@example.test")
    assert non_op.status_code == 201
    non_op_id = non_op.json["user"]["id"]
    non_op_token = non_op.json["session_token"]

    op = _register(client, "op_founder", "op@example.test")
    assert op.status_code == 201
    op_id = op.json["user"]["id"]
    op_token = op.json["session_token"]

    app.config["ENFORCE_OPERATOR_BOUNDARY_IN_TESTS"] = True
    app.config["OPERATOR_USER_IDS"] = {op_id}

    try:
        anon_resp = app.test_client().get("/api/v1/system/diagnostics/status")
        assert anon_resp.status_code == 401

        forbidden_resp = client.get(
            "/api/v1/system/diagnostics/status",
            headers={"Authorization": f"Bearer {non_op_token}"},
        )
        assert forbidden_resp.status_code == 403
        assert non_op.json["user"]["is_operator"] is False
        assert op_id != non_op_id

        allowed_resp = client.get(
            "/api/v1/system/diagnostics/status",
            headers={"Authorization": f"Bearer {op_token}"},
        )
        assert allowed_resp.status_code == 200
        assert allowed_resp.json["status"] == "ready"

        prev_env = app.config.get("FLASK_ENV")
        app.config["FLASK_ENV"] = "production"
        try:
            self_heal_resp = client.post(
                "/api/v1/system/diagnostics/run",
                headers={"Authorization": f"Bearer {op_token}"},
                json={"mode": "self_heal"},
            )
            assert self_heal_resp.status_code == 403
            assert "disabled in production" in self_heal_resp.json["error"].lower()
        finally:
            if prev_env is None:
                app.config.pop("FLASK_ENV", None)
            else:
                app.config["FLASK_ENV"] = prev_env
    finally:
        app.config.pop("ENFORCE_OPERATOR_BOUNDARY_IN_TESTS", None)
        app.config.pop("OPERATOR_USER_IDS", None)


def test_email_verification_gates_starter_credits_and_reconciles_cleanly(app, client):
    PlatformEmailService.clear_outbox()
    rejected = _register(client, "noterms_founder", "noterms@example.test", accept_terms=False)
    assert rejected.status_code == 400
    assert "terms" in rejected.json["error"].lower()

    app.config["REQUIRE_EMAIL_VERIFICATION_FOR_STARTER_CREDITS"] = True
    try:
        reg = _register(client, "verify_founder", "verify@example.test", accept_terms=True)
        assert reg.status_code == 201
        user_id = reg.json["user"]["id"]
        token_hdr = {"Authorization": f"Bearer {reg.json['session_token']}"}
        assert reg.json["user"]["email_verified"] is False

        with app.app_context():
            user = db.session.get(User, user_id)
            assert user.terms_accepted_at is not None
            account = credit_service.get_or_create_account(user_id)
            db.session.commit()
            assert account.balance == 0
            assert account.starter_credits_granted is False

        # Reconcile passes cleanly with 0 balance for unverified accounts
        unverified_reconcile = app.test_cli_runner().invoke(args=["reconcile-credits"])
        assert unverified_reconcile.exit_code == 0

        outbox = PlatformEmailService.get_outbox()
        assert len(outbox) == 1
        assert outbox[0]["category"] == "email_verification"
        assert outbox[0]["to_email"] == "verify@example.test"
        first_token = _extract_token(outbox[0]["text_body"])

        # Resending invalidates prior token and queues a fresh token
        resend = client.post("/api/auth/resend-verification", headers=token_hdr, json={})
        assert resend.status_code == 200
        assert resend.json["sent"] is True
        second_token = _extract_token(PlatformEmailService.get_outbox()[-1]["text_body"])
        assert second_token != first_token

        stale_verify = client.post("/api/auth/verify-email", json={"token": first_token})
        assert stale_verify.status_code == 400

        verified = client.post("/api/auth/verify-email", json={"token": second_token})
        assert verified.status_code == 200
        assert verified.json["email_verified"] is True
        assert verified.json["starter_credits_granted"] == 15
        assert verified.json["user"]["email_verified"] is True

        with app.app_context():
            account = db.session.get(CreditAccount, CreditAccount.query.filter_by(user_id=user_id).one().id)
            assert account.balance == INTRODUCTORY_CREDITS == 15
            assert account.starter_credits_granted is True

        # Token is single-use
        replay = client.post("/api/auth/verify-email", json={"token": second_token})
        assert replay.status_code == 400

        verified_reconcile = app.test_cli_runner().invoke(args=["reconcile-credits"])
        assert verified_reconcile.exit_code == 0
    finally:
        app.config.pop("REQUIRE_EMAIL_VERIFICATION_FOR_STARTER_CREDITS", None)


def test_password_recovery_revokes_active_sessions_and_token_is_single_use(app, client):
    PlatformEmailService.clear_outbox()
    reg = _register(client, "recover_founder", "recover@example.test")
    assert reg.status_code == 201
    old_session_token = reg.json["session_token"]
    user_id = reg.json["user"]["id"]

    # Non-enumerating 200 for unknown email without queuing email
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.test"})
    assert unknown.status_code == 200
    assert PlatformEmailService.get_outbox() == []

    known = client.post("/api/auth/forgot-password", json={"email": "recover@example.test"})
    assert known.status_code == 200
    outbox = PlatformEmailService.get_outbox()
    assert len(outbox) == 1
    assert outbox[0]["category"] == "password_reset"
    reset_token = _extract_token(outbox[0]["text_body"])

    reset_resp = client.post(
        "/api/auth/reset-password",
        json={"token": reset_token, "password": "NewFounderPass456!"},
    )
    assert reset_resp.status_code == 200

    # Prior session token must be invalidated
    verify_old = client.get("/api/auth/verify", headers={"Authorization": f"Bearer {old_session_token}"})
    assert verify_old.status_code == 401
    with app.app_context():
        active_sessions = UserSession.query.filter_by(user_id=user_id, is_active=True).count()
        assert active_sessions == 0

    # Single-use reset token cannot be reused
    reuse = client.post(
        "/api/auth/reset-password",
        json={"token": reset_token, "password": "AnotherPass789!"},
    )
    assert reuse.status_code == 400

    # Old password fails, new password works
    old_login = client.post("/api/auth/login", json={"username": "recover_founder", "password": "FounderPass123!"})
    assert old_login.status_code == 401
    new_login = client.post("/api/auth/login", json={"username": "recover_founder", "password": "NewFounderPass456!"})
    assert new_login.status_code == 200


def test_workspace_invite_queues_email_and_billing_and_gdpr_redaction_hold(app, client):
    PlatformEmailService.clear_outbox()
    reg = _register(client, "ws_owner", "wsowner@example.test")
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json['session_token']}"}
    user_id = reg.json["user"]["id"]

    ws = client.post("/api/v1/workspaces", headers=headers, json={"name": "Venture Team"})
    assert ws.status_code == 201
    ws_id = ws.json["workspace"]["id"]

    invite = client.post(
        f"/api/v1/workspaces/{ws_id}/members",
        headers=headers,
        json={"email": "cofounder@example.test", "role": "admin"},
    )
    assert invite.status_code == 202
    assert invite.json["email_sent"] is True
    assert invite.json["invitation_token"]

    outbox = PlatformEmailService.get_outbox()
    assert len(outbox) == 1
    assert outbox[0]["category"] == "workspace_invitation"
    assert outbox[0]["to_email"] == "cofounder@example.test"
    assert invite.json["invitation_token"] in outbox[0]["text_body"]

    # Usage billing payload reflects starter credits, min top-up, and iDEAL + Card
    usage = client.get("/api/v1/billing/usage", headers=headers)
    assert usage.status_code == 200
    assert usage.json["introductory_credits"] == 15
    assert usage.json["replenishment"]["minimum_credits"] == 100
    assert usage.json["supported_payment_methods"] == ["card", "ideal"]

    # GDPR export redacts UserAuthToken.token_hash if any auth tokens exist
    forgot = client.post("/api/auth/forgot-password", json={"email": "wsowner@example.test"})
    assert forgot.status_code == 200
    with app.app_context():
        exported = DataPrivacyService().export_user_data(user_id)
        tokens = exported["resources"]["user_auth_token"]
        assert len(tokens) == 1
        assert "token_hash" not in tokens[0]
        assert "token_hash" in tokens[0]["_redacted_fields"]

        deletion = DataPrivacyService().delete_account(user_id, str(uuid.uuid4()))
        assert deletion["is_complete"] is True
        assert UserAuthToken.query.filter_by(user_id=user_id).count() == 0
