from types import SimpleNamespace
from uuid import uuid4

from src.models.assessment import db
from src.models.business_development import BusinessDevData
from src.models.vos_records import DocumentRecord
from src.routes import phase6 as phase6_routes
from src.services.phase6_business_dev_service import Phase6BusinessDevService


def _register(client, label):
    suffix = uuid4().hex[:10]
    response = client.post('/api/auth/register', json={
        'username': f'{label}-{suffix}',
        'email': f'{label}-{suffix}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert response.status_code == 201
    return response.json


def test_document_projection_uses_founder_inputs_without_inventing_financials():
    service = Phase6BusinessDevService()
    responses = {
        'bd-s1-1': 'A venture summary supplied by the founder',
        'bd-s1-2': 'A clear value proposition',
        'bd-s2-1': 'Subscription revenue',
        'bd-s2-2': 'Monthly pricing',
        'bd-s2-3': 'Hosting and support costs',
        'bd-s3-1': 'First ten pilot customers',
        'bd-s4-1': 'Structure to be confirmed with an advisor',
    }

    documents = service.generate_documents(
        venture=SimpleNamespace(idea_raw='Founder venture'),
        responses=responses,
        environment={'readiness_score': 25, 'readiness_level': 'CRITICAL', 'decision': 'PAUSE_AND_VALIDATE'},
        source_records=[{'type': 'BusinessDevData', 'id': 9}],
    )

    assert set(documents) == {'PITCH_DECK', 'FINANCIAL_MODEL', 'SOP'}
    pitch = documents['PITCH_DECK']['document_content']
    assert pitch['review_status'] == 'DRAFT_FOR_FOUNDER_REVIEW'
    assert pitch['source_records'] == [{'type': 'BusinessDevData', 'id': 9}]
    assert len(pitch['slides']) == 7
    assert pitch['slides'][0]['key'] == 'overview'
    assert pitch['slides'][0]['items'][0]['source'] == 'Phase 6 · Venture summary'
    assert pitch['slides'][0]['items'][0]['value'] == 'A venture summary supplied by the founder'
    assert pitch['slides'][0]['items'][0]['evidence_ids'] == []
    assert pitch['slides'][1]['items'][0]['value'] is None
    assert pitch['slides'][1]['completeness'] == 'PARTIAL'
    assert any(
        item['value'] == 'A venture summary supplied by the founder'
        for section in pitch['sections'] for item in section['items']
    )
    assert any('not independently verified' in warning.lower() for warning in pitch['warnings'])

    finance = documents['FINANCIAL_MODEL']['document_content']
    assert any('no numeric forecast has been inferred' in warning.lower() for warning in finance['warnings'])
    projection = next(section for section in finance['sections'] if section['key'] == 'structured_projection')
    assert projection['projection']['status'] == 'NOT_PROVIDED'

    sop = documents['SOP']['document_content']
    assert any('does not certify legal' in warning for warning in sop['warnings'])


def test_document_projection_carries_computed_phase4_financial_model_through():
    structured_model = {
        'status': 'COMPUTED',
        'starting_cash_available': 12500,
        'break_even_year': 2,
        'estimated_runway_months': 14,
        'annual_projections': [{'year': 1, 'revenue': 24000, 'costs': 18000}],
    }
    document = Phase6BusinessDevService().generate_documents(
        venture=SimpleNamespace(idea_raw='Venture'),
        responses={},
        environment={},
        phase4_blueprint={'financial_model': structured_model},
    )['FINANCIAL_MODEL']['document_content']

    projection = next(section for section in document['sections'] if section['key'] == 'structured_projection')
    assert projection['projection'] == structured_model
    assert not any('no numeric forecast' in warning.lower() for warning in document['warnings'])


def test_phase6_document_detail_is_authenticated_and_owner_scoped(client):
    owner = _register(client, 'document-owner')
    other = _register(client, 'document-other')
    db.session.add(DocumentRecord(
        user_id=owner['user']['id'],
        venture_id=None,
        phase=6,
        document_type='PITCH_DECK',
        title='Owned draft',
        status='GENERATED',
        source_ids=[],
        evidence_ids=[],
        document_content={'sections': [{'title': 'Private section'}]},
    ))
    db.session.commit()

    owner_response = client.get('/api/v1/phase6/documents', headers={
        'Authorization': f"Bearer {owner['session_token']}",
    })
    other_response = client.get('/api/v1/phase6/documents', headers={
        'Authorization': f"Bearer {other['session_token']}",
    })
    anonymous_response = client.application.test_client().get('/api/v1/phase6/documents')

    assert owner_response.status_code == 200
    assert owner_response.json['documents'][0]['document_content']['sections'][0]['title'] == 'Private section'
    assert other_response.status_code == 200
    assert other_response.json['documents'] == []
    assert anonymous_response.status_code == 401


def test_phase6_submit_persists_three_reviewable_documents(client, monkeypatch):
    owner = _register(client, 'document-submit')
    monkeypatch.setattr(phase6_routes, 'require_phase_unlocked', lambda *_args: None)
    db.session.add(BusinessDevData(
        user_id=owner['user']['id'],
        responses={
            'bd-s1-1': 'Founder supplied summary',
            'bd-s1-2': 'Founder supplied value',
            'bd-s2-1': 'Founder supplied revenue model',
            'bd-s3-1': 'Founder supplied first customer',
            'bd-s4-1': 'Founder supplied structure note',
        },
        completed=False,
    ))
    db.session.commit()

    submitted = client.post('/api/v1/phase6/submit', headers={
        'Authorization': f"Bearer {owner['session_token']}",
    })
    assert submitted.status_code == 201, submitted.json
    assert {item['document_type'] for item in submitted.json['documents']} == {
        'PITCH_DECK', 'FINANCIAL_MODEL', 'SOP',
    }

    details = client.get('/api/v1/phase6/documents', headers={
        'Authorization': f"Bearer {owner['session_token']}",
    })
    assert details.status_code == 200
    finance = next(item for item in details.json['documents'] if item['document_type'] == 'FINANCIAL_MODEL')
    assert finance['document_content']['review_status'] == 'DRAFT_FOR_FOUNDER_REVIEW'
    assert any('no numeric forecast has been inferred' in warning.lower()
               for warning in finance['document_content']['warnings'])

    workspace = client.get('/api/v1/venture-environment/workspace', headers={
        'Authorization': f"Bearer {owner['session_token']}",
    })
    assert workspace.status_code == 200
    modules = {item['id']: item for item in workspace.json['components']}
    for module_id in ('pitch_materials', 'financial_model', 'sops_workflows'):
        module = modules[module_id]
        assert module['exists'] is True
        assert module['status'] == 'DRAFT'
        assert module['action']['url'] == '/venture-environment?tab=documents'

    changed = client.patch('/api/v1/phase6/business-dev', headers={
        'Authorization': f"Bearer {owner['session_token']}",
    }, json={'responses': {'bd-s1-1': 'Updated founder summary'}})
    assert changed.status_code == 200
    stale_documents = client.get('/api/v1/phase6/documents', headers={
        'Authorization': f"Bearer {owner['session_token']}",
    }).json['documents']
    assert {item['status'] for item in stale_documents} == {'STALE'}
    assert all(item['stale_reason'] for item in stale_documents)
