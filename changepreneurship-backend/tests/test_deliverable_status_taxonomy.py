from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from src.services.deliverable_enrichment_service import (
    CANONICAL_DELIVERABLE_STATUSES,
    DeliverableEnrichmentService,
    normalize_deliverable_status,
)
from src.services.professional_review_service import ProfessionalReviewService
from src.services.venture_state_service import VentureStateService
from src.routes import deliverables as deliverables_routes


def _register(client):
    response = client.post('/api/auth/register', json={
        'username': 'deliverable-status-owner',
        'email': 'deliverable-status-owner@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert response.status_code == 201
    return response.json


def test_legacy_statuses_normalize_to_the_ten_canonical_values():
    assert CANONICAL_DELIVERABLE_STATUSES == {
        'SPECULATIVE', 'DRAFT', 'CURRENT', 'NEEDS_REVIEW', 'OUTDATED',
        'APPROVED', 'EXTERNAL_READY', 'BLOCKED', 'SUPERSEDED', 'ARCHIVED',
    }
    assert normalize_deliverable_status('MISSING') == 'SPECULATIVE'
    assert normalize_deliverable_status('INTERNAL') == 'SPECULATIVE'
    assert normalize_deliverable_status('STALE') == 'OUTDATED'
    assert normalize_deliverable_status('INVALIDATED') == 'OUTDATED'
    assert normalize_deliverable_status(' external_ready ') == 'EXTERNAL_READY'
    assert normalize_deliverable_status('unknown-status') == 'NEEDS_REVIEW'
    assert normalize_deliverable_status(None) == 'SPECULATIVE'


@pytest.mark.parametrize(
    ('review_result', 'review_error', 'expected_status', 'expected_ready', 'expected_blocked'),
    [
        ({'is_regulated': False}, False, 'EXTERNAL_READY', True, False),
        ({'is_regulated': True}, False, 'BLOCKED', False, True),
        (None, True, 'NEEDS_REVIEW', False, True),
    ],
)
def test_venture_state_external_ready_uses_professional_review_gate(
    monkeypatch, review_result, review_error, expected_status, expected_ready, expected_blocked,
):
    def detect_for_user(_self, _user_id):
        if review_error:
            raise RuntimeError('review check unavailable')
        return review_result

    monkeypatch.setattr(ProfessionalReviewService, 'detect_for_user', detect_for_user)
    service = VentureStateService()
    enriched = service._enrich_deliverables(
        {'phase_1': {'exists': True, 'status': 'APPROVED'}},
        {'self_discovery': {'status': 'VALIDATED_COMPLETE'}},
        {},
        {'inputs_hash': 'test-version'},
        123,
    )

    assert enriched['phase_1']['effective_status'] == expected_status
    assert enriched['phase_1']['external_ready'] is expected_ready
    assert enriched['phase_1']['professional_review_blocked'] is expected_blocked


def test_venture_state_does_not_mark_unvalidated_approved_deliverable_external_ready(monkeypatch):
    monkeypatch.setattr(
        ProfessionalReviewService,
        'detect_for_user',
        lambda _self, _user_id: {'is_regulated': False},
    )
    enriched = VentureStateService()._enrich_deliverables(
        {'phase_1': {'exists': True, 'status': 'APPROVED'}},
        {'self_discovery': {'status': 'DRAFT_COMPLETE'}},
        {},
        {'inputs_hash': 'test-version'},
        123,
    )

    assert enriched['phase_1']['effective_status'] == 'OUTDATED'
    assert enriched['phase_1']['external_ready'] is False


def test_venture_state_marks_approved_deliverable_outdated_when_upstream_gate_blocks_it(monkeypatch):
    monkeypatch.setattr(
        ProfessionalReviewService,
        'detect_for_user',
        lambda _self, _user_id: {'is_regulated': False},
    )
    enriched = VentureStateService()._enrich_deliverables(
        {'phase_4': {'exists': True, 'status': 'APPROVED'}},
        {'business_pillars': {'status': 'BLOCKED'}},
        {},
        {'inputs_hash': 'test-version'},
        123,
    )

    assert enriched['phase_4']['effective_status'] == 'OUTDATED'
    assert enriched['phase_4']['external_ready'] is False
    assert 'gate is BLOCKED' in enriched['phase_4']['stale_reasons'][0]


def _prepare_registry(monkeypatch, *, regulated=False, review_error=False):
    phases = (
        'self_discovery', 'idea_discovery', 'market_research', 'business_pillars',
        'product_concept_testing', 'business_development', 'business_prototype_testing',
    )
    monkeypatch.setattr(
        VentureStateService,
        'get_or_compute',
        lambda _self, _user_id: {
            'deliverables': {},
            'phase_gates': {phase: {'status': 'VALIDATED_COMPLETE'} for phase in phases},
            'source_version': {'inputs_hash': 'test-source-v1'},
        },
    )
    monkeypatch.setattr(
        deliverables_routes,
        '_find_deliverable',
        lambda _model, _user_id: (
            SimpleNamespace(
                id=7,
                deliverable_status='APPROVED',
                confidence_score=80,
                evidence_count_at_generation=4,
                created_at=None,
                updated_at=None,
            ),
            None,
        ),
    )
    monkeypatch.setattr(
        DeliverableEnrichmentService,
        'enrich',
        lambda _self, **_kwargs: {'ceo_status': 'APPROVED'},
        raising=False,
    )

    if review_error:
        def unavailable(_self, _user_id):
            raise RuntimeError('private lookup error')
        monkeypatch.setattr(ProfessionalReviewService, 'detect_for_user', unavailable)
    else:
        monkeypatch.setattr(
            ProfessionalReviewService,
            'detect_for_user',
            lambda _self, _user_id: {
                'is_regulated': regulated,
                'domain': 'MEDICAL_HEALTH' if regulated else None,
                'block_reason': 'Qualified review required.' if regulated else None,
                'review_pack': [{'task': 'Get qualified review'}] if regulated else [],
            },
        )


@pytest.mark.parametrize(
    ('regulated', 'review_error', 'expected_status', 'expected_ready'),
    [
        (False, False, 'EXTERNAL_READY', True),
        (True, False, 'BLOCKED', False),
        (False, True, 'NEEDS_REVIEW', False),
    ],
)
def test_external_ready_requires_valid_phase_and_available_professional_review(
    app, client, monkeypatch, regulated, review_error, expected_status, expected_ready,
):
    registration = _register(client)
    _prepare_registry(monkeypatch, regulated=regulated, review_error=review_error)

    response = client.get(
        '/api/v1/deliverables',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['count'] == 7
    assert payload['external_ready_count'] == (7 if expected_ready else 0)
    assert payload['professional_review']['check_available'] is (not review_error)
    assert payload['professional_review']['is_regulated'] is regulated
    for item in payload['deliverables']:
        assert item['effective_status'] == expected_status
        assert item['external_ready'] is expected_ready
        assert item['professional_review_blocked'] is (regulated or review_error)


@pytest.mark.parametrize('gate_status', ['DRAFT_COMPLETE', 'BLOCKED'])
@pytest.mark.parametrize('phase_id', range(1, 8))
def test_registry_matches_canonical_stale_status_for_every_phase(
    app, client, monkeypatch, phase_id, gate_status,
):
    registration = _register(client)
    _prepare_registry(monkeypatch)
    phases = (
        'self_discovery', 'idea_discovery', 'market_research', 'business_pillars',
        'product_concept_testing', 'business_development', 'business_prototype_testing',
    )
    gates = {phase: {'status': 'VALIDATED_COMPLETE'} for phase in phases}
    gates[phases[phase_id - 1]] = {'status': gate_status}
    state = {
        'deliverables': {},
        'phase_gates': gates,
        'evidence_summary': {'has_direct_evidence': True},
        'source_version': {'inputs_hash': 'stale-gate-source'},
    }
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda _self, _uid: state)

    response = client.get(
        '/api/v1/deliverables',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 200
    item = response.json['deliverables'][phase_id - 1]
    canonical = VentureStateService()._enrich_deliverables(
        {f'phase_{phase_id}': {'exists': True, 'status': 'APPROVED'}},
        gates, state['evidence_summary'], state['source_version'], registration['user']['id'],
    )[f'phase_{phase_id}']
    assert item['effective_status'] == canonical['effective_status'] == 'OUTDATED'
    assert item['external_ready'] is canonical['external_ready'] is False
    assert item['stale_reasons'] == canonical['stale_reasons']
    assert response.json['external_ready_count'] == 6


def test_registry_does_not_copy_cached_approval_onto_a_new_draft(app, client, monkeypatch):
    registration = _register(client)
    _prepare_registry(monkeypatch)
    monkeypatch.setattr(
        deliverables_routes, '_find_deliverable',
        lambda _model, _uid: (
            SimpleNamespace(id=8, deliverable_status='DRAFT', created_at=None, updated_at=None),
            None,
        ),
    )
    monkeypatch.setattr(
        VentureStateService, 'get_or_compute',
        lambda _self, _uid: {
            'deliverables': {
                'phase_1': {'exists': True, 'effective_status': 'EXTERNAL_READY', 'external_ready': True},
            },
            'phase_gates': {'self_discovery': {'status': 'VALIDATED_COMPLETE'}},
            'source_version': {'inputs_hash': 'prior-approved-record'},
        },
    )

    response = client.get(
        '/api/v1/deliverables',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 200
    assert response.json['external_ready_count'] == 0
    for item in response.json['deliverables']:
        assert item['status'] == item['effective_status'] == 'DRAFT'
        assert item['external_ready'] is False
        assert item['source_ids'] == [8]


def test_registry_without_any_records_remains_available_and_not_external_ready(app, client, monkeypatch):
    registration = _register(client)
    _prepare_registry(monkeypatch)
    monkeypatch.setattr(deliverables_routes, '_find_deliverable', lambda _model, _uid: (None, None))

    response = client.get(
        '/api/v1/deliverables',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 200
    assert response.json['exists_count'] == response.json['external_ready_count'] == 0
    assert all(item['effective_status'] == 'SPECULATIVE' for item in response.json['deliverables'])


def test_registry_reads_only_the_authenticated_owners_real_records(app, client, monkeypatch):
    from src.models.assessment import db
    from src.models.founder_profile import FounderReadinessProfile

    registration = _register(client)
    other = client.post('/api/auth/register', json={
        'username': 'deliverable-status-other',
        'email': 'deliverable-status-other@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    }).json
    with app.app_context():
        owned = FounderReadinessProfile(user_id=registration['user']['id'], deliverable_status='DRAFT')
        foreign = FounderReadinessProfile(user_id=other['user']['id'], deliverable_status='APPROVED')
        db.session.add_all([owned, foreign])
        db.session.commit()
        owned_id, foreign_id = owned.id, foreign.id

    monkeypatch.setattr(
        ProfessionalReviewService, 'detect_for_user', lambda _self, _uid: {'is_regulated': False},
    )
    response = client.get(
        f"/api/v1/deliverables?user_id={other['user']['id']}",
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 200
    owned_item = response.json['deliverables'][0]
    assert owned_item['source_ids'] == [owned_id]
    assert foreign_id not in owned_item['source_ids']
    assert owned_item['status'] == owned_item['effective_status'] == 'DRAFT'
    assert owned_item['external_ready'] is False


def test_registry_requires_authentication(client):
    assert client.get('/api/v1/deliverables').status_code == 401


def _seed_selection_history(app, registration):
    from src.models.assessment import db, User
    from src.models.founder_profile import FounderReadinessProfile
    from src.models.venture_record import VentureRecord

    with app.app_context():
        user_id = registration['user']['id']
        other = User(username='selection-other', email='selection-other@example.test', password_hash='not-a-login')
        active = VentureRecord(user_id=user_id, is_active=True, version=1, idea_raw='CURRENT VENTURE')
        db.session.add_all([other, active])
        db.session.flush()
        archived = VentureRecord(user_id=user_id, is_active=False, version=2, idea_raw='ARCHIVED VENTURE')
        latest_profile = FounderReadinessProfile(user_id=user_id, version=1, is_latest=True)
        historical_profile = FounderReadinessProfile(user_id=user_id, version=2, is_latest=False)
        db.session.add_all([archived, latest_profile, historical_profile])
        db.session.flush()
        ids = {
            'active': active.id, 'archived': archived.id, 'other': other.id,
            'profile': latest_profile.id, 'historical_profile': historical_profile.id,
        }
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        payload_keys = {
            'phase_3': 'report_data', 'phase_4': 'blueprint_data', 'phase_5': 'result_data',
            'phase_6': 'environment_data', 'phase_7': 'result_data',
        }
        for phase_key, payload_key in payload_keys.items():
            model, _ = deliverables_routes._load_model(phase_key)
            current = model(
                user_id=user_id, venture_id=active.id,
                generated_at=now, deliverable_status='DRAFT',
                **{payload_key: {'summary': f'CURRENT {phase_key}'}},
            )
            db.session.add(current)
            db.session.flush()
            # Larger IDs are not necessarily newer generated reports.
            stale = model(
                user_id=user_id, venture_id=active.id,
                generated_at=now - timedelta(days=1), deliverable_status='APPROVED',
                **{payload_key: {'summary': f'OLDER {phase_key}'}},
            )
            archived_report = model(
                user_id=user_id, venture_id=archived.id,
                generated_at=now + timedelta(minutes=1), deliverable_status='APPROVED',
                **{payload_key: {'summary': f'ARCHIVED {phase_key}'}},
            )
            foreign = model(
                user_id=other.id, venture_id=active.id,
                generated_at=now + timedelta(minutes=2), deliverable_status='APPROVED',
                **{payload_key: {'summary': f'OTHER OWNER {phase_key}'}},
            )
            # Market reports are unique per user/venture; the other report
            # models retain multiple generated revisions for this ordering case.
            db.session.add_all(([stale] if phase_key != 'phase_3' else []) + [archived_report, foreign])
            db.session.flush()
            ids[phase_key] = current.id
            ids[f'{phase_key}_older'] = stale.id
            ids[f'{phase_key}_archived'] = archived_report.id
            ids[f'{phase_key}_foreign'] = foreign.id
        db.session.commit()
        return ids


@pytest.mark.parametrize('phase_key', [f'phase_{phase}' for phase in range(1, 8)])
def test_selected_deliverable_matches_active_owner_and_canonical_generation_order(app, client, phase_key):
    registration = _register(client)
    ids = _seed_selection_history(app, registration)
    with app.app_context():
        model, _ = deliverables_routes._load_model(phase_key)
        record, venture = deliverables_routes._find_deliverable(model, registration['user']['id'])
        expected_id = ids['profile'] if phase_key == 'phase_1' else ids['active'] if phase_key == 'phase_2' else ids[phase_key]
        assert record.id == expected_id
        assert venture.id == ids['active']
        assert record.user_id == registration['user']['id']


def test_missing_active_venture_deliverable_does_not_fall_back_to_an_archived_venture(app, client):
    from src.models.assessment import db

    registration = _register(client)
    ids = _seed_selection_history(app, registration)
    with app.app_context():
        model, _ = deliverables_routes._load_model('phase_5')
        model.query.filter_by(user_id=registration['user']['id'], venture_id=ids['active']).delete()
        db.session.commit()
        record, venture = deliverables_routes._find_deliverable(model, registration['user']['id'])
        assert record is None
        assert venture.id == ids['active']


@pytest.mark.parametrize('phase_key', [f'phase_{phase}' for phase in range(3, 8)])
def test_canonical_and_registry_without_active_venture_preserve_only_unassigned_legacy_reports(
    app, client, phase_key,
):
    from src.models.assessment import db
    from src.models.venture_record import VentureRecord

    registration = _register(client)
    ids = _seed_selection_history(app, registration)
    owner_id = registration['user']['id']
    payload_key = {
        'phase_3': 'report_data', 'phase_4': 'blueprint_data', 'phase_5': 'result_data',
        'phase_6': 'environment_data', 'phase_7': 'result_data',
    }[phase_key]
    with app.app_context():
        db.session.get(VentureRecord, ids['active']).is_active = False
        model, _ = deliverables_routes._load_model(phase_key)
        if phase_key == 'phase_3':
            # Market reports require a venture; this phase has no nullable
            # legacy-record policy to preserve.
            db.session.commit()
            canonical = VentureStateService()._get_deliverable_statuses(owner_id, None)[phase_key]
            selected, venture = deliverables_routes._find_deliverable(model, owner_id)
            assert canonical['exists'] is False
            assert selected is None
            assert venture is None
            return
        legacy = model(
            user_id=owner_id, venture_id=None, deliverable_status='DRAFT', confidence_score=11,
            generated_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=7),
            **{payload_key: {'summary': 'Unassigned legacy draft'}},
        )
        db.session.add(legacy)
        db.session.commit()

        canonical = VentureStateService()._get_deliverable_statuses(owner_id, None)[phase_key]
        selected, venture = deliverables_routes._find_deliverable(model, owner_id)
        assert canonical['status'] == selected.deliverable_status == 'DRAFT'
        assert canonical['confidence_score'] == selected.confidence_score == 11
        assert selected.id == legacy.id
        assert venture is None

        db.session.delete(legacy)
        db.session.commit()
        canonical = VentureStateService()._get_deliverable_statuses(owner_id, None)[phase_key]
        selected, venture = deliverables_routes._find_deliverable(model, owner_id)
        assert canonical['exists'] is False
        assert selected is None
        assert venture is None


@pytest.mark.parametrize('operation', ['approve', 'regenerate', 'export'])
def test_mutation_and_export_use_the_same_current_deliverable(app, client, monkeypatch, operation):
    from src.models.assessment import db

    registration = _register(client)
    ids = _seed_selection_history(app, registration)
    monkeypatch.setattr(deliverables_routes, 'trigger_state_refresh', lambda _uid: None)
    monkeypatch.setattr(ProfessionalReviewService, 'detect_for_user', lambda _self, _uid: {'is_regulated': False})
    headers = {'Authorization': f"Bearer {registration['session_token']}"}

    if operation == 'export':
        response = client.get('/api/v1/export/phase_5', headers=headers)
        assert response.status_code == 200
        assert b'CURRENT phase_5' in response.data
        assert b'ARCHIVED phase_5' not in response.data
        assert b'OLDER phase_5' not in response.data
        assert b'OTHER OWNER phase_5' not in response.data
    else:
        response = client.post(
            f'/api/v1/deliverables/phase_5/{operation}', headers=headers,
            json={'approval_confirmed': True},
        )
        assert response.status_code == 200

    with app.app_context():
        model, _ = deliverables_routes._load_model('phase_5')
        current = db.session.get(model, ids['phase_5'])
        assert current.deliverable_status == ('APPROVED' if operation == 'approve' else 'DRAFT')
        for suffix in ('older', 'archived', 'foreign'):
            previous = db.session.get(model, ids[f'phase_5_{suffix}'])
            assert previous.deliverable_status == 'APPROVED'
            assert previous.invalidated_at is None


def test_approval_documents_preserve_previous_identity_and_registry_draft_has_no_old_approval(
    app, client, monkeypatch,
):
    from src.models.assessment import db
    from src.models.vos_records import ApprovalRecord, DocumentRecord, VersionRecord
    from src.services.vos_record_service import VentureOperatingRecordService

    registration = _register(client)
    ids = _seed_selection_history(app, registration)
    owner_id = registration['user']['id']
    with app.app_context():
        service = VentureOperatingRecordService()
        service.record_deliverable_approved(owner_id, ids['active'], 'phase_5', ids['phase_5_older'], phase=5)
        old_document = DocumentRecord.query.filter_by(user_id=owner_id, phase=5).one()
        old_document_id = old_document.id
        old_sources = list(old_document.source_ids)
        db.session.add(VersionRecord(
            user_id=owner_id, venture_id=ids['active'], phase=5,
            target_type='deliverable', target_id=ids['phase_5_older'], source_version='older-approved-record',
        ))
        db.session.commit()
        document_id, approval_id, version_id = deliverables_routes._get_vos_links(owner_id, 5)
        assert (document_id, approval_id, version_id) == (None, None, None)

        service.record_deliverable_approved(owner_id, ids['active'], 'phase_5', ids['phase_5'], phase=5)
        documents = DocumentRecord.query.filter_by(user_id=owner_id, phase=5).order_by(DocumentRecord.id).all()
        assert len(documents) == 2
        assert db.session.get(DocumentRecord, old_document_id).source_ids == old_sources
        assert documents[1].source_ids == [ids['phase_5']]
        assert documents[1].venture_id == ids['active']
        assert ApprovalRecord.query.filter_by(user_id=owner_id, target_id=ids['phase_5']).one().venture_id == ids['active']


@pytest.mark.parametrize('revoked', [False, True])
def test_current_deliverable_links_ignore_other_owner_venture_and_revoked_approvals(app, client, revoked):
    from src.models.assessment import db
    from src.models.vos_records import ApprovalRecord, DocumentRecord, VersionRecord

    registration = _register(client)
    ids = _seed_selection_history(app, registration)
    owner_id = registration['user']['id']
    with app.app_context():
        model, _ = deliverables_routes._load_model('phase_5')
        record = db.session.get(model, ids['phase_5'])
        record.deliverable_status = 'APPROVED'
        doc = DocumentRecord(
            user_id=owner_id, venture_id=ids['active'], phase=5, document_type='DELIVERABLE',
            title='Exact current document', source_ids=[record.id], status='APPROVED',
        )
        approval = ApprovalRecord(
            user_id=owner_id, venture_id=ids['active'], phase=5, approval_type='DELIVERABLE',
            target_type='deliverable', target_id=record.id, status='APPROVED',
        )
        version = VersionRecord(
            user_id=owner_id, venture_id=ids['active'], phase=5,
            target_type='deliverable', target_id=record.id, source_version='exact-current-version',
        )
        db.session.add_all([doc, approval, version])
        db.session.flush()
        expected = (doc.id, approval.id, version.id)
        for user_id, venture_id, phase in (
            (ids['other'], ids['active'], 5),
            (owner_id, ids['archived'], 5),
            (owner_id, ids['active'], 4),
        ):
            db.session.add_all([
                DocumentRecord(
                    user_id=user_id, venture_id=venture_id, phase=phase, document_type='DELIVERABLE',
                    title='Not the current identity', source_ids=[record.id], status='APPROVED',
                ),
                ApprovalRecord(
                    user_id=user_id, venture_id=venture_id, phase=phase, approval_type='DELIVERABLE',
                    target_type='deliverable', target_id=record.id, status='APPROVED',
                ),
                VersionRecord(
                    user_id=user_id, venture_id=venture_id, phase=phase,
                    target_type='deliverable', target_id=record.id, source_version='not-current-identity',
                ),
            ])
        if revoked:
            db.session.add(ApprovalRecord(
                user_id=owner_id, venture_id=ids['active'], phase=5, approval_type='DELIVERABLE',
                target_type='deliverable', target_id=record.id, status='APPROVED',
                revoked_at=datetime.now(timezone.utc).replace(tzinfo=None),
            ))
            expected = (doc.id, None, version.id)
        db.session.commit()
        assert deliverables_routes._get_vos_links(owner_id, 5) == expected


@pytest.mark.parametrize('current_status', ['APPROVED', 'DRAFT'])
def test_export_document_history_never_downgrades_a_prior_approval(app, client, current_status):
    from src.models.vos_records import DocumentRecord
    from src.services.vos_record_service import VentureOperatingRecordService

    registration = _register(client)
    ids = _seed_selection_history(app, registration)
    owner_id = registration['user']['id']
    with app.app_context():
        service = VentureOperatingRecordService()
        service.record_deliverable_approved(owner_id, ids['active'], 'phase_5', ids['phase_5'], phase=5)
        original = DocumentRecord.query.filter_by(user_id=owner_id, phase=5).one()
        original_id = original.id
        service.record_deliverable_exported(
            owner_id, ids['active'], 'phase_5', 'Concept result', phase=5,
            deliverable_id=ids['phase_5'], deliverable_status=current_status,
        )
        records = DocumentRecord.query.filter_by(user_id=owner_id, phase=5).order_by(DocumentRecord.id).all()
        assert records[0].id == original_id
        assert records[0].status == 'APPROVED'
        assert records[0].source_ids == [ids['phase_5']]
        if current_status == 'DRAFT':
            assert len(records) == 2
            assert records[1].status == 'GENERATED'
            assert records[1].source_ids == [ids['phase_5']]
        else:
            assert len(records) == 1


@pytest.mark.parametrize(
    ('effective_status', 'expected_ready'),
    [('EXTERNAL_READY', True), ('NEEDS_REVIEW', False), ('BLOCKED', False)],
)
def test_venture_snapshot_export_uses_centrally_gated_effective_status(
    app, client, monkeypatch, effective_status, expected_ready,
):
    from src.services.venture_cockpit_service import VentureCockpitService

    registration = _register(client)
    deliverable = {
        'exists': True,
        'status': 'APPROVED',
        'effective_status': effective_status,
        'external_ready': effective_status == 'EXTERNAL_READY',
        'stale_reasons': [],
    }
    monkeypatch.setattr(
        VentureCockpitService,
        'build',
        lambda _self, _user_id: {
            'evidence_quality': {},
            'top_blockers': [],
            'do_not_do_warnings': [],
            'validated_phase_count': 7,
        },
    )
    monkeypatch.setattr(
        VentureStateService,
        'get_or_compute',
        lambda _self, _user_id: {
            'deliverables': {'phase_1': deliverable},
            'phase_gates': {'self_discovery': {'status': 'VALIDATED_COMPLETE'}},
            'validated_phase_count': 7,
        },
    )

    response = client.get(
        '/api/v1/export/venture-snapshot',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 200
    phase_1 = next(
        item for item in response.get_json()['snapshot']['deliverables']
        if item['phase_key'] == 'phase_1'
    )
    assert phase_1['status'] == 'APPROVED'
    assert phase_1['effective_status'] == effective_status
    assert phase_1['external_ready'] is expected_ready
