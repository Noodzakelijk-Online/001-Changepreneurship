"""Comprehensive tests for M1-1: First-Class Dutch Stichting & ANBI Track ([FEAT-STG-01])."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import sys

import pytest

from src.models.assessment import User, UserSession, db
from src.models.venture_record import VentureRecord
from src.services.audience_document_service import (
    AUDIENCE_TARGETS,
    STICHTING_DOCUMENT_TEMPLATES,
    AudienceDocumentService,
)
from src.services.startup_formation_service import StartupFormationService
from src.services.stichting_anbi_service import StichtingAnbiService


@pytest.fixture
def stichting_auth(app):
    with app.app_context():
        user = User(
            username='stichting-founder',
            email='stichting@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()

        token = 'stichting-test-token-001'
        session = UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        )
        db.session.add(session)

        venture = VentureRecord(
            user_id=user.id,
            idea_raw='Buurtbibliotheek & Digitaal Onderwijs Nederland',
            idea_clarified='Stichting Digitaal Meedoen',
            problem_statement='Digital literacy gap among low-income residents in Dutch municipalities.',
            target_user_hypothesis='Neighborhood residents, community centers, and municipal partners.',
            value_proposition='Free peer-led digital skills workshops and open educational toolkits.',
            venture_type='NONPROFIT',
            entity_track='STICHTING',
            legal_form='stichting_anbi',
            is_active=True,
        )
        db.session.add(venture)
        db.session.commit()
        user_id = user.id
        venture_id = venture.id

    return {'Authorization': f'Bearer {token}'}, user_id, venture_id


def test_venture_record_exposes_entity_track_and_legal_form(app, stichting_auth):
    _, user_id, venture_id = stichting_auth
    with app.app_context():
        venture = db.session.get(VentureRecord, venture_id)
        assert venture is not None
        assert venture.entity_track == 'STICHTING'
        assert venture.legal_form == 'stichting_anbi'
        data = venture.to_dict()
        assert data['entity_track'] == 'STICHTING'
        assert data['legal_form'] == 'stichting_anbi'
        assert data['user_id'] == user_id


def test_anbi_90_percent_boundary_uses_exact_decimal_math():
    failing = StichtingAnbiService.evaluate_anbi_readiness({
        'legal_form': 'stichting_anbi',
        'algemeen_nut_spend_eur': 8999,
        'total_spend_eur': 10000,
        'has_voorzitter': True,
        'has_secretaris': True,
        'has_penningmeester': True,
        'has_liquidation_anbi_clause': True,
        'has_beleidsplan': True,
        'has_publication_url': True,
        'integrity_declaration_confirmed': True,
    })
    assert failing['algemeen_nut_share_percent'] == 89.99
    assert failing['algemeen_nut_compliant'] is False
    assert failing['anbi_eligible'] is False
    assert failing['readiness_status'] == 'NEEDS_REMEDIATION'
    assert any(b['id'] == 'algemeen_nut_90_pct' for b in failing['blockers'])

    passing = StichtingAnbiService.evaluate_anbi_readiness({
        'legal_form': 'stichting_anbi',
        'algemeen_nut_spend_eur': 9000,
        'total_spend_eur': 10000,
        'board_members': [
            {'role': 'voorzitter', 'name': 'Jan de Vries', 'receives_salary': False},
            {'role': 'secretaris', 'name': 'Sanne Bakker', 'receives_salary': False},
            {'role': 'penningmeester', 'name': 'Kees Jansen', 'receives_salary': False},
        ],
        'has_liquidation_anbi_clause': True,
        'has_beleidsplan': True,
        'has_publication_url': True,
        'integrity_declaration_confirmed': True,
    })
    assert passing['algemeen_nut_share_percent'] == 90.0
    assert passing['algemeen_nut_compliant'] is True
    assert passing['anbi_eligible'] is True
    assert passing['readiness_status'] == 'ANBI_READY'
    assert passing['credit_cost'] == 0
    assert '019-FAB' in passing['scope_boundary']


def test_anbi_rejects_paid_board_missing_role_and_majority_control():
    res = StichtingAnbiService.evaluate_anbi_readiness({
        'legal_form': 'stichting_anbi',
        'algemeen_nut_share_percent': 95,
        'board_members': [
            {'role': 'voorzitter', 'name': 'Alex', 'receives_salary': True, 'is_family_related': True},
            {'role': 'secretaris', 'name': 'Sam', 'receives_salary': False, 'is_family_related': True},
        ],
        'has_liquidation_anbi_clause': False,
        'has_beleidsplan': True,
        'has_publication_url': True,
        'integrity_declaration_confirmed': True,
    })
    blocker_ids = {b['id'] for b in res['blockers']}
    assert 'three_role_bestuur' in blocker_ids
    assert 'beschikkingsmacht' in blocker_ids
    assert 'beloningsbeleid' in blocker_ids
    assert 'liquidation_clause' in blocker_ids
    assert res['anbi_eligible'] is False


def test_anbi_sbbi_alternative_when_below_90_percent_and_social_interest():
    res = StichtingAnbiService.evaluate_anbi_readiness({
        'legal_form': 'stichting',
        'algemeen_nut_share_percent': 60,
        'has_voorzitter': True,
        'has_secretaris': True,
        'has_penningmeester': True,
        'social_interest_sbbi': True,
        'has_liquidation_anbi_clause': True,
        'has_beleidsplan': True,
        'has_publication_url': True,
        'integrity_declaration_confirmed': True,
    })
    assert res['anbi_eligible'] is False
    assert res['sbbi_alternative'] is True
    assert res['readiness_status'] == 'SBBI_ELIGIBLE'


def test_subsidy_budget_and_sroi_scorecard_deterministic():
    res = StichtingAnbiService.build_subsidy_budget({
        'municipal_subsidy_eur': 45000,
        'oranje_fonds_eur': 15000,
        'vsbfonds_eur': 10000,
        'rvo_grant_eur': 0,
        'philanthropic_grants_eur': 5000,
        'private_donations_eur': 5000,
        'algemeen_nut_program_eur': 72000,
        'fundraising_cost_eur': 4000,
        'governance_overhead_eur': 4000,
        'cash_reserve_eur': 10000,
        'target_beneficiaries_count': 400,
        'estimated_social_value_eur': 240000,
    })
    summary = res['funding_summary']
    assert res['equity_applicable'] is False
    assert res['dividend_distribution_prohibited'] is True
    assert summary['total_funding_eur'] == 80000.0
    assert summary['total_budget_eur'] == 80000.0
    assert summary['algemeen_nut_share_percent'] == 90.0
    assert summary['anbi_90_percent_compliant'] is True
    assert summary['funding_gap_eur'] == 0.0
    assert res['sroi_scorecard']['cost_per_beneficiary_eur'] == 200.0
    assert res['sroi_scorecard']['sroi_ratio'] == 3.0
    assert res['credit_cost'] == 0


def test_stichting_routes_enforce_auth_and_validation(client, stichting_auth):
    headers, _, _ = stichting_auth

    for path in (
        '/api/v1/venture/stichting/anbi-check',
        '/api/v1/venture/stichting/subsidy-budget',
        '/api/v1/venture/stichting/beleidsplan-export',
    ):
        unauth = client.post(path, json={})
        assert unauth.status_code == 401

    bad_anbi = client.post(
        '/api/v1/venture/stichting/anbi-check',
        json={'legal_form': 'bv', 'algemeen_nut_share_percent': 95},
        headers=headers,
    )
    assert bad_anbi.status_code == 400
    assert bad_anbi.get_json()['error_code'] == 'INVALID_STICHTING_ANBI_PAYLOAD'

    bad_budget = client.post(
        '/api/v1/venture/stichting/subsidy-budget',
        json={'algemeen_nut_program_eur': -100},
        headers=headers,
    )
    assert bad_budget.status_code == 400
    assert bad_budget.get_json()['error_code'] == 'INVALID_STICHTING_BUDGET_PAYLOAD'


def test_stichting_routes_happy_path_and_exports(client, stichting_auth, monkeypatch):
    headers, _, _ = stichting_auth

    anbi_resp = client.post(
        '/api/v1/venture/stichting/anbi-check',
        json={
            'legal_form': 'stichting_anbi',
            'algemeen_nut_spend_eur': 92000,
            'total_spend_eur': 100000,
            'board_members': [
                {'role': 'voorzitter', 'name': 'A. Voorzitter'},
                {'role': 'secretaris', 'name': 'B. Secretaris'},
                {'role': 'penningmeester', 'name': 'C. Penningmeester'},
            ],
            'has_liquidation_anbi_clause': True,
            'has_beleidsplan': True,
            'has_publication_url': True,
            'integrity_declaration_confirmed': True,
            'persist_track': True,
        },
        headers=headers,
    )
    assert anbi_resp.status_code == 200
    anbi_data = anbi_resp.get_json()
    assert anbi_data['readiness_status'] == 'ANBI_READY'
    assert anbi_data['anbi_eligible'] is True

    budget_resp = client.post(
        '/api/v1/venture/stichting/subsidy-budget',
        json={
            'municipal_subsidy_eur': 30000,
            'oranje_fonds_eur': 20000,
            'algemeen_nut_program_eur': 46000,
            'fundraising_cost_eur': 2000,
            'governance_overhead_eur': 2000,
            'target_beneficiaries_count': 200,
            'estimated_social_value_eur': 150000,
        },
        headers=headers,
    )
    assert budget_resp.status_code == 200
    budget_data = budget_resp.get_json()
    assert budget_data['funding_summary']['anbi_90_percent_compliant'] is True

    # JSON Beleidsplan export
    json_exp = client.post(
        '/api/v1/venture/stichting/beleidsplan-export',
        json={'format': 'json', 'rsin': '861234567', 'publication_url': 'https://digitaalmeedoen.nl/anbi'},
        headers=headers,
    )
    assert json_exp.status_code == 200
    exp_payload = json_exp.get_json()
    assert exp_payload['document']['target'] == 'ANBI_BELEIDSPLAN'
    assert 'Stichting Digitaal Meedoen' in exp_payload['document']['title']
    assert '861234567' in exp_payload['markdown']

    # HTML Beleidsplan export
    html_exp = client.post(
        '/api/v1/venture/stichting/beleidsplan-export',
        json={'format': 'html', 'branding': 'CO_BRANDED', 'brand_name': 'Oranje Fonds'},
        headers=headers,
    )
    assert html_exp.status_code == 200
    assert html_exp.content_type.startswith('text/html')
    assert 'Oranje Fonds' in html_exp.data.decode('utf-8')

    # PDF Beleidsplan export with mocked PDF renderer
    monkeypatch.setitem(
        sys.modules,
        'src.services.pdf_renderer',
        SimpleNamespace(render_html_pdf=lambda _html: b'%PDF-1.7\n%stichting\n%%EOF'),
    )
    pdf_exp = client.post(
        '/api/v1/venture/stichting/beleidsplan-export',
        json={'format': 'pdf'},
        headers=headers,
    )
    assert pdf_exp.status_code == 200
    assert pdf_exp.content_type == 'application/pdf'
    assert pdf_exp.data.startswith(b'%PDF-')


def test_audience_service_keeps_six_targets_and_routes_stichting_grant_proposal(app, stichting_auth):
    _, user_id, _ = stichting_auth
    assert len(AUDIENCE_TARGETS) == 6
    assert 'ANBI_BELEIDSPLAN' in STICHTING_DOCUMENT_TEMPLATES

    with app.app_context():
        svc = AudienceDocumentService()
        grant_doc = svc.generate_audience_document(user_id=user_id, target='GRANT_PROPOSAL')
        assert grant_doc['entity_track'] == 'STICHTING'
        assert 'Beleidsplan' in grant_doc['target_label']
        sec_keys = {s['key'] for s in grant_doc['sections']}
        assert 'stichting_statuten_and_mission' in sec_keys
        assert 'three_role_bestuur_and_beloningsbeleid' in sec_keys
        assert 'algemeen_nut_spend_and_subsidy_plan' in sec_keys
        assert 'sroi_impact_scorecard' in sec_keys

        beleidsplan = svc.generate_stichting_beleidsplan(user_id=user_id)
        assert beleidsplan['target'] == 'ANBI_BELEIDSPLAN'
        assert len(AUDIENCE_TARGETS) == 6


def test_startup_formation_service_stichting_anbi_checklist():
    res = StartupFormationService.evaluate({
        'entity_track': 'STICHTING',
        'legal_form': 'stichting_anbi',
    })
    assert res['recommendation_code'] == 'STICHTING'
    assert res['entity_track'] == 'STICHTING'
    assert res['legal_form'] == 'stichting_anbi'
    assert res['tax_break_even_point_eur'] is None
    step_ids = {s['id'] for s in res['formation_checklist']}
    assert 'stg_uitkeringsverbod' in step_ids
    assert 'stg_three_role_bestuur' in step_ids
    assert 'stg_anbi_beleidsplan_pub' in step_ids


def test_unnamed_board_members_fail_three_role_bestuur_even_with_role_booleans(client, stichting_auth):
    headers, _, _ = stichting_auth
    payload = {
        'legal_form': 'stichting_anbi',
        'algemeen_nut_spend_eur': 95000,
        'total_spend_eur': 100000,
        'board_members': [
            {'role': 'voorzitter', 'name': ''},
            {'role': 'secretaris', 'name': '   '},
            {'role': 'penningmeester', 'name': ''},
        ],
        'has_voorzitter': True,
        'has_secretaris': True,
        'has_penningmeester': True,
        'has_liquidation_anbi_clause': True,
        'has_beleidsplan': True,
        'has_publication_url': True,
        'integrity_declaration_confirmed': True,
    }
    direct = StichtingAnbiService.evaluate_anbi_readiness(payload)
    assert direct['anbi_eligible'] is False
    assert direct['board_governance']['all_three_roles_filled'] is False
    assert any(b['id'] == 'three_role_bestuur' for b in direct['blockers'])

    resp = client.post('/api/v1/venture/stichting/anbi-check', json=payload, headers=headers)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body['anbi_eligible'] is False
    assert body['board_governance']['all_three_roles_filled'] is False
    assert any(b['id'] == 'three_role_bestuur' for b in body['blockers'])


def test_beleidsplan_preserves_sub_90_percent_budget_compliance_without_false_positive(app, client, stichting_auth):
    headers, user_id, _ = stichting_auth

    # Direct build_beleidsplan_data must never OR-override a non-compliant >0 budget
    sub90_budget = StichtingAnbiService.build_subsidy_budget({
        'algemeen_nut_program_eur': 40000,
        'fundraising_cost_eur': 10000,
        'governance_overhead_eur': 10000,
    })
    assert sub90_budget['funding_summary']['algemeen_nut_share_percent'] == 66.67
    assert sub90_budget['funding_summary']['anbi_90_percent_compliant'] is False

    optimistic_anbi = {
        'algemeen_nut_share_percent': 92.0,
        'algemeen_nut_compliant': True,
    }
    beleidsplan = StichtingAnbiService.build_beleidsplan_data(
        venture_name='Stichting Sub90',
        anbi_check=optimistic_anbi,
        subsidy_budget=sub90_budget,
    )
    meta = beleidsplan['anbi_publication_metadata']
    assert meta['algemeen_nut_share_percent'] == 66.67
    assert meta['anbi_90_percent_compliant'] is False

    # End-to-end service & route export with sub-90% budget
    with app.app_context():
        doc = AudienceDocumentService().generate_stichting_beleidsplan(
            user_id=user_id,
            overrides={
                'algemeen_nut_program_eur': 40000,
                'fundraising_cost_eur': 10000,
                'governance_overhead_eur': 10000,
            },
        )
        doc_meta = doc['stichting_metadata']['anbi_publication_metadata']
        assert doc_meta['algemeen_nut_share_percent'] == 66.67
        assert doc_meta['anbi_90_percent_compliant'] is False

    resp = client.post(
        '/api/v1/venture/stichting/beleidsplan-export',
        json={
            'format': 'json',
            'algemeen_nut_program_eur': 40000,
            'fundraising_cost_eur': 10000,
            'governance_overhead_eur': 10000,
        },
        headers=headers,
    )
    assert resp.status_code == 200
    exported_meta = resp.get_json()['document']['stichting_metadata']['anbi_publication_metadata']
    assert exported_meta['algemeen_nut_share_percent'] == 66.67
    assert exported_meta['anbi_90_percent_compliant'] is False
    assert '66.67%' in resp.get_json()['markdown']
    assert 'ANBI >= 90% compliant: No' in resp.get_json()['markdown']


def test_beleidsplan_export_without_budget_reports_pending_and_never_fabricates_92_percent(client, stichting_auth):
    headers, _, _ = stichting_auth

    # 1. No budget/spend/share fields -> Pending, never fabricated 92.0% / Yes
    no_budget_resp = client.post(
        '/api/v1/venture/stichting/beleidsplan-export',
        json={
            'venture_name': 'Stichting NoBudget',
            'legal_form': 'stichting_anbi',
            'format': 'json',
        },
        headers=headers,
    )
    assert no_budget_resp.status_code == 200
    no_budget_payload = no_budget_resp.get_json()
    no_budget_meta = no_budget_payload['document']['stichting_metadata']['anbi_publication_metadata']
    assert no_budget_meta['algemeen_nut_share_percent'] == 0.0
    assert no_budget_meta['anbi_90_percent_compliant'] is False
    assert '92.0%' not in no_budget_payload['markdown']
    assert 'ANBI >= 90% compliant: Yes' not in no_budget_payload['markdown']
    assert 'ANBI >= 90% compliant: Pending' in no_budget_payload['markdown']

    # 2. >= 90% budget -> Yes
    compliant_resp = client.post(
        '/api/v1/venture/stichting/beleidsplan-export',
        json={
            'venture_name': 'Stichting Compliant',
            'legal_form': 'stichting_anbi',
            'format': 'json',
            'algemeen_nut_program_eur': 92000,
            'fundraising_cost_eur': 4000,
            'governance_overhead_eur': 4000,
        },
        headers=headers,
    )
    assert compliant_resp.status_code == 200
    compliant_payload = compliant_resp.get_json()
    compliant_meta = compliant_payload['document']['stichting_metadata']['anbi_publication_metadata']
    assert compliant_meta['algemeen_nut_share_percent'] == 92.0
    assert compliant_meta['anbi_90_percent_compliant'] is True
    assert 'ANBI >= 90% compliant: Yes' in compliant_payload['markdown']
