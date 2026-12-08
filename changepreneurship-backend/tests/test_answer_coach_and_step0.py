from uuid import uuid4

import pytest

from src.models import data_consent_log
from src.routes import phase1 as phase1_routes
from src.services.ai_context_builder import AIContextBuilder, SensitiveDataConsentRequired
from tests.assessment_test_data import authoritative_phase1_payload, phase1_headers


def _register(client, label='coach'):
    suffix = uuid4().hex[:8]
    resp = client.post('/api/auth/register', json={
        'username': f'{label}-{suffix}',
        'email': f'{label}-{suffix}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert resp.status_code == 201, resp.json
    return resp.json


def _auth(reg):
    return {'Authorization': f"Bearer {reg['session_token']}"}


def test_answer_coach_analyze_clarify_polish_bilingual(client):
    reg = _register(client, 'coach-api')
    headers = _auth(reg)

    # 1. Vague EN draft -> flags stuck/needs_focus + returns 3 clarifier prompts
    vague = client.post('/api/v1/assessment/answer-coach', headers=headers, json={
        'phase_id': 'self_discovery',
        'question_id': 'idea_description',
        'question_text': 'What are you trying to build?',
        'draft_text': 'An app for everyone',
        'locale': 'en',
        'mode': 'analyze',
    })
    assert vague.status_code == 200, vague.json
    assert vague.json['clarity_level'] in ('stuck', 'needs_focus')
    assert len(vague.json['clarifier_prompts']) == 3
    assert vague.json['governance']['auto_applied'] is False

    # 2. Stuck mode ('clarify') in NL synthesizes 2 suggestions strictly from micro-inputs
    clarify_nl = client.post('/api/v1/assessment/answer-coach', headers=headers, json={
        'phase_id': 'self_discovery',
        'question_id': 'idea_description',
        'draft_text': '',
        'locale': 'nl',
        'mode': 'clarify',
        'clarifier_answers': {
            'who': 'Zelfstandige fysiotherapeuten',
            'pain': '6 uur per week kwijt aan handmatige declaraties',
            'outcome': 'binnen 15 minuten foutloos afronden',
        },
    })
    assert clarify_nl.status_code == 200, clarify_nl.json
    suggs = clarify_nl.json['suggestions']
    assert len(suggs) == 2
    assert 'fysiotherapeuten' in suggs[0]['text'].lower()
    assert 'declaraties' in suggs[1]['text'].lower()
    assert 'interview' not in suggs[0]['text'].lower()

    # 3. Polish mode on strong draft gives high clarity score + structured options
    strong = client.post('/api/v1/assessment/answer-coach', headers=headers, json={
        'phase_id': 'self_discovery',
        'question_id': 'target_user_description',
        'draft_text': 'Solo dental clinic owners in Utrecht with 10+ monthly insurance claims struggling with manual errors',
        'locale': 'en',
        'mode': 'polish',
    })
    assert strong.status_code == 200, strong.json
    assert strong.json['clarity_score'] >= 70
    assert len(strong.json['suggestions']) == 2


def test_step0_founder_fit_honesty_gdpr_persistence_and_ckpg_propagation(app, client, monkeypatch):
    reg = _register(client, 'step0')
    uid = reg['user']['id']
    headers = _auth(reg)

    # 1. Unassessed user starts with honest incomplete state (no fabricated score)
    init_resp = client.get('/api/v1/step0/founder-fit', headers=headers)
    assert init_resp.status_code == 200, init_resp.json
    assert init_resp.json['completed'] is False
    assert init_resp.json['score'] is None
    assert init_resp.json['tier'] is None
    assert len(init_resp.json['dimensions']) == 8

    # 2. GDPR Art. 9 guard rejects sensitive medical/religious disclosures in optional reflection
    gdpr_bad = client.post('/api/v1/step0/founder-fit', headers=headers, json={
        'answers': {d['id']: 4 for d in init_resp.json['dimensions']},
        'reflection': 'My medical diagnosis is depression and bipolar treatment.',
    })
    assert gdpr_bad.status_code == 400

    # 3. Incomplete ratings rejected cleanly
    incomplete = client.post('/api/v1/step0/founder-fit', headers=headers, json={
        'answers': {'uncertainty_tolerance': 4},
    })
    assert incomplete.status_code == 400

    # 4. Valid Step 0 low-headroom save -> STRENGTHEN_FOUNDATION_FIRST
    low_answers = {d['id']: 2 for d in init_resp.json['dimensions']}
    low_save = client.post('/api/v1/step0/founder-fit', headers=headers, json={
        'answers': low_answers,
        'reflection': 'Excited to start lean, working on cold customer outreach.',
    })
    assert low_save.status_code == 200, low_save.json
    assert low_save.json['completed'] is True
    assert low_save.json['score'] == 40
    assert low_save.json['tier'] == 'STRENGTHEN_FOUNDATION_FIRST'

    # 5. Valid Step 0 high-readiness save -> READY_TO_BUILD
    high_answers = {d['id']: 5 for d in init_resp.json['dimensions']}
    high_save = client.post('/api/v1/step0/founder-fit', headers=headers, json={
        'answers': high_answers,
        'reflection': 'Ready to test 5 real customers per week.',
    })
    assert high_save.status_code == 200, high_save.json
    assert high_save.json['score'] == 100
    assert high_save.json['tier'] == 'READY_TO_BUILD'

    # 6. Submitting Phase 1 preserves Step 0 data inside venture_tree_context
    p1 = client.post(
        '/api/v1/phase1/submit',
        headers=phase1_headers(reg['session_token']),
        json=authoritative_phase1_payload(),
    )
    assert p1.status_code == 200, p1.json

    after_p1 = client.get('/api/v1/step0/founder-fit', headers=headers)
    assert after_p1.status_code == 200
    assert after_p1.json['completed'] is True
    assert after_p1.json['score'] == 100

    # 7. Propagates to CKPG v3.0 FACT_STEP0_FOUNDER_FIT & AIContextBuilder respects SENSITIVE_DATA consent
    kg_resp = client.get('/api/v1/knowledge-graph/context', headers=headers)
    assert kg_resp.status_code == 200
    facts_by_id = {f['id']: f for f in kg_resp.json['facts']}
    assert facts_by_id['FACT_STEP0_FOUNDER_FIT']['populated'] is True
    assert '100%' in facts_by_id['FACT_STEP0_FOUNDER_FIT']['summary']

    builder = AIContextBuilder()
    with app.app_context():
        monkeypatch.setattr(
            data_consent_log,
            'get_user_consent_status',
            lambda _uid, *, for_update=False: {data_consent_log.CATEGORY_SENSITIVE: False},
        )
        with pytest.raises(SensitiveDataConsentRequired):
            builder.build_venture_context(uid)

        monkeypatch.setattr(
            data_consent_log,
            'get_user_consent_status',
            lambda _uid, *, for_update=False: {data_consent_log.CATEGORY_SENSITIVE: True},
        )
        ctx = builder.build_venture_context(uid)
        assert any(af['id'] == 'FACT_STEP0_FOUNDER_FIT' for af in ctx['knowledge_graph']['active_facts'])
