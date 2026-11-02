from datetime import datetime
from types import SimpleNamespace
from uuid import uuid4

from src.models.assessment import Assessment, User, db
from src.models.data_consent_log import CATEGORY_OUTCOME_AGGREGATE, DataConsentLog
from src.models.founder_profile import FounderReadinessProfile
from src.models.mvp_infrastructure import UserAction as MVPUserAction
from src.models.mvp_metrics import HardBlockerMetric, PreventedHarmRecord
from src.models.venture_outcomes import ExitSnapshotRecord, FollowUpRecord, OutcomeFollowUpResponse
from src.services.longitudinal_outcome_metrics import LongitudinalOutcomeMetricsService


def _user(name):
    user = User(
        username=f"{name}_{uuid4().hex[:8]}",
        email=f"{name}_{uuid4().hex}@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    return user


def _grant_aggregate(user):
    db.session.add(DataConsentLog(
        user_id=user.id,
        data_category=CATEGORY_OUTCOME_AGGREGATE,
        consent_given=True,
        consent_text_version="v1.0",
        legal_basis="CONSENT",
    ))


def _make_eligible(user):
    db.session.add(Assessment(
        user_id=user.id,
        phase_id="self_discovery",
        phase_name="Self discovery",
        is_completed=True,
        progress_percentage=100,
    ))
    db.session.add(FounderReadinessProfile(
        user_id=user.id,
        version=1,
        is_latest=True,
        recommended_route="CONTINUE",
        overall_readiness_level=2,
    ))


def test_longitudinal_kpis_report_consent_coverage_unknowns_and_sources(app):
    with app.app_context():
        responder = _user("kpi_responder")
        unknown = _user("kpi_unknown")
        revoked = _user("kpi_revoked")
        for user in (responder, unknown, revoked):
            _make_eligible(user)
            _grant_aggregate(user)
        db.session.add(DataConsentLog(
            user_id=revoked.id,
            data_category=CATEGORY_OUTCOME_AGGREGATE,
            consent_given=False,
            consent_text_version="v1.0",
            legal_basis="CONSENT",
        ))

        snapshot = ExitSnapshotRecord(
            user_id=responder.id,
            last_active_phase=2,
            outcome_status="ACTIVE",
            activation_level=2,
            eligible_for_activation=True,
            source_kind="SELF_REPORTED",
            survey_version="outcome-v1",
            recorded_at=datetime.utcnow(),
        )
        db.session.add(snapshot)
        db.session.flush()
        checkpoint = FollowUpRecord(
            user_id=responder.id,
            exit_snapshot_id=snapshot.id,
            checkpoint="30D",
            scheduled_for=datetime.utcnow(),
            status="COMPLETED",
        )
        db.session.add(checkpoint)
        db.session.flush()
        db.session.add(OutcomeFollowUpResponse(
            user_id=responder.id,
            follow_up_id=checkpoint.id,
            source_kind="SELF_REPORTED",
            first_external_commitment=True,
            survey_version="outcome-v1",
        ))
        unknown_snapshot = ExitSnapshotRecord(
            user_id=unknown.id,
            outcome_status="UNKNOWN",
            eligible_for_activation=True,
            source_kind="SELF_REPORTED",
            survey_version="outcome-v1",
            recorded_at=datetime.utcnow(),
        )
        db.session.add(unknown_snapshot)
        db.session.flush()
        unknown_checkpoint = FollowUpRecord(
            user_id=unknown.id,
            exit_snapshot_id=unknown_snapshot.id,
            checkpoint="30D",
            scheduled_for=datetime.utcnow(),
            status="COMPLETED",
        )
        db.session.add(unknown_checkpoint)
        db.session.flush()
        db.session.add(OutcomeFollowUpResponse(
            user_id=unknown.id,
            follow_up_id=unknown_checkpoint.id,
            source_kind="SELF_REPORTED",
            venture_status="ACTIVE",
            survey_version="outcome-v1",
        ))

        warning_a = HardBlockerMetric(
            user_id=responder.id,
            blocker_type="serious_financial_risk",
            controlled_by_platform=True,
            blocked_action_type="unsafe_loan",
            user_reported_external_proceeded=False,
        )
        warning_b = HardBlockerMetric(
            user_id=responder.id,
            blocker_type="serious_financial_risk",
            controlled_by_platform=True,
            blocked_action_type="premature_spend",
            user_reported_external_proceeded=False,
        )
        db.session.add_all([warning_a, warning_b])
        action = MVPUserAction(
            user_id=responder.id,
            action_type="safer_alternative",
            title="Complete low-cost validation",
            status="executed",
            executed_at=datetime.utcnow(),
            proposed_content="{}",
        )
        db.session.add(action)
        db.session.flush()
        db.session.add(PreventedHarmRecord(
            user_id=responder.id,
            warning_id=warning_a.id,
            safer_action_id=action.id,
            source_kind="SELF_REPORTED",
        ))
        db.session.commit()

        result = LongitudinalOutcomeMetricsService().calculate()
        activation = result["activation_rate"]
        assert activation["available"] is False
        assert activation["suppressed"] is True
        assert "eligible_consented_users" not in activation
        harm = result["prevented_harm_rate"]
        assert harm["available"] is False
        assert harm["suppressed"] is True
        assert "serious_warnings" not in harm


def test_longitudinal_kpis_calculate_only_when_every_sensitive_cell_is_large_enough(app):
    with app.app_context():
        positive = []
        negative = []
        for index in range(30):
            owner = _user(f"kpi_large_{index}")
            _make_eligible(owner)
            _grant_aggregate(owner)
            if index < 10:
                positive.append(owner)
                snapshot = ExitSnapshotRecord(
                    user_id=owner.id,
                    outcome_status="ACTIVE",
                    activation_level=4,
                    source_kind="SELF_REPORTED" if index < 5 else "PLATFORM_EVENT",
                    survey_version="outcome-v1",
                )
                db.session.add(snapshot)
            elif index < 20:
                negative.append(owner)
                db.session.add(ExitSnapshotRecord(
                    user_id=owner.id,
                    outcome_status="ACTIVE",
                    activation_level=2,
                    source_kind="SELF_REPORTED",
                    survey_version="outcome-v1",
                ))
            else:
                continue

        for owner in positive + negative:
            warning = HardBlockerMetric(
                user_id=owner.id,
                blocker_type="serious_financial_risk",
                controlled_by_platform=True,
                blocked_action_type="unsafe_loan",
                user_reported_external_proceeded=False,
            )
            db.session.add(warning)
            if owner in positive:
                action = MVPUserAction(
                    user_id=owner.id,
                    action_type="safer_alternative",
                    title="Complete low-cost validation",
                    status="executed",
                    executed_at=datetime.utcnow(),
                    proposed_content="{}",
                )
                db.session.add(action)
                db.session.flush()
                db.session.add(PreventedHarmRecord(
                    user_id=owner.id,
                    warning_id=warning.id,
                    safer_action_id=action.id,
                    source_kind="SELF_REPORTED",
                ))
        db.session.commit()

        result = LongitudinalOutcomeMetricsService().calculate()

        activation = result["activation_rate"]
        assert activation["available"] is True
        assert activation["eligible_consented_users"] == 30
        assert activation["users_with_outcome_observed"] == 20
        assert activation["users_unknown"] == 10
        assert activation["users_level_4_or_higher"] == 10
        assert activation["rate_among_observed"] == 0.5
        assert round(activation["lower_bound"], 4) == 0.3333
        assert round(activation["upper_bound"], 4) == 0.6667
        assert "self_reported_level_4_or_higher" not in activation

        harm = result["prevented_harm_rate"]
        assert harm["available"] is True
        assert harm["serious_warnings"] == 20
        assert harm["linked_completed_alternatives"] == 10
        assert harm["rate"] == 0.5
        assert "self_reported" not in harm
        assert "platform_observed" not in harm


def test_prevented_harm_capture_requires_owner_warning_and_completed_action(app, client, monkeypatch):
    with app.app_context():
        owner = _user("harm_owner")
        other = _user("harm_other")
        _grant_aggregate(owner)
        warning = HardBlockerMetric(
            user_id=owner.id,
            blocker_type="serious_risk",
            controlled_by_platform=True,
            blocked_action_type="unsafe_action",
            user_reported_external_proceeded=False,
        )
        incomplete = MVPUserAction(
            user_id=owner.id,
            action_type="safer_alternative",
            title="Plan safer alternative",
            status="proposed",
            proposed_content="{}",
        )
        completed = MVPUserAction(
            user_id=owner.id,
            action_type="safer_alternative",
            title="Complete safer alternative",
            status="executed",
            executed_at=datetime.utcnow(),
            proposed_content="{}",
        )
        db.session.add_all([warning, incomplete, completed])
        unconsented = _user("harm_unconsented")
        unconsented_warning = HardBlockerMetric(
            user_id=unconsented.id,
            blocker_type="serious_risk",
            controlled_by_platform=True,
            blocked_action_type="unsafe_action",
            user_reported_external_proceeded=False,
        )
        db.session.add(unconsented_warning)
        db.session.commit()
        current_user = [SimpleNamespace(id=owner.id)]
        monkeypatch.setattr(
            "src.routes.mvp_success_metrics.verify_session_token",
            lambda: (current_user[0], None, None, 200),
        )
        warning_id, incomplete_id, completed_id = warning.id, incomplete.id, completed.id
        other_id = other.id
        unconsented_id = unconsented.id
        unconsented_warning_id = unconsented_warning.id

    path = f"/api/v1/hard-blockers/{warning_id}/safer-alternative"
    assert client.post(path, json={"safer_action_id": incomplete_id}).status_code == 409
    recorded = client.post(path, json={"safer_action_id": completed_id})
    assert recorded.status_code == 201
    assert recorded.json["prevented_harm"]["source_kind"] == "SELF_REPORTED"
    assert client.post(path, json={"safer_action_id": completed_id}).json["replayed"] is True
    current_user[0] = SimpleNamespace(id=unconsented_id)
    unconsented_path = f"/api/v1/hard-blockers/{unconsented_warning_id}/safer-alternative"
    assert client.post(unconsented_path, json={"safer_action_id": completed_id}).status_code == 403
    current_user[0] = SimpleNamespace(id=other_id)
    assert client.post(path, json={"safer_action_id": completed_id}).status_code == 404
