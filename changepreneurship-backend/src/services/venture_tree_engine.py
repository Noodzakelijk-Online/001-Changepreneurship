"""
Unified Dual-Axis Venture Tree Engine
======================================

Deterministically evaluates Changepreneurship's canonical 3-level recursive tree:
  Track A (Founder Readiness & Sustainability: F1..F8)
  Track B (Business Construction & Growth: B0..B10)

Combines live database truth (OnboardingSnapshot, Assessment phases 1-7,
FounderReadinessProfile, VentureRecord, VentureComponentRecord, EvidenceLedgerEntry,
AssumptionRecord, FinancialRecord, ExternalConnection) with the structured
EFMD + Entrepreneur.com playbook knowledge base without fabricating unassessed values.
"""
from __future__ import annotations

import re
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm.attributes import flag_modified

from src.data.online_business_blueprint import (
    ONLINE_ARCHETYPE_IDS,
    ONLINE_BLUEPRINT_SOURCE,
    ONLINE_BUSINESS_ARCHETYPES,
    ONLINE_LAUNCH_STEPS,
    SITE_GOAL_MODELS,
    TEN_MUST_HAVE_SITE_FEATURES,
    get_all_step_check_ids,
)
from src.data.online_business_chapters_kb import (
    ONLINE_BOOK_PARTS,
    ONLINE_CHAPTER_MODULES,
    get_book_encyclopedia_stats,
    get_chapters_for_step,
)
from src.data.venture_playbook_kb import (
    evaluate_failure_patterns,
    get_knowledge_stats,
    get_node_playbook,
)
from src.data.venture_tree_schema import (
    BUSINESS_TYPE_IDS,
    BUSINESS_TYPES,
    BUSINESS_TRACK_NODES,
    CERTAINTY_LEVELS,
    CROSS_AXIS_EDGES,
    ENTRY_ROUTE_IDS,
    ENTRY_ROUTES,
    FOUNDER_TRACK_NODES,
    SAFETY_TIERS,
)
from src.models.assessment import Assessment, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.external_connection import ExternalConnection
from src.models.founder_profile import FounderReadinessProfile
from src.models.mvp_logic import VentureComponentRecord
from src.models.onboarding import OnboardingSnapshot
from src.models.venture import Venture
from src.models.venture_record import VentureRecord
from src.models.vos_records import AssumptionRecord, FinancialRecord


DEFAULT_ENTRY_ROUTE = 'full_time_startup'
ALLOWED_PULSE_STATUSES = {'unassessed', 'gap', 'in_progress', 'validated', 'blocked'}
STATUS_SEVERITY_RANK = {
    'blocked': 0,
    'gap': 1,
    'in_progress': 2,
    'unassessed': 3,
    'validated': 4,
    'not_applicable': 5,
}
CERTAINTY_ORDER = ['V0', 'V1', 'V2', 'V3', 'V4', 'V5']

_LEVEL_TO_STATUS_CERTAINTY: Dict[str, Tuple[str, str]] = {
    'Strong': ('validated', 'V3'),
    'Adequate': ('in_progress', 'V2'),
    'Watch': ('gap', 'V1'),
    'Warning': ('blocked', 'V1'),
    'Soft Block': ('blocked', 'V1'),
    'Hard Block': ('blocked', 'V1'),
    'Hard Stop': ('blocked', 'V1'),
    'Blocked': ('blocked', 'V1'),
}

# GDPR Art. 9 safe-harbor guard: never persist special-category personal disclosures in notes.
_ART9_SENSITIVE_PATTERN = re.compile(
    r'\b('
    r'diagnos(?:is|ed|e)|depression|depressie|bipolar|schizophren\w*|adhd|autism|autisme|'
    r'cancer|kanker|hiv|diabetes|pregnant|zwanger|medication|medicatie|therapy|therapie|'
    r'religion|religie|muslim|christian|jewish|hindu|political\s+party|politieke\s+partij|'
    r'trade\s+union|vakbond|biometric|biometrisch|genetic|genetisch|sexual\s+orientation|seksuele\s+geaardheid'
    r')\b',
    re.IGNORECASE,
)


def _best_certainty(c1: str, c2: str) -> str:
    idx1 = CERTAINTY_ORDER.index(c1) if c1 in CERTAINTY_ORDER else 0
    idx2 = CERTAINTY_ORDER.index(c2) if c2 in CERTAINTY_ORDER else 0
    return CERTAINTY_ORDER[max(idx1, idx2)]


_RUNWAY_BAND_MAP: Dict[str, float] = {
    'none': 0.0,
    'zero': 0.0,
    'no_buffer': 0.0,
    'lt_3': 1.5,
    '<3': 1.5,
    'under_3': 1.5,
    '0-3': 1.5,
    '0_3': 1.5,
    '1-3': 2.0,
    '1_3': 2.0,
    '3-6': 4.5,
    '3_6': 4.5,
    '3_to_6': 4.5,
    '6-12': 9.0,
    '6_12': 9.0,
    '6_to_12': 9.0,
    '12+': 12.0,
    '12_plus': 12.0,
    'gt_12': 12.0,
    '>12': 12.0,
}

_TIME_BAND_MAP: Dict[str, float] = {
    'none': 0.0,
    'lt_5': 4.0,
    '<5': 4.0,
    'under_5': 4.0,
    '5-10': 7.5,
    '5_10': 7.5,
    '5-15': 10.0,
    '5_15': 10.0,
    '10-15': 12.5,
    '10_15': 12.5,
    '10-20': 15.0,
    '10_20': 15.0,
    '15-30': 22.0,
    '15_30': 22.0,
    '20+': 25.0,
    '20_plus': 25.0,
    '30+': 35.0,
    '30_plus': 35.0,
    'full_time': 40.0,
}


def _parse_numeric_or_band(val: Any, band_map: Dict[str, float]) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    raw = str(val).strip().lower()
    if not raw:
        return None
    if raw in band_map:
        return band_map[raw]
    try:
        return float(raw)
    except ValueError:
        match = re.search(r'(\d+(?:\.\d+)?)', raw)
        return float(match.group(1)) if match else None


def _worst_status(s1: str, s2: str) -> str:
    r1 = STATUS_SEVERITY_RANK.get(s1, 3)
    r2 = STATUS_SEVERITY_RANK.get(s2, 3)
    return s1 if r1 <= r2 else s2


def _sanitize_pulse_note(note: Any) -> str:
    if note is None:
        return ''
    text = re.sub(r'[\r\n\t]+', ' ', str(note)).strip()
    if _ART9_SENSITIVE_PATTERN.search(text):
        raise ValueError(
            'Operational notes cannot store medical, religious, political, biometric, or other GDPR Art. 9 sensitive disclosures.'
        )
    return text[:280]


def _normalize_profile_context(
    raw_ctx: Optional[Dict[str, Any]],
    fallback_business_types: Optional[List[str]] = None,
) -> Dict[str, Any]:
    ctx = raw_ctx if isinstance(raw_ctx, dict) else {}
    entry_route = ctx.get('entry_route') or DEFAULT_ENTRY_ROUTE
    if entry_route not in ENTRY_ROUTE_IDS:
        entry_route = DEFAULT_ENTRY_ROUTE

    raw_types = ctx.get('business_types')
    if isinstance(raw_types, list):
        business_types = [bt for bt in raw_types if isinstance(bt, str) and bt in BUSINESS_TYPE_IDS]
    elif fallback_business_types:
        business_types = [bt for bt in fallback_business_types if isinstance(bt, str) and bt in BUSINESS_TYPE_IDS]
    else:
        business_types = []

    raw_pulses = ctx.get('node_pulses')
    node_pulses: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw_pulses, dict):
        for nid, entry in raw_pulses.items():
            if not isinstance(entry, dict):
                continue
            status = entry.get('status')
            if not isinstance(status, str) or status not in ALLOWED_PULSE_STATUSES:
                continue
            note = str(entry.get('note') or '').strip()[:280]
            node_pulses[str(nid)] = {
                'status': status,
                'note': note,
                'updated_at': entry.get('updated_at'),
            }

    valid_check_ids = get_all_step_check_ids()
    raw_checks = ctx.get('step_checks')
    step_checks: Dict[str, bool] = {}
    if isinstance(raw_checks, dict):
        for check_id, val in raw_checks.items():
            cid = str(check_id)
            if cid in valid_check_ids and bool(val):
                step_checks[cid] = True

    online_archetype = ctx.get('online_archetype')
    if not isinstance(online_archetype, str) or online_archetype not in ONLINE_ARCHETYPE_IDS:
        online_archetype = None

    raw_wm = ctx.get('knowledge_graph_watermarks')
    watermarks: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw_wm, dict):
        for node_key, w_entry in raw_wm.items():
            if not isinstance(w_entry, dict):
                continue
            uhash = str(w_entry.get('upstream_hash') or '').strip()[:64]
            if not uhash:
                continue
            watermarks[str(node_key)[:80]] = {
                'upstream_hash': uhash,
                'acknowledged_at': w_entry.get('acknowledged_at'),
                'fact_hashes': w_entry.get('fact_hashes') if isinstance(w_entry.get('fact_hashes'), dict) else {},
            }

    raw_step0 = ctx.get('step0_founder_fit')
    step0_founder_fit = dict(raw_step0) if (isinstance(raw_step0, dict) and raw_step0.get('completed')) else None

    return {
        'entry_route': entry_route,
        'business_types': list(dict.fromkeys(business_types)),
        'online_archetype': online_archetype,
        'step_checks': step_checks,
        'node_pulses': node_pulses,
        'knowledge_graph_watermarks': watermarks,
        'step0_founder_fit': step0_founder_fit,
        'updated_at': ctx.get('updated_at'),
    }


class VentureTreeEngine:
    """Deterministic evaluator and persistence coordinator for the Dual-Axis Venture Tree."""

    def _hydrate_signals(self, user_id: int, venture_id: Optional[int] = None) -> Dict[str, Any]:
        # 1. OnboardingSnapshot
        onboarding_q = OnboardingSnapshot.query.filter_by(user_id=user_id)
        if venture_id is not None:
            scoped = onboarding_q.filter_by(venture_id=venture_id).order_by(OnboardingSnapshot.id.desc()).first()
            onboarding = scoped or onboarding_q.order_by(OnboardingSnapshot.id.desc()).first()
        else:
            onboarding = onboarding_q.order_by(OnboardingSnapshot.id.desc()).first()

        # 2. Assessments (Phases 1-7)
        assessments = Assessment.query.filter_by(user_id=user_id).all()
        phase_map: Dict[str, Dict[str, Any]] = {}
        for row in assessments:
            phase_map[row.phase_id] = {
                'is_completed': bool(row.is_completed),
                'progress_percentage': float(row.progress_percentage or 0.0),
                'has_data': bool(row.get_assessment_data()),
            }

        # 3. FounderReadinessProfile (latest)
        frp = (
            FounderReadinessProfile.query.filter_by(user_id=user_id, is_latest=True)
            .order_by(FounderReadinessProfile.id.desc())
            .first()
        )
        if frp is None:
            frp = (
                FounderReadinessProfile.query.filter_by(user_id=user_id)
                .order_by(FounderReadinessProfile.id.desc())
                .first()
            )

        matrix_dims: Dict[str, Dict[str, Any]] = {}
        if frp is not None:
            dim_names = (
                'financial_readiness', 'time_capacity', 'personal_stability',
                'motivation_quality', 'skills_experience', 'founder_idea_fit',
                'founder_market_fit', 'idea_clarity', 'market_validity',
                'business_model', 'legal_employment', 'health_energy',
                'network_mentorship',
            )
            for dim in dim_names:
                score = getattr(frp, f'{dim}_score', None)
                level = getattr(frp, f'{dim}_level', None)
                if score is not None or level is not None:
                    matrix_dims[dim] = {'score': score, 'level': level}

            raw_ai = frp.raw_ai_analysis if isinstance(frp.raw_ai_analysis, dict) else {}
            if 'evidence_quality' not in matrix_dims and isinstance(raw_ai.get('evidence_quality'), dict):
                matrix_dims['evidence_quality'] = raw_ai['evidence_quality']

        # 4. VentureRecord + Venture (for VentureComponentRecord)
        vr_q = VentureRecord.query.filter_by(user_id=user_id)
        if venture_id is not None:
            venture_rec = (
                vr_q.filter_by(id=venture_id).first()
                or vr_q.filter_by(is_active=True).order_by(VentureRecord.id.desc()).first()
            )
        else:
            venture_rec = (
                vr_q.filter_by(is_active=True).order_by(VentureRecord.id.desc()).first()
                or vr_q.order_by(VentureRecord.id.desc()).first()
            )

        venture_obj = (
            Venture.query.filter_by(user_id=user_id, is_primary=True).order_by(Venture.id.desc()).first()
            or Venture.query.filter_by(user_id=user_id).order_by(Venture.id.desc()).first()
        )

        comp_query = VentureComponentRecord.query.filter_by(user_id=user_id)
        if venture_obj is not None:
            scoped_comps = comp_query.filter_by(venture_id=venture_obj.id).all()
            components = scoped_comps if scoped_comps else comp_query.all()
        else:
            components = comp_query.all()

        component_map: Dict[str, Dict[str, Any]] = {}
        for comp in components:
            inputs = comp.get_section('inputs', {}) if hasattr(comp, 'get_section') else {}
            outputs = comp.get_section('outputs', {}) if hasattr(comp, 'get_section') else {}
            decisions = comp.get_section('decisions', []) if hasattr(comp, 'get_section') else []
            has_content = bool(inputs or outputs or decisions)
            if has_content or comp.component_id not in component_map:
                component_map[comp.component_id] = {
                    'has_content': has_content,
                    'status': getattr(comp, 'lifecycle_status', None),
                }

        # 5. EvidenceLedgerEntry (non-stale)
        evidence_rows = EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
        active_evidence = [row for row in evidence_rows if not row.is_stale]
        validating_evidence = [row for row in active_evidence if row.counts_for_direct_gate]
        behavioral_evidence = [row for row in active_evidence if row.strength == 'BEHAVIORAL']
        revenue_evidence = [
            row for row in active_evidence
            if (row.evidence_type or '').upper() in {
                'PAYMENT', 'PRE_ORDER', 'PAID_PILOT', 'REVENUE', 'INVOICE', 'LOI', 'DEPOSIT'
            }
            or any(
                tok in (row.description or '').lower()
                for tok in ('paid', 'betaald', 'invoice', 'factuur', 'pre-order', 'deposit')
            )
        ]

        # 6. AssumptionRecord
        assumptions = AssumptionRecord.query.filter_by(user_id=user_id).all()
        unvalidated_critical = [
            a for a in assumptions
            if (a.status or '') != 'VALIDATED' and (a.risk_level or '').upper() in {'CRITICAL', 'HIGH'}
        ]

        # 7. FinancialRecord (current non-superseded)
        fin_rows = FinancialRecord.query.filter_by(user_id=user_id).all()
        superseded_ids = {r.supersedes_record_id for r in fin_rows if r.supersedes_record_id is not None}
        current_fin = [r for r in fin_rows if r.id not in superseded_ids]
        runway_months: Optional[float] = None
        for r in reversed(current_fin):
            if r.record_kind == 'RUNWAY':
                try:
                    runway_months = float(r.amount)
                    break
                except (TypeError, ValueError):
                    pass
        if runway_months is None and onboarding is not None and onboarding.runway_months is not None:
            runway_months = _parse_numeric_or_band(onboarding.runway_months, _RUNWAY_BAND_MAP)
        if runway_months is None and frp is not None and isinstance(frp.raw_ai_analysis, dict):
            snap = frp.raw_ai_analysis.get('runway_snapshot')
            if isinstance(snap, dict) and snap.get('months') is not None:
                runway_months = _parse_numeric_or_band(snap['months'], _RUNWAY_BAND_MAP)

        # 8. Active external connections
        active_connections_count = ExternalConnection.query.filter_by(
            user_id=user_id, is_active=True
        ).count()

        # 9. Resolve persisted profile_context
        saved_ctx = None
        if frp is not None and isinstance(frp.raw_ai_analysis, dict):
            saved_ctx = frp.raw_ai_analysis.get('venture_tree_context')
        if saved_ctx is None and venture_rec is not None and isinstance(venture_rec.assumptions, dict):
            saved_ctx = venture_rec.assumptions.get('venture_tree_context')
        if saved_ctx is None and onboarding is not None and isinstance(onboarding.raw_intake, dict):
            saved_ctx = onboarding.raw_intake.get('venture_tree_context')

        fallback_types: List[str] = []
        if venture_rec is not None and venture_rec.venture_type in BUSINESS_TYPE_IDS:
            fallback_types.append(venture_rec.venture_type)
        profile_context = _normalize_profile_context(saved_ctx, fallback_business_types=fallback_types)

        return {
            'onboarding': onboarding,
            'phase_map': phase_map,
            'frp': frp,
            'matrix_dims': matrix_dims,
            'venture_rec': venture_rec,
            'venture_obj': venture_obj,
            'component_map': component_map,
            'active_evidence': active_evidence,
            'validating_evidence': validating_evidence,
            'behavioral_evidence': behavioral_evidence,
            'revenue_evidence': revenue_evidence,
            'assumptions': assumptions,
            'unvalidated_critical_assumptions': unvalidated_critical,
            'current_financial_records': current_fin,
            'runway_months': runway_months,
            'time_per_week': (
                _parse_numeric_or_band(onboarding.time_per_week, _TIME_BAND_MAP)
                if (onboarding and onboarding.time_per_week is not None)
                else None
            ),
            'active_connections_count': active_connections_count,
            'profile_context': profile_context,
        }

    def save_profile_context(
        self,
        user_id: int,
        payload: Dict[str, Any],
        venture_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Persist entry route, business types, and GDPR-safe operational node pulses."""
        if not isinstance(payload, dict):
            raise ValueError('Payload must be a JSON object.')

        signals = self._hydrate_signals(user_id, venture_id=venture_id)
        existing = deepcopy(signals['profile_context'])

        if 'entry_route' in payload:
            route = payload['entry_route']
            if not isinstance(route, str) or route not in ENTRY_ROUTE_IDS:
                raise ValueError(f'Unsupported entry_route: {route}')
            existing['entry_route'] = route

        if 'business_types' in payload:
            raw_bt = payload['business_types']
            if not isinstance(raw_bt, list) or not all(isinstance(bt, str) for bt in raw_bt):
                raise ValueError('business_types must be a list of valid identifiers.')
            invalid_bt = [bt for bt in raw_bt if bt not in BUSINESS_TYPE_IDS]
            if invalid_bt:
                raise ValueError(f'Unsupported business_types: {", ".join(invalid_bt)}')
            existing['business_types'] = list(dict.fromkeys(raw_bt))

        if 'node_pulses' in payload and payload['node_pulses'] is not None:
            raw_pulses = payload['node_pulses']
            if not isinstance(raw_pulses, dict):
                raise ValueError('node_pulses must be an object keyed by node_id.')
            updated_pulses = dict(existing.get('node_pulses', {}))
            now_iso = datetime.now(timezone.utc).isoformat()
            for node_id, entry in raw_pulses.items():
                if not isinstance(node_id, str) or not node_id.strip():
                    raise ValueError('node_pulses keys must be non-empty strings.')
                if entry is None:
                    updated_pulses.pop(node_id, None)
                    continue
                if not isinstance(entry, dict):
                    raise ValueError(f'Pulse entry for {node_id} must be an object.')
                status = entry.get('status')
                if not isinstance(status, str) or status not in ALLOWED_PULSE_STATUSES:
                    raise ValueError(f'Invalid pulse status for {node_id}: {status}')
                note = _sanitize_pulse_note(entry.get('note'))
                updated_pulses[node_id] = {
                    'status': status,
                    'note': note,
                    'updated_at': now_iso,
                }
            existing['node_pulses'] = dict(list(updated_pulses.items())[-120:])

        if 'online_archetype' in payload:
            arch = payload['online_archetype']
            if arch is None or arch == '':
                existing['online_archetype'] = None
            elif isinstance(arch, str) and arch in ONLINE_ARCHETYPE_IDS:
                existing['online_archetype'] = arch
            else:
                raise ValueError(f'Unsupported online_archetype: {arch}')

        if 'step_checks' in payload and payload['step_checks'] is not None:
            raw_checks = payload['step_checks']
            if not isinstance(raw_checks, dict):
                raise ValueError('step_checks must be an object keyed by checklist item ID.')
            valid_check_ids = get_all_step_check_ids()
            updated_checks = dict(existing.get('step_checks', {}))
            for check_id, checked in raw_checks.items():
                if not isinstance(check_id, str) or not check_id.strip():
                    raise ValueError('step_checks keys must be non-empty strings.')
                if check_id not in valid_check_ids:
                    raise ValueError(f'Unknown online blueprint check ID: {check_id}')
                if bool(checked):
                    updated_checks[check_id] = True
                else:
                    updated_checks.pop(check_id, None)
            existing['step_checks'] = updated_checks

        if 'knowledge_graph_watermarks' in payload and isinstance(payload['knowledge_graph_watermarks'], dict):
            updated_wm = dict(existing.get('knowledge_graph_watermarks', {}))
            now_wm_iso = datetime.now(timezone.utc).isoformat()
            for node_key, w_entry in payload['knowledge_graph_watermarks'].items():
                if w_entry is None:
                    updated_wm.pop(str(node_key), None)
                    continue
                if isinstance(w_entry, dict) and w_entry.get('upstream_hash'):
                    updated_wm[str(node_key)[:80]] = {
                        'upstream_hash': str(w_entry['upstream_hash'])[:64],
                        'acknowledged_at': w_entry.get('acknowledged_at') or now_wm_iso,
                        'fact_hashes': w_entry.get('fact_hashes') if isinstance(w_entry.get('fact_hashes'), dict) else {},
                    }
            existing['knowledge_graph_watermarks'] = dict(list(updated_wm.items())[-250:])

        if 'step0_founder_fit' in payload:
            raw_s0 = payload['step0_founder_fit']
            if raw_s0 is None:
                existing['step0_founder_fit'] = None
            elif isinstance(raw_s0, dict):
                existing['step0_founder_fit'] = dict(raw_s0)

        existing['updated_at'] = datetime.now(timezone.utc).isoformat()

        frp = signals['frp']
        vr = signals['venture_rec']
        onboarding = signals['onboarding']

        persisted = False
        if frp is not None:
            raw_ai = dict(frp.raw_ai_analysis) if isinstance(frp.raw_ai_analysis, dict) else {}
            raw_ai['venture_tree_context'] = existing
            frp.raw_ai_analysis = raw_ai
            flag_modified(frp, 'raw_ai_analysis')
            persisted = True

        if vr is not None:
            if isinstance(vr.assumptions, dict):
                assump = dict(vr.assumptions)
                assump['venture_tree_context'] = existing
                vr.assumptions = assump
                flag_modified(vr, 'assumptions')
                persisted = True
            elif vr.assumptions is None:
                vr.assumptions = {'venture_tree_context': existing}
                flag_modified(vr, 'assumptions')
                persisted = True

        if onboarding is not None and not persisted:
            intake = dict(onboarding.raw_intake) if isinstance(onboarding.raw_intake, dict) else {}
            intake['venture_tree_context'] = existing
            onboarding.raw_intake = intake
            flag_modified(onboarding, 'raw_intake')
            persisted = True

        if not persisted:
            if vr is not None:
                snap_new = OnboardingSnapshot(
                    user_id=user_id,
                    venture_id=vr.id,
                    completed=False,
                    raw_intake={'venture_tree_context': existing},
                )
                db.session.add(snap_new)
            else:
                vr_new = VentureRecord(
                    user_id=user_id,
                    is_active=True,
                    assumptions={'venture_tree_context': existing},
                )
                db.session.add(vr_new)

        db.session.commit()
        return self.evaluate(user_id, venture_id=venture_id)

    def _evaluate_subnode(
        self,
        sub: Dict[str, Any],
        parent_id: str,
        signals: Dict[str, Any],
    ) -> Dict[str, Any]:
        profile_ctx = signals['profile_context']
        entry_route = profile_ctx['entry_route']
        selected_bt = set(profile_ctx['business_types'])

        allowed_routes = sub.get('applicable_entry_routes')
        if allowed_routes and entry_route not in allowed_routes:
            return self._build_subnode_payload(
                sub,
                parent_id=parent_id,
                status='not_applicable',
                certainty='V0',
                signals_observed=[],
                blocker_reasons=[],
                applicable=False,
                inapplicability_reason=f'Alleen relevant bij route: {", ".join(allowed_routes)}',
            )

        allowed_bts = sub.get('applicable_business_types')
        if allowed_bts and selected_bt and selected_bt.isdisjoint(set(allowed_bts)):
            return self._build_subnode_payload(
                sub,
                parent_id=parent_id,
                status='not_applicable',
                certainty='V0',
                signals_observed=[],
                blocker_reasons=[],
                applicable=False,
                inapplicability_reason=f'Alleen relevant voor bedrijfstype: {", ".join(allowed_bts)}',
            )

        observed_signals: List[str] = []
        blocker_reasons: List[str] = []
        status = 'unassessed'
        certainty = 'V0'

        def _merge(new_status: str, new_certainty: str, signal_note: Optional[str] = None):
            nonlocal status, certainty
            if signal_note:
                observed_signals.append(signal_note)
            if status == 'unassessed':
                status = new_status
            else:
                status = _worst_status(status, new_status)
            certainty = _best_certainty(certainty, new_certainty)

        # 1. Mapped Founder Operating Matrix dimensions
        for dim in sub.get('linked_dimensions', ()):
            dim_data = signals['matrix_dims'].get(dim)
            if dim_data and dim_data.get('level') in _LEVEL_TO_STATUS_CERTAINTY:
                st, cert = _LEVEL_TO_STATUS_CERTAINTY[dim_data['level']]
                _merge(st, cert, f'{dim}: {dim_data["level"]}')
                if st == 'blocked':
                    blocker_reasons.append(f'{dim} ({dim_data["level"]})')

        # 2. Direct Runway / Time / Burnout signals on specific founder subnodes
        frp = signals['frp']
        if sub['id'] == 'F2.2' and signals['runway_months'] is not None:
            rm = signals['runway_months']
            if rm >= 6:
                _merge('validated', 'V2', f'Runway: {rm:.1f} mnd')
            elif rm >= 3:
                _merge('in_progress', 'V2', f'Runway: {rm:.1f} mnd')
            elif rm >= 1.5:
                _merge('gap', 'V2', f'Runway kort: {rm:.1f} mnd')
            else:
                _merge('blocked', 'V2', f'Kritieke runway: {rm:.1f} mnd')
                blocker_reasons.append(f'Runway onder 1.5 mnd ({rm:.1f})')

        if sub['id'] == 'F5.1' and signals['time_per_week'] is not None:
            tpw = signals['time_per_week']
            if tpw >= 15:
                _merge('validated', 'V2', f'Tijd: {tpw:.0f} u/wk')
            elif tpw >= 8:
                _merge('in_progress', 'V2', f'Tijd: {tpw:.0f} u/wk')
            else:
                _merge('gap', 'V2', f'Beperkte tijd: {tpw:.0f} u/wk')

        if sub['id'] == 'F4.1' and frp is not None:
            if frp.burnout_signal:
                _merge('blocked', 'V2', 'Burnout-signaal actief')
                blocker_reasons.append('Burnout-signaal actief')
            elif frp.overload_signal:
                _merge('gap', 'V2', 'Overload-signaal actief')

        # 3. Mapped Onboarding / VentureRecord clarity fields
        vr = signals['venture_rec']
        ob = signals['onboarding']
        if sub['id'] == 'B1.1' and ((ob and ob.problem_statement) or (vr and vr.problem_statement)):
            _merge('in_progress', 'V1', 'Probleemstelling vastgelegd')
        if sub['id'] == 'B1.2' and ((ob and ob.target_user) or (vr and vr.target_user_hypothesis)):
            _merge('in_progress', 'V1', 'Doelgroep vastgelegd')
        if sub['id'] == 'B1.3' and (vr and vr.value_proposition):
            _merge('in_progress', 'V1', 'Waardepropositie vastgelegd')

        # 4. Evidence Ledger links (strictly elevates certainty & status when validated evidence exists)
        if sub['id'] in {'B1.4', 'B2.1', 'B2.2', 'B2.3', 'B3.2', 'B3.3', 'B4.2', 'B8.3'}:
            val_cnt = len(signals['validating_evidence'])
            tot_cnt = len(signals['active_evidence'])
            if sub['id'] in {'B4.2', 'B8.3'} and signals['revenue_evidence']:
                _merge('validated', 'V4', f'{len(signals["revenue_evidence"])} omzet-/betaalbewijzen')
            elif val_cnt > 0 and sub['id'] in {'B1.4', 'B2.1', 'B2.2', 'B3.2'}:
                _merge('validated', 'V3', f'{val_cnt} directe/gedragsbewijzen')
            elif tot_cnt > 0 and sub['id'] in {'B2.1', 'B2.2'}:
                _merge('in_progress', 'V1', f'{tot_cnt} desk/supportive bewijzen (nog geen direct klantbewijs)')

        # 5. FinancialRecord evidence
        if sub['id'] in {'B5.1', 'B5.2', 'B5.4', 'B5.5'} and signals['current_financial_records']:
            fin_cnt = len(signals['current_financial_records'])
            actual_cnt = sum(
                1 for r in signals['current_financial_records'] if r.record_basis in {'ACTUAL', 'OBSERVED'}
            )
            if actual_cnt > 0:
                _merge('validated', 'V3', f'{actual_cnt} gerealiseerde financiële records')
            else:
                _merge('in_progress', 'V2', f'{fin_cnt} financiële prognose/budget records')

        # 6. Active ExternalConnections on F6.2 / B8.2
        if sub['id'] == 'F6.2' and signals['active_connections_count'] > 0:
            _merge('in_progress', 'V2', f'{signals["active_connections_count"]} verbonden netwerkkanalen')

        # 7. Mapped Phases (1-7)
        for pid in sub.get('linked_phases', ()):
            pdata = signals['phase_map'].get(pid)
            if not pdata:
                continue
            if pdata['is_completed']:
                _merge('in_progress', 'V2', f'Fase {pid} afgerond')
            elif pdata['progress_percentage'] > 0 or pdata['has_data']:
                _merge('in_progress', 'V1', f'Fase {pid}: {pdata["progress_percentage"]:.0f}%')

        # 8. Mapped Venture Builder Components
        saved_comps = [
            cid for cid in sub.get('linked_components', ())
            if cid in signals['component_map'] and signals['component_map'][cid]['has_content']
        ]
        if saved_comps:
            _merge('in_progress', 'V2', f'{len(saved_comps)} builder-component(en) ingevuld')

        # 9. Explicit Founder Operational Pulse override/supplement
        pulse = profile_ctx.get('node_pulses', {}).get(sub['id'])
        if pulse:
            p_status = pulse['status']
            observed_signals.append(
                f'Founder pulse: {p_status}' + (f' ({pulse["note"]})' if pulse.get('note') else '')
            )
            if p_status == 'blocked':
                status = 'blocked'
                blocker_reasons.append(pulse.get('note') or 'Handmatig gemarkeerd als geblokkeerd')
            elif status == 'unassessed' or p_status in {'gap', 'in_progress'}:
                status = p_status
                certainty = _best_certainty(certainty, 'V1')
            elif p_status == 'validated' and status != 'blocked':
                status = 'validated'
                certainty = _best_certainty(certainty, 'V1')

        return self._build_subnode_payload(
            sub,
            parent_id=parent_id,
            status=status,
            certainty=certainty,
            signals_observed=observed_signals,
            blocker_reasons=blocker_reasons,
            applicable=True,
            inapplicability_reason=None,
            pulse=pulse,
        )

    def _build_subnode_payload(
        self,
        sub: Dict[str, Any],
        *,
        parent_id: str,
        status: str,
        certainty: str,
        signals_observed: List[str],
        blocker_reasons: List[str],
        applicable: bool,
        inapplicability_reason: Optional[str],
        pulse: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        pb = get_node_playbook(sub['id'])
        linked_phases = list(sub.get('linked_phases', ()))
        linked_components = list(sub.get('linked_components', ()))
        return {
            'id': sub['id'],
            'parent_id': parent_id,
            'title_nl': sub['title_nl'],
            'title_en': sub['title_en'],
            'determinants_nl': list(sub.get('determinants_nl', ())),
            'determinants_en': list(sub.get('determinants_en', ())),
            'primary_route': sub.get('primary_route', '/venture-blueprint'),
            'safety_tier': sub.get('safety_tier', 'N2'),
            'status': status,
            'certainty': certainty,
            'certainty_label': CERTAINTY_LEVELS.get(certainty, {}),
            'applicable': applicable,
            'inapplicability_reason': inapplicability_reason,
            'signals_observed': signals_observed,
            'blocker_reasons': blocker_reasons,
            'pulse': pulse,
            'linked_phases': linked_phases,
            'linked_components': linked_components,
            'linked_dimensions': list(sub.get('linked_dimensions', ())),
            'linked_kernel': list(sub.get('linked_kernel', ())),
            'phase_ids': linked_phases,
            'venture_component_ids': linked_components,
            'applicable_entry_routes': list(sub.get('applicable_entry_routes') or ()),
            'applicable_business_types': list(sub.get('applicable_business_types') or ()),
            'playbook_summary': {
                'node_id': pb['node_id'],
                'inherited_from': pb.get('inherited_from'),
                'core_patterns_count': len(pb.get('core_patterns', [])),
                'checklists_count': len(pb.get('checklists', [])),
                'formulas_count': len(pb.get('formulas', [])),
            } if pb else None,
        }

    def _evaluate_top_node(
        self,
        top: Dict[str, Any],
        axis: str,
        signals: Dict[str, Any],
    ) -> Dict[str, Any]:
        eval_subs = [
            self._evaluate_subnode(sub, top['id'], signals)
            for sub in top.get('subnodes', ())
        ]
        applicable_subs = [s for s in eval_subs if s['applicable']]

        if not applicable_subs:
            agg_status = 'not_applicable'
            agg_certainty = 'V0'
            completion_pct = 0
        else:
            assessed_subs = [s for s in applicable_subs if s['status'] != 'unassessed']
            if not assessed_subs:
                agg_status = 'unassessed'
                agg_certainty = 'V0'
            else:
                statuses = [s['status'] for s in applicable_subs]
                if 'blocked' in statuses:
                    agg_status = 'blocked'
                elif 'gap' in statuses:
                    agg_status = 'gap'
                elif 'in_progress' in statuses or ('validated' in statuses and 'unassessed' in statuses):
                    agg_status = 'in_progress'
                elif all(st == 'validated' for st in statuses):
                    agg_status = 'validated'
                else:
                    agg_status = 'unassessed'

                cert_indices = [
                    CERTAINTY_ORDER.index(s['certainty'])
                    for s in assessed_subs
                    if s['certainty'] in CERTAINTY_ORDER
                ]
                agg_certainty = CERTAINTY_ORDER[min(cert_indices)] if cert_indices else 'V0'

            points = sum(
                1.0 if s['status'] == 'validated' else (0.5 if s['status'] == 'in_progress' else 0.0)
                for s in applicable_subs
            )
            completion_pct = int(round(100.0 * points / len(applicable_subs)))

        pb = get_node_playbook(top['id'])
        return {
            'id': top['id'],
            'axis': axis,
            'title_nl': top['title_nl'],
            'title_en': top['title_en'],
            'summary_nl': top.get('summary_nl', ''),
            'summary_en': top.get('summary_en', ''),
            'safety_tier': top.get('safety_tier', 'N2'),
            'status': agg_status,
            'certainty': agg_certainty,
            'completion_pct': completion_pct,
            'applicable_count': len(applicable_subs),
            'validated_count': sum(1 for s in applicable_subs if s['status'] == 'validated'),
            'blocked_count': sum(1 for s in applicable_subs if s['status'] == 'blocked'),
            'gap_count': sum(1 for s in applicable_subs if s['status'] == 'gap'),
            'subnodes': eval_subs,
            'playbook_summary': {
                'node_id': pb['node_id'],
                'inherited_from': pb.get('inherited_from'),
                'core_patterns_count': len(pb.get('core_patterns', [])),
                'checklists_count': len(pb.get('checklists', [])),
                'formulas_count': len(pb.get('formulas', [])),
            } if pb else None,
        }

    def _compute_safety_ladder(
        self,
        founder_nodes: List[Dict[str, Any]],
        business_nodes: List[Dict[str, Any]],
        signals: Dict[str, Any],
    ) -> Dict[str, Any]:
        node_by_id = {n['id']: n for n in founder_nodes + business_nodes}
        sub_by_id = {
            s['id']: s
            for n in founder_nodes + business_nodes
            for s in n['subnodes']
        }

        def _check_group(req_ids: List[str], min_direct_evidence: int = 0) -> Dict[str, Any]:
            blockers: List[str] = []
            gaps: List[str] = []
            unassessed: List[str] = []
            for nid in req_ids:
                item = sub_by_id.get(nid) or node_by_id.get(nid)
                if not item or not item.get('applicable', True):
                    continue
                st = item['status']
                label = f"{nid} ({item['title_nl']})"
                if st == 'blocked':
                    blockers.append(label)
                elif st == 'gap':
                    gaps.append(label)
                elif st == 'unassessed':
                    unassessed.append(label)

            val_count = len(signals['validating_evidence'])
            if min_direct_evidence > 0 and val_count < min_direct_evidence:
                gaps.append(
                    f'Minstens {min_direct_evidence} direct/gedragsbewijs vereist (nu: {val_count})'
                )

            if blockers:
                tier_status = 'locked'
            elif gaps or unassessed:
                tier_status = 'attention'
            else:
                tier_status = 'ready'

            return {
                'status': tier_status,
                'blocking_reasons': blockers,
                'gap_checks': gaps,
                'unassessed_checks': unassessed,
            }

        n1_eval = _check_group(['F2.2', 'F4.1', 'F1.1', 'B0.1', 'B1.1', 'B1.2'])
        n2_eval = _check_group(['B1.4', 'B2.1', 'B2.2', 'B3.2', 'B5.2'], min_direct_evidence=1)
        if n1_eval['status'] == 'locked':
            n2_eval['status'] = 'locked'
            n2_eval['blocking_reasons'].insert(0, 'N1 Start-Veiligheid bevat eerst op te lossen blokkades')

        n3_eval = _check_group(['B5.4', 'B6.1', 'B6.5', 'B8.3', 'B9.1'])
        if n1_eval['status'] == 'locked' or n2_eval['status'] == 'locked':
            n3_eval['status'] = 'locked'

        tiers_meta = {t['id']: t for t in SAFETY_TIERS}
        tiers_out = [
            {**tiers_meta['N1'], **n1_eval, 'focus_nodes': ['F2.2', 'F4.1', 'F1.1', 'B0.1', 'B1.1', 'B1.2']},
            {**tiers_meta['N2'], **n2_eval, 'focus_nodes': ['B1.4', 'B2.1', 'B2.2', 'B3.2', 'B5.2']},
            {**tiers_meta['N3'], **n3_eval, 'focus_nodes': ['B5.4', 'B6.1', 'B6.5', 'B8.3', 'B9.1']},
        ]

        if n1_eval['status'] != 'ready':
            current_tier = 'N1'
        elif n2_eval['status'] != 'ready':
            current_tier = 'N2'
        else:
            current_tier = 'N3'

        return {
            'current_tier': current_tier,
            'tiers': tiers_out,
        }

    def _build_failure_signals(
        self,
        founder_nodes: List[Dict[str, Any]],
        business_nodes: List[Dict[str, Any]],
        signals: Dict[str, Any],
    ) -> Dict[str, Any]:
        sub_by_id = {
            s['id']: s
            for n in founder_nodes + business_nodes
            for s in n['subnodes']
        }
        profile_ctx = signals['profile_context']
        entry_route = profile_ctx['entry_route']
        selected_bt = set(profile_ctx['business_types'])
        app_biz = [s for n in business_nodes for s in n['subnodes'] if s['applicable']]
        unassessed_biz = sum(1 for s in app_biz if s['status'] == 'unassessed')
        unassessed_ratio = (unassessed_biz / len(app_biz)) if app_biz else 1.0

        frp = signals['frp']
        matrix = signals['matrix_dims']
        runway = signals['runway_months']

        high_confidence_zero_ev = False
        if len(signals['validating_evidence']) == 0:
            if (matrix.get('idea_clarity', {}).get('level') in {'Adequate', 'Strong'}) or (
                sub_by_id.get('B1.3', {}).get('status') in {'in_progress', 'validated'}
            ):
                high_confidence_zero_ev = True

        team_active = bool(
            selected_bt.intersection({'local_brick_mortar', 'team_venture', 'marketplace', 'physical_product'})
            or sub_by_id.get('F6.4', {}).get('status') in {'in_progress', 'gap', 'blocked'}
            or sub_by_id.get('B10.2', {}).get('status') in {'in_progress', 'gap', 'blocked'}
        )
        step_checks = profile_ctx.get('step_checks') or {}
        is_online_context = bool(
            selected_bt.intersection({'digital_saas', 'ecommerce_retail', 'marketplace'})
            or step_checks
            or profile_ctx.get('online_archetype')
        )
        scaling_or_proto = bool(
            signals['phase_map'].get('business_prototype_testing', {}).get('progress_percentage', 0) > 0
            or sub_by_id.get('B10.1', {}).get('status') in {'in_progress', 'validated'}
            or sub_by_id.get('B8.3', {}).get('status') == 'validated'
            or step_checks.get('ob09_multichannel_cross_promotion')
        )

        return {
            'unassessed_business_core_ratio_high': unassessed_ratio >= 0.70,
            'short_runway_or_unverified_cash': (
                (runway is not None and runway < 4)
                or (len(signals['current_financial_records']) == 0 and unassessed_ratio < 0.95)
            ),
            'high_confidence_zero_direct_evidence': high_confidence_zero_ev,
            'low_runway_high_capital_route': bool(
                (runway is not None and runway < 6)
                and (
                    entry_route in {'buy_existing_business', 'franchise'}
                    or bool(selected_bt.intersection({'local_brick_mortar', 'physical_product', 'ecommerce_retail'}))
                )
            ),
            'employment_legal_watch': matrix.get('legal_employment', {}).get('level') in {'Watch', 'Warning', 'Blocked'},
            'team_without_governance': (
                team_active and sub_by_id.get('F6.4', {}).get('status') in {'unassessed', 'gap', 'blocked'}
            ),
            'entry_buy_existing': entry_route == 'buy_existing_business' and sub_by_id.get('B0.3', {}).get('status') != 'validated',
            'entry_franchise': entry_route == 'franchise' and sub_by_id.get('B6.3', {}).get('status') != 'validated',
            'business_model_pricing_weak': (
                matrix.get('business_model', {}).get('level') in {'Watch', 'Warning', 'Blocked'}
                or sub_by_id.get('B5.2', {}).get('status') in {'gap', 'blocked'}
            ),
            'weak_sales_channel_signal': sub_by_id.get('B8.2', {}).get('status') in {'gap', 'blocked'},
            'low_network_mentorship': matrix.get('network_mentorship', {}).get('level') in {'Watch', 'Warning', 'Blocked'},
            'overload_or_low_health_energy': bool(
                (frp and (frp.burnout_signal or frp.overload_signal))
                or matrix.get('health_energy', {}).get('level') in {'Watch', 'Warning', 'Blocked'}
            ),
            'low_time_capacity': (
                (signals['time_per_week'] is not None and signals['time_per_week'] < 10)
                or matrix.get('time_capacity', {}).get('level') in {'Watch', 'Warning', 'Blocked'}
            ),
            'prototype_or_operating_stage': bool(
                signals['phase_map'].get('business_prototype_testing', {}).get('progress_percentage', 0) > 0
                or sub_by_id.get('B8.3', {}).get('status') == 'validated'
            ),
            'physical_location_unverified': bool(
                'local_brick_mortar' in selected_bt and sub_by_id.get('B9.5', {}).get('status') != 'validated'
            ),
            'early_stage_uninsured_operations': bool(
                len(signals['component_map']) > 0 and sub_by_id.get('B6.5', {}).get('status') != 'validated'
            ),
            'team_venture_active': team_active and sub_by_id.get('B6.2', {}).get('status') != 'validated',
            'scaling_stage_active': bool(
                sub_by_id.get('B10.1', {}).get('status') in {'in_progress', 'validated'}
                and sub_by_id.get('B10.4', {}).get('status') != 'validated'
            ),
            'online_site_clarity_unverified': bool(
                is_online_context
                and not step_checks.get('ob06_20_second_clarity_test')
                and sub_by_id.get('B8.1', {}).get('status') != 'validated'
            ),
            'online_infra_backup_unverified': bool(
                is_online_context
                and not (
                    step_checks.get('ob04_host_no_multiyear_lockin')
                    and step_checks.get('ob04_automated_offsite_backups')
                )
                and sub_by_id.get('B9.4', {}).get('status') != 'validated'
            ),
            'online_payment_fraud_guard_unverified': bool(
                is_online_context
                and not (
                    step_checks.get('ob07_billing_shipping_fraud_check')
                    and step_checks.get('ob07_stock_check_before_charge')
                )
                and sub_by_id.get('B7.2', {}).get('status') != 'validated'
            ),
            'online_inventory_accounting_risk': bool(
                bool(selected_bt.intersection({'ecommerce_retail', 'physical_product'}))
                and not step_checks.get('ob07_accrual_books_separate_loans')
                and sub_by_id.get('B7.2', {}).get('status') != 'validated'
            ),
            'online_ip_clearance_unverified': bool(
                is_online_context
                and not (
                    step_checks.get('ob03_trademark_domain_clearance')
                    and step_checks.get('ob06_copyright_clean_fast_media')
                )
                and sub_by_id.get('B6.4', {}).get('status') != 'validated'
            ),
            'online_email_spam_risk': bool(
                is_online_context
                and not step_checks.get('ob08_optin_newsletter_anti_spam_backup')
                and sub_by_id.get('B8.2', {}).get('status') != 'validated'
            ),
            'online_written_contracts_missing': bool(
                is_online_context
                and not (
                    step_checks.get('ob03_entity_and_written_agreements')
                    and step_checks.get('ob05_written_scope_ip_contract')
                )
                and sub_by_id.get('B6.2', {}).get('status') != 'validated'
            ),
            'online_cross_border_unverified': bool(
                is_online_context
                and scaling_or_proto
                and not (
                    step_checks.get('ob10_localization_and_incoterms')
                    and step_checks.get('ob10_export_controls_escrow_insurance')
                )
                and sub_by_id.get('B10.4', {}).get('status') != 'validated'
            ),
            'online_hosting_before_strategy': bool(
                is_online_context
                and not step_checks.get('ob03_four_anchor_questions')
                and not step_checks.get('ob04_stack_first_12pt_host_audit')
                and sub_by_id.get('B9.4', {}).get('status') != 'validated'
            ),
            'online_security_or_payment_spof': bool(
                is_online_context
                and not (
                    step_checks.get('ob04_physical_locks_16min_patch_dmz')
                    and step_checks.get('ob07_cnp_fee_audit_backup_rail')
                )
                and sub_by_id.get('B9.4', {}).get('status') != 'validated'
            ),
            'online_policy_or_contest_risk': bool(
                is_online_context
                and not (
                    step_checks.get('ob03_mlm_profanity_dual_aup_check')
                    and step_checks.get('ob09_pr_and_compliant_giveaways')
                )
                and sub_by_id.get('B6.3', {}).get('status') != 'validated'
            ),
            'online_fair_use_copyright_risk': bool(
                is_online_context
                and not step_checks.get('ob06_copyright_dmca_150k_protocol')
                and sub_by_id.get('B6.4', {}).get('status') != 'validated'
            ),
            'online_tax_ledger_gap': bool(
                is_online_context
                and not (
                    step_checks.get('ob07_four_field_ledgers_setup')
                    and step_checks.get('ob07_sales_tax_nexus_fiscal_calendar')
                )
                and sub_by_id.get('B7.2', {}).get('status') != 'validated'
            ),
            'online_community_moderation_risk': bool(
                is_online_context
                and not step_checks.get('ob08_moderation_and_live_chat_threshold')
                and sub_by_id.get('B8.4', {}).get('status') != 'validated'
            ),
        }

    def _evaluate_online_launch_blueprint(
        self,
        sub_by_id: Dict[str, Dict[str, Any]],
        signals: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Evaluate the 10 sequential Online Business Launch Blueprint steps deterministically."""
        profile_ctx = signals['profile_context']
        step_checks = profile_ctx.get('step_checks') or {}
        selected_archetype = profile_ctx.get('online_archetype')

        steps_out: List[Dict[str, Any]] = []
        status_by_step: Dict[str, str] = {}
        total_checks = 0
        completed_checks = 0

        for step in ONLINE_LAUNCH_STEPS:
            hydrated_checklist: List[Dict[str, Any]] = []
            checked_count = 0
            for item in step['checklist']:
                is_checked = bool(step_checks.get(item['id']))
                if is_checked:
                    checked_count += 1
                hydrated_checklist.append({
                    **item,
                    'checked': is_checked,
                })

            total_step_checks = len(hydrated_checklist)
            total_checks += total_step_checks
            completed_checks += checked_count

            linked_nodes_summary: List[Dict[str, Any]] = []
            linked_statuses: List[str] = []
            for nid in step['linked_tree_nodes']:
                node = sub_by_id.get(nid)
                if node:
                    linked_nodes_summary.append({
                        'id': nid,
                        'title_nl': node['title_nl'],
                        'title_en': node['title_en'],
                        'status': node['status'],
                        'certainty': node['certainty'],
                    })
                    if node.get('applicable', True):
                        linked_statuses.append(node['status'])

            has_blocked = any(st == 'blocked' for st in linked_statuses)
            has_gap = any(st == 'gap' for st in linked_statuses)
            has_active_tree = any(st in {'in_progress', 'validated'} for st in linked_statuses)

            if has_blocked:
                step_status = 'blocked'
            elif checked_count == total_step_checks and total_step_checks > 0 and not has_gap:
                step_status = 'validated'
            elif checked_count > 0 or has_active_tree:
                step_status = 'in_progress'
            elif has_gap:
                step_status = 'gap'
            else:
                step_status = 'unassessed'

            status_by_step[step['id']] = step_status
            checklist_pct = int(round(100.0 * checked_count / total_step_checks)) if total_step_checks else 0

            linked_chapter_mods = get_chapters_for_step(step['id'])
            chapter_refs = [
                {
                    'id': ch['id'],
                    'chapter_number': ch['chapter_number'],
                    'title_nl': ch['title_nl'],
                    'title_en': ch['title_en'],
                }
                for ch in linked_chapter_mods
            ]
            key_formulas: List[Dict[str, str]] = []
            seen_fx = set()
            for ch in linked_chapter_mods:
                for fx in ch.get('formulas_and_benchmarks', []):
                    if fx['name'] not in seen_fx:
                        seen_fx.add(fx['name'])
                        key_formulas.append(fx)
                    if len(key_formulas) >= 3:
                        break
                if len(key_formulas) >= 3:
                    break

            steps_out.append({
                'id': step['id'],
                'step_number': step['step_number'],
                'part_ref': step['part_ref'],
                'book_chapters': list(step['book_chapters']),
                'chapter_refs': chapter_refs,
                'key_formulas': key_formulas,
                'title_nl': step['title_nl'],
                'title_en': step['title_en'],
                'goal_nl': step['goal_nl'],
                'goal_en': step['goal_en'],
                'inputs_from_steps': list(step['inputs_from_steps']),
                'outputs_to_steps': list(step['outputs_to_steps']),
                'linked_tree_nodes': list(step['linked_tree_nodes']),
                'linked_nodes_summary': linked_nodes_summary,
                'linked_phases': list(step['linked_phases']),
                'linked_components': list(step['linked_components']),
                'primary_route': step['primary_route'],
                'frameworks_nl': list(step['frameworks_nl']),
                'frameworks_en': list(step['frameworks_en']),
                'pitfalls_nl': list(step['pitfalls_nl']),
                'pitfalls_en': list(step['pitfalls_en']),
                'checklist': hydrated_checklist,
                'checked_count': checked_count,
                'total_checks': total_step_checks,
                'checklist_pct': checklist_pct,
                'completion_pct': checklist_pct,
                'status': step_status,
            })

        step_pct_by_id = {s['id']: s['completion_pct'] for s in steps_out}
        chapters_index = []
        for ch in ONLINE_CHAPTER_MODULES:
            linked_pcts = [step_pct_by_id[sid] for sid in ch['linked_steps'] if sid in step_pct_by_id]
            avg_pct = int(round(sum(linked_pcts) / len(linked_pcts))) if linked_pcts else 0
            chapters_index.append({
                'id': ch['id'],
                'chapter_number': ch['chapter_number'],
                'part_id': ch['part_id'],
                'title_nl': ch['title_nl'],
                'title_en': ch['title_en'],
                'summary_nl': ch['summary_nl'],
                'summary_en': ch['summary_en'],
                'linked_steps': list(ch['linked_steps']),
                'linked_tree_nodes': list(ch['linked_tree_nodes']),
                'rules_count': len(ch['operational_rules_en']),
                'matrices_count': len(ch['decision_matrices']),
                'procedures_count': len(ch['step_by_step_procedures']),
                'sections_count': len(ch['section_coverage_en']),
                'formulas_count': len(ch['formulas_and_benchmarks']),
                'cases_count': len(ch['case_lessons']),
                'warnings_count': len(ch['warnings_en']),
                'progress_pct': avg_pct,
            })

        for step_payload in steps_out:
            upstream_ids = step_payload['inputs_from_steps']
            step_payload['upstream_ready'] = (
                True if not upstream_ids
                else all(status_by_step.get(uid) in {'in_progress', 'validated'} for uid in upstream_ids)
            )

        completed_steps_count = sum(1 for s in steps_out if s['status'] == 'validated')
        current_step = next((s for s in steps_out if s['status'] != 'validated'), steps_out[-1] if steps_out else None)
        overall_pct = int(round(100.0 * completed_checks / total_checks)) if total_checks else 0

        return {
            'source': ONLINE_BLUEPRINT_SOURCE,
            'selected_archetype': selected_archetype,
            'current_step_id': current_step['id'] if current_step else 'OB-01',
            'completed_steps_count': completed_steps_count,
            'total_steps_count': len(steps_out),
            'completed_checks_count': completed_checks,
            'total_checks_count': total_checks,
            'overall_pct': overall_pct,
            'site_goal_models': list(SITE_GOAL_MODELS),
            'archetypes_catalog': list(ONLINE_BUSINESS_ARCHETYPES),
            'ten_must_have_features': list(TEN_MUST_HAVE_SITE_FEATURES),
            'book_parts': list(ONLINE_BOOK_PARTS),
            'chapters_index': chapters_index,
            'encyclopedia_stats': get_book_encyclopedia_stats(),
            'steps': steps_out,
        }

    def evaluate(self, user_id: int, venture_id: Optional[int] = None) -> Dict[str, Any]:
        """Evaluate the complete Dual-Axis Venture Tree and playbook posture for a user."""
        signals = self._hydrate_signals(user_id, venture_id=venture_id)
        founder_nodes = [self._evaluate_top_node(node, 'A', signals) for node in FOUNDER_TRACK_NODES]
        business_nodes = [self._evaluate_top_node(node, 'B', signals) for node in BUSINESS_TRACK_NODES]

        all_subs = [s for n in founder_nodes + business_nodes for s in n['subnodes']]
        applicable_subs = [s for s in all_subs if s['applicable']]
        founder_subs = [s for n in founder_nodes for s in n['subnodes'] if s['applicable']]
        business_subs = [s for n in business_nodes for s in n['subnodes'] if s['applicable']]

        def _pct(items: List[Dict[str, Any]]) -> int:
            if not items:
                return 0
            pts = sum(
                1.0 if s['status'] == 'validated' else (0.5 if s['status'] == 'in_progress' else 0.0)
                for s in items
            )
            return int(round(100.0 * pts / len(items)))

        node_by_id = {n['id']: n for n in founder_nodes + business_nodes}
        sub_by_id = {s['id']: s for s in all_subs}

        cross_impacts = []
        for edge in CROSS_AXIS_EDGES:
            src_id = edge['source']
            tgt_id = edge['target']
            src = node_by_id.get(src_id) or sub_by_id.get(src_id)
            tgt = node_by_id.get(tgt_id) or sub_by_id.get(tgt_id)
            src_status = src['status'] if src else 'unassessed'
            tgt_status = tgt['status'] if tgt else 'unassessed'
            cross_impacts.append({
                'source': src_id,
                'target': tgt_id,
                'direction': edge['direction'],
                'rule_nl': edge['rule_nl'],
                'rule_en': edge['rule_en'],
                'source_status': src_status,
                'target_status': tgt_status,
                'is_active_risk': src_status in {'blocked', 'gap'},
            })

        safety_ladder = self._compute_safety_ladder(founder_nodes, business_nodes, signals)
        failure_signals = self._build_failure_signals(founder_nodes, business_nodes, signals)
        active_warnings = evaluate_failure_patterns(failure_signals)
        online_blueprint = self._evaluate_online_launch_blueprint(sub_by_id, signals)

        priority_candidates = [
            s for s in applicable_subs
            if s['status'] in {'blocked', 'gap', 'unassessed'}
        ]
        priority_candidates.sort(key=lambda s: STATUS_SEVERITY_RANK.get(s['status'], 9))
        recommended_next = [
            {
                'id': s['id'],
                'title_nl': s['title_nl'],
                'title_en': s['title_en'],
                'status': s['status'],
                'certainty': s['certainty'],
                'linked_phases': s['linked_phases'],
                'linked_components': s['linked_components'],
            }
            for s in priority_candidates[:5]
        ]

        return {
            'schema_version': '2.0',
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'profile_context': signals['profile_context'],
            'business_type_catalog': list(BUSINESS_TYPES),
            'entry_route_catalog': list(ENTRY_ROUTES),
            'certainty_scale': CERTAINTY_LEVELS,
            'knowledge_stats': get_knowledge_stats(),
            'safety_ladder': safety_ladder,
            'tracks': {
                'founder': {
                    'id': 'A',
                    'title_nl': 'Track A — Ondernemersfundament (Mens, Tijd, Energie & Legal)',
                    'title_en': 'Track A — Founder Foundation (Mindset, Time, Runway & Legal)',
                    'completion_pct': _pct(founder_subs),
                    'nodes': founder_nodes,
                },
                'business': {
                    'id': 'B',
                    'title_nl': 'Track B — Bedrijfsopbouw & Groei (Entree, Bewijs, Model, Operatie & Schaal)',
                    'title_en': 'Track B — Business Construction & Scale (Entry, Evidence, Model, Ops & Exit)',
                    'completion_pct': _pct(business_subs),
                    'nodes': business_nodes,
                },
            },
            'cross_axis_impacts': cross_impacts,
            'active_failure_warnings': active_warnings,
            'recommended_next_nodes': recommended_next,
            'online_launch_blueprint': online_blueprint,
            'summary': {
                'total_subnodes': len(all_subs),
                'applicable_subnodes': len(applicable_subs),
                'not_applicable_subnodes': len(all_subs) - len(applicable_subs),
                'validated_subnodes': sum(1 for s in applicable_subs if s['status'] == 'validated'),
                'in_progress_subnodes': sum(1 for s in applicable_subs if s['status'] == 'in_progress'),
                'gap_subnodes': sum(1 for s in applicable_subs if s['status'] == 'gap'),
                'blocked_subnodes': sum(1 for s in applicable_subs if s['status'] == 'blocked'),
                'unassessed_subnodes': sum(1 for s in applicable_subs if s['status'] == 'unassessed'),
                'founder_completion_pct': _pct(founder_subs),
                'business_completion_pct': _pct(business_subs),
                'overall_completion_pct': _pct(applicable_subs),
                'validating_evidence_count': len(signals['validating_evidence']),
                'total_evidence_count': len(signals['active_evidence']),
                'has_assessed_profile': bool(signals['matrix_dims'] or signals['onboarding'] or signals['phase_map']),
            },
        }

    def build_ai_knowledge_slice(
        self,
        user_id: int,
        venture_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Build a compact bounded tree + playbook slice for AIContextBuilder prompts."""
        tree = self.evaluate(user_id, venture_id=venture_id)
        p_ctx = tree['profile_context']
        warnings = [
            {
                'id': w['id'],
                'severity': w['severity'],
                'node_id': w['node_id'],
                'title': w['title_en'],
                'advice': w['advice_en'],
            }
            for w in tree['active_failure_warnings'][:5]
        ]

        priority_nodes = tree['recommended_next_nodes'][:4]
        relevant_playbooks: List[Dict[str, Any]] = []
        seen_pb = set()
        target_ids = [n['id'] for n in priority_nodes] + [w['node_id'] for w in warnings]
        if p_ctx['entry_route'] == 'buy_existing_business':
            target_ids.insert(0, 'B0.3')
        elif p_ctx['entry_route'] == 'franchise':
            target_ids.insert(0, 'B6.3')

        for nid in target_ids:
            pb = get_node_playbook(nid)
            if not pb or pb['node_id'] in seen_pb:
                continue
            seen_pb.add(pb['node_id'])
            relevant_playbooks.append({
                'node_id': pb['node_id'],
                'patterns': pb.get('core_patterns', [])[:2],
                'formulas': [f"{f['name']}: {f['expression']}" for f in pb.get('formulas', [])[:2]],
                'checklists': pb.get('checklists', [])[:2],
            })
            if len(relevant_playbooks) >= 4:
                break

        obp = tree.get('online_launch_blueprint') or {}
        obp_steps = obp.get('steps') or []
        curr_obp = next(
            (s for s in obp_steps if s.get('id') == obp.get('current_step_id')),
            obp_steps[0] if obp_steps else None,
        )
        next_unchecked = (
            [item['title_en'] for item in curr_obp.get('checklist', []) if not item.get('checked')][:3]
            if curr_obp else []
        )

        return {
            'entry_route': p_ctx['entry_route'],
            'business_types': p_ctx['business_types'],
            'safety_tier': tree['safety_ladder']['current_tier'],
            'founder_completion_pct': tree['summary']['founder_completion_pct'],
            'business_completion_pct': tree['summary']['business_completion_pct'],
            'blocked_subnodes': tree['summary']['blocked_subnodes'],
            'gap_subnodes': tree['summary']['gap_subnodes'],
            'top_failure_warnings': warnings,
            'priority_nodes': [
                {'id': p['id'], 'title': p['title_en'], 'status': p['status']}
                for p in priority_nodes
            ],
            'relevant_playbooks': relevant_playbooks,
            'online_blueprint_progress': {
                'current_step_id': obp.get('current_step_id', 'OB-01'),
                'current_step_title': curr_obp.get('title_en') if curr_obp else 'Step 1',
                'completed_steps': obp.get('completed_steps_count', 0),
                'total_steps': obp.get('total_steps_count', 10),
                'completed_checks': obp.get('completed_checks_count', 0),
                'total_checks': obp.get('total_checks_count', 0),
                'next_unchecked_items': next_unchecked,
                'active_step_chapters': [
                    c['id'] for c in (curr_obp.get('chapter_refs') or [])
                ] if curr_obp else [],
                'active_step_formulas': [
                    f"{f['name']}: {f['expression']}"
                    for f in (curr_obp.get('key_formulas') or [])[:2]
                ] if curr_obp else [],
            },
        }
