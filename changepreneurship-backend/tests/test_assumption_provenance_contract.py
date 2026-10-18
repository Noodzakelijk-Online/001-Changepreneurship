from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import IntegrityError

from src.models.assessment import User, UserSession, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.venture_record import VentureRecord
from src.models.vos_records import AssumptionRecord, DecisionRecord
from src.models.user_action import UserAction
from src.routes import assessment as assessment_routes
from src.routes import phase2 as phase2_routes
from src.services.assumption_tracker import (
    evidence_supports_validation,
    normalize_assumption_dict,
)
from src.services.phase2_artifact_service import Phase2ArtifactService
from src.services.vos_record_service import VentureOperatingRecordService
from tests.assessment_test_data import complete_phase_responses


def _owner(app, token, suffix):
    with app.app_context():
        user = User(
            username=f'assumption-owner-{suffix}',
            email=f'assumption-owner-{suffix}@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
            is_active=True,
        ))
        venture = VentureRecord(
            user_id=user.id,
            idea_raw='A concrete founder evidence workspace',
        )
        db.session.add(venture)
        db.session.commit()
        return user.id, venture.id, {'Authorization': f'Bearer {token}'}


def _evidence(*, user_id, venture_id, strength):
    entry = EvidenceLedgerEntry(
        user_id=user_id,
        venture_id=venture_id,
        phase=2,
        evidence_type='CUSTOMER_INTERVIEW',
        strength=strength,
        description=f'{strength} evidence for the linked claim',
    )
    db.session.add(entry)
    db.session.commit()
    return entry.id


def test_manual_assumption_creation_reserves_evidence_and_provider_types(
    app,
    client,
):
    user_id, _venture_id, headers = _owner(app, 'manual-type-token', 'manual')

    rejected = client.post(
        '/api/v1/vos/assumptions',
        json={
            'assumption_text': 'This is not independently verified',
            'assumption_type': 'VERIFIED_FACT',
        },
        headers=headers,
    )
    accepted = client.post(
        '/api/v1/vos/assumptions',
        json={
            'assumption_text': 'Customers may pay for this workflow',
            'assumption_type': 'USER_BELIEF',
        },
        headers=headers,
    )

    assert rejected.status_code == 400
    assert accepted.status_code == 201
    assert accepted.get_json()['assumption']['provenance'] == 'USER'
    with app.app_context():
        records = AssumptionRecord.query.filter_by(user_id=user_id).all()
        assert len(records) == 1
        assert records[0].assumption_type == 'USER_BELIEF'


@pytest.mark.parametrize('assumption_type', [
    'HYPOTHESIS',
    'STRONG_VALIDATION',
    'VERIFIED_FACT',
])
def test_database_rejects_user_asserted_validation_without_evidence(
    app,
    assumption_type,
):
    user_id, venture_id, _headers = _owner(
        app,
        f'forged-{assumption_type.lower()}-token',
        f'forged-{assumption_type.lower()}',
    )

    with app.app_context():
        db.session.add(AssumptionRecord(
            user_id=user_id,
            venture_id=venture_id,
            assumption_text='Unsupported founder confidence claim',
            assumption_type=assumption_type,
            status='VALIDATED',
            evidence_ids=[],
            provenance='USER',
        ))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_legacy_json_confidence_without_evidence_is_downgraded():
    normalized = normalize_assumption_dict({
        'claim': 'Unsupported legacy fact',
        'assumption_type': 'VERIFIED_FACT',
        'provenance': 'LEGACY_UNKNOWN',
        'tested': True,
    })

    assert normalized['assumption_type'] == 'HYPOTHESIS'
    assert normalized['provenance'] == 'LEGACY_UNKNOWN'


def test_legacy_json_cannot_claim_evidence_provenance_from_unresolved_ids():
    normalized = normalize_assumption_dict({
        'claim': 'A JSON claim with a fabricated evidence link',
        'assumption_type': 'STRONG_VALIDATION',
        'provenance': 'EVIDENCE',
        'status': 'VALIDATED',
        'evidence_ids': [True, -1, '999999'],
        'tested': True,
    })

    assert normalized['assumption_type'] == 'HYPOTHESIS'
    assert normalized['provenance'] == 'LEGACY_UNKNOWN'
    assert normalized['status'] == 'TESTED'
    assert normalized['evidence_ids'] == []


def test_legacy_validated_status_is_not_qualifying():
    entry = SimpleNamespace(
        is_stale=False,
        evidence_status='VALIDATED',
    )

    assert evidence_supports_validation([entry]) is False


def test_assumption_patch_rejects_reserved_type_and_cross_owner_evidence(
    app,
    client,
):
    user_id, venture_id, headers = _owner(app, 'link-owner-token', 'link-owner')
    other_id, other_venture_id, _ = _owner(
        app,
        'link-other-token',
        'link-other',
    )
    created = client.post(
        '/api/v1/vos/assumptions',
        json={'assumption_text': 'A claim that needs evidence'},
        headers=headers,
    ).get_json()['assumption']
    with app.app_context():
        foreign_evidence_id = _evidence(
            user_id=other_id,
            venture_id=other_venture_id,
            strength='DIRECT',
        )

    forged_type = client.patch(
        f"/api/v1/vos/assumptions/{created['id']}",
        json={'assumption_type': 'VERIFIED_FACT'},
        headers=headers,
    )
    foreign_link = client.patch(
        f"/api/v1/vos/assumptions/{created['id']}",
        json={'evidence_ids': [foreign_evidence_id], 'status': 'VALIDATED'},
        headers=headers,
    )
    missing_link = client.patch(
        f"/api/v1/vos/assumptions/{created['id']}",
        json={'evidence_ids': [2_147_483_647], 'status': 'VALIDATED'},
        headers=headers,
    )

    assert forged_type.status_code == 400
    assert foreign_link.status_code == 400
    assert missing_link.status_code == 400
    with app.app_context():
        record = db.session.get(AssumptionRecord, created['id'])
        assert record.user_id == user_id
        assert record.venture_id == venture_id
        assert record.status == 'UNTESTED'
        assert record.evidence_ids == []


def test_validation_and_confidence_are_derived_from_owned_fresh_evidence(
    app,
    client,
):
    user_id, venture_id, headers = _owner(
        app,
        'derive-evidence-token',
        'derive',
    )
    created = client.post(
        '/api/v1/vos/assumptions',
        json={'assumption_text': 'Customers experience this weekly'},
        headers=headers,
    ).get_json()['assumption']
    with app.app_context():
        weak_id = _evidence(
            user_id=user_id,
            venture_id=venture_id,
            strength='BELIEF',
        )
        direct_id = _evidence(
            user_id=user_id,
            venture_id=venture_id,
            strength='DIRECT',
        )

    weak_validation = client.patch(
        f"/api/v1/vos/assumptions/{created['id']}",
        json={'evidence_ids': [weak_id], 'status': 'VALIDATED'},
        headers=headers,
    )
    validated = client.patch(
        f"/api/v1/vos/assumptions/{created['id']}",
        json={'evidence_ids': [direct_id], 'status': 'VALIDATED'},
        headers=headers,
    )

    assert weak_validation.status_code == 400
    assert validated.status_code == 200
    record = validated.get_json()['assumption']
    assert record['status'] == 'VALIDATED'
    assert record['assumption_type'] == 'STRONG_VALIDATION'
    assert record['provenance'] == 'EVIDENCE'
    assert record['evidence_ids'] == [direct_id]


def test_database_rejects_status_only_validation(app):
    user_id, venture_id, _headers = _owner(
        app,
        'ai-context-token',
        'ai-context',
    )
    with app.app_context():
        db.session.add(AssumptionRecord(
            user_id=user_id,
            venture_id=venture_id,
            assumption_text='Legacy status-only validation',
            assumption_type='HYPOTHESIS',
            status='VALIDATED',
            provenance='LEGACY_UNKNOWN',
            evidence_ids=[],
        ))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_validated_action_outcome_without_evidence_stays_tested(app):
    user_id, venture_id, _headers = _owner(
        app,
        'outcome-without-evidence-token',
        'outcome-without-evidence',
    )
    with app.app_context():
        action = UserAction(
            user_id=user_id,
            action_type='VALIDATE_ASSUMPTION',
            approval_status='OUTCOME_RECORDED',
            rationale='Customers will pay for a durable evidence workflow',
        )
        db.session.add(action)
        db.session.commit()

        VentureOperatingRecordService().record_assumption_from_outcome(
            user_id,
            venture_id,
            action,
            'VALIDATED_ASSUMPTION',
            evidence_id=None,
        )
        record = AssumptionRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action.id,
        ).one()

        assert record.status == 'TESTED'
        assert record.assumption_type == 'HYPOTHESIS'
        assert record.provenance == 'ACTION_OUTCOME'
        assert record.evidence_ids == []


@pytest.mark.parametrize(
    ('strength', 'stale_at'),
    (
        ('BELIEF', None),
        ('DIRECT', datetime.utcnow() - timedelta(days=1)),
    ),
)
def test_positive_signal_without_qualifying_evidence_does_not_make_decision(
    app,
    strength,
    stale_at,
):
    user_id, venture_id, _headers = _owner(
        app,
        f'weak-positive-{strength.lower()}-token',
        f'weak-positive-{strength.lower()}',
    )
    with app.app_context():
        action = UserAction(
            user_id=user_id,
            action_type='VALIDATE_ASSUMPTION',
            approval_status='OUTCOME_RECORDED',
            rationale='Customers will pay for a durable evidence workflow',
        )
        evidence = EvidenceLedgerEntry(
            user_id=user_id,
            venture_id=venture_id,
            phase=3,
            evidence_type='validation_signal',
            strength=strength,
            description='A signal that is not qualifying validation proof',
            stale_at=stale_at,
        )
        db.session.add_all((action, evidence))
        db.session.commit()

        service = VentureOperatingRecordService()
        finalized_assumption = service.record_assumption_from_outcome(
            user_id,
            venture_id,
            action,
            'VALIDATION_SIGNAL_POSITIVE',
            evidence_id=evidence.id,
            commit=False,
        )
        service.record_decision_from_outcome(
            user_id,
            venture_id,
            action,
            'VALIDATION_SIGNAL_POSITIVE',
            evidence_id=evidence.id,
            finalized_assumption=finalized_assumption,
            commit=False,
        )
        db.session.commit()

        assumption = AssumptionRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action.id,
        ).one()
        decisions = DecisionRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action.id,
        ).all()

        assert finalized_assumption.status == 'TESTED'
        assert assumption.status == 'TESTED'
        assert decisions == []


def test_positive_signal_with_fresh_behavioral_evidence_makes_decision(app):
    user_id, venture_id, _headers = _owner(
        app,
        'fresh-positive-token',
        'fresh-positive',
    )
    with app.app_context():
        action = UserAction(
            user_id=user_id,
            action_type='VALIDATE_ASSUMPTION',
            approval_status='OUTCOME_RECORDED',
            rationale='Customers completed the intended behavior',
        )
        evidence = EvidenceLedgerEntry(
            user_id=user_id,
            venture_id=venture_id,
            phase=3,
            evidence_type='validation_signal',
            strength='BEHAVIORAL',
            description='Observed customer behavior',
            stale_at=datetime.utcnow() + timedelta(days=30),
        )
        db.session.add_all((action, evidence))
        db.session.commit()

        service = VentureOperatingRecordService()
        finalized_assumption = service.record_assumption_from_outcome(
            user_id,
            venture_id,
            action,
            'VALIDATION_SIGNAL_POSITIVE',
            evidence_id=evidence.id,
            commit=False,
        )
        service.record_decision_from_outcome(
            user_id,
            venture_id,
            action,
            'VALIDATION_SIGNAL_POSITIVE',
            evidence_id=evidence.id,
            finalized_assumption=finalized_assumption,
            commit=False,
        )
        db.session.commit()

        decision = DecisionRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action.id,
        ).one()

        assert finalized_assumption.status == 'VALIDATED'
        assert decision.decision_type == 'VALIDATE'
        assert decision.status == 'MADE'


@pytest.mark.parametrize(
    ('label', 'endpoint', 'payload'),
    (
        (
            'phase2',
            '/api/v1/phase2/evidence',
            {
                'evidence_type': 'INTERVIEW',
                'strength': 'DIRECT',
                'description': 'A customer described the recurring problem.',
            },
        ),
        (
            'phase3',
            '/api/v1/phase3/evidence',
            {
                'evidence_type': 'INTERVIEW',
                'strength': 'DIRECT',
                'description': 'A customer described the recurring problem.',
            },
        ),
    ),
)
def test_phase_evidence_writers_assign_freshness_expiry(
    app,
    client,
    label,
    endpoint,
    payload,
):
    user_id, venture_id, headers = _owner(
        app,
        f'freshness-{label}-token',
        f'freshness-{label}',
    )
    request_payload = dict(payload)
    if endpoint.endswith('/phase2/evidence'):
        request_payload['venture_id'] = venture_id

    response = client.post(endpoint, json=request_payload, headers=headers)

    assert response.status_code == 201
    evidence_id = (
        response.get_json().get('evidence_id')
        or response.get_json()['evidence']['id']
    )
    with app.app_context():
        evidence = db.session.get(EvidenceLedgerEntry, evidence_id)
        assert evidence.user_id == user_id
        assert evidence.collected_at is not None
        assert evidence.stale_at is not None
        assert evidence.stale_at > datetime.utcnow()


def test_phase3_evidence_rejects_future_dates_before_freshness_calculation(
    app,
    client,
):
    user_id, venture_id, headers = _owner(
        app,
        'future-phase3-evidence-token',
        'future-phase3-evidence',
    )

    response = client.post(
        '/api/v1/phase3/evidence',
        json={
            'evidence_type': 'INTERVIEW',
            'strength': 'DIRECT',
            'description': 'A future-dated record must not enter the ledger.',
            'evidence_date': '9999-12-31',
        },
        headers=headers,
    )

    assert response.status_code == 400
    assert response.get_json()['error'] == 'evidence_date cannot be in the future'
    with app.app_context():
        assert EvidenceLedgerEntry.query.filter_by(
            user_id=user_id,
            venture_id=venture_id,
        ).count() == 0


def test_phase2_artifact_service_persists_template_hypotheses_atomically(app):
    user_id, _venture_id, _headers = _owner(
        app,
        'phase2-service-token',
        'phase2-service',
    )
    with app.app_context():
        artifact = Phase2ArtifactService().persist(
            user_id=user_id,
            responses={
                **complete_phase_responses('idea_discovery'),
                'sector_family': 'food_hospitality_catering',
            },
        )
        db.session.commit()

        records = AssumptionRecord.query.filter_by(
            user_id=user_id,
            venture_id=artifact.venture.id,
            phase=2,
        ).all()
        assumptions = artifact.venture.assumptions
        sector = artifact.venture.sector
        from src.models.vos_records import IdeaRecord
        idea_records = IdeaRecord.query.filter_by(
            user_id=user_id,
            venture_id=artifact.venture.id,
        ).all()

    assert artifact.phase_result.cvc_generated is True
    assert len(records) == 3
    assert {record.assumption_type for record in records} == {'HYPOTHESIS'}
    assert {record.provenance for record in records} == {'TEMPLATE'}
    assert {item['assumption_type'] for item in assumptions} == {'HYPOTHESIS'}
    assert {item['provenance'] for item in assumptions} == {'TEMPLATE'}
    assert sector == 'food_hospitality_catering'
    assert len(idea_records) == 1
    assert idea_records[0].source_label == 'PHASE2_ASSESSMENT'
    assert idea_records[0].snapshot['sector'] == 'food_hospitality_catering'


def test_canonical_phase2_completion_creates_cvc_and_template_projection(
    app,
    client,
    monkeypatch,
):
    user_id, _venture_id, headers = _owner(
        app,
        'phase2-canonical-token',
        'phase2-canonical',
    )
    monkeypatch.setattr(
        assessment_routes,
        'require_phase_unlocked',
        lambda *_args: None,
    )

    response = client.post(
        '/api/assessment/idea_discovery/submit',
        json={'responses': complete_phase_responses('idea_discovery')},
        headers=headers,
    )

    assert response.status_code == 201
    with app.app_context():
        venture = VentureRecord.query.filter_by(
            user_id=user_id,
            is_active=True,
        ).one()
        records = AssumptionRecord.query.filter_by(
            user_id=user_id,
            venture_id=venture.id,
            phase=2,
        ).all()
        assert venture.status == 'CLARIFIED'
        assert len(venture.assumptions) == 3
        assert len(records) == 3
        assert {record.provenance for record in records} == {'TEMPLATE'}


def test_direct_phase2_persistence_rolls_back_venture_and_projection_together(
    app,
    client,
    monkeypatch,
):
    user_id, venture_id, headers = _owner(
        app,
        'phase2-rollback-token',
        'phase2-rollback',
    )
    monkeypatch.setattr(
        phase2_routes,
        'require_phase_unlocked',
        lambda *_args: None,
    )

    def fail_commit():
        raise RuntimeError('forced commit failure')

    monkeypatch.setattr(phase2_routes.db.session, 'commit', fail_commit)
    response = client.post(
        '/api/v1/phase2/submit',
        json={'responses': complete_phase_responses('idea_discovery')},
        headers=headers,
    )

    assert response.status_code == 500
    with app.app_context():
        venture = db.session.get(VentureRecord, venture_id)
        assert venture.user_id == user_id
        assert venture.status == 'DRAFT'
        assert venture.assumptions == []
        assert AssumptionRecord.query.filter_by(user_id=user_id).count() == 0


def test_phase2_gate_evaluation_fails_closed(app, monkeypatch):
    from src.services.phase_gate_evaluator import PhaseGateEvaluator

    monkeypatch.setattr(
        PhaseGateEvaluator,
        'evaluate_all',
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError('boom')),
    )
    with app.app_context():
        result = phase2_routes._evaluate_phase_gates(1, None, 2)

    assert result['all_required_met'] is False
    assert result['evaluation_status'] == 'UNAVAILABLE'
