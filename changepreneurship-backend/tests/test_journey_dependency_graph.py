from datetime import datetime
from types import SimpleNamespace
from uuid import uuid4

from src.models.assessment import db
from src.models.onboarding import OnboardingSnapshot
from src.models.founder_profile import FounderReadinessProfile
from src.models.venture_record import VentureRecord
from src.models.market_research import MarketContext, MarketValidityReport
from src.models.business_pillars import BusinessPillarsData, BusinessPillarsBlueprint
from src.models.concept_testing import ConceptTestResult
from src.models.business_development import BusinessDevData, VentureEnvironment
from src.models.prototype_testing import PrototypeTestResult
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.vos_records import RiskRecord, DocumentRecord
from src.routes import phase4 as phase4_routes
from src.routes import phase5 as phase5_routes
from src.routes import phase6 as phase6_routes
from src.routes import phase7 as phase7_routes
from src.services.phase3_market_service import Phase3MarketService
from src.services.phase5_concept_service import Phase5ConceptService
from src.services.phase6_business_dev_service import Phase6BusinessDevService
from src.services.phase7_prototype_service import generate_report
from src.services.post_journey_roadmap_service import PostJourneyRoadmapService
from src.services.audience_document_service import AudienceDocumentService
from tests.assessment_test_data import authoritative_phase1_payload, complete_phase_responses, phase1_headers


def _register(client, label='journey'):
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


def test_phase1_persists_phase1_inputs_without_setting_founder_type(client):
    reg = _register(client, 'p1-inputs')
    payload = authoritative_phase1_payload(
        idea_description='Invoice automation for independent clinics',
        target_user_description='Practice managers at dental clinics',
    )
    resp = client.post(
        '/api/v1/phase1/submit',
        headers=phase1_headers(reg['session_token']),
        json=payload,
    )
    assert resp.status_code == 200, resp.json
    frp = FounderReadinessProfile.query.filter_by(user_id=reg['user']['id']).first()
    assert frp is not None
    assert frp.founder_type is None
    raw_ai = frp.raw_ai_analysis or {}
    assert raw_ai.get('_phase1_inputs', {}).get('idea_description') == payload['idea_description']
    assert raw_ai.get('_phase1_inputs', {}).get('target_user_description') == payload['target_user_description']


def test_phase3_evaluate_assumptions_reads_claim_key():
    service = Phase3MarketService()
    result = service.evaluate_assumptions(
        assumptions=[
            {'claim': 'Dental clinics lose 10h/week on manual billing', 'source': 'interview', 'criticality': 'HIGH'},
        ],
        evidence_items=[
            {'evidence_type': 'DIRECT', 'description': '8 of 10 clinics confirmed 10+ hours/week'},
        ],
    )
    assert result['total'] == 1
    assert 'dental clinics lose 10h/week on manual billing' in result['results'][0]['assumption']
    assert result['results'][0]['evidence_count'] == 1


def test_journey_context_and_prefill_endpoints_propagate_all_stages(app, client):
    reg = _register(client, 'ctx')
    uid = reg['user']['id']
    headers = _auth(reg)

    with app.app_context():
        db.session.add(OnboardingSnapshot(
            user_id=uid,
            completed=True,
            starting_point='have_idea',
            recommended_starting_phase=1,
            problem_statement='Manual reconciliation wastes clinic hours',
            target_user='Independent physiotherapy practices',
            existing_evidence='customerConversations',
            runway_months='threeToSixMonths',
            time_per_week='fiveToFifteenHours',
            raw_intake={
                'answers': {
                    'q_problem': 'Manual reconciliation wastes clinic hours',
                    'q_who': 'Independent physiotherapy practices',
                    'q_evidence': 'customerConversations',
                    'q_runway': 'threeToSixMonths',
                    'q_time': 'fiveToFifteenHours',
                },
            },
        ))
        db.session.commit()

    p1 = client.post(
        '/api/v1/phase1/submit',
        headers=phase1_headers(reg['session_token']),
        json=authoritative_phase1_payload(
            idea_description='Automated clinic reconciliation',
            target_user_description='Independent physiotherapy practices',
            weekly_available_hours=15,
            financial_runway_months=6,
            paying_customers_exist=False,
        ),
    )
    assert p1.status_code == 200, p1.json

    with app.app_context():
        venture = VentureRecord(
            user_id=uid,
            idea_raw='Automated clinic reconciliation',
            problem_statement='Manual reconciliation wastes 10h/week',
            target_user_hypothesis='Independent physiotherapy practices',
            value_proposition='Save 10h/week via automated reconciliation',
            sector='health_wellness_care',
            is_active=True,
        )
        db.session.add(venture)
        db.session.flush()

        db.session.add(MarketContext(
            user_id=uid,
            venture_id=venture.id,
            target_segment='Physiotherapy clinics (3-15 staff)',
            estimated_price_range='EUR 199/month',
        ))
        db.session.add(MarketValidityReport(
            user_id=uid,
            venture_id=venture.id,
            report_data={'validity_score': 78, 'direct_evidence_count': 4},
        ))
        db.session.add(BusinessPillarsBlueprint(
            user_id=uid,
            venture_id=venture.id,
            coherence_score=84,
            ready_for_concept_testing=True,
            blueprint_data={
                'financial_model': {
                    'status': 'COMPUTED',
                    'starting_cash_available': 18000,
                    'year_1_revenue': 72000,
                    'year_1_costs': 48000,
                    'estimated_runway_months': 14,
                },
                'risk_register': [{'risk': 'Healthcare compliance', 'mitigation': 'NEN 7510 audit'}],
            },
        ))
        db.session.commit()

    ctx_resp = client.get('/api/v1/journey/context', headers=headers)
    assert ctx_resp.status_code == 200, ctx_resp.json
    ctx = ctx_resp.json['data'] if 'data' in ctx_resp.json else ctx_resp.json
    assert ctx['dependency_graph_version'] == '3.0'
    phase3_cfg = next(p for p in ctx['canonical_phase_order'] if p['phase_id'] == 'market_research')
    assert phase3_cfg['section_order'][0] == 'problem-classification'
    assert ctx['stages']['onboarding']['answers']['q_problem'] == 'Manual reconciliation wastes clinic hours'
    assert ctx['stages']['phase_1']['inputs']['idea_description'] == 'Automated clinic reconciliation'
    assert ctx['venture_builder_seed']['problem_opportunity']['items']
    assert ctx['startup_tools_prefill']['unit_economics']['cash_on_hand'] == 18000.0
    assert ctx['startup_tools_prefill']['startup_formation']['sector_family'] == 'health_wellness_care'

    prefill_p3 = client.get('/api/v1/journey/prefill/market_research', headers=headers)
    assert prefill_p3.status_code == 200, prefill_p3.json
    p3_data = prefill_p3.json['data'] if 'data' in prefill_p3.json else prefill_p3.json
    assert p3_data['phase_id'] == 'market_research'
    assert 'primary-persona' in p3_data['questions']


def test_phase4_5_6_7_roadmap_and_audience_cross_phase_wiring(app, client, monkeypatch):
    reg = _register(client, 'flow4567')
    uid = reg['user']['id']
    headers = _auth(reg)
    for mod in (phase4_routes, phase5_routes, phase6_routes, phase7_routes):
        monkeypatch.setattr(mod, 'require_phase_unlocked', lambda *_args: None)

    with app.app_context():
        venture = VentureRecord(
            user_id=uid,
            idea_raw='Clinic reconciliation SaaS',
            problem_statement='Manual billing causes errors',
            target_user_hypothesis='Independent clinics',
            value_proposition='Automated reconciliation',
            sector='health_wellness_care',
            is_active=True,
        )
        db.session.add(venture)
        db.session.flush()
        db.session.add(MarketValidityReport(
            user_id=uid,
            venture_id=venture.id,
            report_data={'validity_score': 82, 'verdict': 'Validated need'},
        ))
        db.session.commit()

    # Phase 4 save + submit preserves _section_responses and syncs VOS RiskRecord
    p4_payload = complete_phase_responses(
        'business_pillars',
        **{
            'segment-priority': 'Dental clinics',
            'unique-selling-proposition': 'Automated reconciliation',
            'revenue-model': 'Monthly SaaS',
            'funding-strategy': 'Bootstrapped',
            'venture-financial-model': {
                'starting_cash_available': '15000',
                'year_1_revenue': '60000',
                'year_1_costs': '48000',
                'year_2_revenue': '120000',
                'year_2_costs': '72000',
                'year_3_revenue': '200000',
                'year_3_costs': '100000',
            },
            'risk-register': [{'risk': 'Slow payer onboarding', 'likelihood': 3, 'impact': 4, 'mitigation': 'Pre-built templates'}],
        },
    )
    p4_save = client.patch('/api/v1/phase4/pillars', headers=headers, json={'responses': p4_payload})
    assert p4_save.status_code == 200, p4_save.json
    p4_resp = client.post('/api/v1/phase4/submit', headers=headers)
    assert p4_resp.status_code == 200, p4_resp.json
    with app.app_context():
        bp_data = BusinessPillarsData.query.filter_by(user_id=uid).first()
        assert '_section_responses' in (bp_data.pillars or {})
        p4_risk = RiskRecord.query.filter_by(user_id=uid, risk_type='PHASE4_PILLARS').first()
        assert p4_risk is not None

    # Phase 5 save + submit injects upstream_context and records non-prevalidated EXPERIMENT ledger entry
    p5_svc = Phase5ConceptService()
    p5_res = p5_svc.generate_result(
        SimpleNamespace(idea_raw='Clinic reconciliation SaaS'),
        responses={
            'pct-s1-1': 'Clickable prototype landing page',
            'pct-s2-2': '20',
            'pct-s3-2': 'STRONG',
            'pct-s3-4': '6',
            'pct-s3-5': '4 signed LOIs',
            'pct-s4-1': 'Onboarding setup friction',
        },
        phase4_blueprint={'target_segments': 'Dental clinics', 'value_proposition': 'Automated reconciliation'},
    )
    assert p5_res['upstream_context']['target_segment'] == 'Dental clinics'
    assert p5_res['upstream_context']['usp'] == 'Automated reconciliation'

    p5_payload = complete_phase_responses(
        'product_concept_testing',
        **{
            'pct-s1-1': 'Clickable prototype landing page',
            'pct-s2-1': 'Direct clinic outreach',
            'pct-s2-2': '20',
            'pct-s3-2': 'STRONG',
            'pct-s3-4': '6',
            'pct-s3-5': '4 signed LOIs',
            'pct-s4-1': 'Onboarding setup friction',
        },
    )
    p5_save = client.patch('/api/v1/phase5/concept-tests', headers=headers, json={'responses': p5_payload})
    assert p5_save.status_code == 200, p5_save.json
    p5_submit = client.post('/api/v1/phase5/submit', headers=headers)
    assert p5_submit.status_code in (200, 201), p5_submit.json
    with app.app_context():
        ev5 = EvidenceLedgerEntry.query.filter_by(user_id=uid, phase=5).first()
        assert ev5 is not None
        assert ev5.evidence_type == 'EXPERIMENT'
        assert ev5.externally_validated is False
        assert ev5.validated_by is None

    # Phase 6 save + submit populates DocumentRecord provenance, recommended_tools, and VOS RiskRecord
    p6_svc = Phase6BusinessDevService()
    p6_env = p6_svc.generate_environment(
        SimpleNamespace(idea_raw='Clinic reconciliation SaaS'),
        responses={'bd-s4-1': 'BV structure', 'bd-s2-1': 'Subscription', 'bd-s2-2': 'EUR 199/mo'},
        phase4_blueprint={'coherence_score': 88, 'financial_model': {'status': 'COMPUTED'}},
        phase5_result={'adoption_signal': 'STRONG', 'decision': 'PROCEED'},
    )
    assert 'recommended_tools' in p6_env
    assert 'upstream_links' in p6_env

    p6_payload = complete_phase_responses(
        'business_development',
        **{
            'bd-s1-1': 'Clinic reconciliation SaaS',
            'bd-s1-2': 'Cut billing reconciliation by 80%',
            'bd-s2-1': 'Monthly tiered SaaS',
            'bd-s2-2': 'EUR 199/mo validated',
            'bd-s2-3': 'Cloud + support',
            'bd-s3-1': 'Direct dental network',
            'bd-s4-1': 'BV structure',
            'bd-s5-1': 'Compliance delay risk',
            'bd-s5-2': 'Engage compliance advisor month 1',
            'bd-s5-3': 'Close 5 paying pilot clinics',
            'bd-s5-4': 'Reach EUR 3k MRR',
            'bd-s5-5': 'Scale outbound to NL clinics',
        },
    )
    p6_save = client.patch('/api/v1/phase6/business-dev', headers=headers, json={'responses': p6_payload})
    assert p6_save.status_code == 200, p6_save.json
    p6_submit = client.post('/api/v1/phase6/submit', headers=headers)
    assert p6_submit.status_code in (200, 201), p6_submit.json
    with app.app_context():
        docs = DocumentRecord.query.filter_by(user_id=uid, phase=6).all()
        assert docs
        assert any((doc.source_ids or []) for doc in docs)
        assert RiskRecord.query.filter_by(user_id=uid, risk_type='PHASE6_DEV').first() is not None

        # PostJourneyRoadmap imports Phase 6 30/60/90 commitments
        roadmap = PostJourneyRoadmapService().build(
            user_id=uid,
            mode_id='operations',
            state={'phase_gates': {}, 'blockers': []},
        )
        all_30 = [item.get('title', '') for item in (roadmap.get('days_0_30') or [])]
        assert any('Close 5 paying pilot clinics' in t for t in all_30)

    # Phase 7 save + submit + /history + plan_vs_actual
    report = generate_report(
        {'idea_raw': 'Clinic SaaS'},
        {'pt-s1-1': 'paying_customers', 'pt-s1-2': '5', 'pt-s2-1': '25', 'pt-s4-1': 'met_plan'},
        upstream_plan={
            'financial_model': {'year_1_revenue': 60000},
            'phase6_roadmap': {'bd-s2-2': 'EUR 199/mo', 'bd-s3-1': 'Direct dental network'},
        },
    )
    assert 'plan_vs_actual' in report

    p7_payload = complete_phase_responses(
        'business_prototype_testing',
        **{
            'pt-s1-1': 'paying_customers',
            'pt-s1-2': '5',
            'pt-s2-1': '25',
            'pt-s3-1': 'all_delivered',
            'pt-s4-1': 'met_plan',
            'pt-s5-1': 'very_satisfied',
        },
    )
    p7_save = client.patch('/api/v1/phase7/prototype-test', headers=headers, json={'responses': p7_payload})
    assert p7_save.status_code == 200, p7_save.json
    p7_submit = client.post('/api/v1/phase7/submit', headers=headers)
    assert p7_submit.status_code in (200, 201), p7_submit.json
    p7_report = (p7_submit.json.get('report') or {}).get('result_data') or {}
    p7_pva = p7_report.get('plan_vs_actual') or {}
    assert p7_pva.get('has_upstream_baseline') is True
    assert p7_pva.get('planned_year1_revenue') == 60000.0
    assert p7_pva.get('planned_year1_costs') == 48000.0
    assert p7_pva.get('phase5_conversion_rate_pct') is not None
    assert p7_pva.get('phase5_conversion_rate_pct') == 0.0
    assert p7_pva.get('phase6_30d_plan') == 'Close 5 paying pilot clinics'
    hist = client.get('/api/v1/phase7/history', headers=headers)
    assert hist.status_code == 200, hist.json
    assert len(hist.json.get('versions') or []) >= 1

    # AudienceDocumentService surfaces Phases 5 & 7
    with app.app_context():
        aud = AudienceDocumentService()
        ctx = aud.gather_venture_context(uid)
        assert ctx.get('phase5_result') is not None
        assert ctx.get('phase7_result') is not None
        doc = aud.generate_audience_document(uid, 'INVESTOR_PITCH_DECK')
        assert doc.get('sections')


def test_phase7_plan_vs_actual_populates_planned_benchmarks_from_phases_4_5_6():
    upstream_from_raw_shapes = {
        'financial_model': {
            'status': 'COMPUTED',
            'projections': [
                {'year': 1, 'revenue': 95000, 'costs': 32000},
                {'year': 2, 'revenue': 180000, 'costs': 60000},
            ],
        },
        'phase5_summary': {
            'response_summary': {'conversion_rate': 18.5},
        },
        'phase6_roadmap': {
            'bd-s5-3': 'Launch 10 clinic pilots in Utrecht',
        },
    }
    report = generate_report(
        {'venture_name': 'Benchmarks QA'},
        {'pt-s2-1': '20', 'pt-s2-2': '5', 'pt-s4-1': 'met_plan', 'pt-s4-2': 'under_budget'},
        upstream_plan=upstream_from_raw_shapes,
    )
    pva = report['plan_vs_actual']
    assert pva['has_upstream_baseline'] is True
    assert pva['planned_year1_revenue'] == 95000
    assert pva['planned_year1_costs'] == 32000
    assert pva['phase5_conversion_rate_pct'] == 18.5
    assert pva['phase7_conversion_rate_pct'] == 25.0
    assert pva['phase6_30d_plan'] == 'Launch 10 clinic pilots in Utrecht'
