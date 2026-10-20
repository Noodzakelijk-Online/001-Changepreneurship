from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.data_consent_log import DataConsentLog
from src.models.mvp_infrastructure import (
    ExternalConnection,
    PhaseGate,
    UserAction,
)
from src.models.mvp_logic import (
    ActionOutcome,
    BenchmarkEvent,
    CostEstimate,
    EvidenceRecord,
    UserFitAssessment,
)
from src.models.venture import Venture
from src.models.vos_records import AssumptionRecord


def _user(name, *, authenticated=False):
    user = User(
        username=name,
        email=f"{name}@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    if not authenticated:
        return user, None
    token = f"{name}-token"
    db.session.add(UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    return user, {"Authorization": f"Bearer {token}"}


def _assert_collection_page(
    client,
    headers,
    path,
    collection_key,
    expected_ids,
    *,
    pagination_key=None,
):
    def nested(payload, key):
        for part in key.split("."):
            payload = payload[part]
        return payload

    first = client.get(f"{path}?per_page=2", headers=headers)
    assert first.status_code == 200
    assert first.json["success"] is True
    first_collection = nested(first.json, collection_key)
    first_page = first.json[pagination_key] if pagination_key else first.json
    assert [row["id"] for row in first_collection] == expected_ids[:2]
    assert {
        key: first_page[key]
        for key in (
            "count",
            "page",
            "per_page",
            "pages",
            "has_next",
            "has_previous",
        )
    } == {
        "count": 3,
        "page": 1,
        "per_page": 2,
        "pages": 2,
        "has_next": True,
        "has_previous": False,
    }

    final = client.get(f"{path}?page=99&per_page=2", headers=headers)
    assert final.status_code == 200
    final_page = final.json[pagination_key] if pagination_key else final.json
    assert [row["id"] for row in nested(final.json, collection_key)] == expected_ids[2:]
    assert final_page["page"] == 2
    assert final_page["has_next"] is False
    assert final_page["has_previous"] is True

    capped = client.get(f"{path}?per_page=1000", headers=headers)
    assert capped.status_code == 200
    capped_page = capped.json[pagination_key] if pagination_key else capped.json
    assert capped_page["per_page"] == 100
    assert [row["id"] for row in nested(capped.json, collection_key)] == expected_ids


def test_mvp_infrastructure_collections_are_owner_scoped_bounded_and_stable(
    app, client
):
    tied_at = datetime(2026, 1, 1)
    with app.app_context():
        owner, headers = _user("legacy-infrastructure-owner", authenticated=True)
        other, _ = _user("legacy-infrastructure-other")

        ventures = [
            Venture(
                user_id=owner.id,
                venture_name=f"Venture {index}",
                created_at=tied_at,
            )
            for index in range(3)
        ]
        gates = [
            PhaseGate(
                user_id=owner.id,
                phase_id=f"phase-{index}",
                created_at=tied_at,
            )
            for index in range(3)
        ]
        actions = [
            UserAction(
                user_id=owner.id,
                action_type="manual",
                title=f"Action {index}",
                created_at=tied_at,
            )
            for index in range(3)
        ]
        connections = [
            ExternalConnection(
                user_id=owner.id,
                platform=f"platform-{index}",
                created_at=tied_at,
            )
            for index in range(3)
        ]
        consent_logs = [
            DataConsentLog(
                user_id=owner.id,
                data_category=f"category-{index}",
                consent_given=True,
                consented_at=tied_at,
            )
            for index in range(3)
        ]
        db.session.add_all(
            ventures + gates + actions + connections + consent_logs
        )
        db.session.add_all([
            Venture(
                user_id=other.id,
                venture_name="Other venture",
                created_at=tied_at,
            ),
            PhaseGate(
                user_id=other.id,
                phase_id="other-phase",
                created_at=tied_at,
            ),
            UserAction(
                user_id=other.id,
                action_type="manual",
                title="Other action",
                created_at=tied_at,
            ),
            ExternalConnection(
                user_id=other.id,
                platform="other-platform",
                created_at=tied_at,
            ),
            DataConsentLog(
                user_id=other.id,
                data_category="other-category",
                consent_given=True,
                consented_at=tied_at,
            ),
        ])
        db.session.commit()

        routes = [
            (
                "/api/mvp/ventures",
                "ventures",
                sorted((row.id for row in ventures), reverse=True),
            ),
            (
                "/api/mvp/phase-gates",
                "phase_gates",
                sorted((row.id for row in gates), reverse=True),
            ),
            (
                "/api/mvp/actions",
                "legacy_history.actions",
                sorted((row.id for row in actions), reverse=True),
                "legacy_history",
            ),
            (
                "/api/mvp/external-connections",
                "external_connections",
                sorted((row.id for row in connections), reverse=True),
            ),
            (
                "/api/mvp/consent",
                "consent_logs",
                sorted((row.id for row in consent_logs), reverse=True),
            ),
        ]

    for route in routes:
        path, collection_key, expected_ids, *pagination = route
        _assert_collection_page(
            client,
            headers,
            path,
            collection_key,
            expected_ids,
            pagination_key=pagination[0] if pagination else None,
        )


def test_mvp_logic_collections_are_owner_scoped_bounded_and_stable(app, client):
    tied_at = datetime(2026, 1, 1)
    with app.app_context():
        owner, headers = _user("legacy-logic-owner", authenticated=True)
        other, _ = _user("legacy-logic-other")
        action = UserAction(
            user_id=owner.id,
            action_type="manual",
            title="Owner action",
        )
        other_action = UserAction(
            user_id=other.id,
            action_type="manual",
            title="Other action",
        )
        db.session.add_all([action, other_action])
        db.session.flush()

        evidence = [
            EvidenceRecord(
                user_id=owner.id,
                claim=f"Evidence {index}",
                created_at=tied_at,
            )
            for index in range(3)
        ]
        assumptions = [
            AssumptionRecord(
                user_id=owner.id,
                assumption_text=f"Assumption {index}",
                created_at=tied_at,
            )
            for index in range(3)
        ]
        user_fit = [
            UserFitAssessment(
                user_id=owner.id,
                created_at=tied_at,
            )
            for _index in range(3)
        ]
        outcomes = [
            ActionOutcome(
                action_id=action.id,
                user_id=owner.id,
                created_at=tied_at,
            )
            for _index in range(3)
        ]
        benchmark_events = [
            BenchmarkEvent(
                user_id=owner.id,
                event_type=f"event-{index}",
                created_at=tied_at,
            )
            for index in range(3)
        ]
        cost_estimates = [
            CostEstimate(
                user_id=owner.id,
                created_at=tied_at,
            )
            for _index in range(3)
        ]
        db.session.add_all(
            evidence
            + assumptions
            + user_fit
            + outcomes
            + benchmark_events
            + cost_estimates
        )
        db.session.add_all([
            EvidenceRecord(
                user_id=other.id,
                claim="Other evidence",
                created_at=tied_at,
            ),
            AssumptionRecord(
                user_id=other.id,
                assumption_text="Other assumption",
                created_at=tied_at,
            ),
            UserFitAssessment(user_id=other.id, created_at=tied_at),
            ActionOutcome(
                action_id=other_action.id,
                user_id=other.id,
                created_at=tied_at,
            ),
            BenchmarkEvent(
                user_id=other.id,
                event_type="other-event",
                created_at=tied_at,
            ),
            CostEstimate(user_id=other.id, created_at=tied_at),
        ])
        db.session.commit()

        routes = [
            (
                "/api/mvp/logic/evidence",
                "evidence",
                sorted((row.id for row in evidence), reverse=True),
            ),
            (
                "/api/mvp/logic/assumptions",
                "assumptions",
                sorted((row.id for row in assumptions), reverse=True),
            ),
            (
                "/api/mvp/logic/user-fit",
                "user_fit_assessments",
                sorted((row.id for row in user_fit), reverse=True),
            ),
            (
                f"/api/mvp/logic/actions/{action.id}/outcomes",
                "outcomes",
                sorted((row.id for row in outcomes), reverse=True),
            ),
            (
                "/api/mvp/logic/benchmark-events",
                "benchmark_events",
                sorted((row.id for row in benchmark_events), reverse=True),
            ),
            (
                "/api/mvp/logic/cost-estimates",
                "cost_estimates",
                sorted((row.id for row in cost_estimates), reverse=True),
            ),
        ]

    for path, collection_key, expected_ids in routes:
        _assert_collection_page(
            client, headers, path, collection_key, expected_ids
        )


def test_mvp_collection_helpers_enforce_defaults_and_hard_maximum(app, client):
    tied_at = datetime(2026, 1, 1)
    with app.app_context():
        owner, headers = _user("legacy-pagination-bounds", authenticated=True)
        ventures = [
            Venture(
                user_id=owner.id,
                venture_name=f"Venture {index}",
                created_at=tied_at,
            )
            for index in range(101)
        ]
        evidence = [
            EvidenceRecord(
                user_id=owner.id,
                claim=f"Evidence {index}",
                created_at=tied_at,
            )
            for index in range(101)
        ]
        db.session.add_all(ventures + evidence)
        db.session.commit()

    for path, collection_key in (
        ("/api/mvp/ventures", "ventures"),
        ("/api/mvp/logic/evidence", "evidence"),
    ):
        fallback = client.get(
            f"{path}?page=invalid&per_page=invalid",
            headers=headers,
        )
        assert fallback.status_code == 200
        assert fallback.json["page"] == 1
        assert fallback.json["per_page"] == 20
        assert len(fallback.json[collection_key]) == 20

        clamped = client.get(
            f"{path}?page=-10&per_page=-10",
            headers=headers,
        )
        assert clamped.status_code == 200
        assert clamped.json["page"] == 1
        assert clamped.json["per_page"] == 1
        assert len(clamped.json[collection_key]) == 1

        capped = client.get(f"{path}?per_page=1000", headers=headers)
        assert capped.status_code == 200
        assert capped.json["count"] == 101
        assert capped.json["per_page"] == 100
        assert capped.json["pages"] == 2
        assert capped.json["has_next"] is True
        assert len(capped.json[collection_key]) == 100
