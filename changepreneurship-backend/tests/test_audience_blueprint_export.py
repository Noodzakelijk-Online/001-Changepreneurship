import sys
from types import SimpleNamespace
import pytest

from src.models.assessment import db
from src.models.venture_record import VentureRecord
from src.models.founder_profile import FounderReadinessProfile
from src.models.market_research import MarketValidityReport
from src.models.business_pillars import BusinessPillarsBlueprint, BusinessPillarsData
from src.models.business_development import VentureEnvironment, BusinessDevData
from src.services.audience_document_service import AUDIENCE_TARGETS


def _register(client, username='audience-tester', email='audience-tester@example.test'):
    response = client.post(
        '/api/auth/register',
        json={
            'username': username,
            'email': email,
            'password': 'Password12345!',
            'password_confirmation': 'Password12345!',
        },
    )
    assert response.status_code == 201
    return response.json


def _headers(registration):
    return {'Authorization': f"Bearer {registration['session_token']}"}


def _seed_complete_venture(app, user_id, venture_name='Solaris Logistics AI'):
    with app.app_context():
        venture = VentureRecord(
            user_id=user_id,
            idea_raw='AI routing for solar panel distribution',
            idea_clarified=venture_name,
            problem_statement='High fuel costs and missed delivery windows in solar installation logistics.',
            target_user_hypothesis='Regional solar panel installers and distributors',
            value_proposition='Autonomous route optimization reducing solar installation transit delays by 35%.',
            sector='clean_technology',
            is_active=True,
        )
        db.session.add(venture)
        db.session.flush()

        founder = FounderReadinessProfile(
            user_id=user_id,
            founder_type='SO',
            overall_readiness_level=4,
            recommended_route='CONTINUE',
        )
        db.session.add(founder)

        mvr = MarketValidityReport(
            user_id=user_id,
            venture_id=venture.id,
            report_data={
                'validity_score': 82,
                'verdict': 'Strong customer demand validated across 18 installer interviews.',
                'willingness_to_pay': True,
                'estimated_price_range': '€400-€750/month',
            },
        )
        db.session.add(mvr)

        pillars = BusinessPillarsData(
            user_id=user_id,
            venture_id=venture.id,
            pillars={
                'value_proposition': 'Dynamic routing engine saving 35% fuel for solar logistics.',
                'customer_structure': 'Commercial solar installers with 5+ vehicle fleets.',
                'revenue_model': 'Monthly tiered SaaS subscription (€499/fleet/month).',
                'cost_structure': 'Cloud hosting (AWS), mapping APIs (Google Maps), customer support.',
                'delivery_model': 'Web application and dispatch mobile dashboard.',
                'market_positioning': 'Vertical-specific solar transport optimization vs generic fleet trackers.',
                'operations': 'Continuous GPS dispatching, partner API integrations, automated invoicing.',
                'legal_structure': 'BV / Limited Liability Company.',
                'success_metrics': 'Net monthly churn < 2%, fleet route adherence > 94%.',
                'strategic_risks': 'API pricing escalation, fleet hardware installation delays.',
            },
            completed=True,
        )
        db.session.add(pillars)

        bp = BusinessPillarsBlueprint(
            user_id=user_id,
            venture_id=venture.id,
            coherence_score=88,
            ready_for_concept_testing=True,
            blueprint_data={
                'pricing_funding_assumptions': 'WTP confirmed. Target price €499/mo per 5-vehicle fleet.',
                'major_risks': 'API rate limits, customer onboarding friction.',
                'risk_register': [
                    {'risk': 'Mapping API price increases', 'likelihood': 3, 'impact': 4, 'mitigation': 'Cache route models and evaluate open-source routing engine fallbacks.'},
                    {'risk': 'Fleet hardware onboarding friction', 'likelihood': 2, 'impact': 3, 'mitigation': 'Provide self-install OBD-II plug-and-play beacons.'},
                ],
                'financial_model': {
                    'status': 'COMPUTED',
                    'starting_cash_available': 45000.0,
                    'estimated_runway_months': 14.5,
                    'break_even_year': 2,
                    'runway_method': 'Starting cash divided by monthly year-one burn.',
                    'projections': [
                        {'year': 1, 'revenue': 60000.0, 'costs': 96000.0, 'operating_profit': -36000.0, 'operating_margin_percent': -60.0},
                        {'year': 2, 'revenue': 180000.0, 'costs': 150000.0, 'operating_profit': 30000.0, 'operating_margin_percent': 16.67},
                        {'year': 3, 'revenue': 380000.0, 'costs': 260000.0, 'operating_profit': 120000.0, 'operating_margin_percent': 31.58},
                    ],
                },
            },
        )
        db.session.add(bp)

        bd = BusinessDevData(
            user_id=user_id,
            venture_id=venture.id,
            responses={
                'bd-s1-1': 'Solaris Logistics AI optimizes transport for renewable energy installers.',
                'bd-s1-2': '35% route transit reduction and automated customer arrival alerts.',
                'bd-s1-3': 'Regional solar distributors and installation contractors.',
                'bd-s1-4': 'First specialized clean-energy transport scheduling model.',
                'bd-s2-1': 'B2B subscription per fleet vehicle.',
                'bd-s2-2': 'Tiered pricing starting at €499/mo.',
                'bd-s2-3': 'Cloud hosting €1,500/mo, developer salaries €6,500/mo.',
                'bd-s2-4': 'Bootstrapped with €45,000 founder capital, exploring seed grant.',
                'bd-s3-1': '5 pilot letters of intent signed with regional Dutch installers.',
                'bd-s3-2': 'Direct sales at trade expos and cold outreach via LinkedIn.',
                'bd-s3-3': 'Public beta launch in Month 3, first 25 paying fleets by Month 6.',
                'bd-s3-4': 'Solar panel wholesale supplier partnership in Gelderland.',
                'bd-s4-1': 'Besloten Vennootschap (BV) incorporated in the Netherlands.',
                'bd-s4-2': 'Agile 2-week development sprints, weekly customer feedback triage.',
                'bd-s4-3': 'GitHub, AWS ECS, Stripe Billing, Linear, Mixpanel.',
                'bd-s4-4': 'Retained startup legal counsel and corporate accountant.',
                'bd-s5-1': 'Driver compliance and dispatch adoption pushback.',
                'bd-s5-2': 'Driver incentive rewards and mobile UI designed for rapid single-tap use.',
                'bd-s5-3': 'Finalize pilot contracts and deploy hardware beacons.',
                'bd-s5-4': 'Onboard 10 pilot fleets and measure fuel savings metrics.',
                'bd-s5-5': 'Publish verified case study and open inbound signups.',
            },
            completed=True,
        )
        db.session.add(bd)

        env = VentureEnvironment(
            user_id=user_id,
            venture_id=venture.id,
            readiness_score=85,
            operational_ready=True,
            decision='PROCEED_TO_PROTOTYPE',
            environment_data={
                'readiness_score': 85,
                'decision': 'PROCEED_TO_PROTOTYPE',
                'decision_rationale': 'Core components and financial model validated.',
            },
        )
        db.session.add(env)
        db.session.commit()
        return venture.id


def test_audience_export_requires_authentication(client):
    res = client.get('/api/v1/export/audience/mentor_brief')
    assert res.status_code == 401


def test_audience_export_validates_target(app, client):
    reg = _register(client, 'audience-val-1', 'audience-val-1@example.test')
    res = client.get('/api/v1/export/audience/invalid_target_key', headers=_headers(reg))
    assert res.status_code == 400
    assert res.json['error_code'] == 'INVALID_AUDIENCE_TARGET'


def test_audience_export_validates_format(app, client):
    reg = _register(client, 'audience-val-2', 'audience-val-2@example.test')
    res = client.get('/api/v1/export/audience/mentor_brief?format=docx', headers=_headers(reg))
    assert res.status_code == 400
    assert res.json['error_code'] == 'INVALID_EXPORT_FORMAT'


def test_all_six_audience_targets_generate_json_structure(app, client):
    reg = _register(client, 'audience-all-targets', 'audience-all-targets@example.test')
    _seed_complete_venture(app, reg['user']['id'])

    for target_key in AUDIENCE_TARGETS:
        res = client.get(
            f'/api/v1/export/audience/{target_key}?format=json',
            headers=_headers(reg),
        )
        assert res.status_code == 200, f"Failed for {target_key}: {res.data}"
        data = res.json['document']
        assert data['target'] == target_key
        assert 'Solaris Logistics AI' in data['title']
        assert len(data['sections']) >= 4
        # Verify required executive summary
        sec_keys = [s['key'] for s in data['sections']]
        assert 'executive_summary' in sec_keys


def test_all_six_audience_targets_generate_html(app, client):
    reg = _register(client, 'audience-html-targets', 'audience-html-targets@example.test')
    _seed_complete_venture(app, reg['user']['id'])

    for target_key in AUDIENCE_TARGETS:
        res = client.get(
            f'/api/v1/export/audience/{target_key}?format=html',
            headers=_headers(reg),
        )
        assert res.status_code == 200, target_key
        assert res.content_type.startswith('text/html')
        assert 'attachment; filename=' in res.headers['Content-Disposition']
        html = res.data.decode('utf-8')
        assert 'Solaris Logistics AI' in html
        assert 'FOUNDER REVIEW DRAFT' in html
        assert 'Review & Compliance Disclaimers' in html


def test_audience_targets_pdf_export_with_mock_renderer(app, client, monkeypatch):
    reg = _register(client, 'audience-pdf-user', 'audience-pdf-user@example.test')
    _seed_complete_venture(app, reg['user']['id'])

    rendered_markups = []

    def mock_pdf_render(markup):
        rendered_markups.append(markup)
        return b'%PDF-1.7\n%synthetic-audience-pdf-bytes\n%%EOF'

    monkeypatch.setitem(
        sys.modules,
        'src.services.pdf_renderer',
        SimpleNamespace(render_html_pdf=mock_pdf_render),
    )

    for target_key in AUDIENCE_TARGETS:
        res = client.get(
            f'/api/v1/export/audience/{target_key}?format=pdf',
            headers=_headers(reg),
        )
        assert res.status_code == 200, target_key
        assert res.content_type == 'application/pdf'
        assert res.headers['Content-Disposition'].endswith('.pdf"')
        assert res.data.startswith(b'%PDF-')

    assert len(rendered_markups) == 6


def test_audience_branding_modes_influence_rendered_output(app, client):
    reg = _register(client, 'audience-branding-user', 'audience-branding-user@example.test')
    _seed_complete_venture(app, reg['user']['id'])

    # 1. NO_BRANDING
    res1 = client.get(
        '/api/v1/export/audience/mentor_brief?format=html&branding=NO_BRANDING',
        headers=_headers(reg),
    )
    assert res1.status_code == 200
    html1 = res1.data.decode('utf-8')
    assert 'CHANGEPRENEURSHIP PLATFORM · STARTUP BLUEPRINT' in html1

    # 2. CO_BRANDED with partner name
    res2 = client.get(
        '/api/v1/export/audience/investor_pitch_deck?format=html&branding=CO_BRANDED&brand_name=Rockstart+Accelerator',
        headers=_headers(reg),
    )
    assert res2.status_code == 200
    html2 = res2.data.decode('utf-8')
    assert 'PREPARED WITH Rockstart Accelerator' in html2
    assert 'Prepared with Rockstart Accelerator' in html2

    # 3. WHITE_LABEL for executive review
    res3 = client.get(
        '/api/v1/export/audience/bank_business_plan?format=html&branding=WHITE_LABEL&brand_name=ABN+AMRO+Commercial+Lending',
        headers=_headers(reg),
    )
    assert res3.status_code == 200
    html3 = res3.data.decode('utf-8')
    assert 'CHANGEPRENEURSHIP PLATFORM · STARTUP BLUEPRINT' not in html3
    assert 'ABN AMRO Commercial Lending' in html3
    assert 'Prepared for ABN AMRO Commercial Lending' in html3


def test_audience_post_endpoint_compatibility(app, client):
    reg = _register(client, 'audience-post-user', 'audience-post-user@example.test')
    _seed_complete_venture(app, reg['user']['id'])

    payload = {
        'target': 'BANK_BUSINESS_PLAN',
        'format': 'json',
        'branding': 'WHITE_LABEL',
        'brand_name': 'Rabobank Business',
    }
    res = client.post(
        '/api/v1/export/audience',
        json=payload,
        headers=_headers(reg),
    )
    assert res.status_code == 200
    data = res.json['document']
    assert data['target'] == 'BANK_BUSINESS_PLAN'
    assert data['branding'] == 'WHITE_LABEL'
    assert data['brand_name'] == 'Rabobank Business'
    # Verify bank specific sections
    sec_keys = [s['key'] for s in data['sections']]
    assert 'legal_and_governance' in sec_keys
    assert 'cashflow_and_liquidity_controls' in sec_keys


def test_regulated_venture_fails_closed_on_audience_export(app, client, monkeypatch):
    reg = _register(client, 'audience-reg-user', 'audience-reg-user@example.test')
    _seed_complete_venture(app, reg['user']['id'])

    # Force professional review to return is_regulated = True
    class MockReviewService:
        def detect_for_user(self, user_id):
            return {
                'is_regulated': True,
                'domain': 'Medical and Healthcare Diagnostics',
                'block_reason': 'Clinical software review required',
                'review_pack': ['medical_device_directive_check'],
            }

    monkeypatch.setattr(
        'src.services.professional_review_service.ProfessionalReviewService',
        MockReviewService,
    )

    res = client.get(
        '/api/v1/export/audience/investor_pitch_deck?format=html',
        headers=_headers(reg),
    )
    assert res.status_code == 403
    assert res.json['error_code'] == 'PROFESSIONAL_REVIEW_REQUIRED'
    assert res.json['domain'] == 'Medical and Healthcare Diagnostics'


def test_stichting_grant_proposal_routes_anbi_beleidsplan_without_mutating_six_targets(app, client):
    assert len(AUDIENCE_TARGETS) == 6
    reg = _register(client, 'audience-stichting-user', 'audience-stichting@example.test')
    venture_id = _seed_complete_venture(app, reg['user']['id'], venture_name='Stichting Buurtkracht')
    with app.app_context():
        venture = db.session.get(VentureRecord, venture_id)
        venture.entity_track = 'STICHTING'
        venture.legal_form = 'stichting_anbi'
        venture.venture_type = 'NONPROFIT'
        db.session.commit()

    res = client.get('/api/v1/export/audience/grant_proposal?format=json', headers=_headers(reg))
    assert res.status_code == 200
    doc = res.json['document']
    assert doc['entity_track'] == 'STICHTING'
    assert 'Beleidsplan' in doc['target_label']
    sec_keys = [s['key'] for s in doc['sections']]
    assert 'stichting_statuten_and_mission' in sec_keys
    assert 'three_role_bestuur_and_beloningsbeleid' in sec_keys
    assert 'sroi_impact_scorecard' in sec_keys
    assert len(AUDIENCE_TARGETS) == 6
