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
        'concept_testing', 'business_development', 'prototype_testing',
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
