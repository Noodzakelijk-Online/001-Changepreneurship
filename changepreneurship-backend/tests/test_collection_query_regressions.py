from datetime import datetime, timedelta

from sqlalchemy import event

from src.models.assessment import Assessment, AssessmentResponse, User, UserSession, db
from src.models.credits import CreditLedgerEntry
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.market_research import CompetitorEntry
from src.models.venture_record import VentureRecord
from src.models.workspace import Workspace, WorkspaceMembership
from src.services import credit_service


def _user(name):
    user = User(
        username=name,
        email=f"{name}@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    token = f"{name}-token"
    db.session.add(
        UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        )
    )
    return user, {"Authorization": f"Bearer {token}"}


def _captured_selects(app, request_call):
    statements = []

    def capture(_connection, _cursor, statement, _parameters, _context, _many):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(" ".join(statement.lower().split()))

    with app.app_context():
        engine = db.engine
        db.session.remove()
        event.listen(engine, "before_cursor_execute", capture)
        try:
            response = request_call()
        finally:
            event.remove(engine, "before_cursor_execute", capture)
    return response, statements


def test_credit_history_clamps_negative_limit_and_breaks_timestamp_ties_by_id(app, client):
    with app.app_context():
        user, headers = _user("bounded-credit-history")
        db.session.commit()
        for index in range(3):
            allowed, _receipt = credit_service.charge(
                user_id=user.id,
                action_type=f"history-{index}",
                category="AI_REASONING",
                actual_cost_eur=0,
            )
            assert allowed
        entries = CreditLedgerEntry.query.filter_by(user_id=user.id).all()
        tied_at = datetime(2026, 1, 1)
        for entry in entries:
            entry.created_at = tied_at
        db.session.commit()
        user_id = user.id
        expected_id = max(entry.id for entry in entries)

    response = client.get(
        "/api/v1/credits/history?limit=-1",
        headers=headers,
    )

    assert response.status_code == 200
    assert [entry["id"] for entry in response.json["entries"]] == [expected_id]
    with app.app_context():
        assert [entry["id"] for entry in credit_service.get_history(user_id, limit=-5)] == [
            expected_id
        ]


def test_workspace_pages_are_stable_and_eager_load_related_rows(app, client):
    tied_at = datetime(2026, 1, 1)
    with app.app_context():
        owner, headers = _user("workspace-page-owner")
        workspaces = []
        memberships = []
        for index in range(3):
            workspace = Workspace(
                name=f"Workspace {index}",
                owner_id=owner.id,
                created_at=tied_at,
            )
            db.session.add(workspace)
            db.session.flush()
            membership = WorkspaceMembership(
                workspace_id=workspace.id,
                user_id=owner.id,
                role="owner",
                created_at=tied_at,
            )
            db.session.add(membership)
            db.session.flush()
            workspaces.append(workspace)
            memberships.append(membership)

        member_rows = [memberships[0]]
        for index in range(2):
            member, _member_headers = _user(f"workspace-page-member-{index}")
            membership = WorkspaceMembership(
                workspace_id=workspaces[0].id,
                user_id=member.id,
                role="member",
                created_at=tied_at,
            )
            db.session.add(membership)
            db.session.flush()
            member_rows.append(membership)
        db.session.commit()

        expected_workspace_ids = [
            membership.workspace_id
            for membership in sorted(memberships, key=lambda value: value.id, reverse=True)[:2]
        ]
        expected_member_ids = [
            membership.id
            for membership in sorted(member_rows, key=lambda value: value.id)[:2]
        ]
        workspace_id = workspaces[0].id

    response, statements = _captured_selects(
        app,
        lambda: client.get(
            "/api/v1/workspaces?per_page=2",
            headers=headers,
        ),
    )
    assert response.status_code == 200
    assert [workspace["id"] for workspace in response.json["workspaces"]] == expected_workspace_ids
    assert any("join workspace" in statement for statement in statements)
    assert not any(
        "from workspace where workspace.id =" in statement
        for statement in statements
    )

    response, statements = _captured_selects(
        app,
        lambda: client.get(
            f"/api/v1/workspaces/{workspace_id}/members?per_page=2",
            headers=headers,
        ),
    )
    assert response.status_code == 200
    assert [member["id"] for member in response.json["members"]] == expected_member_ids
    assert any("join user" in statement for statement in statements)
    assert sum(
        "from user where user.id =" in statement
        for statement in statements
    ) <= 1


def test_phase3_collections_are_active_venture_scoped_paginated_and_stable(app, client):
    tied_at = datetime(2026, 1, 1)
    with app.app_context():
        user, headers = _user("phase3-collection-owner")
        old_venture = VentureRecord(user_id=user.id, version=1, is_active=False)
        active_venture = VentureRecord(user_id=user.id, version=2, is_active=True)
        db.session.add_all([old_venture, active_venture])
        db.session.flush()

        old_evidence = EvidenceLedgerEntry(
            user_id=user.id,
            venture_id=old_venture.id,
            evidence_type="survey",
            strength="DIRECT",
            description="Old venture evidence",
            created_at=tied_at,
        )
        old_competitor = CompetitorEntry(
            user_id=user.id,
            venture_id=old_venture.id,
            name="Old venture competitor",
            created_at=tied_at,
        )
        db.session.add_all([old_evidence, old_competitor])

        active_evidence = []
        active_competitors = []
        for index in range(3):
            evidence = EvidenceLedgerEntry(
                user_id=user.id,
                venture_id=active_venture.id,
                evidence_type="survey",
                strength="DIRECT",
                description=f"Active evidence {index}",
                created_at=tied_at,
            )
            competitor = CompetitorEntry(
                user_id=user.id,
                venture_id=active_venture.id,
                name=f"Active competitor {index}",
                created_at=tied_at,
            )
            db.session.add_all([evidence, competitor])
            db.session.flush()
            active_evidence.append(evidence)
            active_competitors.append(competitor)
        db.session.commit()

        evidence_ids = sorted(
            (entry.id for entry in active_evidence),
            reverse=True,
        )
        competitor_ids = sorted(entry.id for entry in active_competitors)
        old_evidence_id = old_evidence.id
        old_competitor_id = old_competitor.id

    evidence = client.get(
        "/api/v1/phase3/evidence?per_page=2",
        headers=headers,
    )
    assert evidence.status_code == 200
    assert [entry["id"] for entry in evidence.json["evidence"]] == evidence_ids[:2]
    assert evidence.json["count"] == 3
    assert evidence.json["pages"] == 2
    assert old_evidence_id not in [entry["id"] for entry in evidence.json["evidence"]]

    final_page = client.get(
        "/api/v1/phase3/evidence?page=99&per_page=2",
        headers=headers,
    )
    assert final_page.json["page"] == 2
    assert [entry["id"] for entry in final_page.json["evidence"]] == evidence_ids[2:]

    competitors = client.get(
        "/api/v1/phase3/competitors?per_page=2",
        headers=headers,
    )
    assert competitors.status_code == 200
    assert [entry["id"] for entry in competitors.json["competitors"]] == competitor_ids[:2]
    assert competitors.json["count"] == 3
    assert old_competitor_id not in [
        entry["id"] for entry in competitors.json["competitors"]
    ]


def test_progress_history_caps_range_and_aggregates_only_the_owner(app, client):
    now = datetime.utcnow()
    with app.app_context():
        user, headers = _user("bounded-progress-owner")
        other, _other_headers = _user("bounded-progress-other")
        assessment = Assessment(
            user_id=user.id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
            is_completed=True,
            completed_at=now - timedelta(days=2),
        )
        old_assessment = Assessment(
            user_id=user.id,
            phase_id="idea_discovery",
            phase_name="Idea Discovery",
        )
        other_assessment = Assessment(
            user_id=other.id,
            phase_id="self_discovery",
            phase_name="Self Discovery",
        )
        db.session.add_all([assessment, old_assessment, other_assessment])
        db.session.flush()

        recent_at = now - timedelta(hours=12)
        rows = [
            AssessmentResponse(
                assessment_id=assessment.id,
                section_id="general",
                question_id=f"recent-{index}",
                question_text="Recent",
                response_type="text",
                response_value="yes",
                updated_at=recent_at,
            )
            for index in range(2)
        ]
        rows.extend([
            AssessmentResponse(
                assessment_id=old_assessment.id,
                section_id="general",
                question_id="too-old",
                question_text="Old",
                response_type="text",
                response_value="yes",
                updated_at=now - timedelta(days=400),
            ),
            AssessmentResponse(
                assessment_id=other_assessment.id,
                section_id="general",
                question_id="other-owner",
                question_text="Other",
                response_type="text",
                response_value="yes",
                updated_at=recent_at,
            ),
        ])
        db.session.add_all(rows)
        db.session.commit()
        completed_date = assessment.completed_at.date().isoformat()

    response = client.get(
        "/api/analytics/dashboard/progress-history?days=999999",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json["data"] == [
        {
            "date": completed_date,
            "responses_count": 0,
            "assessments_updated": 0,
            "phases_completed": 1,
        },
        {
            "date": recent_at.date().isoformat(),
            "responses_count": 2,
            "assessments_updated": 1,
            "phases_completed": 0,
        },
    ]
