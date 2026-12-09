"""Tests for M1-4: Launch-Readiness Graduation Boundary & 019-FAB Handover (#229, [FEAT-VOS-03])."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import sys
from types import SimpleNamespace

import pytest

from src.models.assessment import User, UserSession, db
from src.models.business_pillars import BusinessPillarsBlueprint
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.mvp_logic import VentureComponentRecord
from src.models.prototype_testing import PrototypeTestResult
from src.models.venture_record import VentureRecord
from src.models.vos_records import FinancialRecord, RiskRecord
from src.routes import deliverables as deliverables_routes
from src.services.launch_handover_service import (
    HANDOVER_SCHEMA_VERSION,
    HANDOVER_TARGET_SYSTEM,
    LaunchHandoverService,
    OutOfScopePostLaunchError,
    validate_prelaunch_scope,
)
from src.services.post_journey_decision_service import PostJourneyDecisionService
from src.services.professional_review_service import ProfessionalReviewService
from src.services.venture_state_service import PHASES, VentureStateService

_PHASE_IDS = [p['id'] for p in PHASES]


def _all_validated_state(
    *,
    draft_phase_id: str | None = None,
    direct_count: int = 2,
    behavioral_count: int = 1,
    ai_research_count: int = 0,
    reality_checks: dict | None = None,
    blockers: list | None = None,
):
    gates = {
        pid: {'order': idx + 1, 'name': pid, 'status': 'VALIDATED_COMPLETE', 'validated': True}
        for idx, pid in enumerate(_PHASE_IDS)
    }
    if draft_phase_id and draft_phase_id in gates:
        gates[draft_phase_id]['status'] = 'DRAFT_COMPLETE'
        gates[draft_phase_id]['validated'] = False
    return {
        'phase_gates': gates,
        'blockers': blockers or [],
        'founder_matrix': {},
        'evidence_summary': {
            'total': direct_count + behavioral_count + ai_research_count,
            'direct_count': direct_count,
            'behavioral_count': behavioral_count,
            'strong_count': direct_count + behavioral_count,
            'ai_research_count': ai_research_count,
            'has_direct_evidence': (direct_count + behavioral_count) > 0,
        },
        'stale_evidence': [],
        'deliverables': {},
        'not_ready_for': [],
        'reality_checks': reality_checks if reality_checks is not None else {
            'status': 'ok',
            'blocking_count': 0,
            'warning_count': 0,
            'checks': [],
            'contradictions': [],
            'metrics': {
                'cash_reserve_eur': '24000.00',
                'net_monthly_burn_eur': '2000.00',
                'runway_months': '12.0',
                'ltv_eur': '1800.00',
                'cac_eur': '250.00',
                'ltv_cac_ratio': '7.20',
                'cac_payback_months': '3.5',
            },
            'launch_ready_blocked': False,
            'credit_cost': 0,
        },
    }


@pytest.fixture
def auth_user(app):
    with app.app_context():
        user = User(
            username='handover-founder',
            email='handover-founder@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()

        token = 'handover-test-token-001'
        session = UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        )
        db.session.add(session)

        venture = VentureRecord(
            user_id=user.id,
            idea_raw='AI workflow assistant for Dutch architects',
            idea_clarified='ArchFlow NL',
            problem_statement='Dutch architecture studios lose 6 hours/week on permit checks.',
            target_user_hypothesis='Small architectural firms in the Netherlands (2-15 staff).',
            value_proposition='Automated pre-submission permit readiness checklist.',
            venture_type='FORPROFIT',
            entity_track='COMMERCIAL',
            legal_form='bv',
            sector='b2b_software',
            is_active=True,
        )
        db.session.add(venture)
        db.session.flush()

        db.session.add(FinancialRecord(
            user_id=user.id,
            venture_id=venture.id,
            record_kind='CASH_OBSERVATION',
            record_basis='ACTUAL',
            amount=Decimal('24000.00'),
            currency='EUR',
            period_start=datetime(2026, 11, 1).date(),
            source_label='Opening bank balance',
        ))
        db.session.add(RiskRecord(
            user_id=user.id,
            venture_id=venture.id,
            phase=6,
            risk_text='Municipal permit API format changes in Q2',
            risk_type='TECH',
            severity=3,
            status='OPEN',
            mitigation='Maintain manual fallback validator',
        ))
        db.session.commit()
        return {'Authorization': f'Bearer {token}'}, user.id, venture.id


def test_certification_gate_never_accepts_draft_complete_or_ai_research(app, auth_user):
    _, user_id, _ = auth_user
    svc = LaunchHandoverService()

    with app.app_context():
        # DRAFT_COMPLETE in phase 3 must block LAUNCH_READY even if statutory & evidence pass
        draft_state = _all_validated_state(draft_phase_id='market_research')
        res_draft = svc.evaluate_launch_readiness(
            user_id,
            state=draft_state,
            statutory_overrides={'statutory_checklist_complete': True},
        )
        assert res_draft['status'] == 'BLOCKED'
        assert res_draft['launch_ready'] is False
        assert any(r['code'] == 'PHASE_NOT_VALIDATED' and r['phase_id'] == 'market_research' for r in res_draft['missing_requirements'])

        # AI_RESEARCH alone (0 DIRECT/BEHAVIORAL) must block LAUNCH_READY
        ai_only_state = _all_validated_state(direct_count=0, behavioral_count=0, ai_research_count=5)
        res_ai = svc.evaluate_launch_readiness(
            user_id,
            state=ai_only_state,
            statutory_overrides={'statutory_checklist_complete': True},
        )
        assert res_ai['status'] == 'BLOCKED'
        assert res_ai['launch_ready'] is False
        assert any(r['code'] == 'DIRECT_OR_BEHAVIORAL_EVIDENCE_REQUIRED' for r in res_ai['missing_requirements'])


def test_certification_gate_blocks_critical_reality_checks_and_incomplete_commercial_statutory(app, auth_user):
    _, user_id, _ = auth_user
    svc = LaunchHandoverService()

    with app.app_context():
        blocked_rc = {
            'status': 'blocked',
            'blocking_count': 1,
            'warning_count': 0,
            'launch_ready_blocked': True,
            'checks': [{
                'id': 'CHECK_UNIT_ECONOMICS',
                'blocking': True,
                'status': 'critical',
                'title_en': 'Unit Economics & LTV:CAC Reality Check',
                'explanation_en': 'LTV:CAC 0.90:1 is below 1.50:1 critical floor.',
                'recommendation_en': 'Lower CAC or raise ARPU.',
            }],
            'contradictions': [],
            'metrics': {},
        }
        res = svc.evaluate_launch_readiness(
            user_id,
            state=_all_validated_state(reality_checks=blocked_rc),
        )
        assert res['status'] == 'BLOCKED'
        assert res['launch_ready'] is False
        codes = {r['code'] for r in res['missing_requirements']}
        assert 'CRITICAL_REALITY_CHECK_BLOCKER' in codes
        assert 'STATUTORY_COMMERCIAL_INCOMPLETE' in codes

        # Complete statutory commercial checklist + clean reality checks => LAUNCH_READY
        ready = svc.evaluate_launch_readiness(
            user_id,
            state=_all_validated_state(),
            statutory_overrides={
                'completed_step_ids': [
                    'step_name_check',
                    'step_shareholder_agreement',
                    'step_notary_incorporation',
                    'step_ubo_registration',
                    'step_bank_account',
                    'step_tax_id_setup',
                    'step_ip_assignment',
                ],
            },
        )
        assert ready['status'] == 'LAUNCH_READY'
        assert ready['launch_ready'] is True
        assert ready['missing_requirements'] == []
        assert ready['credit_cost'] == 0
        assert ready['handover_target'] == HANDOVER_TARGET_SYSTEM


def test_certification_gate_stichting_anbi_track_integration(app, auth_user):
    _, user_id, venture_id = auth_user
    svc = LaunchHandoverService()

    with app.app_context():
        venture = db.session.get(VentureRecord, venture_id)
        venture.venture_type = 'NONPROFIT'
        venture.entity_track = 'STICHTING'
        venture.legal_form = 'stichting_anbi'
        db.session.commit()

        # Failing ANBI (<90% algemeen nut, missing 3-role bestuur) -> BLOCKED
        blocked = svc.evaluate_launch_readiness(
            user_id,
            state=_all_validated_state(),
            statutory_overrides={
                'legal_form': 'stichting_anbi',
                'algemeen_nut_spend_eur': 80000,
                'total_spend_eur': 100000,
                'board_members': [{'role': 'voorzitter', 'name': 'Jan'}],
            },
        )
        assert blocked['status'] == 'BLOCKED'
        assert blocked['entity_track'] == 'STICHTING'
        assert any(r['code'] == 'STATUTORY_STICHTING_INCOMPLETE' for r in blocked['missing_requirements'])

        # Passing full Stichting/ANBI checklist -> LAUNCH_READY
        ready = svc.evaluate_launch_readiness(
            user_id,
            state=_all_validated_state(),
            statutory_overrides={
                'legal_form': 'stichting_anbi',
                'algemeen_nut_spend_eur': 92000,
                'total_spend_eur': 100000,
                'board_members': [
                    {'role': 'voorzitter', 'name': 'Jan de Vries', 'receives_salary': False},
                    {'role': 'secretaris', 'name': 'Sanne Bakker', 'receives_salary': False},
                    {'role': 'penningmeester', 'name': 'Kees Jansen', 'receives_salary': False},
                ],
                'has_liquidation_anbi_clause': True,
                'has_beleidsplan': True,
                'has_publication_url': True,
                'integrity_declaration_confirmed': True,
            },
        )
        assert ready['status'] == 'LAUNCH_READY'
        assert ready['launch_ready'] is True
        assert ready['entity_track'] == 'STICHTING'
        assert ready['anbi_readiness']['anbi_eligible'] is True


def test_scope_guard_rejects_post_launch_bookkeeping_and_vat_filings():
    for bad_op in (
        'daily_bookkeeping',
        'vat_return',
        'btw-aangifte',
        'payroll',
        'operational_invoicing',
        'bank_reconciliation',
    ):
        with pytest.raises(OutOfScopePostLaunchError) as exc_info:
            validate_prelaunch_scope(operation=bad_op)
        payload = exc_info.value.to_dict()
        assert payload['error_code'] == 'POST_LAUNCH_OPERATIONS_OUT_OF_SCOPE'
        assert payload['target_system'] == '019-FAB'
        assert payload['out_of_scope'] is True

    ok = validate_prelaunch_scope(operation='day1_handover_bundle')
    assert ok['in_scope'] is True
    assert ok['target_system'] == '019-FAB'


def test_routes_enforce_auth_scope_guard_and_export_json_csv_pdf(app, client, auth_user, monkeypatch):
    headers, user_id, venture_id = auth_user

    # Anonymous access must fail closed with 401
    assert client.get('/api/v1/post-journey/launch-readiness').status_code == 401
    assert client.get('/api/v1/post-journey/handover-bundle').status_code == 401

    # Scope guard rejects post-launch VAT return / bookkeeping requests with 422 -> 019-FAB
    for endpoint in (
        '/api/v1/post-journey/launch-readiness?operation=vat_return',
        '/api/v1/post-journey/handover-bundle?operation=daily_bookkeeping',
        '/api/v1/post-journey/launch-readiness?scope=payroll',
    ):
        guard_resp = client.get(endpoint, headers=headers)
        assert guard_resp.status_code == 422
        guard_json = guard_resp.get_json()
        assert guard_json['error_code'] == 'POST_LAUNCH_OPERATIONS_OUT_OF_SCOPE'
        assert guard_json['target_system'] == '019-FAB'

    # Valid launch-readiness endpoint returns 0-credit certification verdict
    lr_resp = client.get('/api/v1/post-journey/launch-readiness', headers=headers)
    assert lr_resp.status_code == 200
    lr_data = lr_resp.get_json()
    assert lr_data['credit_cost'] == 0
    assert lr_data['status'] in ('LAUNCH_READY', 'BLOCKED')
    assert lr_data['handover_target'] == '019-FAB'

    # JSON Day-1 Handover Bundle
    json_resp = client.get('/api/v1/post-journey/handover-bundle?format=json', headers=headers)
    assert json_resp.status_code == 200
    bundle = json_resp.get_json()
    assert bundle['schema_version'] == HANDOVER_SCHEMA_VERSION
    assert bundle['handover_target'] == '019-FAB'
    assert bundle['credit_cost'] == 0
    for key in (
        'certification',
        'venture_identity',
        'opening_cash_and_runway',
        'unit_economics_baseline',
        'kvk_and_anbi_compliance_pack',
        'cofounder_and_board_commitments',
        'open_risk_register',
        'scope_boundary',
    ):
        assert key in bundle

    # CSV Day-1 Handover Bundle (plus formula neutralization check)
    with app.app_context():
        db.session.add(RiskRecord(
            user_id=user_id,
            venture_id=venture_id,
            risk_text='=HYPERLINK("http://evil.example","Click")',
            risk_type='TECH',
            severity=2,
            status='OPEN',
        ))
        db.session.commit()

    csv_resp = client.get('/api/v1/post-journey/handover-bundle?format=csv', headers=headers)
    assert csv_resp.status_code == 200
    assert csv_resp.content_type.startswith('text/csv')
    csv_text = csv_resp.data.decode('utf-8')
    assert 'section,item_key,label,value,unit_or_currency,status' in csv_text
    assert "'=HYPERLINK" in csv_text

    # PDF Day-1 Handover Bundle (mocked renderer + error safety)
    monkeypatch.setitem(
        sys.modules,
        'src.services.pdf_renderer',
        SimpleNamespace(render_html_pdf=lambda _html: b'%PDF-1.7\n%019-fab\n%%EOF'),
    )
    pdf_resp = client.get('/api/v1/post-journey/handover-bundle?format=pdf', headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content_type == 'application/pdf'
    assert pdf_resp.data.startswith(b'%PDF-')

    # Invalid format rejected cleanly
    bad_fmt = client.get('/api/v1/post-journey/handover-bundle?format=xlsx', headers=headers)
    assert bad_fmt.status_code == 400
    assert bad_fmt.get_json()['error_code'] == 'INVALID_HANDOVER_FORMAT'


def test_deliverables_blocks_external_ready_on_critical_reality_checks_and_wires_handover(
    app, client, auth_user, monkeypatch,
):
    headers, user_id, venture_id = auth_user

    monkeypatch.setattr(
        ProfessionalReviewService,
        'detect_for_user',
        lambda _self, _uid: {'is_regulated': False, 'review_pack': []},
    )
    monkeypatch.setattr(
        deliverables_routes,
        '_find_deliverable',
        lambda _model, _uid: (
            SimpleNamespace(
                id=11,
                deliverable_status='APPROVED',
                confidence_score=85,
                evidence_count_at_generation=3,
                created_at=None,
                updated_at=None,
            ),
            None,
        ),
    )

    blocked_state = _all_validated_state(reality_checks={
        'status': 'blocked',
        'blocking_count': 1,
        'warning_count': 0,
        'launch_ready_blocked': True,
        'checks': [{'id': 'CHECK_BURN_RUNWAY', 'blocking': True}],
        'contradictions': [],
        'metrics': {},
    })
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda _self, _uid: blocked_state)

    resp = client.get('/api/v1/deliverables', headers=headers)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['external_ready_count'] == 0
    assert data['reality_checks']['launch_ready_blocked'] is True
    assert all(d['effective_status'] == 'BLOCKED' and d['external_ready'] is False for d in data['deliverables'])

    # deliverables.py export/handover-bundle works with 0 credits
    dlv_handover = client.get('/api/v1/export/handover-bundle?format=json', headers=headers)
    assert dlv_handover.status_code == 200
    assert dlv_handover.get_json()['handover_target'] == '019-FAB'
    assert dlv_handover.get_json()['credit_cost'] == 0


def test_venture_state_attaches_reality_checks_and_post_journey_respects_blocking(app, auth_user):
    _, user_id, venture_id = auth_user
    with app.app_context():
        db.session.add(VentureComponentRecord(
            user_id=user_id,
            venture_id=venture_id,
            component_id='economic_model',
            component_name='Economic Model',
            domain='viability',
        ))
        comp = VentureComponentRecord.query.filter_by(user_id=user_id, component_id='economic_model').one()
        comp.set_section('inputs', {
            'arpu_eur': '50',
            'gross_margin_pct': '50',
            'monthly_churn_pct': '10',
            'cac_eur': '500',  # LTV = (50*0.5)/0.10 = 250 -> LTV:CAC = 0.50 (<1.50 critical)
        })
        db.session.commit()

        state = VentureStateService().compute(user_id)
        assert 'reality_checks' in state
        assert state['reality_checks']['credit_cost'] == 0
        assert state['reality_checks']['launch_ready_blocked'] is True
        assert state['reality_checks']['blocking_count'] >= 1
        assert any(w['code'] == 'REALITY_CHECK_BLOCKERS_ACTIVE' for w in state['not_ready_for'])

        # PostJourneyDecisionService downgrades SCALE_CAREFULLY when reality_checks block
        pjd = PostJourneyDecisionService()
        pjd.get_phase7_report = lambda _uid: {
            'decision': 'SCALE_CAREFULLY',
            'scale_score': 82,
            'what_worked': ['Strong pilot'],
            'what_broke': [],
        }
        pjd._build_roadmap = lambda *a, **kw: {'days_0_30': [], 'days_31_60': [], 'days_61_90': [], 'total_items': 0}
        verdict = pjd.compute(user_id, state=_all_validated_state(reality_checks=state['reality_checks']))
        assert verdict['graduation_status'] == 'GRADUATED_FIX_OPERATIONS_FIRST'
        assert verdict['readiness']['operations'] == 'BLOCKED'
        assert verdict['readiness']['export'] == 'INTERNAL_ONLY'
        assert verdict['launch_readiness']['status'] == 'BLOCKED'


@pytest.mark.parametrize(
    'bad_label,bad_note',
    [
        ('Q4 VAT-return filing', None),
        ('Monthly payroll run', None),
        ('Dagelijkse boekhouding invoer', None),
        ('Pre-launch reserve note', 'Post-launch bookkeeping and bank reconciliation'),
        ('Bankmutaties importeren', None),
        ('General ledger journal', 'Grootboek mutatie'),
        ('Operational invoicing batch', None),
    ],
)
def test_vos_financial_records_rejects_post_launch_operational_entries(
    app, client, auth_user, bad_label, bad_note,
):
    headers, _, venture_id = auth_user
    resp = client.post(
        '/api/v1/vos/financial-records',
        headers=headers,
        json={
            'record_kind': 'COST',
            'record_basis': 'ACTUAL',
            'amount': '125.00',
            'currency': 'EUR',
            'period_start': '2026-11-01',
            'source_label': bad_label,
            'source_note': bad_note,
            'venture_id': venture_id,
        },
    )
    assert resp.status_code == 422
    payload = resp.get_json()
    assert payload['error_code'] == 'POST_LAUNCH_OPERATIONS_OUT_OF_SCOPE'
    assert payload['target_system'] == '019-FAB'
    assert payload['out_of_scope'] is True


def test_csv_formula_injection_neutralizes_whitespace_and_newline_prefixes():
    from src.services.launch_handover_service import _safe_csv_cell

    for payload in (
        ' =CMD|"/C calc"!A0',
        '\n=CMD|"/C calc"!A0',
        '\t+SUM(1,2)',
        '  -1+1',
        '\r\n@SUM(A1:A2)',
    ):
        neutralized = _safe_csv_cell(payload)
        assert neutralized.startswith("'"), f"Expected leading quote for {payload!r}, got {neutralized!r}"

