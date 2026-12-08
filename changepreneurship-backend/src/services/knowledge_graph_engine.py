"""Canonical Knowledge & Propagation Graph Engine (CKPG v3.0).

Unifies Onboarding, Assessment Phases 1-7, the 10-Step Online Blueprint (81 checks),
19-Chapter Encyclopedia (32 matrices, 19 procedures, 50 formulas), Dual-Axis Tree
(F1..F8, B0..B10), Executable Formulas, Failure Rules, Reactive Stale-Ripple, and AIContextBuilder.
"""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Any, Dict, List, Optional, Tuple

from src.data.knowledge_graph_schema import (
    CANONICAL_FACTS,
    FACT_DOMAINS,
    KNOWLEDGE_GRAPH_VERSION,
    build_node_adjacency,
    get_fact,
    get_facts_for_node,
    stage_badge,
)
from src.data.online_business_chapters_kb import get_chapter_module
from src.data.venture_playbook_kb import FAILURE_PATTERN_RULES
from src.services.derived_formula_engine import DerivedFormulaEngine
from src.services.journey_dependency_graph_service import (
    CANONICAL_PHASE_IDS,
    JourneyDependencyGraphService,
    _clean_text,
)
from src.services.venture_tree_engine import VentureTreeEngine


_REGULATED_SECTORS = frozenset({
    'health_wellness_care',
    'finance_insurance_accounting_fintech',
    'legal_compliance_governance',
    'biotech_life_sciences',
    'energy_cleantech_utilities',
})

_PHASE_KEY_TO_PREFIX = {
    'self_discovery': 'P1:',
    'idea_discovery': 'P2:',
    'market_research': 'P3:',
    'business_pillars': 'P4:',
    'product_concept_testing': 'P5:',
    'business_development': 'P6:',
    'business_prototype_testing': 'P7:',
}

_FP_BY_ID: Dict[str, Dict[str, Any]] = {r['id']: r for r in FAILURE_PATTERN_RULES}

_TRANSLATIONS_NODE_LABELS = {
    'STEP0:': ('Stap 0 · Ondernemerscheck', 'Step 0 · Founder Readiness'),
    'ONB:': ('Intake', 'Onboarding'),
    'P1:': ('Fase 1', 'Phase 1'),
    'P2:': ('Fase 2', 'Phase 2'),
    'P3:': ('Fase 3', 'Phase 3'),
    'P4:': ('Fase 4', 'Phase 4'),
    'P5:': ('Fase 5', 'Phase 5'),
    'P6:': ('Fase 6', 'Phase 6'),
    'P7:': ('Fase 7', 'Phase 7'),
}


def _stable_hash(obj: Any) -> str:
    encoded = json.dumps(obj, sort_keys=True, default=str, ensure_ascii=False).encode('utf-8')
    return sha256(encoded).hexdigest()


def _is_populated(val: Any) -> bool:
    if val is None or isinstance(val, bool):
        return isinstance(val, bool) and val
    if isinstance(val, (int, float)):
        return True
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, (list, dict)):
        return len(val) > 0
    return False


def _extract_raw_node_values(stages: Dict[str, Any], tree: Dict[str, Any]) -> Dict[str, Any]:
    """Flatten live Onboarding, Phases 1-7, Online Blueprint, and Tree into canonical node_id -> value."""
    onb = stages.get('onboarding') or {}
    onb_ans = onb.get('answers') or {}
    p1 = stages.get('phase_1') or {}
    p1_in = p1.get('inputs') or {}
    p2 = stages.get('phase_2') or {}
    p2_r = p2.get('responses') or {}
    p3 = stages.get('phase_3') or {}
    p3_r = p3.get('responses') or {}
    p4 = stages.get('phase_4') or {}
    p4_r = p4.get('responses') or {}
    p4_bp = p4.get('blueprint') or {}
    p4_p = p4.get('pillars') or {}
    p5 = stages.get('phase_5') or {}
    p5_r = p5.get('responses') or {}
    p6 = stages.get('phase_6') or {}
    p6_r = p6.get('responses') or {}
    p7 = stages.get('phase_7') or {}
    p7_r = p7.get('responses') or {}

    def _flatten_nested(section_map: Dict[str, Any]) -> Dict[str, Any]:
        flat: Dict[str, Any] = {}
        for k, v in section_map.items():
            if isinstance(v, dict):
                flat[k] = v
                for sub_k, sub_v in v.items():
                    flat[sub_k] = sub_v
            else:
                flat[k] = v
        return flat

    p2_f = _flatten_nested(p2_r)
    p3_f = _flatten_nested(p3_r)
    p4_f = _flatten_nested(p4_r)
    p5_f = _flatten_nested(p5_r)
    p6_f = _flatten_nested(p6_r)
    p7_f = _flatten_nested(p7_r)

    p_ctx = tree.get('profile_context') or {}
    obp = tree.get('online_launch_blueprint') or {}

    values: Dict[str, Any] = {}

    # Step 0 · Entrepreneurial Readiness Check
    step0 = p_ctx.get('step0_founder_fit')
    if isinstance(step0, dict) and step0.get('completed'):
        values['STEP0:founder_fit'] = f"Score {step0.get('score')}% · {step0.get('tier')}"

    # Onboarding
    for key in ('q_problem', 'q_who', 'q_evidence', 'q_runway', 'q_time', 'q_fear', 'q_regulatory'):
        if onb_ans.get(key) not in (None, ''):
            values[f'ONB:{key}'] = onb_ans.get(key)
    if onb.get('starting_point'):
        values['ONB:starting_point'] = onb.get('starting_point')

    # Phase 1
    p1_keys = (
        'idea_description',
        'value_proposition',
        'target_user_description',
        'weekly_available_hours',
        'financial_runway_months',
        'liquid_savings',
        'monthly_essential_burn',
        'monthly_outside_income',
        'income_stable',
        'has_spoken_to_users',
        'paying_customers_exist',
        'has_technical_cofounder',
        'domain_skill_level',
        'recommended_route',
        'risk_tolerance',
        'motivation_type',
        'primary_fear',
        'falsification_criteria',
    )
    for k in p1_keys:
        if k == 'financial_runway_months':
            val = p1.get('financial_runway_months') if p1.get('financial_runway_months') not in (None, '') else (
                p1.get('runway_months') if p1.get('runway_months') not in (None, '') else p1_in.get('financial_runway_months')
            )
        elif k == 'weekly_available_hours':
            val = p1.get('weekly_available_hours') if p1.get('weekly_available_hours') not in (None, '') else (
                p1.get('weekly_hours') if p1.get('weekly_hours') not in (None, '') else p1_in.get('weekly_available_hours', p1_in.get('weekly_hours'))
            )
        else:
            val = p1.get(k) if p1.get(k) not in (None, '') else p1_in.get(k)
        if val not in (None, ''):
            values[f'P1:{k}'] = val
    legal_bundle = {
        k: p1.get(k)
        for k in ('has_non_compete', 'employer_ip_risk', 'immigration_restriction')
        if p1.get(k)
    }
    if legal_bundle:
        values['P1:legal_restrictions'] = legal_bundle

    # Phase 2
    p2_map = {
        'P2:problem-experiences': p2_f.get('problem-experiences') or p2.get('problem_statement'),
        'P2:problem-observation': p2_f.get('problem-observation') or p2.get('idea_raw'),
        'P2:value-proposition': p2_f.get('value-proposition') or p2.get('value_proposition'),
        'P2:target-customer': p2_f.get('target-customer') or p2.get('target_user_hypothesis'),
        'P2:current-skills': p2_f.get('current-skills'),
        'P2:passion-work-matrix': p2_f.get('passion-work-matrix'),
        'P2:opportunity-criteria': p2_f.get('opportunity-criteria'),
        'P2:sector_family': p2.get('sector_family') or p2_f.get('sector_family'),
    }
    for k, v in p2_map.items():
        if _is_populated(v):
            values[k] = v

    # Phase 3
    p3_map = {
        'P3:problem-type': p3_f.get('problem-type'),
        'P3:problem-urgency': p3_f.get('problem-urgency') or p3.get('pain_intensity'),
        'P3:problem-frequency': p3_f.get('problem-frequency'),
        'P3:primary-persona': p3_f.get('primary-persona') or p3.get('target_segment'),
        'P3:customer-validation': p3_f.get('customer-validation'),
        'P3:stakeholder-ecosystem': p3_f.get('stakeholder-ecosystem'),
        'P3:competitor-identification': p3_f.get('competitor-identification') or (p3.get('competitors') if p3.get('competitors') else None),
        'P3:competitive-advantage': p3_f.get('competitive-advantage'),
        'P3:market-positioning': p3_f.get('market-positioning'),
        'P3:validation-methods': p3_f.get('validation-methods'),
        'P3:success-metrics': p3_f.get('success-metrics'),
        'P3:validation-timeline': p3_f.get('validation-timeline'),
        'P3:market-data': p3.get('estimated_price_range') or p3.get('willingness_to_pay') or p3_f.get('willingness-to-pay'),
    }
    for k, v in p3_map.items():
        if _is_populated(v):
            values[k] = v

    # Phase 4
    p4_map = {
        'P4:target-segments': p4_f.get('target-segments'),
        'P4:segment-priority': p4_f.get('segment-priority'),
        'P4:value-proposition-canvas': p4_f.get('value-proposition-canvas'),
        'P4:unique-selling-proposition': p4_f.get('unique-selling-proposition'),
        'P4:business-model-canvas': p4_f.get('business-model-canvas'),
        'P4:revenue-model': p4_f.get('revenue-model') or p4_p.get('revenue_model'),
        'P4:venture-financial-model': p4_f.get('venture-financial-model') or p4_bp.get('financial_model'),
        'P4:financial-projections': p4_f.get('financial-projections'),
        'P4:risk-register': p4_f.get('risk-register') or p4_bp.get('risk_register'),
        'P4:funding-strategy': p4_f.get('funding-strategy'),
        'P4:key-resources': p4_f.get('key-resources'),
        'P4:key-partnerships': p4_f.get('key-partnerships'),
        'P4:customer-acquisition': p4_f.get('customer-acquisition'),
        'P4:marketing-channels': p4_f.get('marketing-channels'),
        'P4:launch-timeline': p4_f.get('launch-timeline'),
    }
    for k, v in p4_map.items():
        if _is_populated(v):
            values[k] = v

    # Phase 5
    for qid in ('pct-s1-1', 'pct-s1-2', 'pct-s1-3', 'pct-s1-4', 'pct-s2-1', 'pct-s2-2', 'pct-s2-4', 'pct-s3-5', 'pct-s4-3'):
        if qid in p5_f and p5_f.get(qid) not in (None, ''):
            values[f'P5:{qid}'] = p5_f.get(qid)

    # Phase 6
    for qid in (
        'bd-s1-1', 'bd-s1-2', 'bd-s1-3', 'bd-s1-4',
        'bd-s2-1', 'bd-s2-2', 'bd-s2-3', 'bd-s2-4',
        'bd-s3-1', 'bd-s3-2', 'bd-s3-3', 'bd-s3-4',
        'bd-s4-1', 'bd-s4-2', 'bd-s4-4',
        'bd-s5-1', 'bd-s5-2', 'bd-s5-3', 'bd-s5-4', 'bd-s5-5',
    ):
        if qid in p6_f and p6_f.get(qid) not in (None, ''):
            values[f'P6:{qid}'] = p6_f.get(qid)

    # Phase 7
    for qid in ('pt-s1-1', 'pt-s1-2', 'pt-s2-1', 'pt-s2-2', 'pt-s3-1', 'pt-s4-1', 'pt-s4-2', 'pt-s6-1', 'pt-s6-2'):
        if qid in p7_f and p7_f.get(qid) not in (None, ''):
            values[f'P7:{qid}'] = p7_f.get(qid)

    # Tree & Online Blueprint
    if p_ctx.get('entry_route'):
        values['TREE:entry_route'] = p_ctx.get('entry_route')
    if p_ctx.get('business_types'):
        values['TREE:business_types'] = p_ctx.get('business_types')
    if p_ctx.get('online_archetype'):
        values['TREE:online_archetype'] = p_ctx.get('online_archetype')
    for step in obp.get('steps') or []:
        if step.get('completed_checks', 0) > 0:
            values[step['id']] = f"{step['completed_checks']}/{step['total_checks']} ({step['completion_pct']}%)"

    return values


def _node_phase_short(node_id: str) -> str:
    return stage_badge(node_id)


def _node_label_pair(node_id: str) -> Tuple[str, str]:
    clean = str(node_id).split(':', 1)[-1].replace('_', ' ').replace('-', ' ').strip()
    for prefix, (nl_p, en_p) in _TRANSLATIONS_NODE_LABELS.items():
        if node_id.startswith(prefix):
            return f"{nl_p} · {clean}", f"{en_p} · {clean}"
    return node_id, node_id


def _summarize_chapter_card(ch_id: str) -> Optional[Dict[str, Any]]:
    ch = get_chapter_module(ch_id)
    if not ch:
        return None
    mat = (ch.get('decision_matrices') or [None])[0]
    proc = (ch.get('step_by_step_procedures') or [None])[0]
    return {
        'id': ch['id'],
        'title_nl': ch['title_nl'],
        'title_en': ch['title_en'],
        'summary_nl': ch['summary_nl'],
        'summary_en': ch['summary_en'],
        'primary_matrix': {
            'title_nl': mat['title_nl'],
            'title_en': mat['title_en'],
            'columns_nl': mat['columns_nl'],
            'columns_en': mat['columns_en'],
            'rows_nl': (mat.get('rows_nl') or mat.get('rows') or [])[:6],
            'rows_en': (mat.get('rows_en') or mat.get('rows') or [])[:6],
        } if mat else None,
        'primary_procedure': {
            'title_nl': proc['title_nl'],
            'title_en': proc['title_en'],
            'steps_nl': (proc.get('steps_nl') or [])[:6],
            'steps_en': (proc.get('steps_en') or [])[:6],
        } if proc else None,
    }


def _bfs_chain(
    start_node: str,
    adjacency: Dict[str, List[Dict[str, str]]],
    max_hops: int = 4,
) -> List[Dict[str, Any]]:
    visited = {start_node}
    queue = deque([(start_node, 0)])
    chain: List[Dict[str, Any]] = []

    while queue:
        curr, hop = queue.popleft()
        if hop >= max_hops:
            continue
        for edge in adjacency.get(curr, []):
            nxt = edge['node_id']
            if nxt in visited:
                continue
            visited.add(nxt)
            next_hop = hop + 1
            chain.append({
                'node_id': nxt,
                'phase_code': _node_phase_short(nxt),
                'fact_id': edge['fact_id'],
                'fact_title_nl': edge['title_nl'],
                'fact_title_en': edge['title_en'],
                'hop': next_hop,
            })
            queue.append((nxt, next_hop))
    return chain


class KnowledgeGraphEngine:
    """Evaluates transitive X -> Y -> Z dependencies, live formulas, and reactive stale drift."""

    def __init__(self) -> None:
        self._dep_svc = JourneyDependencyGraphService()
        self._tree_engine = VentureTreeEngine()
        self._formula_engine = DerivedFormulaEngine()

    def evaluate_graph(
        self,
        user_id: int,
        venture_id: Optional[int] = None,
        *,
        preloaded_stages: Optional[Dict[str, Any]] = None,
        preloaded_tree: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        stages = preloaded_stages if preloaded_stages is not None else self._dep_svc._load_stages(user_id)
        tree = preloaded_tree if preloaded_tree is not None else self._tree_engine.evaluate(user_id, venture_id=venture_id)
        profile_ctx = tree.get('profile_context') or {}
        watermarks = profile_ctx.get('knowledge_graph_watermarks') if isinstance(profile_ctx.get('knowledge_graph_watermarks'), dict) else {}

        node_values = _extract_raw_node_values(stages, tree)
        formulas = self._formula_engine.evaluate(stages, tree_profile_context=profile_ctx)
        formulas_by_id = {f['id']: f for f in formulas}

        # 1. Resolve every canonical fact
        resolved_facts: Dict[str, Dict[str, Any]] = {}
        facts_list: List[Dict[str, Any]] = []
        for spec in CANONICAL_FACTS:
            fid = spec['id']
            contrib: List[Dict[str, Any]] = []
            for p_node in spec['producers']:
                if p_node in node_values:
                    val = node_values[p_node]
                    lbl_nl, lbl_en = _node_label_pair(p_node)
                    contrib.append({
                        'node_id': p_node,
                        'phase_code': _node_phase_short(p_node),
                        'label_nl': lbl_nl,
                        'label_en': lbl_en,
                        'summary': _clean_text(val, max_len=200),
                        'value': val,
                    })

            populated = len(contrib) > 0
            primary_summary = contrib[-1]['summary'] if populated else ''
            value_hash = _stable_hash({c['node_id']: c['value'] for c in contrib}) if populated else ''

            linked_formulas = [
                {
                    'id': fx_id,
                    'status': formulas_by_id[fx_id]['status'],
                    'title_nl': formulas_by_id[fx_id]['title_nl'],
                    'title_en': formulas_by_id[fx_id]['title_en'],
                    'result_display_nl': formulas_by_id[fx_id]['result_display_nl'],
                    'result_display_en': formulas_by_id[fx_id]['result_display_en'],
                    'severity': formulas_by_id[fx_id]['severity'],
                }
                for fx_id in spec.get('formula_ids', [])
                if fx_id in formulas_by_id
            ]

            resolved = {
                **spec,
                'populated': populated,
                'summary': primary_summary,
                'contributors': [
                    {k: v for k, v in c.items() if k != 'value'}
                    for c in contrib
                ],
                'value_hash': value_hash,
                'linked_formulas': linked_formulas,
            }
            resolved_facts[fid] = resolved
            facts_list.append(resolved)

        # 2. Build multi-hop DAG index + Stale detection for every referenced node
        forward_adj, reverse_adj = build_node_adjacency()
        all_nodes = set(forward_adj.keys()) | set(reverse_adj.keys())
        node_index: Dict[str, Dict[str, Any]] = {}
        stale_nodes: List[Dict[str, Any]] = []

        for nid in sorted(all_nodes):
            up_chain = _bfs_chain(nid, reverse_adj, max_hops=4)
            down_chain = _bfs_chain(nid, forward_adj, max_hops=4)
            # Attach live summaries to upstream items when populated
            enriched_up = []
            for item in up_chain:
                src_id = item['node_id']
                src_val = node_values.get(src_id)
                enriched_up.append({
                    **item,
                    'populated': src_id in node_values,
                    'summary': _clean_text(src_val, max_len=180) if src_id in node_values else '',
                })

            node_facts = get_facts_for_node(nid)
            consumed_fact_hashes = {
                f['id']: resolved_facts[f['id']]['value_hash']
                for f in node_facts['consumes']
                if resolved_facts[f['id']]['populated']
            }
            current_upstream_hash = _stable_hash(consumed_fact_hashes) if consumed_fact_hashes else ''
            wm = watermarks.get(nid)
            wm_hash = wm.get('upstream_hash') if isinstance(wm, dict) else None

            is_node_populated = nid in node_values
            changed_fact_ids: List[str] = []
            is_stale = False
            if is_node_populated and wm_hash and current_upstream_hash and wm_hash != current_upstream_hash:
                is_stale = True
                old_fhashes = wm.get('fact_hashes') if isinstance(wm.get('fact_hashes'), dict) else {}
                for cf_id, cf_hash in consumed_fact_hashes.items():
                    if old_fhashes.get(cf_id) != cf_hash:
                        changed_fact_ids.append(cf_id)

            changed_titles_nl = [resolved_facts[fid]['title_nl'] for fid in changed_fact_ids if fid in resolved_facts]
            changed_titles_en = [resolved_facts[fid]['title_en'] for fid in changed_fact_ids if fid in resolved_facts]
            stale_info = {
                'is_stale': is_stale,
                'current_upstream_hash': current_upstream_hash,
                'watermark_hash': wm_hash,
                'changed_facts': changed_fact_ids,
                'reason_nl': (
                    f"Bovenliggende invoer gewijzigd: {', '.join(changed_titles_nl or ['upstream feit'])}. Controleer of jouw antwoord hier nog klopt."
                    if is_stale else ''
                ),
                'reason_en': (
                    f"Upstream inputs changed: {', '.join(changed_titles_en or ['upstream fact'])}. Review if your answer here still holds."
                    if is_stale else ''
                ),
            }
            if is_stale:
                stale_nodes.append({
                    'node_id': nid,
                    'phase_code': _node_phase_short(nid),
                    'changed_facts': changed_fact_ids,
                    'reason_nl': stale_info['reason_nl'],
                    'reason_en': stale_info['reason_en'],
                })

            # Collect chapters, formulas & rules linked via consumed or produced facts
            ch_ids: List[str] = []
            fp_ids: List[str] = []
            fx_ids: List[str] = []
            for f_spec in node_facts['consumes'] + node_facts['produces']:
                for cid in f_spec['chapters']:
                    if cid not in ch_ids:
                        ch_ids.append(cid)
                for r_id in f_spec['failure_rules']:
                    if r_id not in fp_ids:
                        fp_ids.append(r_id)
                for fx_id in f_spec.get('formula_ids', []):
                    if fx_id not in fx_ids:
                        fx_ids.append(fx_id)

            # Also include any formula explicitly targeting this node
            for f_res in formulas:
                if nid in f_res['target_nodes'] and f_res['id'] not in fx_ids:
                    fx_ids.append(f_res['id'])

            matched_chapters = [
                card for card in (_summarize_chapter_card(cid) for cid in ch_ids[:2])
                if card is not None
            ]
            computed_formulas_for_node = [
                formulas_by_id[fx_id]
                for fx_id in fx_ids
                if fx_id in formulas_by_id and formulas_by_id[fx_id]['status'] == 'computed'
            ]
            linked_rules = [
                {
                    'id': fid,
                    'severity': _FP_BY_ID[fid]['severity'],
                    'title_nl': _FP_BY_ID[fid]['title_nl'],
                    'title_en': _FP_BY_ID[fid]['title_en'],
                    'advice_nl': _FP_BY_ID[fid]['advice_nl'],
                    'advice_en': _FP_BY_ID[fid]['advice_en'],
                }
                for fid in fp_ids[:3]
                if fid in _FP_BY_ID
            ]

            node_index[nid] = {
                'node_id': nid,
                'phase_code': _node_phase_short(nid),
                'populated': is_node_populated,
                'upstream_chain': enriched_up,
                'downstream_ripple': down_chain,
                'computed_formulas': computed_formulas_for_node,
                'matched_chapters': matched_chapters,
                'linked_chapter_ids': ch_ids,
                'matched_failure_rules': linked_rules,
                'stale_info': stale_info,
            }

        # Tag each canonical fact with stale status across its consumers
        stale_by_node = {s['node_id']: s for s in stale_nodes}
        for f_item in facts_list:
            f_item['stale_consumers'] = [
                stale_by_node[c_nid]
                for c_nid in f_item['consumers']
                if c_nid in stale_by_node
            ]
            f_item['is_stale_impacted'] = len(f_item['stale_consumers']) > 0

        # 3. Cross-phase contradictions
        contradictions = self._detect_cross_phase_contradictions(stages, node_values, profile_ctx, formulas_by_id)

        computed_only = [f for f in formulas if f['status'] == 'computed']
        return {
            'knowledge_graph_version': KNOWLEDGE_GRAPH_VERSION,
            'domains': list(FACT_DOMAINS),
            'facts': facts_list,
            'computed_formulas': computed_only,
            'all_formulas': formulas,
            'stale_nodes': stale_nodes,
            'cross_phase_contradictions': contradictions,
            'node_index': node_index,
            'summary': {
                'total_facts': len(facts_list),
                'populated_facts': sum(1 for f in facts_list if f['populated']),
                'computed_formulas_count': len(computed_only),
                'total_formulas_count': len(formulas),
                'stale_nodes_count': len(stale_nodes),
                'contradictions_count': len(contradictions),
            },
        }

    def _detect_cross_phase_contradictions(
        self,
        stages: Dict[str, Any],
        node_values: Dict[str, Any],
        profile_ctx: Dict[str, Any],
        formulas_by_id: Dict[str, Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        p1 = stages.get('phase_1') or {}
        onb_ans = (stages.get('onboarding') or {}).get('answers') or {}
        found: List[Dict[str, Any]] = []

        # 1. Limited weekly hours (<5) paired with heavy build / high volume
        hours = node_values.get('P1:weekly_available_hours')
        try:
            hours_f = float(hours) if hours is not None else None
        except (TypeError, ValueError):
            hours_f = None
        step_checks = profile_ctx.get('step_checks') or {}
        archetype = profile_ctx.get('online_archetype')
        if hours_f is not None and hours_f < 5 and (archetype in ('marketplace_auction_reseller', 'community_ugc_platform') or step_checks.get('ob04_stack_first_12pt_host_audit')):
            found.append({
                'id': 'XCON_LOW_HOURS_HEAVY_BUILD',
                'severity': 'warning',
                'nodes': ['P1:weekly_available_hours', 'OB-04', 'TREE:online_archetype'],
                'title_nl': 'Beperkte weekuren (<5 u/wk) vs. bewerkelijk technisch/operationeel model',
                'title_en': 'Tight weekly hours (<5 hrs/wk) vs. high-touch build or operations model',
                'explanation_nl': 'Met minder dan 5 uur/week botsen zelfbouw-infrastructuur of zware dagelijkse veilingoperaties met je capaciteit (H2/H10). Start mager of delegeer 5 min/dag (H18).',
                'explanation_en': 'With <5 hrs/week, custom infra or high-turnover inventory exceeds solo capacity (Ch. 2/10). Favor turnkey SaaS/POD or 5-min/day delegation (Ch. 18).',
            })

        # 2. Bootstrapping with < 3 months runway & unstable outside income
        funding = str(node_values.get('P4:funding-strategy') or '').lower()
        runway_fx = formulas_by_id.get('FX_RUNWAY_NET_BURN') or {}
        eff_runway = (runway_fx.get('result_value') or {}).get('effective_runway_months') if runway_fx.get('status') == 'computed' else None
        if funding == 'bootstrap' and eff_runway is not None and eff_runway < 3 and not p1.get('income_stable'):
            found.append({
                'id': 'XCON_BOOTSTRAP_LOW_RUNWAY',
                'severity': 'critical',
                'nodes': ['P1:financial_runway_months', 'P4:funding-strategy', 'P6:bd-s2-4'],
                'title_nl': 'Bootstrap-keuze in P4 met < 3 maanden effectieve runway in P1',
                'title_en': 'P4 Bootstrap Strategy Paired with < 3 Months Effective P1 Runway',
                'explanation_nl': 'Zonder stabiel neveninkomen of extra kasbuffer geeft bootstrap te weinig tijd om vertraagde online vraag (H2) op gang te brengen.',
                'explanation_en': 'Without outside income or buffer, <3m runway clashes with delayed online discovery timelines (Ch. 2) — build part-time or cut fixed spend.',
            })

        # 3. Regulated flags or non-compete/IP risk with unaddressed P6 legal setup
        sector = str(node_values.get('P2:sector_family') or '')
        has_reg = bool(
            onb_ans.get('q_regulatory') in ('yes', 'unsure', True, 'ja')
            or sector in _REGULATED_SECTORS
            or node_values.get('P1:legal_restrictions')
        )
        p6_legal = node_values.get('P6:bd-s4-1')
        if has_reg and (not _is_populated(p6_legal) or 'sole' in str(p6_legal).lower()):
            found.append({
                'id': 'XCON_REGULATED_UNPROTECTED',
                'severity': 'warning',
                'nodes': ['ONB:q_regulatory', 'P1:legal_restrictions', 'P6:bd-s4-1', 'B6.1'],
                'title_nl': 'Gereguleerde/IP-risicovlag vraagt bewuste rechtsvorm & aansprakelijkheidsschild (H16)',
                'title_en': 'Regulated or Employer-IP Flag Requires Entity Liability Review (Ch. 16)',
                'explanation_nl': 'Eerdere fases melden toezicht- of IP-risico; voorkom privé-aansprakelijkheid via juridische toets en geschikte rechtsvorm (LLC/BV/Corp).',
                'explanation_en': 'Upstream intake flags regulatory, non-compete, or employer-IP exposure — verify clearance and limited liability entity choices (Ch. 16).',
            })

        # 4. Zero concept conversions paired with STRONG evidence rating
        conv_raw = node_values.get('P5:pct-s3-5')
        ev_rating = str(node_values.get('P5:pct-s4-3') or '').upper()
        try:
            conv_num = float(conv_raw) if conv_raw is not None else None
        except (TypeError, ValueError):
            conv_num = None
        if conv_num == 0 and ev_rating == 'STRONG':
            found.append({
                'id': 'XCON_ZERO_CONVERSION_STRONG_CLAIM',
                'severity': 'critical',
                'nodes': ['P5:pct-s3-5', 'P5:pct-s4-3', 'B4.3'],
                'title_nl': '0 conversies in P5 botst met beoordeling STRONG bewijs',
                'title_en': 'Zero Concept Conversions Contradicts STRONG Evidence Claim',
                'explanation_nl': 'Zonder betalend of aantoonbaar gedrag mag een concepttest niet als STRONG worden aangemerkt — verzamel herhaalde testbewijzen.',
                'explanation_en': '0 conversions cannot substantiate a STRONG signal — iterate the offer or collect verifiable behavioral evidence first.',
            })

        return found

    def get_node_context_packet(
        self,
        user_id: int,
        node_id: str,
        venture_id: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        graph = self.evaluate_graph(user_id, venture_id=venture_id)
        if node_id in graph['node_index']:
            return {
                'kind': 'node',
                **graph['node_index'][node_id],
                'contradictions': [c for c in graph['cross_phase_contradictions'] if node_id in c['nodes']],
            }
        # Support resolving a canonical fact ID too
        fact = next((f for f in graph['facts'] if f['id'] == node_id), None)
        if fact:
            return {
                'kind': 'fact',
                'fact': fact,
                'matched_chapters': [
                    c for c in (_summarize_chapter_card(cid) for cid in fact['chapters'][:3])
                    if c is not None
                ],
                'computed_formulas': [
                    fx for fx in graph['computed_formulas'] if fx['id'] in fact.get('formula_ids', [])
                ],
                'contradictions': graph['cross_phase_contradictions'],
            }
        return None

    def preview_change_impact(
        self,
        user_id: int,
        source_node_id: str,
        proposed_value: Any = None,
        venture_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        graph = self.evaluate_graph(user_id, venture_id=venture_id)
        node_entry = graph['node_index'].get(source_node_id)
        if not node_entry:
            return {
                'source_node_id': source_node_id,
                'found': False,
                'hop_1_targets': [],
                'hop_2_plus_targets': [],
                'affected_formulas': [],
                'affected_chapters': [],
            }
        ripple = node_entry['downstream_ripple']
        return {
            'source_node_id': source_node_id,
            'proposed_preview': _clean_text(proposed_value, max_len=140),
            'found': True,
            'hop_1_targets': [r for r in ripple if r['hop'] == 1],
            'hop_2_plus_targets': [r for r in ripple if r['hop'] >= 2],
            'already_populated_downstream': [
                r for r in ripple
                if (graph['node_index'].get(r['node_id']) or {}).get('populated')
            ],
            'affected_formulas': node_entry['computed_formulas'],
            'affected_chapters': node_entry['linked_chapter_ids'],
        }

    def record_phase_save_watermarks(
        self,
        user_id: int,
        phase_id: str,
        venture_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Record current upstream hashes for populated nodes of `phase_id` right on save."""
        prefix = _PHASE_KEY_TO_PREFIX.get(phase_id)
        if not prefix:
            return {}
        stages = self._dep_svc._load_stages(user_id)
        tree = self._tree_engine.evaluate(user_id, venture_id=venture_id)
        node_values = _extract_raw_node_values(stages, tree)
        graph = self.evaluate_graph(user_id, venture_id=venture_id, preloaded_stages=stages, preloaded_tree=tree)
        facts_by_id = {f['id']: f for f in graph['facts']}

        updates: Dict[str, Dict[str, Any]] = {}
        now_iso = datetime.now(timezone.utc).isoformat()
        for nid in node_values:
            if not nid.startswith(prefix):
                continue
            n_facts = get_facts_for_node(nid)
            consumed_hashes = {
                f['id']: facts_by_id[f['id']]['value_hash']
                for f in n_facts['consumes']
                if facts_by_id[f['id']]['populated']
            }
            if consumed_hashes:
                updates[nid] = {
                    'upstream_hash': _stable_hash(consumed_hashes),
                    'acknowledged_at': now_iso,
                    'fact_hashes': consumed_hashes,
                }

        if updates:
            try:
                self._tree_engine.save_profile_context(
                    user_id,
                    {'knowledge_graph_watermarks': updates},
                    venture_id=venture_id,
                )
            except Exception:
                from src.models.assessment import db
                db.session.rollback()
                return {}
        return updates

    def acknowledge_stale(
        self,
        user_id: int,
        node_id: str,
        venture_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        graph = self.evaluate_graph(user_id, venture_id=venture_id)
        facts_by_id = {f['id']: f for f in graph['facts']}
        n_facts = get_facts_for_node(node_id)
        consumed_hashes = {
            f['id']: facts_by_id[f['id']]['value_hash']
            for f in n_facts['consumes']
            if facts_by_id[f['id']]['populated']
        }
        wm_payload = {
            node_id: {
                'upstream_hash': _stable_hash(consumed_hashes) if consumed_hashes else 'clean',
                'acknowledged_at': datetime.now(timezone.utc).isoformat(),
                'fact_hashes': consumed_hashes,
            }
        }
        self._tree_engine.save_profile_context(
            user_id,
            {'knowledge_graph_watermarks': wm_payload},
            venture_id=venture_id,
        )
        return {'acknowledged_node': node_id, 'upstream_hash': wm_payload[node_id]['upstream_hash']}

    def build_ai_graph_slice(
        self,
        user_id: int,
        venture_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Bounded knowledge-graph summary for AIContextBuilder (strictly gated behind SENSITIVE_DATA)."""
        graph = self.evaluate_graph(user_id, venture_id=venture_id)
        active_facts = [
            {
                'id': f['id'],
                'title': f['title_en'],
                'summary': f['summary'][:120],
                'downstream_count': len(f['consumers']),
            }
            for f in graph['facts'] if f['populated']
        ][:8]
        formulas_compact = [
            {
                'id': fx['id'],
                'title': fx['title_en'],
                'result': fx['result_display_en'][:110],
                'severity': fx['severity'],
            }
            for fx in graph['computed_formulas']
        ][:5]
        contradictions_compact = [
            {
                'id': c['id'],
                'severity': c['severity'],
                'title': c['title_en'][:100],
            }
            for c in graph['cross_phase_contradictions']
        ][:4]
        stale_compact = [
            {
                'node_id': s['node_id'],
                'reason': s['reason_en'][:100],
            }
            for s in graph['stale_nodes']
        ][:5]
        return {
            'version': graph['knowledge_graph_version'],
            'populated_facts_count': graph['summary']['populated_facts'],
            'total_facts_count': graph['summary']['total_facts'],
            'active_facts': active_facts,
            'computed_formulas': formulas_compact,
            'cross_phase_contradictions': contradictions_compact,
            'stale_nodes': stale_compact,
        }
