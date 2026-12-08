from uuid import uuid4

from src.data.online_business_blueprint import (
    ONLINE_BUSINESS_ARCHETYPES,
    ONLINE_LAUNCH_STEPS,
    TEN_MUST_HAVE_SITE_FEATURES,
    get_all_step_check_ids,
)
from src.data.online_business_chapters_kb import (
    ONLINE_BOOK_PARTS,
    ONLINE_CHAPTER_MODULES,
    get_chapter_module,
)
from src.data.venture_component_specs import VENTURE_COMPONENT_SPECS
from src.data.venture_playbook_kb import FAILURE_PATTERN_RULES, KNOWLEDGE_SOURCES, NODE_PLAYBOOKS
from src.data.venture_tree_schema import (
    BUSINESS_TRACK_NODES,
    FOUNDER_TRACK_NODES,
    find_node,
    iter_subnodes,
)
from src.models import data_consent_log
from src.models.assessment import db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.founder_profile import FounderReadinessProfile
from src.models.onboarding import OnboardingSnapshot
from src.services.ai_context_builder import AIContextBuilder, SensitiveDataConsentRequired
from src.services.founder_operating_matrix_service import FounderOperatingMatrixService
from src.services.journey_dependency_graph_service import CANONICAL_PHASE_IDS
from src.services.venture_kernel import VentureKernel
from src.services.venture_tree_engine import VentureTreeEngine


def _register(client, label='vtree'):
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


def test_master_tree_covers_all_platform_primitives():
    nodes = list(FOUNDER_TRACK_NODES) + list(BUSINESS_TRACK_NODES) + list(iter_subnodes())

    mapped_components = set()
    mapped_kernel = set()
    mapped_phases = set()
    mapped_matrix_dims = set()

    for node in nodes:
        mapped_components.update(node.get('linked_components', ()))
        mapped_kernel.update(node.get('linked_kernel', ()))
        mapped_phases.update(node.get('linked_phases', ()))
        mapped_matrix_dims.update(node.get('linked_dimensions', ()))

    spec_ids = {spec[0] for spec in VENTURE_COMPONENT_SPECS}
    missing_specs = spec_ids - mapped_components
    assert not missing_specs, f'Unmapped VENTURE_COMPONENT_SPECS: {sorted(missing_specs)}'

    kernel_ids = {criterion[0] for criterion in VentureKernel.CRITERIA}
    missing_kernel = kernel_ids - mapped_kernel
    assert not missing_kernel, f'Unmapped VentureKernel.CRITERIA: {sorted(missing_kernel)}'

    missing_phases = set(CANONICAL_PHASE_IDS) - mapped_phases
    assert not missing_phases, f'Unmapped CANONICAL_PHASE_IDS: {sorted(missing_phases)}'

    expected_matrix_dims = {
        'financial_readiness', 'time_capacity', 'personal_stability',
        'motivation_quality', 'skills_experience', 'founder_idea_fit',
        'founder_market_fit', 'idea_clarity', 'market_validity',
        'business_model', 'legal_employment', 'health_energy',
        'network_mentorship',
    }
    missing_dims = expected_matrix_dims - mapped_matrix_dims
    assert not missing_dims, f'Unmapped founder matrix dimensions: {sorted(missing_dims)}'

    for pb_node_id in NODE_PLAYBOOKS:
        assert find_node(pb_node_id) is not None, f'Playbook key {pb_node_id} not in schema'

    for rule in FAILURE_PATTERN_RULES:
        assert find_node(rule['node_id']) is not None, f'Rule {rule["id"]} node {rule["node_id"]} not in schema'

    assert len(FOUNDER_TRACK_NODES) == 8
    assert len(BUSINESS_TRACK_NODES) == 11


def test_operating_matrix_provides_adequate_actions_for_all_dimensions():
    service = FounderOperatingMatrixService()
    dims = {
        'motivation_quality': {'level': 1, 'score': 65},
        'idea_clarity': {'level': 1, 'score': 65},
        'founder_idea_fit': {'level': 1, 'score': 65},
        'founder_market_fit': {'level': 1, 'score': 65},
        'market_validity': {'level': 1, 'score': 65},
        'business_model': {'level': 1, 'score': 65},
        'financial_readiness': {'level': 1, 'score': 65},
        'health_energy': {'level': 1, 'score': 65},
        'time_capacity': {'level': 1, 'score': 65},
        'personal_stability': {'level': 1, 'score': 65},
        'skills_experience': {'level': 1, 'score': 65},
        'evidence_quality': {'level': 1, 'score': 65},
        'network_mentorship': {'level': 1, 'score': 65},
        'legal_employment': {'level': 1, 'score': 65},
    }
    enriched = service._enrich_dimensions(dims)
    assert set(enriched.keys()) == set(dims.keys())
    for dim_id, meta in enriched.items():
        action = meta.get('recommended_action', '')
        assert action and action != 'Maintain current approach.', (
            f'Dimension {dim_id} is missing an explicit action_adequate recommendation'
        )


def test_unassessed_user_does_not_fabricate_progress(app, client):
    reg = _register(client, 'unassessed')
    headers = _auth(reg)

    resp = client.get('/api/v1/venture/tree', headers=headers)
    assert resp.status_code == 200, resp.json
    data = resp.json

    assert data['summary']['has_assessed_profile'] is False
    assert data['summary']['founder_completion_pct'] == 0
    assert data['summary']['business_completion_pct'] == 0
    assert data['summary']['validated_subnodes'] == 0

    for track in (data['tracks']['founder'], data['tracks']['business']):
        for node in track['nodes']:
            for sub in node['subnodes']:
                if sub['applicable']:
                    assert sub['status'] == 'unassessed'
                    assert sub['certainty'] == 'V0'


def test_entry_route_business_type_and_gdpr_guard_via_endpoints(app, client):
    reg = _register(client, 'routes')
    headers = _auth(reg)

    # 1. Acquisition entry route + local_brick_mortar triggers DD and lease trap warnings
    resp_acq = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={
            'entry_route': 'buy_existing_business',
            'business_types': ['local_brick_mortar'],
            'node_pulses': {
                'B0.1': {'status': 'in_progress', 'note': 'Comparing two regional acquisition targets.'},
            },
        },
    )
    assert resp_acq.status_code == 200, resp_acq.json
    acq_data = resp_acq.json
    assert acq_data['profile_context']['entry_route'] == 'buy_existing_business'
    assert acq_data['profile_context']['business_types'] == ['local_brick_mortar']

    warning_ids = {w['id'] for w in acq_data['active_failure_warnings']}
    assert 'FP_ACQUISITION_DD_REQUIRED' in warning_ids
    assert 'FP_LEASE_LOCATION_TRAP' in warning_ids
    assert 'FP_FRANCHISE_FDD_REQUIRED' not in warning_ids

    # 2. Franchise entry route + digital_saas switches warnings and filters physical-only B9.5
    resp_fr = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={
            'entry_route': 'franchise',
            'business_types': ['digital_saas'],
        },
    )
    assert resp_fr.status_code == 200, resp_fr.json
    fr_warning_ids = {w['id'] for w in resp_fr.json['active_failure_warnings']}
    assert 'FP_FRANCHISE_FDD_REQUIRED' in fr_warning_ids
    assert 'FP_ACQUISITION_DD_REQUIRED' not in fr_warning_ids

    biz_subs = {s['id']: s for n in resp_fr.json['tracks']['business']['nodes'] for s in n['subnodes']}
    assert biz_subs['B9.5']['applicable'] is False
    assert biz_subs['B9.5']['status'] == 'not_applicable'

    # 3. GDPR Art. 9 sensitive disclosure in note is rejected cleanly with 400
    resp_bad = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={
            'node_pulses': {
                'F4.1': {'status': 'blocked', 'note': 'Founder diagnosis depression'},
            },
        },
    )
    assert resp_bad.status_code == 400

    # 4. Playbook lookup returns 200 for known node and 404 for unknown
    pb_ok = client.get('/api/v1/venture/playbook/B0.3', headers=headers)
    assert pb_ok.status_code == 200, pb_ok.json
    checklists = pb_ok.json['playbook']['checklists']
    assert len(checklists) >= 2
    assert any('15-pt' in item for item in checklists)
    pb_404 = client.get('/api/v1/venture/playbook/NON_EXISTENT', headers=headers)
    assert pb_404.status_code == 404


def test_safety_ladder_burnout_lock_and_evidence_elevation(app, client):
    reg = _register(client, 'safety')
    uid = reg['user']['id']
    headers = _auth(reg)

    with app.app_context():
        db.session.add(OnboardingSnapshot(
            user_id=uid,
            completed=True,
            starting_point='have_idea',
            recommended_starting_phase=1,
            runway_months='none',
            time_per_week='5_15',
            problem_statement='Clinics waste 6 hours/week reconciling claims manually',
            target_user='Independent physical therapy clinic owners',
        ))
        frp, _ = FounderReadinessProfile.create_latest(
            user_id=uid,
            financial_readiness_score=80,
            financial_readiness_level='Strong',
            health_energy_score=25,
            health_energy_level='Blocked',
            burnout_signal=True,
        )
        db.session.add(EvidenceLedgerEntry(
            user_id=uid,
            phase=2,
            evidence_type='INTERVIEW',
            strength='DIRECT',
            description='9 direct clinic owner interviews confirming manual pain',
        ))
        from src.models.mvp_logic import VentureComponentRecord
        from src.models.venture import Venture
        venture = Venture(user_id=uid, venture_name='Clinic QA', is_primary=True)
        db.session.add(venture)
        db.session.flush()
        comp = VentureComponentRecord(
            user_id=uid,
            venture_id=venture.id,
            component_id='venture_identity',
            component_name='Venture identity and boundary',
            domain='foundation',
            definition='Define scope and boundary',
        )
        comp.set_section('inputs', {'scope': 'Independent PT clinics in NL'})
        db.session.add(comp)
        db.session.commit()

    resp = client.get('/api/v1/venture/tree', headers=headers)
    assert resp.status_code == 200, resp.json
    data = resp.json

    tiers = {t['id']: t for t in data['safety_ladder']['tiers']}
    assert tiers['N1']['status'] == 'locked'
    assert tiers['N2']['status'] == 'locked'
    assert data['summary']['validating_evidence_count'] == 1
    assert any(w['id'] == 'FP_BURNOUT_OVERLOAD_PACE' for w in data['active_failure_warnings'])

    biz_subs = {s['id']: s for n in data['tracks']['business']['nodes'] for s in n['subnodes']}
    assert biz_subs['B2.1']['status'] == 'validated'
    assert biz_subs['B2.1']['certainty'] == 'V3'


def test_ai_context_builder_integrates_tree_playbook_knowledge(app, client, monkeypatch):
    reg = _register(client, 'aicontext')
    uid = reg['user']['id']

    with app.app_context():
        builder = AIContextBuilder()
        monkeypatch.setattr(
            data_consent_log,
            'get_user_consent_status',
            lambda _uid, *, for_update=False: {data_consent_log.CATEGORY_SENSITIVE: False},
        )
        try:
            builder.build_venture_context(uid)
            assert False, 'Expected SensitiveDataConsentRequired'
        except SensitiveDataConsentRequired:
            pass

        VentureTreeEngine().save_profile_context(uid, {'entry_route': 'buy_existing_business'})
        monkeypatch.setattr(
            data_consent_log,
            'get_user_consent_status',
            lambda _uid, *, for_update=False: {data_consent_log.CATEGORY_SENSITIVE: True},
        )
        ctx = builder.build_venture_context(uid)
        assert 'venture_tree_knowledge' in ctx
        assert ctx['venture_tree_knowledge']['entry_route'] == 'buy_existing_business'
        prompt = builder.format_context_for_prompt(ctx)
        assert 'VENTURE MASTER TREE & PLAYBOOK KNOWLEDGE:' in prompt
        assert 'FP_ACQUISITION_DD_REQUIRED' in prompt or 'B0.3' in prompt
        assert 'Online Launch Blueprint:' in prompt


def test_online_business_blueprint_schema_and_links():
    assert len(KNOWLEDGE_SOURCES) == 4
    assert any(src['id'] == 'online_business_blueprint_19ch' for src in KNOWLEDGE_SOURCES)
    assert len(ONLINE_LAUNCH_STEPS) == 10
    assert len(ONLINE_BUSINESS_ARCHETYPES) == 12
    assert len(TEN_MUST_HAVE_SITE_FEATURES) == 10
    assert len(FAILURE_PATTERN_RULES) == 32
    assert len(ONLINE_BOOK_PARTS) == 6
    assert len(ONLINE_CHAPTER_MODULES) == 19

    check_ids = get_all_step_check_ids()
    assert len(check_ids) >= 80

    spec_ids = {spec[0] for spec in VENTURE_COMPONENT_SPECS}
    step_ids = {step['id'] for step in ONLINE_LAUNCH_STEPS}
    covered_chapters = set()

    for idx, step in enumerate(ONLINE_LAUNCH_STEPS, start=1):
        assert step['id'] == f'OB-{idx:02d}'
        assert step['step_number'] == idx
        covered_chapters.update(step['book_chapters'])
        for nid in step['linked_tree_nodes']:
            assert find_node(nid) is not None, f'Step {step["id"]} linked unknown node {nid}'
        for pid in step['linked_phases']:
            assert pid in CANONICAL_PHASE_IDS, f'Step {step["id"]} linked unknown phase {pid}'
        for cid in step['linked_components']:
            assert cid in spec_ids, f'Step {step["id"]} linked unknown component {cid}'
        for upstream in step['inputs_from_steps']:
            assert upstream.startswith('OB-')
        for downstream in step['outputs_to_steps']:
            assert downstream.startswith('OB-')

    assert covered_chapters == set(range(1, 20)), f'Missing chapters: {set(range(1, 20)) - covered_chapters}'

    for idx, ch in enumerate(ONLINE_CHAPTER_MODULES, start=1):
        assert ch['id'] == f'CH-{idx:02d}'
        assert ch['chapter_number'] == idx
        assert len(ch['operational_rules_en']) >= 4
        assert len(ch['decision_matrices']) >= 1
        assert len(ch['formulas_and_benchmarks']) >= 2
        assert len(ch['case_lessons']) >= 1
        assert len(ch['warnings_en']) >= 2
        for sid in ch['linked_steps']:
            assert sid in step_ids, f'Chapter {ch["id"]} linked unknown step {sid}'
        for nid in ch['linked_tree_nodes']:
            assert find_node(nid) is not None, f'Chapter {ch["id"]} linked unknown node {nid}'
        assert get_chapter_module(idx)['id'] == ch['id']


def test_online_blueprint_step_checks_persistence_warnings_and_ai_context(app, client, monkeypatch):
    reg = _register(client, 'onlinebp')
    uid = reg['user']['id']
    headers = _auth(reg)

    # 1. Unassessed baseline has 0% online blueprint completion and starts at OB-01
    init_resp = client.get('/api/v1/venture/blueprint/steps', headers=headers)
    assert init_resp.status_code == 200, init_resp.json
    obp_init = init_resp.json['online_launch_blueprint']
    assert obp_init['current_step_id'] == 'OB-01'
    assert obp_init['completed_steps_count'] == 0
    assert obp_init['completed_checks_count'] == 0
    assert obp_init['total_steps_count'] == 10

    # 2. Selecting ecommerce_retail + online archetype triggers online failure guardrails
    cfg_resp = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={
            'business_types': ['ecommerce_retail'],
            'online_archetype': 'consumer_products',
        },
    )
    assert cfg_resp.status_code == 200, cfg_resp.json
    warn_ids = {w['id'] for w in cfg_resp.json['active_failure_warnings']}
    assert 'FP_ONLINE_INVENTORY_CASH_ACCOUNTING' in warn_ids
    assert 'FP_ONLINE_PAYMENT_FRAUD_BACKORDER' in warn_ids
    assert 'FP_ONLINE_HOSTING_LOCKIN_OR_NO_BACKUP' in warn_ids

    # 3. Checking all OB-01 checklist items marks OB-01 validated and advances current_step_id to OB-02
    ob01_checks = {item['id']: True for item in ONLINE_LAUNCH_STEPS[0]['checklist']}
    ob01_resp = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={'step_checks': ob01_checks},
    )
    assert ob01_resp.status_code == 200, ob01_resp.json

    steps_resp = client.get('/api/v1/venture/blueprint/steps', headers=headers)
    assert steps_resp.status_code == 200
    obp_after = steps_resp.json['online_launch_blueprint']
    assert obp_after['completed_steps_count'] == 1
    assert obp_after['current_step_id'] == 'OB-02'
    assert obp_after['steps'][0]['status'] == 'validated'
    assert obp_after['steps'][1]['upstream_ready'] is True

    # 4. Checking accrual accounting item clears FP_ONLINE_INVENTORY_CASH_ACCOUNTING
    accrual_resp = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={'step_checks': {'ob07_accrual_books_separate_loans': True}},
    )
    assert accrual_resp.status_code == 200
    accrual_warn_ids = {w['id'] for w in accrual_resp.json['active_failure_warnings']}
    assert 'FP_ONLINE_INVENTORY_CASH_ACCOUNTING' not in accrual_warn_ids

    # 5. Unknown checklist ID returns 400
    bad_resp = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={'step_checks': {'invalid_step_check_id': True}},
    )
    assert bad_resp.status_code == 400

    # 6. AIContextBuilder injects bounded online blueprint progress when consent is active
    with app.app_context():
        monkeypatch.setattr(
            data_consent_log,
            'get_user_consent_status',
            lambda _uid, *, for_update=False: {data_consent_log.CATEGORY_SENSITIVE: True},
        )
        builder = AIContextBuilder()
        ctx = builder.build_venture_context(uid)
        obp_ctx = ctx['venture_tree_knowledge']['online_blueprint_progress']
        assert obp_ctx['current_step_id'] == 'OB-02'
        assert obp_ctx['completed_steps'] == 1
        assert len(obp_ctx['next_unchecked_items']) >= 1
        prompt = builder.format_context_for_prompt(ctx)
        assert 'Online Launch Blueprint: OB-02' in prompt


def test_online_blueprint_chapters_endpoints_and_expanded_guardrails(app, client):
    reg = _register(client, 'ch19')
    headers = _auth(reg)

    # 1. Complete 19-chapter encyclopedia index
    idx_resp = client.get('/api/v1/venture/blueprint/chapters', headers=headers)
    assert idx_resp.status_code == 200, idx_resp.json
    assert len(idx_resp.json['book_parts']) == 6
    assert len(idx_resp.json['chapters_index']) == 19
    assert idx_resp.json['encyclopedia_stats']['chapters_count'] == 19
    assert idx_resp.json['encyclopedia_stats']['total_matrices'] >= 20

    # 2. Specific deep-dive chapters: Ch. 16 (6-Entity Legal Matrix), Ch. 17 (4 Accounting Schemas), Ch. 10 (7-Day Timetable)
    ch16 = client.get('/api/v1/venture/blueprint/chapters/CH-16', headers=headers)
    assert ch16.status_code == 200, ch16.json
    mat16_titles = [m['title_en'] for m in ch16.json['chapter']['decision_matrices']]
    assert any('6-Entity Legal Decision Matrix' in t for t in mat16_titles)
    assert len(ch16.json['chapter']['decision_matrices'][0]['rows']) == 6

    ch17 = client.get('/api/v1/venture/blueprint/chapters/CH-17', headers=headers)
    assert ch17.status_code == 200, ch17.json
    mat17_titles = [m['title_en'] for m in ch17.json['chapter']['decision_matrices']]
    assert any('4 Field-Level Accounting' in t for t in mat17_titles)
    fx17_names = [f['name'] for f in ch17.json['chapter']['formulas_and_benchmarks']]
    assert any('Straight-Line' in n for n in fx17_names)

    ch10 = client.get('/api/v1/venture/blueprint/chapters/10', headers=headers)
    assert ch10.status_code == 200, ch10.json
    mat10_titles = [m['title_en'] for m in ch10.json['chapter']['decision_matrices']]
    assert any('7-Day Marketplace Operations Timetable' in t for t in mat10_titles)

    ch_404 = client.get('/api/v1/venture/blueprint/chapters/CH-99', headers=headers)
    assert ch_404.status_code == 404

    # 3. Verify new online failure rules trigger in online context and clear when checked
    ctx_resp = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={'business_types': ['digital_saas']},
    )
    assert ctx_resp.status_code == 200
    w_ids = {w['id'] for w in ctx_resp.json['active_failure_warnings']}
    assert 'FP_ONLINE_PRE_STRATEGY_HOSTING_SPEND' in w_ids
    assert 'FP_ONLINE_TAX_RECORDS_OR_NEXUS_GAP' in w_ids
    assert 'FP_ONLINE_PREMATURE_LIVE_CHAT_OR_UNMODERATED_UGC' in w_ids

    clear_resp = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={
            'step_checks': {
                'ob03_four_anchor_questions': True,
                'ob07_four_field_ledgers_setup': True,
                'ob07_sales_tax_nexus_fiscal_calendar': True,
                'ob08_moderation_and_live_chat_threshold': True,
            }
        },
    )
    assert clear_resp.status_code == 200
    cleared_ids = {w['id'] for w in clear_resp.json['active_failure_warnings']}
    assert 'FP_ONLINE_PRE_STRATEGY_HOSTING_SPEND' not in cleared_ids
    assert 'FP_ONLINE_TAX_RECORDS_OR_NEXUS_GAP' not in cleared_ids
    assert 'FP_ONLINE_PREMATURE_LIVE_CHAT_OR_UNMODERATED_UGC' not in cleared_ids


def test_book_encyclopedia_full_bilingual_parity_and_complete_tables(app, client):
    from src.data.online_business_chapters_kb import (
        ONLINE_CHAPTER_MODULES,
        get_book_encyclopedia_stats,
        get_chapter_module,
    )

    stats = get_book_encyclopedia_stats()
    assert stats['parts_count'] == 6
    assert stats['chapters_count'] == 19
    assert stats['total_matrices'] >= 30
    assert stats['total_procedures'] >= 19
    assert stats['total_sections_covered'] >= 75
    assert stats['total_cases'] >= 25

    for ch in ONLINE_CHAPTER_MODULES:
        assert len(ch['section_coverage_en']) >= 3, ch['id']
        assert len(ch['section_coverage_nl']) == len(ch['section_coverage_en']), ch['id']
        assert len(ch['step_by_step_procedures']) >= 1, ch['id']
        for proc in ch['step_by_step_procedures']:
            assert proc['title_nl'] and proc['title_en']
            assert len(proc['steps_nl']) >= 4
            assert len(proc['steps_nl']) == len(proc['steps_en'])
        for mat in ch['decision_matrices']:
            assert mat['rows_nl'] and mat['rows_en'], mat['title_en']
            assert len(mat['rows_nl']) == len(mat['rows_en'])
            assert len(mat['columns_nl']) == len(mat['columns_en'])
        for fx in ch['formulas_and_benchmarks']:
            for k in ('name_nl', 'name_en', 'name', 'expression', 'benchmark_nl', 'benchmark_en', 'benchmark'):
                assert fx.get(k), (ch['id'], k)

    # Verify specific numbered tables & case lessons across API chapter endpoint
    reg = _register(client, 'encyclopedia_parity')
    headers = _auth(reg)

    ch02 = client.get('/api/v1/venture/blueprint/chapters/CH-02', headers=headers).get_json()['chapter']
    ch02_titles = ' '.join(m['title_en'] for m in ch02['decision_matrices'])
    assert 'Table 2-2' in ch02_titles
    assert 'Online Classifieds' in ch02_titles
    ch02_cases = ' '.join(c['title'] for c in ch02['case_lessons'])
    assert 'Grandma Jam' in ch02_cases
    assert 'Gabe Martin' in ch02_cases

    ch08 = client.get('/api/v1/venture/blueprint/chapters/CH-08', headers=headers).get_json()['chapter']
    tld_text = ' '.join(' '.join(r) for r in ch08['decision_matrices'][0]['rows_en'])
    for tld in ('.aero', '.biz', '.com', '.coop', '.edu', '.gov', '.info', '.mil', '.museum', '.name', '.net', '.org', '.pro'):
        assert tld in tld_text

    ch10 = client.get('/api/v1/venture/blueprint/chapters/CH-10', headers=headers).get_json()['chapter']
    ch10_mat_text = ' '.join(' '.join(' '.join(r) for r in m['rows_en']) for m in ch10['decision_matrices'])
    assert 'Dutch Auction' in ch10_mat_text

    ch14 = client.get('/api/v1/venture/blueprint/chapters/CH-14', headers=headers).get_json()['chapter']
    assert any('Table 14-1' in m['title_en'] for m in ch14['decision_matrices'])

    ch16 = client.get('/api/v1/venture/blueprint/chapters/CH-16', headers=headers).get_json()['chapter']
    en_rows_flat = ' '.join(' '.join(r) for r in ch16['decision_matrices'][0]['rows_en'])
    assert 'Sole Proprietorship' in en_rows_flat
    assert 'Privé inkomstenbelasting' not in en_rows_flat
    assert '8-Step' in ch16['step_by_step_procedures'][0]['title_en']

    ch17 = client.get('/api/v1/venture/blueprint/chapters/CH-17', headers=headers).get_json()['chapter']
    ch17_en = ' '.join(' '.join(' '.join(r) for r in m['rows_en']) for m in ch17['decision_matrices'])
    for state in ('Montana', 'Alaska', 'Delaware', 'New Hampshire', 'Oregon'):
        assert state in ch17_en
    assert '6-Step' in ch17['step_by_step_procedures'][0]['title_en']

    ch18 = get_chapter_module(18)
    assert len(ch18['decision_matrices'][0]['rows_en']) == 10

    ch19 = get_chapter_module('CH-19')
    ch19_cases = ' '.join(c['title'] for c in ch19['case_lessons'])
    assert 'iSkip.com' in ch19_cases and 'VB Helper' in ch19_cases

    listing = client.get('/api/v1/venture/blueprint/chapters', headers=headers).get_json()
    assert listing['encyclopedia_stats']['total_procedures'] == 19
    assert listing['chapters_index'][0]['procedures_count'] >= 1
    assert listing['chapters_index'][0]['sections_count'] >= 3


def test_venture_state_and_tree_reject_non_dict_json_bool_venture_id_and_non_str_business_types(client):
    reg = _register(client, 'robust-inputs')
    headers = _auth(reg)

    endpoints = (
        '/api/v1/venture/tree/profile-context',
        '/api/v1/knowledge-graph/impact-preview',
        '/api/v1/knowledge-graph/acknowledge-stale',
        '/api/v1/assessment/answer-coach',
        '/api/v1/step0/founder-fit',
    )
    for bad_body in ([1, 2], [], 'hello', 123, False, [{'a': 1}]):
        for ep in endpoints:
            res = client.post(ep, headers=headers, json=bad_body)
            assert res.status_code == 400, (ep, bad_body, res.status_code, res.data)

    # Boolean venture_id rejected on profile-context and ignored safely on sibling endpoints
    bool_vid = client.post(
        '/api/v1/venture/tree/profile-context',
        headers=headers,
        json={'venture_id': True, 'entry_route': 'full_time_startup'},
    )
    assert bool_vid.status_code == 400

    preview_bool_vid = client.post(
        '/api/v1/knowledge-graph/impact-preview',
        headers=headers,
        json={'source_node_id': 'P1:weekly_available_hours', 'venture_id': True},
    )
    assert preview_bool_vid.status_code == 200

    ack_bool_vid = client.post(
        '/api/v1/knowledge-graph/acknowledge-stale',
        headers=headers,
        json={'node_id': 'P3:competitor-identification', 'venture_id': True},
    )
    assert ack_bool_vid.status_code == 200

    # Non-string business_types and unhashable field values return 400 instead of 500
    for bad_ctx in (
        {'business_types': [123]},
        {'business_types': [{'a': 1}]},
        {'entry_route': ['full_time_startup']},
        {'online_archetype': {'id': 'digital_tools_saas'}},
        {'node_pulses': {'B0.1': {'status': ['in_progress']}}},
        {'step_checks': {123: True}},
    ):
        ctx_res = client.post(
            '/api/v1/venture/tree/profile-context',
            headers=headers,
            json=bad_ctx,
        )
        assert ctx_res.status_code == 400, (bad_ctx, ctx_res.status_code, ctx_res.data)
