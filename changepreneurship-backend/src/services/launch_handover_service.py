"""Launch-Readiness Graduation Boundary & Day-1 Handover Service (`#229`, `[FEAT-VOS-03]`).

Deterministic, 0-credit service implementing:
  1. Launch-Readiness Certification Gate (`LAUNCH_READY` vs `BLOCKED`) requiring:
     - All 7 phases `VALIDATED_COMPLETE` (`DRAFT_COMPLETE` never satisfies)
     - Statutory commercial formation checklist OR Dutch Stichting/ANBI checklist complete
     - Initial real-world evidence verified (`DIRECT` or `BEHAVIORAL`, never `AI_RESEARCH`)
     - Zero critical `reality_checks` (`launch_ready_blocked == False`) & no active hard blockers
  2. Day-1 Handover Bundle builder (`JSON`, `CSV`, `PDF`) for `019-FAB` import:
     - Opening cash & runway budgets
     - Unit-economics baselines (or Stichting/ANBI allocation & SROI baseline)
     - KvK / ANBI statutory compliance pack
     - Co-founder / board commitments
     - Open risk register
  3. Strict `019-FAB` Pre-Launch Scope Boundary Guard:
     - Explicitly rejects post-launch daily bookkeeping, VAT return filing, payroll,
       and operational invoice requests with structured guidance pointing to `019-FAB`.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from decimal import Decimal
from html import escape as escape_html
import io
import logging
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from flask import has_app_context

from src.services.reality_check_engine import RealityCheckEngine
from src.services.startup_formation_service import StartupFormationService
from src.services.stichting_anbi_service import (
    PRE_LAUNCH_SCOPE_BOUNDARY,
    STICHTING_LEGAL_FORMS,
    StichtingAnbiService,
    normalize_entity_track,
    normalize_legal_form,
)

logger = logging.getLogger(__name__)

HANDOVER_TARGET_SYSTEM = '019-FAB'
HANDOVER_SCHEMA_VERSION = '019-fab-day1-handover-v1'

CANONICAL_PHASE_ORDER: Tuple[Tuple[int, str, str], ...] = (
    (1, 'self_discovery', 'Self Discovery Assessment'),
    (2, 'idea_discovery', 'Idea Discovery Assessment'),
    (3, 'market_research', 'Market Research'),
    (4, 'business_pillars', 'Business Pillars Planning'),
    (5, 'product_concept_testing', 'Product Concept Testing'),
    (6, 'business_development', 'Business Development'),
    (7, 'business_prototype_testing', 'Business Prototype Testing'),
)

CORE_STICHTING_CHECK_IDS = frozenset({
    'uitkeringsverbod',
    'three_role_bestuur',
    'beschikkingsmacht',
    'beloningsbeleid',
    'integrity_declaration',
})

OUT_OF_SCOPE_OPERATION_CODES = frozenset({
    'daily_bookkeeping',
    'bookkeeping',
    'post_launch_bookkeeping',
    'vat_return',
    'vat_filing',
    'btw_aangifte',
    'btw_return',
    'payroll',
    'loonadministratie',
    'salarisadministratie',
    'operational_invoicing',
    'operational_invoice',
    'invoice_issuance',
    'facturatie',
    'bank_reconciliation',
    'general_ledger',
    'grootboek',
    'accounts_payable',
    'accounts_receivable',
    'post_launch_erp',
})

_OUT_OF_SCOPE_PATTERN = re.compile(
    r'\b('
    r'vat[-_\s]+returns?|vat[-_\s]+filings?|btw[-_\s]?aangiftes?|'
    r'daily[-_\s]+bookkeeping|post[-_\s]+launch[-_\s]+bookkeeping|dag(?:elijkse)?\s*boekhouding|'
    r'payroll|loonadministratie|salarisadministratie|'
    r'operational[-_\s]+invoicing|operational[-_\s]+invoices?|issue[-_\s]+invoices?|'
    r'verkoopfactu(?:ur|ren)|facturatie|'
    r'bank[-_\s]+reconciliation|bankmutaties|general[-_\s]+ledger|grootboek|journaalposten|'
    r'accounts[-_\s]+payable|accounts[-_\s]+receivable'
    r')\b',
    re.IGNORECASE,
)

HANDOVER_VALIDATION_ERRORS = frozenset({
    'Unsupported handover format. Choose json, csv, or pdf.',
    'Unsupported scope parameter.',
})


class OutOfScopePostLaunchError(ValueError):
    """Raised when a caller requests post-launch operational accounting belonging to 019-FAB."""

    def __init__(self, requested_operation: str = '') -> None:
        self.requested_operation = (requested_operation or 'post_launch_operations')[:120]
        super().__init__(
            'Ongoing post-launch daily bookkeeping, VAT return filing, payroll, and operational invoicing '
            'are outside 001-Changepreneurship scope and belong in 019-FAB.'
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            'success': False,
            'error': str(self),
            'error_nl': (
                'Doorlopende dagelijkse boekhouding, btw-aangifte, loonadministratie en operationele facturatie '
                'vallen buiten 001-Changepreneurship en horen thuis in 019-FAB.'
            ),
            'error_code': 'POST_LAUNCH_OPERATIONS_OUT_OF_SCOPE',
            'out_of_scope': True,
            'target_system': HANDOVER_TARGET_SYSTEM,
            'allowed_scope': 'pre_launch_venture_building_to_day1_handover',
            'requested_operation': self.requested_operation,
            'guidance': (
                'Export your 0-credit Day-1 Handover Bundle from 001-Changepreneurship and import it into '
                '019-FAB to start ongoing daily bookkeeping, VAT filings, payroll, and invoicing.'
            ),
            'guidance_nl': (
                'Exporteer je 0-credit Dag-1 Overdrachtspakket vanuit 001-Changepreneurship en importeer het '
                'in 019-FAB voor doorlopende boekhouding, btw-aangiftes, loonadministratie en facturatie.'
            ),
            'scope_boundary': PRE_LAUNCH_SCOPE_BOUNDARY,
        }


def validate_prelaunch_scope(
    *,
    operation: Optional[str] = None,
    scope: Optional[str] = None,
    text_inputs: Iterable[Optional[str]] = (),
) -> Dict[str, Any]:
    """Enforce strict 019-FAB pre-launch boundary; raises OutOfScopePostLaunchError on breach."""
    candidates: List[str] = []
    for item in (operation, scope, *text_inputs):
        if isinstance(item, str) and item.strip():
            candidates.append(item.strip())

    for raw in candidates:
        normalized_code = raw.lower().replace('-', '_').replace(' ', '_')
        if normalized_code in OUT_OF_SCOPE_OPERATION_CODES:
            raise OutOfScopePostLaunchError(raw)
        match = _OUT_OF_SCOPE_PATTERN.search(raw)
        if match:
            raise OutOfScopePostLaunchError(match.group(0))

    return {
        'in_scope': True,
        'allowed_scope': 'pre_launch_venture_building_to_day1_handover',
        'target_system': HANDOVER_TARGET_SYSTEM,
        'scope_boundary': PRE_LAUNCH_SCOPE_BOUNDARY,
    }


def _safe_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula prefixes (CWE-1236) before CSV serialization."""
    if value is None:
        return ''
    text = str(value).replace('\r\n', ' ').replace('\n', ' ').replace('\r', ' ')
    stripped = text.lstrip()
    if (text and text[0] in ('=', '+', '-', '@', '\t')) or (
        stripped and stripped[0] in ('=', '+', '-', '@', '\t')
    ):
        return "'" + text
    return text


def _pick_first_non_empty(*values: Any) -> Any:
    for val in values:
        if val not in (None, '', [], {}):
            return val
    return None


class LaunchHandoverService:
    """Deterministic Launch-Readiness Gate & 019-FAB Day-1 Handover Bundle builder (0 credits)."""

    def __init__(self) -> None:
        self._reality_engine = RealityCheckEngine()

    def evaluate_launch_readiness(
        self,
        user_id: int,
        *,
        state: Optional[Dict[str, Any]] = None,
        reality_checks: Optional[Dict[str, Any]] = None,
        statutory_overrides: Optional[Dict[str, Any]] = None,
        entity_track: Optional[str] = None,
        legal_form: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Evaluate Launch-Readiness Certification Gate returning LAUNCH_READY vs BLOCKED."""
        resolved_state = state if isinstance(state, dict) else self._load_state_safe(user_id)
        venture = self._load_active_venture_safe(user_id)
        components = self._load_components_safe(user_id, getattr(venture, 'id', None) if venture else None)
        comp_by_id = self._index_components(components)
        tasks = self._load_tasks_safe(user_id, getattr(venture, 'id', None) if venture else None)

        resolved_track, resolved_legal_form = self._resolve_entity_identity(
            venture=venture,
            comp_by_id=comp_by_id,
            reality_checks=reality_checks or resolved_state.get('reality_checks'),
            statutory_overrides=statutory_overrides,
            entity_track=entity_track,
            legal_form=legal_form,
        )

        # 1. Phases 1-7 VALIDATED_COMPLETE (DRAFT_COMPLETE never satisfies)
        phase_gates = resolved_state.get('phase_gates') or {}
        validated_phases: List[int] = []
        draft_phases: List[int] = []
        missing_requirements: List[Dict[str, Any]] = []

        for order, pid, label in CANONICAL_PHASE_ORDER:
            gate = phase_gates.get(pid) or {}
            status = str(gate.get('status') or 'NOT_STARTED').upper()
            if status == 'VALIDATED_COMPLETE':
                validated_phases.append(order)
            else:
                if status == 'DRAFT_COMPLETE':
                    draft_phases.append(order)
                missing_requirements.append({
                    'code': 'PHASE_NOT_VALIDATED',
                    'category': 'phase_gates',
                    'phase_order': order,
                    'phase_id': pid,
                    'current_status': status,
                    'title': f'Phase {order} ({label}) must reach VALIDATED_COMPLETE',
                    'title_nl': f'Fase {order} ({label}) moet VALIDATED_COMPLETE zijn',
                    'detail': (
                        f'Current status is {status}; DRAFT_COMPLETE and incomplete phases never satisfy launch readiness.'
                    ),
                    'remediation': (
                        'Add required DIRECT/BEHAVIORAL validation evidence and approve the phase deliverable.'
                    ),
                    'route': '/evidence-ledger' if status == 'DRAFT_COMPLETE' else '/assessment',
                })

        # 2. Initial evidence verified (DIRECT or BEHAVIORAL, never AI_RESEARCH)
        evidence_summary = resolved_state.get('evidence_summary') or {}
        direct_count = int(evidence_summary.get('direct_count') or 0)
        behavioral_count = int(evidence_summary.get('behavioral_count') or 0)
        strong_count = max(
            direct_count + behavioral_count,
            int(evidence_summary.get('strong_count') or 0),
        )
        if strong_count < 1 and has_app_context():
            strong_count = self._count_fresh_strong_evidence_safe(user_id)

        evidence_verified = strong_count >= 1
        if not evidence_verified:
            missing_requirements.append({
                'code': 'DIRECT_OR_BEHAVIORAL_EVIDENCE_REQUIRED',
                'category': 'evidence',
                'title': 'At least 1 verified DIRECT or BEHAVIORAL evidence entry required',
                'title_nl': 'Minimaal 1 geverifieerd DIRECT of BEHAVIORAL bewijs vereist',
                'detail': (
                    'AI_RESEARCH, BELIEF, OPINION, DESK_RESEARCH, and stale entries never qualify as launch validation.'
                ),
                'remediation': 'Log at least one fresh customer interview, LOI, pilot, or payment signal in Evidence Ledger.',
                'route': '/evidence-ledger',
            })

        # 3. Reality checks & hard blockers
        rc = (
            reality_checks
            if isinstance(reality_checks, dict)
            else resolved_state.get('reality_checks')
        )
        if not isinstance(rc, dict):
            rc = self._evaluate_reality_checks_safe(
                user_id,
                venture_id=getattr(venture, 'id', None) if venture else None,
                entity_track=resolved_track,
            )

        rc_blocking_count = int(rc.get('blocking_count') or 0)
        rc_blocked = bool(rc.get('launch_ready_blocked')) or rc_blocking_count > 0
        if rc_blocked:
            blocking_items = [
                c for c in (rc.get('checks') or []) if isinstance(c, dict) and c.get('blocking')
            ]
            blocking_contradictions = [
                c for c in (rc.get('contradictions') or []) if isinstance(c, dict) and c.get('blocking')
            ]
            if blocking_items or blocking_contradictions:
                for chk in blocking_items:
                    missing_requirements.append({
                        'code': 'CRITICAL_REALITY_CHECK_BLOCKER',
                        'category': 'reality_checks',
                        'check_id': chk.get('id'),
                        'title': chk.get('title_en') or chk.get('id') or 'Critical math reality check failed',
                        'title_nl': chk.get('title_nl') or chk.get('title_en') or 'Kritieke rekenkundige blokkade',
                        'detail': chk.get('explanation_en') or 'Critical mathematical inconsistency detected.',
                        'remediation': chk.get('recommendation_en') or 'Resolve conflicting financial or sizing assumptions.',
                        'route': '/venture-builder',
                    })
                for con in blocking_contradictions:
                    missing_requirements.append({
                        'code': 'CRITICAL_REALITY_CHECK_BLOCKER',
                        'category': 'reality_checks',
                        'check_id': con.get('type'),
                        'title': f"Contradiction: {con.get('type', 'CRITICAL')}",
                        'title_nl': f"Tegenstrijdigheid: {con.get('type', 'KRITIEK')}",
                        'detail': con.get('explanation') or 'Critical cross-phase contradiction detected.',
                        'remediation': con.get('recommendation') or 'Reconcile conflicting venture assumptions.',
                        'route': '/venture-builder',
                    })
            else:
                missing_requirements.append({
                    'code': 'CRITICAL_REALITY_CHECK_BLOCKER',
                    'category': 'reality_checks',
                    'title': 'Critical reality check errors must be resolved',
                    'title_nl': 'Kritieke realiteitscheck-fouten moeten worden opgelost',
                    'detail': f'{rc_blocking_count} critical reality-check blocker(s) detected.',
                    'remediation': 'Open Reality Check Drawer to fix blocking unit-economics, runway, or ANBI errors.',
                    'route': '/ai-insights',
                })

        hard_blockers = [
            b for b in (resolved_state.get('blockers') or [])
            if isinstance(b, dict) and int(b.get('level') or 0) >= 4
        ]
        for blocker in hard_blockers:
            missing_requirements.append({
                'code': 'ACTIVE_HARD_BLOCKER',
                'category': 'blockers',
                'blocker_type': blocker.get('type'),
                'title': f"Resolve hard blocker: {blocker.get('type', 'UNKNOWN')}",
                'title_nl': f"Los harde blokkade op: {blocker.get('type', 'ONBEKEND')}",
                'detail': blocker.get('what_is_blocked') or 'An unresolved hard blocker prevents launch handover.',
                'remediation': blocker.get('unlock_condition') or 'Resolve the active blocker in Action Center.',
                'route': '/action-center',
            })

        # 4. Statutory Commercial OR Dutch Stichting/ANBI Checklist
        statutory_eval = self._evaluate_statutory_checklist(
            entity_track=resolved_track,
            legal_form=resolved_legal_form,
            venture=venture,
            comp_by_id=comp_by_id,
            tasks=tasks,
            statutory_overrides=statutory_overrides,
        )
        missing_requirements.extend(statutory_eval['missing_requirements'])

        is_ready = len(missing_requirements) == 0
        status = 'LAUNCH_READY' if is_ready else 'BLOCKED'

        return {
            'status': status,
            'launch_ready': is_ready,
            'entity_track': resolved_track,
            'legal_form': resolved_legal_form,
            'missing_requirements': missing_requirements,
            'checklist_summary': {
                'phases_validated': len(validated_phases),
                'total_phases': len(CANONICAL_PHASE_ORDER),
                'draft_complete_phases': draft_phases,
                'statutory_complete': statutory_eval['complete'],
                'statutory_completed': statutory_eval['completed_count'],
                'statutory_total': statutory_eval['total_count'],
                'direct_behavioral_evidence_count': strong_count,
                'evidence_verified': evidence_verified,
                'reality_checks_status': rc.get('status', 'insufficient_inputs'),
                'reality_checks_blocking_count': rc_blocking_count,
                'reality_checks_warning_count': int(rc.get('warning_count') or 0),
                'launch_ready_blocked': rc_blocked,
                'active_hard_blockers_count': len(hard_blockers),
            },
            'statutory_checks': statutory_eval['items'],
            'anbi_readiness': statutory_eval.get('anbi_readiness'),
            'reality_checks_summary': {
                'status': rc.get('status', 'insufficient_inputs'),
                'blocking_count': rc_blocking_count,
                'warning_count': int(rc.get('warning_count') or 0),
                'launch_ready_blocked': rc_blocked,
            },
            'handover_target': HANDOVER_TARGET_SYSTEM,
            'scope_boundary': PRE_LAUNCH_SCOPE_BOUNDARY,
            'credit_cost': 0,
            'evaluated_at': datetime.now(timezone.utc).isoformat(),
        }

    def build_handover_bundle(
        self,
        user_id: int,
        *,
        state: Optional[Dict[str, Any]] = None,
        reality_checks: Optional[Dict[str, Any]] = None,
        statutory_overrides: Optional[Dict[str, Any]] = None,
        entity_track: Optional[str] = None,
        legal_form: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Build 0-credit Day-1 Handover Bundle for 019-FAB import."""
        resolved_state = state if isinstance(state, dict) else self._load_state_safe(user_id)
        venture = self._load_active_venture_safe(user_id)
        venture_id = getattr(venture, 'id', None) if venture else resolved_state.get('venture_id')
        components = self._load_components_safe(user_id, venture_id)
        comp_by_id = self._index_components(components)
        fin_records = self._load_financial_records_safe(user_id, venture_id)
        risk_records = self._load_risk_records_safe(user_id, venture_id)
        opportunities = self._load_opportunities_safe(user_id, venture_id)
        tasks = self._load_tasks_safe(user_id, venture_id)

        rc = (
            reality_checks
            if isinstance(reality_checks, dict)
            else resolved_state.get('reality_checks')
        )
        if not isinstance(rc, dict):
            rc = self._evaluate_reality_checks_safe(
                user_id,
                venture_id=venture_id,
                entity_track=entity_track,
            )

        certification = self.evaluate_launch_readiness(
            user_id,
            state=resolved_state,
            reality_checks=rc,
            statutory_overrides=statutory_overrides,
            entity_track=entity_track,
            legal_form=legal_form,
        )

        resolved_track = certification['entity_track']
        resolved_legal_form = certification['legal_form']

        venture_name = (
            getattr(venture, 'idea_clarified', None)
            or getattr(venture, 'idea_raw', None)
            or (resolved_state.get('venture_summary') or {}).get('name')
            or 'Unnamed Venture'
        )
        venture_identity = {
            'venture_id': venture_id,
            'venture_name': venture_name,
            'entity_track': resolved_track,
            'legal_form': resolved_legal_form,
            'sector': getattr(venture, 'sector', None) if venture else None,
            'problem_statement': getattr(venture, 'problem_statement', None) if venture else None,
            'target_customer': getattr(venture, 'target_user_hypothesis', None) if venture else None,
            'value_proposition': getattr(venture, 'value_proposition', None) if venture else None,
        }

        opening_cash_and_runway = self._build_opening_cash_and_runway(rc, fin_records)
        unit_economics_baseline = self._build_unit_economics_baseline(
            resolved_track=resolved_track,
            rc=rc,
            comp_by_id=comp_by_id,
            statutory_overrides=statutory_overrides,
        )
        kvk_and_anbi_compliance_pack = self._build_compliance_pack(
            resolved_track=resolved_track,
            resolved_legal_form=resolved_legal_form,
            certification=certification,
            venture_name=venture_name,
        )
        cofounder_and_board_commitments = self._build_commitments(
            resolved_track=resolved_track,
            comp_by_id=comp_by_id,
            opportunities=opportunities,
            tasks=tasks,
            statutory_overrides=statutory_overrides,
        )
        open_risk_register = self._build_open_risk_register(
            risk_records=risk_records,
            blockers=resolved_state.get('blockers') or [],
            reality_checks=rc,
            not_ready_for=resolved_state.get('not_ready_for') or [],
        )

        return {
            'schema_version': HANDOVER_SCHEMA_VERSION,
            'handover_target': HANDOVER_TARGET_SYSTEM,
            'export_type': 'day1_handover_bundle',
            'credit_cost': 0,
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'certification': certification,
            'venture_identity': venture_identity,
            'opening_cash_and_runway': opening_cash_and_runway,
            'unit_economics_baseline': unit_economics_baseline,
            'kvk_and_anbi_compliance_pack': kvk_and_anbi_compliance_pack,
            'cofounder_and_board_commitments': cofounder_and_board_commitments,
            'open_risk_register': open_risk_register,
            'scope_boundary': {
                'target_system': HANDOVER_TARGET_SYSTEM,
                'summary': PRE_LAUNCH_SCOPE_BOUNDARY,
                'in_scope': [
                    'Pre-launch venture validation (Phases 1-7)',
                    'Day-1 opening cash, runway & unit-economics baseline',
                    'KvK / notarial statuten & ANBI beleidsplan pre-registration pack',
                    'Co-founder / bestuur commitments & open risk register',
                ],
                'out_of_scope': [
                    'Ongoing post-launch daily bookkeeping (019-FAB)',
                    'Quarterly/monthly BTW / VAT return filing (019-FAB)',
                    'Payroll administration (019-FAB)',
                    'Operational sales invoicing & bank reconciliation (019-FAB)',
                ],
            },
        }

    def render_handover_csv(self, bundle: Dict[str, Any]) -> str:
        """Render deterministic, formula-safe CSV export of the 019-FAB Day-1 Handover Bundle."""
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(['section', 'item_key', 'label', 'value', 'unit_or_currency', 'status'])

        cert = bundle.get('certification') or {}
        identity = bundle.get('venture_identity') or {}
        cash = bundle.get('opening_cash_and_runway') or {}
        ue = bundle.get('unit_economics_baseline') or {}
        comp_pack = bundle.get('kvk_and_anbi_compliance_pack') or {}
        commitments = bundle.get('cofounder_and_board_commitments') or {}
        risks = bundle.get('open_risk_register') or {}

        rows: List[Tuple[str, str, str, Any, str, str]] = [
            ('certification', 'status', 'Launch Readiness Status', cert.get('status'), '', cert.get('status') or ''),
            ('certification', 'handover_target', 'Handover Target', bundle.get('handover_target'), '', '0-CREDIT'),
            ('venture_identity', 'venture_name', 'Venture Name', identity.get('venture_name'), '', identity.get('entity_track') or ''),
            ('venture_identity', 'entity_track', 'Entity Track', identity.get('entity_track'), '', ''),
            ('venture_identity', 'legal_form', 'Legal Form', identity.get('legal_form'), '', ''),
            ('opening_cash_and_runway', 'opening_cash_eur', 'Opening Cash Reserve', cash.get('opening_cash_eur'), 'EUR', ''),
            ('opening_cash_and_runway', 'net_monthly_burn_eur', 'Net Monthly Burn', cash.get('net_monthly_burn_eur'), 'EUR/month', ''),
            ('opening_cash_and_runway', 'runway_months', 'Computed Runway', cash.get('runway_months'), 'MONTHS', ''),
            ('opening_cash_and_runway', 'cash_zero_date', 'Cash-Zero Date', cash.get('cash_zero_date'), 'ISO_DATE', ''),
            ('unit_economics_baseline', 'arpu_eur', 'ARPU', ue.get('arpu_eur'), 'EUR/month', ''),
            ('unit_economics_baseline', 'cac_eur', 'CAC', ue.get('cac_eur'), 'EUR', ''),
            ('unit_economics_baseline', 'ltv_eur', 'LTV', ue.get('ltv_eur'), 'EUR', ''),
            ('unit_economics_baseline', 'ltv_cac_ratio', 'LTV:CAC Ratio', ue.get('ltv_cac_ratio'), 'ratio', ''),
            ('unit_economics_baseline', 'cac_payback_months', 'CAC Payback', ue.get('cac_payback_months'), 'MONTHS', ''),
            ('unit_economics_baseline', 'tam_eur', 'TAM', ue.get('tam_eur'), 'EUR', ''),
            ('unit_economics_baseline', 'sam_eur', 'SAM', ue.get('sam_eur'), 'EUR', ''),
            ('unit_economics_baseline', 'som_eur', 'SOM', ue.get('som_eur'), 'EUR', ''),
        ]

        for entry in (cash.get('financial_records') or []):
            rows.append((
                'opening_financial_records',
                f"{entry.get('record_kind')}_{entry.get('id') or ''}",
                entry.get('source_label') or entry.get('record_kind') or 'Record',
                entry.get('amount'),
                entry.get('currency') or entry.get('unit') or '',
                entry.get('record_basis') or '',
            ))

        for item in (comp_pack.get('statutory_checks') or []):
            rows.append((
                'kvk_anbi_compliance',
                item.get('id') or '',
                item.get('title') or '',
                item.get('detail') or item.get('authority') or '',
                item.get('citation') or '',
                'PASSED' if item.get('passed') else 'PENDING',
            ))

        for member in (commitments.get('board_members') or []):
            rows.append((
                'board_commitments',
                member.get('role') or 'bestuur',
                member.get('name') or 'To be appointed',
                'Unpaid statutory board (vacatiegeld/expenses only)' if not member.get('receives_salary') else 'Salaried',
                '',
                'CONFIRMED' if member.get('name') else 'PENDING',
            ))

        for founder in (commitments.get('cofounders') or []):
            rows.append((
                'cofounder_commitments',
                founder.get('id') or founder.get('name') or 'founder',
                founder.get('name') or 'Co-Founder',
                founder.get('role_title') or 'Co-Founder',
                f"{founder.get('equity_percent', '')}%",
                founder.get('vesting_summary') or '48m / 12m cliff',
            ))

        for risk in (risks.get('items') or []):
            rows.append((
                'open_risk_register',
                risk.get('id') or risk.get('category') or 'risk',
                risk.get('title') or 'Open Risk',
                risk.get('detail') or '',
                f"severity={risk.get('severity', '')}",
                risk.get('status') or 'OPEN',
            ))

        for sec, key, label, val, unit, status in rows:
            writer.writerow([
                _safe_csv_cell(sec),
                _safe_csv_cell(key),
                _safe_csv_cell(label),
                _safe_csv_cell(val),
                _safe_csv_cell(unit),
                _safe_csv_cell(status),
            ])

        return buf.getvalue()

    def render_handover_html(self, bundle: Dict[str, Any]) -> str:
        """Render escaped HTML document for the 019-FAB Day-1 Handover Bundle."""
        cert = bundle.get('certification') or {}
        identity = bundle.get('venture_identity') or {}
        cash = bundle.get('opening_cash_and_runway') or {}
        ue = bundle.get('unit_economics_baseline') or {}
        comp = bundle.get('kvk_and_anbi_compliance_pack') or {}
        commitments = bundle.get('cofounder_and_board_commitments') or {}
        risks = bundle.get('open_risk_register') or {}

        status = str(cert.get('status') or 'BLOCKED')
        badge_bg = '#059669' if status == 'LAUNCH_READY' else '#dc2626'

        missing_html = ''.join(
            f"<li><strong>{escape_html(str(m.get('title', '')), quote=True)}</strong>: "
            f"{escape_html(str(m.get('remediation', '')), quote=True)}</li>"
            for m in (cert.get('missing_requirements') or [])
        ) or '<li>All launch-readiness certification checks passed.</li>'

        statutory_rows = ''.join(
            f"<tr><td>{escape_html(str(item.get('title', '')), quote=True)}</td>"
            f"<td>{escape_html(str(item.get('citation') or item.get('authority') or ''), quote=True)}</td>"
            f"<td>{'PASSED' if item.get('passed') else 'PENDING'}</td></tr>"
            for item in (comp.get('statutory_checks') or [])
        )

        risk_rows = ''.join(
            f"<tr><td>{escape_html(str(r.get('category', '')), quote=True)}</td>"
            f"<td>{escape_html(str(r.get('title', '')), quote=True)}</td>"
            f"<td>{escape_html(str(r.get('severity', '')), quote=True)}</td></tr>"
            for r in (risks.get('items') or [])
        ) or '<tr><td colspan="3">No open risks recorded.</td></tr>'

        return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>019-FAB Day-1 Handover Bundle — {escape_html(str(identity.get('venture_name', '')), quote=True)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 840px; margin: 32px auto; padding: 0 24px; color: #111827; }}
  h1, h2 {{ margin: 0 0 8px; }}
  h2 {{ margin-top: 24px; font-size: 16px; border-bottom: 1px solid #e5e7eb; padding-bottom: 6px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 13px; }}
  th, td {{ text-align: left; border: 1px solid #e5e7eb; padding: 6px 8px; }}
  th {{ background: #f9fafb; }}
  .badge {{ display: inline-block; padding: 3px 10px; border-radius: 99px; font-size: 12px; font-weight: 700; color: #fff; background: {badge_bg}; }}
  .notice {{ margin-top: 16px; padding: 10px 12px; background: #fffbeb; border: 1px solid #fcd34d; border-radius: 6px; font-size: 12px; }}
</style>
</head>
<body>
  <p style="font-size:11px;color:#6b7280;margin:0">001-CHANGEPRENEURSHIP -> 019-FAB HANDOVER BUNDLE (0 CREDITS)</p>
  <h1>{escape_html(str(identity.get('venture_name', 'Venture')), quote=True)}</h1>
  <p><span class="badge">{escape_html(status, quote=True)}</span>
     &nbsp; Track: <strong>{escape_html(str(identity.get('entity_track', '')), quote=True)}</strong>
     &nbsp; Legal Form: <strong>{escape_html(str(identity.get('legal_form', '')), quote=True)}</strong></p>

  <div class="notice">
    <strong>019-FAB Scope Boundary:</strong> {escape_html(PRE_LAUNCH_SCOPE_BOUNDARY, quote=True)}
  </div>

  <h2>1. Launch-Readiness Certification Gate</h2>
  <ul>{missing_html}</ul>

  <h2>2. Opening Cash & Runway Budget</h2>
  <table>
    <tr><th>Metric</th><th>Value</th></tr>
    <tr><td>Opening Cash Reserve</td><td>EUR {escape_html(str(cash.get('opening_cash_eur') or 'Not set'), quote=True)}</td></tr>
    <tr><td>Net Monthly Burn</td><td>EUR {escape_html(str(cash.get('net_monthly_burn_eur') or 'Not set'), quote=True)}</td></tr>
    <tr><td>Computed Runway</td><td>{escape_html(str(cash.get('runway_months') or 'Not set'), quote=True)} months</td></tr>
    <tr><td>Cash-Zero Date</td><td>{escape_html(str(cash.get('cash_zero_date') or 'N/A'), quote=True)}</td></tr>
  </table>

  <h2>3. Unit-Economics Baseline</h2>
  <table>
    <tr><th>Metric</th><th>Value</th></tr>
    <tr><td>ARPU</td><td>EUR {escape_html(str(ue.get('arpu_eur') or 'Not set'), quote=True)}</td></tr>
    <tr><td>CAC</td><td>EUR {escape_html(str(ue.get('cac_eur') or 'Not set'), quote=True)}</td></tr>
    <tr><td>LTV</td><td>EUR {escape_html(str(ue.get('ltv_eur') or 'Not set'), quote=True)}</td></tr>
    <tr><td>LTV:CAC Ratio</td><td>{escape_html(str(ue.get('ltv_cac_ratio') or 'Not set'), quote=True)}</td></tr>
    <tr><td>CAC Payback</td><td>{escape_html(str(ue.get('cac_payback_months') or 'Not set'), quote=True)} months</td></tr>
  </table>

  <h2>4. KvK / ANBI Statutory Compliance Pack</h2>
  <table>
    <tr><th>Requirement</th><th>Citation / Authority</th><th>Status</th></tr>
    {statutory_rows}
  </table>

  <h2>5. Co-Founder / Board Commitments</h2>
  <p style="font-size:13px;">Co-founders: {len(commitments.get('cofounders') or [])} &middot;
     Board members: {len(commitments.get('board_members') or [])} &middot;
     Active commitments: {len(commitments.get('committed_opportunities') or [])}</p>

  <h2>6. Open Risk Register</h2>
  <table>
    <tr><th>Category</th><th>Risk</th><th>Severity</th></tr>
    {risk_rows}
  </table>
</body>
</html>'''

    def render_handover_pdf(self, bundle: Dict[str, Any]) -> bytes:
        """Render PDF bytes for the 019-FAB Day-1 Handover Bundle (0 credits)."""
        from src.services.pdf_renderer import render_html_pdf
        return render_html_pdf(self.render_handover_html(bundle))

    # ------------------------------------------------------------------
    # Internal evaluators & data builders
    # ------------------------------------------------------------------

    def _resolve_entity_identity(
        self,
        *,
        venture: Any,
        comp_by_id: Dict[str, Any],
        reality_checks: Optional[Dict[str, Any]],
        statutory_overrides: Optional[Dict[str, Any]],
        entity_track: Optional[str],
        legal_form: Optional[str],
    ) -> Tuple[str, str]:
        overrides = statutory_overrides if isinstance(statutory_overrides, dict) else {}
        legal_comp = self._extract_component_payload(comp_by_id.get('legal_compliance'))

        raw_form = _pick_first_non_empty(
            legal_form,
            overrides.get('legal_form'),
            getattr(venture, 'legal_form', None) if venture else None,
            legal_comp.get('legal_form'),
        )
        norm_form: Optional[str] = None
        if raw_form is not None:
            try:
                norm_form = normalize_legal_form(raw_form)
            except ValueError:
                norm_form = None

        raw_track = _pick_first_non_empty(
            entity_track,
            overrides.get('entity_track'),
            getattr(venture, 'entity_track', None) if venture else None,
            legal_comp.get('entity_track'),
            reality_checks.get('entity_track') if isinstance(reality_checks, dict) else None,
        )
        norm_track: Optional[str] = None
        if raw_track is not None:
            try:
                norm_track = normalize_entity_track(raw_track, norm_form)
            except ValueError:
                norm_track = None

        if norm_track is None:
            v_type = str(getattr(venture, 'venture_type', '') or '').upper() if venture else ''
            if norm_form in STICHTING_LEGAL_FORMS or v_type == 'NONPROFIT':
                norm_track = 'STICHTING'
            else:
                norm_track = 'COMMERCIAL'

        if norm_form is None:
            norm_form = 'stichting_anbi' if norm_track == 'STICHTING' else 'bv'
        elif norm_track == 'STICHTING' and norm_form not in STICHTING_LEGAL_FORMS:
            norm_form = 'stichting_anbi'

        return norm_track, norm_form

    def _evaluate_statutory_checklist(
        self,
        *,
        entity_track: str,
        legal_form: str,
        venture: Any,
        comp_by_id: Dict[str, Any],
        tasks: List[Any],
        statutory_overrides: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        overrides = statutory_overrides if isinstance(statutory_overrides, dict) else {}
        legal_comp = self._extract_component_payload(comp_by_id.get('legal_compliance'))
        gov_comp = self._extract_component_payload(comp_by_id.get('governance_decisions'))
        own_comp = self._extract_component_payload(comp_by_id.get('ownership_rights'))
        fin_comp = self._extract_component_payload(comp_by_id.get('finance_capital'))

        if entity_track == 'STICHTING':
            anbi_inputs: Dict[str, Any] = {
                'legal_form': legal_form if legal_form in STICHTING_LEGAL_FORMS else 'stichting_anbi',
            }
            for src in (fin_comp, own_comp, gov_comp, legal_comp, overrides):
                for key, val in src.items():
                    if val not in (None, ''):
                        anbi_inputs[key] = val

            if (
                'algemeen_nut_share_percent' not in anbi_inputs
                and 'algemeen_nut_spend_eur' in anbi_inputs
                and 'total_budget_eur' in anbi_inputs
                and 'total_spend_eur' not in anbi_inputs
            ):
                anbi_inputs['total_spend_eur'] = anbi_inputs['total_budget_eur']

            anbi_res = StichtingAnbiService.evaluate_anbi_readiness(anbi_inputs)
            all_checks = anbi_res.get('checks') or []
            if legal_form == 'stichting_anbi':
                relevant_checks = all_checks
                complete = bool(anbi_res.get('anbi_eligible'))
            else:
                relevant_checks = [c for c in all_checks if c.get('id') in CORE_STICHTING_CHECK_IDS]
                complete = all(bool(c.get('passed')) for c in relevant_checks)

            items = [
                {
                    'id': c.get('id'),
                    'title': c.get('title'),
                    'title_nl': c.get('title_nl'),
                    'citation': c.get('citation'),
                    'authority': 'Notaris / KvK / Belastingdienst ANBI',
                    'passed': bool(c.get('passed')),
                    'mandatory': True,
                    'detail': c.get('detail'),
                    'remediation': c.get('remediation'),
                }
                for c in relevant_checks
            ]
            missing: List[Dict[str, Any]] = []
            for item in items:
                if not item['passed']:
                    missing.append({
                        'code': 'STATUTORY_STICHTING_INCOMPLETE',
                        'category': 'statutory',
                        'check_id': item['id'],
                        'citation': item['citation'],
                        'title': item['title'],
                        'title_nl': item['title_nl'],
                        'detail': item['detail'],
                        'remediation': item['remediation'],
                        'route': '/startup-toolkit',
                    })

            return {
                'complete': complete,
                'completed_count': sum(1 for i in items if i['passed']),
                'total_count': len(items),
                'items': items,
                'anbi_readiness': anbi_res,
                'missing_requirements': missing,
            }

        # COMMERCIAL track (eenmanszaak | bv | vof)
        checklist_code = (legal_form or 'bv').strip().upper()
        if checklist_code not in ('EENMANSZAAK', 'BV', 'VOF'):
            checklist_code = 'BV'
        steps = StartupFormationService._build_checklist(checklist_code)

        completed_ids = set()
        for src in (legal_comp, gov_comp, own_comp, overrides):
            raw_ids = src.get('completed_step_ids')
            if isinstance(raw_ids, (list, tuple, set)):
                completed_ids.update(str(x).strip() for x in raw_ids if str(x).strip())
            raw_map = src.get('checklist_statuses')
            if isinstance(raw_map, dict):
                for k, v in raw_map.items():
                    if v is True or str(v).upper() in ('COMPLETED', 'DONE', 'PASSED', 'VERIFIED'):
                        completed_ids.add(str(k).strip())

        flag_to_step = {
            'name_checked': 'step_name_check',
            'kvk_registered': 'step_kvk_registration',
            'notary_deed_executed': 'step_notary_incorporation',
            'sha_signed': 'step_shareholder_agreement',
            'ubo_registered': 'step_ubo_registration',
            'bank_account_opened': 'step_bank_account',
            'tax_id_received': 'step_tax_id_setup',
            'ip_assigned': 'step_ip_assignment',
        }
        for src in (legal_comp, gov_comp, own_comp, overrides):
            for flag, step_id in flag_to_step.items():
                if src.get(flag) is True:
                    completed_ids.add(step_id)

        for t in tasks:
            if getattr(t, 'status', None) == 'COMPLETED':
                title_lower = str(getattr(t, 'title', '') or '').lower()
                for s in steps:
                    if s.id in title_lower:
                        completed_ids.add(s.id)

        all_marked_complete = bool(
            overrides.get('statutory_checklist_complete') is True
            or legal_comp.get('statutory_checklist_complete') is True
        )

        items = []
        missing = []
        for s in steps:
            passed = all_marked_complete or (s.id in completed_ids)
            item = {
                'id': s.id,
                'title': s.title,
                'title_nl': s.title,
                'citation': s.authority,
                'authority': s.authority,
                'passed': passed,
                'mandatory': bool(s.mandatory),
                'detail': s.description,
                'remediation': f'Complete {s.title} ({s.authority}).',
            }
            items.append(item)
            if s.mandatory and not passed:
                missing.append({
                    'code': 'STATUTORY_COMMERCIAL_INCOMPLETE',
                    'category': 'statutory',
                    'step_id': s.id,
                    'authority': s.authority,
                    'title': s.title,
                    'title_nl': s.title,
                    'detail': s.description,
                    'remediation': item['remediation'],
                    'route': '/startup-toolkit',
                })

        return {
            'complete': len(missing) == 0,
            'completed_count': sum(1 for i in items if i['passed']),
            'total_count': len(items),
            'items': items,
            'anbi_readiness': None,
            'missing_requirements': missing,
        }

    def _build_opening_cash_and_runway(
        self,
        rc: Dict[str, Any],
        fin_records: List[Any],
    ) -> Dict[str, Any]:
        metrics = rc.get('metrics') or {}
        serialized_records = []
        for rec in fin_records[:50]:
            if hasattr(rec, 'to_dict'):
                serialized_records.append(rec.to_dict())
            elif isinstance(rec, dict):
                serialized_records.append(dict(rec))

        return {
            'opening_cash_eur': metrics.get('cash_reserve_eur') or metrics.get('financial_records_cash_eur'),
            'total_monthly_costs_eur': metrics.get('total_monthly_costs_eur'),
            'net_monthly_burn_eur': metrics.get('net_monthly_burn_eur'),
            'runway_months': metrics.get('runway_months') or metrics.get('financial_records_runway_months'),
            'cash_zero_date': metrics.get('cash_zero_date'),
            'self_sustaining_cash_flow': metrics.get('self_sustaining_cash_flow'),
            'observed_cost_eur': metrics.get('financial_records_observed_cost_eur'),
            'observed_revenue_eur': metrics.get('financial_records_observed_revenue_eur'),
            'financial_records': serialized_records,
        }

    def _build_unit_economics_baseline(
        self,
        *,
        resolved_track: str,
        rc: Dict[str, Any],
        comp_by_id: Dict[str, Any],
        statutory_overrides: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        metrics = rc.get('metrics') or {}
        baseline: Dict[str, Any] = {
            'arpu_eur': metrics.get('arpu_eur'),
            'contribution_margin_eur': metrics.get('contribution_margin_eur'),
            'contribution_margin_pct': metrics.get('contribution_margin_pct'),
            'ltv_eur': metrics.get('ltv_eur'),
            'cac_eur': metrics.get('cac_eur'),
            'ltv_cac_ratio': metrics.get('ltv_cac_ratio'),
            'cac_payback_months': metrics.get('cac_payback_months'),
            'tam_eur': metrics.get('tam_eur'),
            'sam_eur': metrics.get('sam_eur'),
            'som_eur': metrics.get('som_eur'),
            'bottom_up_som_eur': metrics.get('bottom_up_som_eur'),
            'som_divergence_ratio': metrics.get('som_divergence_ratio'),
        }
        if resolved_track == 'STICHTING':
            fin_comp = self._extract_component_payload(comp_by_id.get('finance_capital'))
            eco_comp = self._extract_component_payload(comp_by_id.get('economic_model'))
            merged: Dict[str, Any] = {}
            merged.update(eco_comp)
            merged.update(fin_comp)
            if isinstance(statutory_overrides, dict):
                merged.update(statutory_overrides)
            try:
                subsidy_budget = StichtingAnbiService.build_subsidy_budget(merged)
            except ValueError:
                subsidy_budget = StichtingAnbiService.build_subsidy_budget({})
            baseline['stichting_budget_baseline'] = subsidy_budget
        return baseline

    def _build_compliance_pack(
        self,
        *,
        resolved_track: str,
        resolved_legal_form: str,
        certification: Dict[str, Any],
        venture_name: str,
    ) -> Dict[str, Any]:
        pack: Dict[str, Any] = {
            'entity_track': resolved_track,
            'legal_form': resolved_legal_form,
            'statutory_complete': certification['checklist_summary']['statutory_complete'],
            'statutory_checks': certification.get('statutory_checks') or [],
            'tax_administration_handoff': (
                'Pre-launch RSIN / BTW-id setup verified. Ongoing quarterly VAT return filings, '
                'daily bookkeeping, payroll, and invoicing hand over to 019-FAB on Day 1.'
            ),
        }
        if resolved_track == 'STICHTING':
            pack['anbi_readiness'] = certification.get('anbi_readiness')
            pack['beleidsplan_seed'] = StichtingAnbiService.build_beleidsplan_data(
                venture_name=venture_name,
                legal_form=resolved_legal_form,
                anbi_check=certification.get('anbi_readiness'),
            )
        return pack

    def _build_commitments(
        self,
        *,
        resolved_track: str,
        comp_by_id: Dict[str, Any],
        opportunities: List[Any],
        tasks: List[Any],
        statutory_overrides: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        own_comp = self._extract_component_payload(comp_by_id.get('ownership_rights'))
        gov_comp = self._extract_component_payload(comp_by_id.get('governance_decisions'))
        overrides = statutory_overrides if isinstance(statutory_overrides, dict) else {}

        raw_cofounders = _pick_first_non_empty(
            overrides.get('cofounders'),
            own_comp.get('cofounders'),
            gov_comp.get('cofounders'),
        )
        cofounders: List[Dict[str, Any]] = []
        if isinstance(raw_cofounders, list):
            for idx, item in enumerate(raw_cofounders):
                if isinstance(item, dict):
                    cofounders.append({
                        'id': item.get('id') or f'cofounder_{idx + 1}',
                        'name': item.get('name') or f'Co-Founder {idx + 1}',
                        'role_title': item.get('role_title') or 'Co-Founder',
                        'equity_percent': item.get('equity_percent') or item.get('calculated_equity_percent'),
                        'vesting_summary': item.get('vesting_summary') or '48-month vesting, 12-month cliff',
                    })

        raw_board = _pick_first_non_empty(
            overrides.get('board_members'),
            gov_comp.get('board_members'),
            own_comp.get('board_members'),
        )
        board_members: List[Dict[str, Any]] = []
        if isinstance(raw_board, list):
            for item in raw_board:
                if isinstance(item, dict):
                    board_members.append({
                        'role': item.get('role') or 'bestuurslid',
                        'name': item.get('name') or '',
                        'receives_salary': bool(item.get('receives_salary', False)),
                        'is_family_related': bool(item.get('is_family_related', False)),
                    })

        committed_opps = [
            o.to_dict() for o in opportunities
            if getattr(o, 'stage', None) in ('COMMITTED', 'WON', 'ENGAGED')
        ]
        governance_tasks = [
            t.to_dict() for t in tasks[:25]
        ]

        return {
            'entity_track': resolved_track,
            'equity_applicable': resolved_track != 'STICHTING',
            'cofounders': cofounders,
            'board_members': board_members,
            'committed_opportunities': committed_opps,
            'governance_tasks': governance_tasks,
        }

    def _build_open_risk_register(
        self,
        *,
        risk_records: List[Any],
        blockers: List[Dict[str, Any]],
        reality_checks: Dict[str, Any],
        not_ready_for: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        items: List[Dict[str, Any]] = []
        for rec in risk_records:
            if getattr(rec, 'status', 'OPEN') == 'OPEN':
                items.append({
                    'id': f'risk_{rec.id}',
                    'category': getattr(rec, 'risk_type', None) or 'EXECUTION',
                    'title': (getattr(rec, 'risk_text', '') or '')[:120],
                    'detail': getattr(rec, 'mitigation', None) or getattr(rec, 'risk_text', ''),
                    'severity': getattr(rec, 'severity', 3),
                    'status': 'OPEN',
                })
        for chk in (reality_checks.get('checks') or []):
            if isinstance(chk, dict) and chk.get('status') in ('critical', 'warning'):
                items.append({
                    'id': chk.get('id'),
                    'category': chk.get('category') or 'reality_check',
                    'title': chk.get('title_en') or chk.get('id'),
                    'detail': chk.get('explanation_en') or '',
                    'severity': 5 if chk.get('blocking') else 3,
                    'status': 'BLOCKING' if chk.get('blocking') else 'WARNING',
                })
        for b in blockers:
            if isinstance(b, dict):
                items.append({
                    'id': f"blocker_{b.get('id', b.get('type', 'unknown'))}",
                    'category': 'blocker',
                    'title': str(b.get('type') or 'Active Blocker'),
                    'detail': str(b.get('what_is_blocked') or b.get('unlock_condition') or ''),
                    'severity': int(b.get('level') or 3),
                    'status': str(b.get('severity') or 'OPEN'),
                })
        return {
            'open_count': len(items),
            'items': items,
            'not_ready_for': list(not_ready_for),
        }

    # ------------------------------------------------------------------
    # Fail-safe DB loaders
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_component_payload(record: Any) -> Dict[str, Any]:
        if record is None:
            return {}
        merged: Dict[str, Any] = {}
        if isinstance(record, dict):
            for sec in ('inputs', 'outputs', 'financial_effects'):
                part = record.get(sec)
                if isinstance(part, dict):
                    merged.update(part)
        else:
            get_sec = getattr(record, 'get_section', None)
            if callable(get_sec):
                for sec in ('inputs', 'outputs', 'financial_effects'):
                    part = get_sec(sec, {})
                    if isinstance(part, dict):
                        merged.update(part)
        return merged

    @staticmethod
    def _index_components(records: Iterable[Any]) -> Dict[str, Any]:
        by_id: Dict[str, Any] = {}
        for rec in records:
            cid = rec.get('component_id') if isinstance(rec, dict) else getattr(rec, 'component_id', None)
            if cid:
                by_id[str(cid)] = rec
        return by_id

    @staticmethod
    def _load_state_safe(user_id: int) -> Dict[str, Any]:
        if not has_app_context():
            return {}
        try:
            from src.services.venture_state_service import VentureStateService
            return VentureStateService().get_or_compute(user_id) or {}
        except Exception as exc:
            logger.warning('[LaunchHandover] state load failed user_id=%d error_type=%s', user_id, type(exc).__name__)
            return {}

    def _evaluate_reality_checks_safe(
        self,
        user_id: int,
        *,
        venture_id: Optional[int],
        entity_track: Optional[str],
    ) -> Dict[str, Any]:
        if not has_app_context():
            return {'status': 'insufficient_inputs', 'blocking_count': 0, 'warning_count': 0, 'checks': [], 'contradictions': [], 'metrics': {}, 'launch_ready_blocked': False, 'credit_cost': 0}
        try:
            return self._reality_engine.evaluate(user_id, venture_id=venture_id, entity_track=entity_track)
        except Exception as exc:
            logger.warning('[LaunchHandover] reality check failed user_id=%d error_type=%s', user_id, type(exc).__name__)
            return {'status': 'insufficient_inputs', 'blocking_count': 0, 'warning_count': 0, 'checks': [], 'contradictions': [], 'metrics': {}, 'launch_ready_blocked': False, 'credit_cost': 0}

    @staticmethod
    def _load_active_venture_safe(user_id: int) -> Any:
        if not has_app_context():
            return None
        try:
            from src.models.venture_record import VentureRecord
            return (
                VentureRecord.query
                .filter_by(user_id=user_id, is_active=True)
                .order_by(VentureRecord.version.desc(), VentureRecord.id.desc())
                .first()
            )
        except Exception as exc:
            logger.warning('[LaunchHandover] venture load skipped user_id=%d error_type=%s', user_id, type(exc).__name__)
            return None

    @staticmethod
    def _load_components_safe(user_id: int, venture_id: Optional[int]) -> List[Any]:
        if not has_app_context():
            return []
        try:
            from src.models.mvp_logic import VentureComponentRecord
            if venture_id is not None:
                default_rows = VentureComponentRecord.query.filter_by(user_id=user_id, venture_id=None).all()
                scoped_rows = VentureComponentRecord.query.filter_by(user_id=user_id, venture_id=venture_id).all()
                by_id = {r.component_id: r for r in default_rows}
                for r in scoped_rows:
                    by_id[r.component_id] = r
                return list(by_id.values())
            return VentureComponentRecord.query.filter_by(user_id=user_id, venture_id=None).all()
        except Exception as exc:
            logger.warning('[LaunchHandover] components load skipped user_id=%d error_type=%s', user_id, type(exc).__name__)
            return []

    @staticmethod
    def _load_financial_records_safe(user_id: int, venture_id: Optional[int]) -> List[Any]:
        if not has_app_context():
            return []
        try:
            from src.models.vos_records import FinancialRecord
            q = FinancialRecord.query.filter_by(user_id=user_id)
            if venture_id is not None:
                q = q.filter_by(venture_id=venture_id)
            return q.order_by(FinancialRecord.created_at.desc(), FinancialRecord.id.desc()).limit(50).all()
        except Exception as exc:
            logger.warning('[LaunchHandover] financial records load skipped user_id=%d error_type=%s', user_id, type(exc).__name__)
            return []

    @staticmethod
    def _load_risk_records_safe(user_id: int, venture_id: Optional[int]) -> List[Any]:
        if not has_app_context():
            return []
        try:
            from src.models.vos_records import RiskRecord
            q = RiskRecord.query.filter_by(user_id=user_id)
            if venture_id is not None:
                q = q.filter_by(venture_id=venture_id)
            return q.order_by(RiskRecord.severity.desc(), RiskRecord.id.desc()).limit(50).all()
        except Exception as exc:
            logger.warning('[LaunchHandover] risk records load skipped user_id=%d error_type=%s', user_id, type(exc).__name__)
            return []

    @staticmethod
    def _load_opportunities_safe(user_id: int, venture_id: Optional[int]) -> List[Any]:
        if not has_app_context():
            return []
        try:
            from src.models.vos_records import OpportunityRecord
            q = OpportunityRecord.query.filter_by(user_id=user_id)
            if venture_id is not None:
                q = q.filter_by(venture_id=venture_id)
            return q.order_by(OpportunityRecord.updated_at.desc()).limit(50).all()
        except Exception as exc:
            logger.warning('[LaunchHandover] opportunities load skipped user_id=%d error_type=%s', user_id, type(exc).__name__)
            return []

    @staticmethod
    def _load_tasks_safe(user_id: int, venture_id: Optional[int]) -> List[Any]:
        if not has_app_context():
            return []
        try:
            from src.models.vos_records import TaskRecord
            q = TaskRecord.query.filter_by(user_id=user_id)
            if venture_id is not None:
                q = q.filter_by(venture_id=venture_id)
            return q.order_by(TaskRecord.priority.desc(), TaskRecord.updated_at.desc()).limit(50).all()
        except Exception as exc:
            logger.warning('[LaunchHandover] tasks load skipped user_id=%d error_type=%s', user_id, type(exc).__name__)
            return []

    @staticmethod
    def _count_fresh_strong_evidence_safe(user_id: int) -> int:
        if not has_app_context():
            return 0
        try:
            from src.models.ecosystem import EvidenceLedgerEntry
            now = datetime.utcnow()
            entries = EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
            count = 0
            for item in entries:
                stale_at = getattr(item, 'stale_at', None)
                if stale_at and stale_at <= now:
                    continue
                if getattr(item, 'strength', None) in ('DIRECT', 'BEHAVIORAL'):
                    count += 1
            return count
        except Exception as exc:
            logger.warning('[LaunchHandover] evidence count skipped user_id=%d error_type=%s', user_id, type(exc).__name__)
            return 0
