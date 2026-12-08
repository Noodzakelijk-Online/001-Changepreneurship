import json
from uuid import uuid4

import pytest

from src.data.knowledge_graph_schema import validate_knowledge_graph_integrity
from src.models import data_consent_log
from src.models.assessment import Assessment, AssessmentResponse, db
from src.models.founder_profile import FounderReadinessProfile
from src.models.onboarding import OnboardingSnapshot
from src.models.venture_record import VentureRecord
from src.routes import assessment as assessment_routes
from src.services.ai_context_builder import (
    AIContextBuilder,
    SensitiveDataConsentRequired,
)
from src.services.derived_formula_engine import DerivedFormulaEngine
from src.services.knowledge_graph_engine import KnowledgeGraphEngine
from tests.assessment_test_data import authoritative_phase1_payload, phase1_headers


def _register(client, label='ckpg'):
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


def test_knowledge_graph_schema_integrity():
    report = validate_knowledge_graph_integrity()
    assert report['version'] == '3.0'
    assert report['facts_count'] >= 34
    assert report['domains_count'] == 8
    assert report['acyclic'] is True
    assert report['edges_count'] > 0


def test_derived_formula_engine_all_nine_calculators():
    engine = DerivedFormulaEngine()

    # Empty stages must honestly return insufficient_inputs across all 9 formulas
    blank = engine.evaluate({}, tree_profile_context={})
    assert len(blank) == 9
    assert all(f['status'] == 'insufficient_inputs' for f in blank)

    # Full stages (40 vs 41 units threshold check + all 9 computed)
    stages_40 = {
        'phase_1': {
            'liquid_savings': 12000,
            'monthly_essential_burn': 3000,
            'monthly_outside_income': 1000,
            'income_stable': False,
        },
        'phase_4': {
            'blueprint': {
                'financial_model': {
                    'year_1_revenue': 100000,
                    'year_1_costs': 50000,
                },
            },
            'responses': {
                'monthly_unit_volume': 40,
                'estimated_cac': 100,
                'estimated_ltv': 300,
                'monthly_target_visits': 10000,
                'avg_page_mb': 2.0,
                'cpm_rate': 10.0,
                'expected_ctr_pct': 2.0,
            },
        },
        'phase_5': {
            'responses': {
                'pct-s2-2': 50,
                'pct-s3-5': 10,
            },
        },
        'phase_6': {
            'responses': {
                'office_area': 15,
                'total_home_area': 100,
                'workstation_cost': 2500,
            },
        },
        'phase_7': {
            'responses': {
                'pt-s2-1': 100,
                'pt-s2-2': 15,
            },
        },
    }
    res_40 = {
        f['id']: f
        for f in engine.evaluate(stages_40, tree_profile_context={'online_archetype': 'ecommerce_retail'})
    }
    assert all(res_40[fid]['status'] == 'computed' for fid in res_40)
    assert res_40['FX_RUNWAY_NET_BURN']['result_value']['net_burn'] == 2000.0
    assert res_40['FX_RUNWAY_NET_BURN']['result_value']['effective_runway_months'] == 6.0
    assert res_40['FX_PRO_MERCHANT_41_UNIT_BREAKEVEN']['result_value']['pro_recommended'] is False
    assert res_40['FX_EFMD_PRICE_CUT_EROSION']['result_value']['gross_margin_pct'] == 50.0
    assert res_40['FX_EFMD_PRICE_CUT_EROSION']['result_value']['extra_volume_needed_for_10pct_cut'] == 25.0
    assert res_40['FX_LTV_CAC_RATIO']['result_value']['ltv_cac_ratio'] == 3.0
    assert res_40['FX_Q4_SEASONAL_RESERVE']['result_value']['q4_expected_revenue'] == 33000.0
    assert res_40['FX_HOSTING_BANDWIDTH_TIER']['result_value']['gb_per_month'] == 20.0
    assert res_40['FX_CPM_VS_CPC_BREAKEVEN']['result_value']['effective_cpc'] == 0.5
    assert res_40['FX_CONVERSION_AND_PLAN_VS_ACTUAL']['result_value']['concept_conversion_pct'] == 20.0
    assert res_40['FX_CONVERSION_AND_PLAN_VS_ACTUAL']['result_value']['prototype_conversion_pct'] == 15.0
    assert res_40['FX_HOME_OFFICE_AND_DEPRECIATION']['result_value']['home_office_pct'] == 15.0
    assert res_40['FX_HOME_OFFICE_AND_DEPRECIATION']['result_value']['annual_depreciation'] == 500.0

    # 41 units crosses Ch. 9 Pro Merchant threshold
    stages_40['phase_4']['responses']['monthly_unit_volume'] = 41
    res_41 = {
        f['id']: f
        for f in engine.evaluate(stages_40, tree_profile_context={'online_archetype': 'ecommerce_retail'})
    }
    assert res_41['FX_PRO_MERCHANT_41_UNIT_BREAKEVEN']['result_value']['pro_recommended'] is True


def test_api_knowledge_graph_and_non_overwriting_stale_ripple(app, client, monkeypatch):
    reg = _register(client, 'stale')
    uid = reg['user']['id']
    headers = _auth(reg)
    monkeypatch.setattr(assessment_routes, 'require_phase_unlocked', lambda *_args: None)

    with app.app_context():
        db.session.add(OnboardingSnapshot(
            user_id=uid,
            completed=True,
            starting_point='have_idea',
            recommended_starting_phase=1,
            problem_statement='Slow clinic onboarding',
            target_user='B2B HR teams',
            existing_evidence='customerConversations',
            runway_months='underThreeMonths',
            time_per_week='fiveToFifteenHours',
            raw_intake={
                'answers': {
                    'q_problem': 'Slow clinic onboarding',
                    'q_who': 'B2B HR teams',
                    'q_evidence': 'customerConversations',
                    'q_runway': 'underThreeMonths',
                    'q_time': 'fiveToFifteenHours',
                },
            },
        ))
        db.session.commit()

    p1_resp = client.post(
        '/api/v1/phase1/submit',
        headers=phase1_headers(reg['session_token']),
        json=authoritative_phase1_payload(
            idea_description='Automated employee onboarding checklists',
            target_user_description='B2B HR teams',
            weekly_available_hours=8,
            financial_runway_months=2,
            liquid_savings=4000,
            monthly_essential_burn=2000,
        ),
    )
    assert p1_resp.status_code == 200, p1_resp.json

    # Save a downstream Phase 3 response that consumes FACT_TARGET_BUYER / P1:target_user_description
    start_p3 = client.post('/api/assessment/start/market_research', headers=headers)
    assert start_p3.status_code == 200, start_p3.json
    assessment_id = start_p3.json['assessment']['id']

    initial_p3_value = [{'title': 'Legacy HR suite', 'description': 'Manual spreadsheets for HR'}]
    save_p3 = client.post(
        f'/api/assessment/{assessment_id}/response',
        headers=headers,
        json={
            'section_id': 'competitive-analysis',
            'question_id': 'competitor-identification',
            'question_text': 'Competitor identification',
            'response_type': 'list',
            'response_value': initial_p3_value,
        },
    )
    assert save_p3.status_code == 200, save_p3.json

    # Confirm initial graph state: populated facts > 0, no stale nodes yet
    kg_initial = client.get('/api/v1/knowledge-graph/context', headers=headers)
    assert kg_initial.status_code == 200, kg_initial.json
    kg_data = kg_initial.json['data'] if 'data' in kg_initial.json else kg_initial.json
    assert kg_data['knowledge_graph_version'] == '3.0'
    assert kg_data['summary']['populated_facts'] > 0
    assert kg_data['summary']['stale_nodes_count'] == 0

    j_ctx = client.get('/api/v1/journey/context', headers=headers)
    assert j_ctx.status_code == 200, j_ctx.json
    j_data = j_ctx.json['data'] if 'data' in j_ctx.json else j_ctx.json
    assert j_data['dependency_graph_version'] == '3.0'
    assert j_data['knowledge_graph']['summary']['populated_facts'] > 0

    # Now mutate upstream Phase 1 target_user_description -> Phase 3 competitor-identification becomes stale, NOT overwritten
    p1_edit_headers = {
        **phase1_headers(reg['session_token']),
        'Idempotency-Key': f'p1-edit-{uuid4().hex}',
    }
    p1_edit = client.post(
        '/api/v1/phase1/submit',
        headers=p1_edit_headers,
        json=authoritative_phase1_payload(
            idea_description='Automated employee onboarding checklists',
            target_user_description='Solo SaaS founders',
            weekly_available_hours=8,
            financial_runway_months=2,
            liquid_savings=4000,
            monthly_essential_burn=2000,
        ),
    )
    assert p1_edit.status_code == 200, p1_edit.json

    with app.app_context():
        p3_row = AssessmentResponse.query.filter_by(
            assessment_id=assessment_id,
            question_id='competitor-identification',
        ).first()
        assert p3_row is not None
        assert p3_row.get_response_value() == initial_p3_value

    kg_stale = client.get('/api/v1/knowledge-graph/context', headers=headers)
    assert kg_stale.status_code == 200
    kg_stale_data = kg_stale.json['data'] if 'data' in kg_stale.json else kg_stale.json
    stale_ids = {s['node_id'] for s in kg_stale_data['stale_nodes']}
    assert 'P3:competitor-identification' in stale_ids

    # Node inspector & impact-preview endpoints
    node_resp = client.get('/api/v1/knowledge-graph/node/P3:competitor-identification', headers=headers)
    assert node_resp.status_code == 200, node_resp.json
    node_data = node_resp.json['data'] if 'data' in node_resp.json else node_resp.json
    assert node_data['stale_info']['is_stale'] is True
    assert len(node_data['upstream_chain']) > 0
    assert len(node_data['downstream_ripple']) > 0
    assert len(node_data['matched_chapters']) > 0

    preview_resp = client.post(
        '/api/v1/knowledge-graph/impact-preview',
        headers=headers,
        json={'source_node_id': 'P1:target_user_description', 'proposed_value': 'Enterprise fintech CTOs'},
    )
    assert preview_resp.status_code == 200, preview_resp.json
    preview_data = preview_resp.json['data'] if 'data' in preview_resp.json else preview_resp.json
    assert preview_data['found'] is True
    assert any(t['node_id'] == 'P3:competitor-identification' for t in preview_data['already_populated_downstream'])

    # Acknowledge stale clears flag cleanly and persists
    ack_resp = client.post(
        '/api/v1/knowledge-graph/acknowledge-stale',
        headers=headers,
        json={'node_id': 'P3:competitor-identification'},
    )
    assert ack_resp.status_code == 200, ack_resp.json
    kg_clean = client.get('/api/v1/knowledge-graph/context', headers=headers)
    assert kg_clean.status_code == 200
    kg_clean_data = kg_clean.json['data'] if 'data' in kg_clean.json else kg_clean.json
    assert 'P3:competitor-identification' not in {s['node_id'] for s in kg_clean_data['stale_nodes']}


def test_cross_phase_contradictions_detected(app, client):
    with app.app_context():
        engine = KnowledgeGraphEngine()
        # Conflicting inputs: <5h/wk + marketplace_auction_reseller, bootstrap + <3m runway, 0 conversions + STRONG rating
        conflict_stages = {
            'onboarding': {'answers': {'q_regulatory': 'yes'}},
            'phase_1': {
                'weekly_available_hours': 3,
                'liquid_savings': 1000,
                'monthly_essential_burn': 1000,
                'income_stable': False,
            },
            'phase_4': {'responses': {'funding-strategy': 'bootstrap'}},
            'phase_5': {'responses': {'pct-s3-5': 0, 'pct-s4-3': 'STRONG'}},
            'phase_6': {'responses': {}},
        }
        conflict_tree = {'profile_context': {'online_archetype': 'marketplace_auction_reseller', 'step_checks': {}}}
        out = engine.evaluate_graph(1, preloaded_stages=conflict_stages, preloaded_tree=conflict_tree)
        ids = {c['id'] for c in out['cross_phase_contradictions']}
        assert {'XCON_LOW_HOURS_HEAVY_BUILD', 'XCON_BOOTSTRAP_LOW_RUNWAY', 'XCON_REGULATED_UNPROTECTED', 'XCON_ZERO_CONVERSION_STRONG_CLAIM'} <= ids

        # Canonical step check ob04_stack_first_12pt_host_audit also triggers XCON_LOW_HOURS_HEAVY_BUILD
        step_conflict_tree = {'profile_context': {'online_archetype': None, 'step_checks': {'ob04_stack_first_12pt_host_audit': True}}}
        step_out = engine.evaluate_graph(1, preloaded_stages=conflict_stages, preloaded_tree=step_conflict_tree)
        assert 'XCON_LOW_HOURS_HEAVY_BUILD' in {c['id'] for c in step_out['cross_phase_contradictions']}

        # Resolved inputs clear those contradictions
        resolved_stages = {
            'onboarding': {'answers': {'q_regulatory': 'no'}},
            'phase_1': {
                'weekly_available_hours': 25,
                'liquid_savings': 24000,
                'monthly_essential_burn': 2000,
                'income_stable': True,
            },
            'phase_4': {'responses': {'funding-strategy': 'bootstrap'}},
            'phase_5': {'responses': {'pct-s3-5': 5, 'pct-s4-3': 'STRONG'}},
            'phase_6': {'responses': {'bd-s4-1': 'Dutch BV limited liability company formed with IP assignment'}},
        }
        resolved_tree = {'profile_context': {'online_archetype': 'digital_tools_saas', 'step_checks': {}}}
        clean = engine.evaluate_graph(1, preloaded_stages=resolved_stages, preloaded_tree=resolved_tree)
        assert clean['cross_phase_contradictions'] == []

    # Persisted profile state through HTTP endpoints triggers XCON_LOW_HOURS_HEAVY_BUILD
    reg = _register(client, 'xcon-persisted')
    uid = reg['user']['id']
    headers = _auth(reg)
    with app.app_context():
        db.session.add(FounderReadinessProfile(
            user_id=uid,
            raw_ai_analysis={'_phase1_inputs': {'weekly_available_hours': 3}},
            macro_dimension_assessments={'_enablement_pulse': {'weekly_available_hours': 3}},
        ))
        db.session.commit()
    save_ctx = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={
            'online_archetype': 'marketplace_auction_reseller',
            'step_checks': {'ob04_stack_first_12pt_host_audit': True},
        },
    )
    assert save_ctx.status_code == 200, save_ctx.json
    kg_res = client.get('/api/v1/knowledge-graph/context', headers=headers)
    assert kg_res.status_code == 200, kg_res.json
    assert 'XCON_LOW_HOURS_HEAVY_BUILD' in {
        c['id'] for c in kg_res.json['cross_phase_contradictions']
    }


def test_derived_formula_engine_rejects_non_finite_negative_and_uses_canonical_digital_saas():
    engine = DerivedFormulaEngine()
    bad_stages = {
        'phase_1': {
            'liquid_savings': float('nan'),
            'monthly_essential_burn': float('inf'),
            'monthly_outside_income': float('-inf'),
            'financial_runway_months': -4,
        },
        'phase_4': {
            'responses': {
                'monthly_unit_volume': '1e309',
                'year_1_revenue': 'nan',
                'year_1_costs': 'inf',
                'estimated_cac': -10,
                'estimated_ltv': 100,
                'monthly_target_visits': float('inf'),
                'cpm_rate': -5,
                'expected_ctr_pct': 'inf',
            },
        },
        'phase_5': {
            'responses': {
                'pct-s2-2': 10,
                'pct-s3-5': -5,
            },
        },
        'phase_6': {
            'responses': {
                'office_area': -15,
                'total_home_area': 100,
                'workstation_cost': -500,
            },
        },
        'phase_7': {
            'users_active': 10,
            'conversions': -2,
        },
    }
    bad_results = engine.evaluate(bad_stages, tree_profile_context={'business_types': ['digital_saas']})
    assert json.dumps(bad_results, allow_nan=False)
    for rec in bad_results:
        assert rec['status'] == 'insufficient_inputs', (rec['id'], rec)

    # Canonical BUSINESS_TYPE_IDS 'digital_saas' triggers FX_Q4_SEASONAL_RESERVE
    saas_stages = {
        'phase_4': {
            'financial_model': {
                'year_1_revenue': 120000,
                'year_1_costs': 40000,
            },
        },
    }
    saas_results = {
        r['id']: r
        for r in engine.evaluate(saas_stages, tree_profile_context={'business_types': ['digital_saas']})
    }
    assert saas_results['FX_Q4_SEASONAL_RESERVE']['status'] == 'computed'
    assert saas_results['FX_Q4_SEASONAL_RESERVE']['result_value']['q4_expected_revenue'] == 39600.0
    assert json.dumps(list(saas_results.values()), allow_nan=False)

    # Extreme finite floats causing arithmetic overflow (1e-308 / 1e308) must never emit -inf/inf/nan
    overflow_stages = {
        'phase_1': {
            'liquid_savings': 1e308,
            'monthly_essential_burn': 1e-308,
            'monthly_outside_income': 0,
        },
        'phase_4': {
            'responses': {
                'year_1_revenue': 1e-308,
                'year_1_costs': 1e308,
                'estimated_cac': 1e-308,
                'estimated_ltv': 1e308,
                'monthly_target_visits': 1e308,
                'avg_page_mb': 1e308,
                'cpm_rate': 1e308,
                'expected_ctr_pct': 1e-308,
            },
        },
        'phase_5': {
            'responses': {
                'pct-s2-2': 1e-308,
                'pct-s3-5': 1e308,
            },
        },
        'phase_6': {
            'responses': {
                'office_area': 1e308,
                'total_home_area': 1e-308,
            },
        },
    }
    overflow_results = engine.evaluate(overflow_stages, tree_profile_context={'business_types': ['digital_saas']})
    assert json.dumps(overflow_results, allow_nan=False)
    by_id = {r['id']: r for r in overflow_results}
    assert by_id['FX_EFMD_PRICE_CUT_EROSION']['status'] == 'insufficient_inputs'
    assert by_id['FX_LTV_CAC_RATIO']['status'] == 'insufficient_inputs'
    assert by_id['FX_HOSTING_BANDWIDTH_TIER']['status'] == 'insufficient_inputs'
    assert by_id['FX_CPM_VS_CPC_BREAKEVEN']['status'] == 'insufficient_inputs'
    assert by_id['FX_RUNWAY_NET_BURN']['result_value']['effective_runway_months'] == 99.0


def test_ai_context_builder_respects_sensitive_data_consent(app, client, monkeypatch):
    reg = _register(client, 'aic')
    uid = reg['user']['id']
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
        db.session.add(FounderReadinessProfile(
            user_id=uid,
            raw_ai_analysis={'_phase1_inputs': {'idea_description': 'Consent-gated AI knowledge graph test', 'weekly_available_hours': 12}},
        ))
        db.session.add(VentureRecord(
            user_id=uid,
            idea_raw='Consent-gated AI knowledge graph test',
            is_active=True,
        ))
        db.session.commit()

        ctx = builder.build_venture_context(uid)
        assert 'knowledge_graph' in ctx
        assert ctx['knowledge_graph']['version'] == '3.0'
        assert ctx['knowledge_graph']['populated_facts_count'] >= 1

        prompt_text = builder.format_context_for_prompt(ctx)
        assert 'KNOWLEDGE GRAPH (X->Y->Z v3.0' in prompt_text
        kg_section = prompt_text.split('KNOWLEDGE GRAPH (X->Y->Z')[1].split('AI GOVERNANCE RULES')[0].strip()
        assert len(kg_section) <= 2520
