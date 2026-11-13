"""Phase C tests: customer validation micro-surveys, 0-credit notes extractor, deliverable share links, funnel metrics."""

from __future__ import annotations

from src.models.assessment import db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.founder_profile import FounderReadinessProfile
from src.models.vos_records import AssumptionRecord
from src.services.credit_service import get_balance
from src.services.platform_email_service import PlatformEmailService


def _register(client, username: str, email: str):
    return client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": "FounderPass123!",
            "accept_terms": True,
        },
    )


def test_validation_survey_public_response_records_evidence_and_transitions_assumption(app, client):
    PlatformEmailService.clear_outbox()
    reg = _register(client, "survey_founder", "survey@example.test")
    assert reg.status_code == 201
    user_id = reg.json["user"]["id"]
    headers = {"Authorization": f"Bearer {reg.json['session_token']}"}

    with app.app_context():
        assumption = AssumptionRecord(
            user_id=user_id,
            assumption_text="Agencies spend 5+ hours/week reconciling invoices manually.",
            assumption_type="HYPOTHESIS",
            status="UNTESTED",
            provenance="USER",
            evidence_ids=[],
        )
        db.session.add(assumption)
        db.session.commit()
        assumption_id = assumption.id

    create_res = client.post(
        "/api/v1/validation-surveys",
        headers=headers,
        json={
            "title": "Invoice Reconciliation Pain Check",
            "problem_prompt": "How painful is weekly invoice reconciliation for your team?",
            "target_segment": "Independent design agencies",
            "assumption_id": assumption_id,
        },
    )
    assert create_res.status_code == 201
    survey = create_res.json["survey"]
    slug = survey["slug"]
    assert survey["is_active"] is True

    anon_client = app.test_client()
    public_get = anon_client.get(f"/api/v1/public/validation-surveys/{slug}")
    assert public_get.status_code == 200
    assert public_get.json["survey"]["title"] == "Invoice Reconciliation Pain Check"
    assert "user_id" not in public_get.json["survey"]

    submit_res = anon_client.post(
        f"/api/v1/public/validation-surveys/{slug}/respond",
        json={
            "pain_severity": 5,
            "problem_frequency": "weekly",
            "current_workaround": "Manual spreadsheets and emails",
            "open_feedback": "We lose Friday afternoons chasing missing PDF receipts.",
            "would_try_solution": True,
        },
    )
    assert submit_res.status_code == 201
    assert submit_res.json == {"submitted": True, "evidence_recorded": True}

    with app.app_context():
        evidence = EvidenceLedgerEntry.query.filter_by(user_id=user_id).first()
        assert evidence is not None
        assert evidence.evidence_type == "survey"
        assert evidence.strength == "DIRECT"
        assert evidence.externally_validated is False
        assert evidence.validated_by is None

        refreshed = db.session.get(AssumptionRecord, assumption_id)
        assert refreshed.provenance == "EVIDENCE"
        assert refreshed.assumption_type == "WEAK_SIGNAL"
        assert refreshed.status == "TESTED"
        assert evidence.id in (refreshed.evidence_ids or [])

    list_res = client.get("/api/v1/validation-surveys", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json["surveys"][0]["response_count"] == 1
    assert len(list_res.json["surveys"][0]["recent_responses"]) == 1

    pause_res = client.patch(
        f"/api/v1/validation-surveys/{survey['id']}",
        headers=headers,
        json={"is_active": False},
    )
    assert pause_res.status_code == 200
    assert pause_res.json["survey"]["is_active"] is False

    assert anon_client.get(f"/api/v1/public/validation-surveys/{slug}").status_code == 404
    assert (
        anon_client.post(
            f"/api/v1/public/validation-surveys/{slug}/respond",
            json={
                "pain_severity": 3,
                "problem_frequency": "monthly",
                "open_feedback": "Paused survey test payload",
                "would_try_solution": False,
            },
        ).status_code
        == 404
    )


def test_zero_credit_interview_notes_extractor_preview_and_persist(app, client):
    PlatformEmailService.clear_outbox()
    reg = _register(client, "notes_founder", "notes@example.test")
    assert reg.status_code == 201
    user_id = reg.json["user"]["id"]
    headers = {"Authorization": f"Bearer {reg.json['session_token']}"}

    with app.app_context():
        balance_before = get_balance(user_id)

    notes_text = (
        "- Customer paid €400 invoice last month for an external contractor workaround.\n"
        "- Spends 6 hours every week manually copying order rows in Excel.\n"
        "- Ready to run a 2-week pilot on Monday."
    )

    preview_res = client.post(
        "/api/v1/evidence/extract-notes",
        headers=headers,
        json={"raw_notes": notes_text, "phase": 3, "persist": False},
    )
    assert preview_res.status_code == 200
    assert preview_res.json["credits_charged"] == 0
    assert len(preview_res.json["items"]) == 3
    assert len(preview_res.json["persisted_entries"]) == 0

    with app.app_context():
        assert EvidenceLedgerEntry.query.filter_by(user_id=user_id).count() == 0
        assert get_balance(user_id) == balance_before

    persist_res = client.post(
        "/api/v1/evidence/extract-notes",
        headers=headers,
        json={"raw_notes": notes_text, "phase": 3, "persist": True},
    )
    assert persist_res.status_code == 200
    assert persist_res.json["credits_charged"] == 0
    assert len(persist_res.json["persisted_entries"]) == 3

    with app.app_context():
        entries = EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
        assert len(entries) == 3
        assert all(e.externally_validated is False and e.validated_by is None for e in entries)
        assert get_balance(user_id) == balance_before


def test_deliverable_share_link_lifecycle_and_revocation(app, client):
    PlatformEmailService.clear_outbox()
    reg = _register(client, "share_founder", "share@example.test")
    assert reg.status_code == 201
    user_id = reg.json["user"]["id"]
    headers = {"Authorization": f"Bearer {reg.json['session_token']}"}

    with app.app_context():
        profile = FounderReadinessProfile(
            user_id=user_id,
            is_latest=True,
            financial_readiness_score=80,
            financial_readiness_level=0,
            recommended_route="CONTINUE",
            deliverable_status="APPROVED",
        )
        db.session.add(profile)
        db.session.commit()

    create_res = client.post(
        "/api/v1/deliverables/phase_1/share-links",
        headers=headers,
        json={"expires_in_days": 14},
    )
    assert create_res.status_code == 201
    share_link = create_res.json["share_link"]
    share_path = share_link["share_path"]
    assert share_path.startswith("/share/")
    raw_token = share_path.removeprefix("/share/")

    anon_client = app.test_client()
    pub_res = anon_client.get(f"/api/v1/public/shared-deliverables/{raw_token}")
    assert pub_res.status_code == 200
    shared_payload = pub_res.json["shared_deliverable"]
    assert shared_payload["view_count"] == 1
    assert shared_payload["title"] == "Founder Readiness Profile"
    assert len(shared_payload["snapshot"]["fields"]) > 0

    list_res = client.get("/api/v1/deliverables/share-links", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json["share_links"][0]["view_count"] == 1

    revoke_res = client.delete(
        f"/api/v1/deliverables/share-links/{share_link['id']}",
        headers=headers,
    )
    assert revoke_res.status_code == 200
    assert revoke_res.json["revoked"] is True

    assert anon_client.get(f"/api/v1/public/shared-deliverables/{raw_token}").status_code == 404


def test_public_funnel_event_and_operator_funnel_metrics(app, client):
    PlatformEmailService.clear_outbox()
    anon_client = app.test_client()
    assert anon_client.post(
        "/api/v1/public/funnel-event",
        json={"event_name": "landing_view", "locale": "nl"},
    ).status_code == 202
    assert anon_client.post(
        "/api/v1/public/funnel-event",
        json={"event_name": "landing_view", "locale": "nl"},
    ).status_code == 202
    assert anon_client.post(
        "/api/v1/public/funnel-event",
        json={"event_name": "snapshot_preview_completed", "locale": "en"},
    ).status_code == 202
    assert anon_client.post(
        "/api/v1/public/funnel-event",
        json={"event_name": "not_a_valid_event", "locale": "en"},
    ).status_code == 400

    non_op = _register(client, "funnel_nonop", "funnel_nonop@example.test")
    assert non_op.status_code == 201
    non_op_hdr = {"Authorization": f"Bearer {non_op.json['session_token']}"}

    op = _register(client, "funnel_op", "funnel_op@example.test")
    assert op.status_code == 201
    op_id = op.json["user"]["id"]
    op_hdr = {"Authorization": f"Bearer {op.json['session_token']}"}

    app.config["ENFORCE_OPERATOR_BOUNDARY_IN_TESTS"] = True
    app.config["OPERATOR_USER_IDS"] = {op_id}
    try:
        assert client.get("/api/v1/system/funnel-metrics", headers=non_op_hdr).status_code == 403
        metrics_res = client.get("/api/v1/system/funnel-metrics", headers=op_hdr)
        assert metrics_res.status_code == 200
        assert metrics_res.json["totals"]["landing_view"] >= 2
        assert metrics_res.json["totals"]["snapshot_preview_completed"] >= 1
    finally:
        app.config.pop("ENFORCE_OPERATOR_BOUNDARY_IN_TESTS", None)
        app.config.pop("OPERATOR_USER_IDS", None)
