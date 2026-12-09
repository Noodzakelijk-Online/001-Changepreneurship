"""Tests for startup formation, equity vesting, runway unit economics, and VOS routes."""
from datetime import datetime, timedelta
import pytest
from src.models.assessment import User, UserSession, db
from src.services.startup_formation_service import StartupFormationService
from src.services.equity_vesting_service import EquityVestingService
from src.services.runway_unit_economics_service import RunwayUnitEconomicsService


@pytest.fixture
def auth_headers(app):
    with app.app_context():
        user = User(username='founder-tools-test', email='founder-tools@example.com', password_hash='hashed')
        db.session.add(user)
        db.session.flush()

        token = 'test-token-tools-123'
        session = UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        )
        db.session.add(session)
        db.session.commit()

        user_id = user.id

    return {'Authorization': f'Bearer {token}'}, user_id


def test_startup_formation_evaluator_solo_founder():
    res = StartupFormationService.evaluate({
        'founder_count': 1,
        'projected_annual_profit_eur': 45000,
        'liability_risk': 'LOW',
        'seeking_equity_funding': False,
    })
    assert res['recommendation_code'] == 'EENMANSZAAK'
    assert len(res['formation_checklist']) > 0
    assert any(s['id'] == 'step_kvk_registration' for s in res['formation_checklist'])


def test_startup_formation_evaluator_multi_founder_high_risk():
    res = StartupFormationService.evaluate({
        'founder_count': 2,
        'projected_annual_profit_eur': 120000,
        'liability_risk': 'HIGH',
        'seeking_equity_funding': True,
    })
    assert res['recommendation_code'] == 'BV'
    assert any(s['id'] == 'step_notary_incorporation' for s in res['formation_checklist'])
    assert any(s['id'] == 'step_ubo_registration' for s in res['formation_checklist'])


def test_equity_split_calculation():
    founders = [
        {
            'id': 'f1',
            'name': 'Alice (Tech & Idea)',
            'role_title': 'CTO',
            'hours_per_week': 40,
            'cash_invested_eur': 5000,
            'originator_of_idea': True,
            'technical_ip_creator': True,
            'domain_experience_years': 6,
            'full_time_commitment': True,
        },
        {
            'id': 'f2',
            'name': 'Bob (Commercial & Growth)',
            'role_title': 'CEO',
            'hours_per_week': 40,
            'cash_invested_eur': 15000,
            'originator_of_idea': False,
            'technical_ip_creator': False,
            'domain_experience_years': 4,
            'has_relevant_network': True,
            'full_time_commitment': True,
        },
    ]
    res = EquityVestingService.calculate_split(founders)
    assert len(res['founders']) == 2
    total = sum(f['calculated_equity_percent'] for f in res['founders'])
    assert round(total, 1) == 100.0
    terms = res['standard_vesting_terms']
    assert terms['total_vesting_months'] == 48
    assert terms['cliff_months'] == 12


def test_runway_unit_economics_simulation():
    res = RunwayUnitEconomicsService.simulate({
        'current_cash_reserve_eur': 60000,
        'monthly_fixed_costs_eur': 4000,
        'monthly_variable_costs_eur': 1000,
        'monthly_revenue_eur': 2000,
        'monthly_mrr_growth_percent': 10,
        'cac_acquisition_cost_eur': 200,
        'arpu_monthly_revenue_per_customer_eur': 60,
        'gross_margin_percent': 85,
        'monthly_churn_rate_percent': 3,
    })
    metrics = res['metrics']
    assert metrics['net_monthly_burn_eur'] == 3000.0
    assert metrics['runway_months'] == 20.0
    assert metrics['runway_status'] == 'EXCELLENT'
    assert metrics['ltv_cac_ratio'] > 5.0
    assert len(res['projections_24_months']) == 24
    assert len(res['sensitivity_analysis']) == 3


def test_startup_tools_api_endpoints(client, auth_headers):
    headers, _ = auth_headers

    # 1. Legal Entity Recommendation
    resp = client.post('/api/v1/venture/legal-entity-recommendation', json={
        'founder_count': 2,
        'seeking_equity_funding': True,
    }, headers=headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['recommendation_code'] == 'BV'

    # 1b. Stichting & ANBI Legal Entity Recommendation + Checklist
    resp = client.post('/api/v1/venture/legal-entity-recommendation', json={
        'entity_track': 'STICHTING',
        'legal_form': 'stichting_anbi',
    }, headers=headers)
    assert resp.status_code == 200
    stg_data = resp.get_json()
    assert stg_data['recommendation_code'] == 'STICHTING'
    assert stg_data['entity_track'] == 'STICHTING'
    assert stg_data['legal_form'] == 'stichting_anbi'
    assert any(s['id'] == 'stg_anbi_beleidsplan_pub' for s in stg_data['formation_checklist'])

    # 2. Formation Checklist
    resp = client.get('/api/v1/venture/formation-checklist?entity=BV', headers=headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['entity_code'] == 'BV'
    assert len(data['checklist']) >= 5

    resp_stg = client.get('/api/v1/venture/formation-checklist?entity=STICHTING_ANBI', headers=headers)
    assert resp_stg.status_code == 200
    stg_checklist = resp_stg.get_json()
    assert stg_checklist['entity_code'] == 'STICHTING_ANBI'
    assert any(s['id'] == 'stg_three_role_bestuur' for s in stg_checklist['checklist'])

    # 3. Equity Split
    resp = client.post('/api/v1/venture/equity-split', json={
        'founders': [
            {'name': 'Founder A', 'technical_ip_creator': True, 'hours_per_week': 40},
            {'name': 'Founder B', 'has_relevant_network': True, 'hours_per_week': 40},
        ]
    }, headers=headers)
    assert resp.status_code == 200
    assert len(resp.get_json()['founders']) == 2

    # 4. Unit Economics Simulator
    resp = client.post('/api/v1/venture/unit-economics-simulator', json={
        'current_cash_reserve_eur': 50000,
        'monthly_fixed_costs_eur': 5000,
        'monthly_revenue_eur': 1000,
    }, headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()['metrics']['net_monthly_burn_eur'] == 4000.0


def test_vos_new_endpoints(client, auth_headers):
    headers, _ = auth_headers

    # 1. Create Contact
    resp = client.post('/api/v1/vos/contacts', json={
        'name': 'Jan Jansen',
        'contact_type': 'CUSTOMER',
        'email': 'jan@example.com',
        'notes': 'Met at startup hub; interested in early pilot.',
    }, headers=headers)
    assert resp.status_code == 201
    contact = resp.get_json()['contact']
    assert contact['name'] == 'Jan Jansen'
    contact_id = contact['id']

    # 2. Create Outreach linked to Contact
    resp = client.post('/api/v1/vos/outreach', json={
        'contact_record_id': contact_id,
        'channel': 'EMAIL',
        'message_type': 'VALIDATION_INTERVIEW',
        'notes': 'Sent initial problem exploration questionnaire.',
    }, headers=headers)
    assert resp.status_code == 201
    outreach = resp.get_json()['outreach']
    assert outreach['channel'] == 'EMAIL'

    # 3. Create Task
    resp = client.post('/api/v1/vos/tasks', json={
        'title': 'Draft shareholder agreement',
        'priority': 4,
        'task_type': 'MANUAL_EXECUTION',
    }, headers=headers)
    assert resp.status_code == 201
    task = resp.get_json()['task']
    assert task['title'] == 'Draft shareholder agreement'
    task_id = task['id']

    # 4. Update Task status to COMPLETED
    resp = client.patch(f'/api/v1/vos/tasks/{task_id}', json={
        'status': 'COMPLETED',
    }, headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()['task']['status'] == 'COMPLETED'


def test_growth_strategy_evaluation_endpoint(client, auth_headers):
    headers, _ = auth_headers
    resp = client.post('/api/v1/venture/growth-strategy-simulator', json={
        'monthly_price': 150,
        'competitor_monthly_price': 100,
        'expected_monthly_revenue_per_customer': 150,
        'target_city': 'Amsterdam',
        'growth_route': 'organic',
        'experiment_hypothesis': 'Free trial with 5 pilot accounts will convert at 40%',
    }, headers=headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert 'status' in data
    assert 'signals' in data
    assert data['strategy']['city_density_assessment'] == 'major_city_candidate'
