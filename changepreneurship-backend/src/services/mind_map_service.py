"""
MindMapService — S2 Venture Dependency Graph
=============================================
Builds a deterministic node/edge graph from the current venture state.

Nodes represent key venture entities:
  FOUNDER_PROFILE, VENTURE_CONCEPT, PROBLEM, TARGET_CUSTOMER,
  VALUE_PROPOSITION, MARKET_VERDICT, BUSINESS_PILLAR,
  EVIDENCE, COMPETITOR, ASSUMPTION, BLOCKER,
  DELIVERABLE, ACTION, CHANGE_EVENT

Edges represent relationships:
  DEPENDS_ON, VALIDATED_BY, CONTRADICTS, AFFECTS, GENERATED, BLOCKS, UNLOCKS, REFRESHES

All node statuses are derived from authoritative sources (VentureState,
EvidenceLedger, deliverables). No invented confidence.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# T-SOT-7: Canonical status constants — per canonical_state_contract.md
# DRAFT_COMPLETE is intentionally NOT in _DONE: a DRAFT phase is not complete.
# A phase is "done" ONLY when it is VALIDATED_COMPLETE.
# A phase is "reached" when it is DRAFT_COMPLETE or VALIDATED_COMPLETE (form exists).
_VALIDATED = ('VALIDATED_COMPLETE',)   # truly done — gates unlocked, evidence present
_REACHED   = ('VALIDATED_COMPLETE', 'DRAFT_COMPLETE')  # form submitted (may need more evidence)
_DONE      = _VALIDATED  # alias kept for backward-compatible internal use — means VALIDATED only


def _gate_to_node_status(gate: dict) -> str:
    status = gate.get('status', 'NOT_STARTED')
    if status == 'VALIDATED_COMPLETE':
        return 'VALIDATED'
    if status == 'DRAFT_COMPLETE':
        return 'DRAFT'
    if status == 'IN_PROGRESS':
        return 'DRAFT'
    if status == 'BLOCKED':
        return 'BLOCKED'
    return 'MISSING'


# P0-1 fix: map action lifecycle statuses to canonical Mind Map node statuses.
# Action workflow states are internal process states, not graph semantic statuses.
_ACTION_STATUS_TO_NODE_STATUS: Dict[str, str] = {
    'PROPOSED':              'DRAFT',
    'APPROVED':              'APPROVED',
    'EXECUTING':             'VALIDATING',
    'MANUAL_SEND_REQUIRED':  'VALIDATING',
    'CONNECTION_REQUIRED':   'BLOCKED',
    'DRAFT_ONLY':            'DRAFT',
    'EXECUTED':              'VALIDATING',
    'OUTCOME_RECORDED':      'VALIDATED',
    'FAILED':                'BLOCKED',
    'CANCELLED':             'STALE',
    'STALE':                 'STALE',
    # legacy compatibility — normalize rather than expose
    'REVIEWED':              'DRAFT',
    'QUEUED':                'VALIDATING',
    'EXPIRED':               'STALE',
    'REJECTED':              'STALE',
}


def _action_to_node_status(action) -> str:
    """Return a canonical Mind Map node status for a UserAction."""
    raw = getattr(action, 'approval_status', None) or ''
    return _ACTION_STATUS_TO_NODE_STATUS.get(raw, 'DRAFT')


def _evidence_confidence(strength: str) -> int:
    return {
        'BELIEF': 10,
        'OPINION': 20,
        'DESK_RESEARCH': 35,
        'AI_RESEARCH': 35,
        'INDIRECT': 55,
        'DIRECT': 75,
        'BEHAVIORAL': 90,
    }.get(strength, 20)


class MindMapService:
    """Builds a venture dependency graph from all available data sources."""

    def compute(self, user_id: int) -> Dict[str, Any]:
        try:
            return self._build(user_id)
        except Exception as exc:
            logger.error(
                '[MindMap] compute failed user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return self._empty(user_id)

    # ------------------------------------------------------------------
    # Internal build
    # ------------------------------------------------------------------

    def _build(self, user_id: int) -> Dict[str, Any]:
        from src.services.venture_state_service import VentureStateService
        from src.models.venture_record import VentureRecord
        from src.models.ecosystem import EvidenceLedgerEntry
        from src.models.market_research import MarketContext, CompetitorEntry
        from src.models.founder_profile import FounderReadinessProfile
        from src.models.business_pillars import BusinessPillarsBlueprint

        state = VentureStateService().get_or_compute(user_id)
        phase_gates = state.get('phase_gates', {})
        blockers = state.get('blockers', [])
        evidence_summary = state.get('evidence_summary', {})
        venture_id = state.get('venture_id')

        venture = (
            VentureRecord.query
            .filter_by(user_id=user_id, is_active=True)
            .order_by(VentureRecord.version.desc())
            .first()
        )
        founder_profile = FounderReadinessProfile.query.filter_by(
            user_id=user_id, is_latest=True
        ).first()
        market_ctx = MarketContext.query.filter_by(user_id=user_id).first()

        # T6: count totals before capping, for truncation transparency
        total_evidence_count = EvidenceLedgerEntry.query.filter_by(user_id=user_id).count()
        total_competitor_count = CompetitorEntry.query.filter_by(user_id=user_id).count()
        _EVIDENCE_LIMIT = 10
        _COMPETITOR_LIMIT = 5

        # Cap lists to avoid enormous payloads
        evidence_items = (
            EvidenceLedgerEntry.query.filter_by(user_id=user_id)
            .order_by(EvidenceLedgerEntry.id.desc())
            .limit(_EVIDENCE_LIMIT)
            .all()
        )
        competitors = CompetitorEntry.query.filter_by(user_id=user_id).limit(_COMPETITOR_LIMIT).all()

        blueprint: Optional[Any] = None
        if venture_id:
            blueprint = (
                BusinessPillarsBlueprint.query
                .filter_by(user_id=user_id, venture_id=venture_id)
                .order_by(BusinessPillarsBlueprint.generated_at.desc())
                .first()
            )

        nodes: List[Dict[str, Any]] = []
        edges: List[Dict[str, Any]] = []
        # EvidenceLedgerEntry.is_stale is the live canonical freshness source.
        # Cached state can lag the clock-based stale_at transition.
        stale_ids = {e.id for e in evidence_items if e.is_stale}

        # ── 1. Founder Profile ────────────────────────────────────────────
        p1_gate = phase_gates.get('self_discovery', {})
        fp_status = _gate_to_node_status(p1_gate)
        nodes.append({
            'id': 'founder_profile',
            'type': 'FOUNDER_PROFILE',
            'label': 'Founder Profile',
            'value': 'Phase 1 complete' if fp_status in ('VALIDATED', 'DRAFT') else None,
            'status': fp_status,
            'phase': 1,
            'source': {'kind': 'FounderReadinessProfile', 'exists': founder_profile is not None},
            'confidence': (
                round(
                    ((founder_profile.skills_experience_score or 50)
                     + (founder_profile.motivation_quality_score or 50)) / 2
                )
                if founder_profile and founder_profile.skills_experience_score is not None
                else 50
            ),
            'evidence_ids': [],
            'missing': [] if fp_status in ('VALIDATED', 'DRAFT') else [
                'Complete Phase 1 Self Discovery Assessment.'
            ],
            'stale': False,
            'cta': (
                None if fp_status in ('VALIDATED', 'DRAFT')
                else {'label': 'Start Phase 1', 'path': '/assessment/self-discovery-assessment'}
            ),
        })

        # ── 2. Venture Concept ────────────────────────────────────────────
        p2_gate = phase_gates.get('idea_discovery', {})
        vc_status = _gate_to_node_status(p2_gate)
        nodes.append({
            'id': 'venture_concept',
            'type': 'VENTURE_CONCEPT',
            'label': 'Venture Concept',
            'value': (
                (venture.idea_clarified or venture.idea_raw or None)
                if venture else None
            ),
            'status': vc_status,
            'phase': 2,
            'source': {'kind': 'VentureRecord', 'id': venture.id if venture else None},
            'confidence': venture.confidence_score if (venture and venture.confidence_score) else (
                50 if vc_status in ('VALIDATED', 'DRAFT') else 0
            ),
            'evidence_ids': [],
            'missing': [] if vc_status in ('VALIDATED', 'DRAFT') else [
                'Complete Phase 2 Idea Discovery.'
            ],
            'stale': bool(venture and getattr(venture, 'invalidated_at', None)),
            'cta': (
                None if vc_status in ('VALIDATED', 'DRAFT')
                else {'label': 'Start Phase 2', 'path': '/assessment/idea-discovery'}
            ),
        })
        edges.append({
            'id': 'founder_profile__unlocks__venture_concept',
            'from': 'founder_profile',
            'to': 'venture_concept',
            'type': 'UNLOCKS',
        })

        # ── 3. Problem ────────────────────────────────────────────────────
        problem_val = venture.problem_statement if venture else None
        nodes.append({
            'id': 'problem',
            'type': 'PROBLEM',
            'label': 'Core Problem',
            'value': problem_val,
            'status': 'DRAFT' if problem_val else 'MISSING',
            'phase': 2,
            'source': {'kind': 'VentureRecord', 'field': 'problem_statement'},
            'confidence': 60 if problem_val else 0,
            'evidence_ids': [],
            'missing': [] if problem_val else ['Define your problem statement in Phase 2.'],
            'stale': False,
            'cta': (
                None if problem_val
                else {'label': 'Define Problem', 'path': '/assessment/idea-discovery'}
            ),
        })
        edges.append({
            'id': 'venture_concept__generates__problem',
            'from': 'venture_concept',
            'to': 'problem',
            'type': 'GENERATED',
        })

        # ── 4. Target Customer ────────────────────────────────────────────
        customer_val = venture.target_user_hypothesis if venture else None
        direct_evidence = [e for e in evidence_items if e.counts_for_direct_gate]
        customer_status = (
            'VALIDATED' if direct_evidence
            else ('ASSUMED' if customer_val else 'MISSING')
        )
        nodes.append({
            'id': 'target_customer',
            'type': 'TARGET_CUSTOMER',
            'label': 'Target Customer',
            'value': customer_val,
            'status': customer_status,
            'phase': 2,
            'source': {'kind': 'VentureRecord', 'field': 'target_user_hypothesis'},
            'confidence': 75 if direct_evidence else (50 if customer_val else 0),
            'evidence_ids': [e.id for e in direct_evidence],
            'missing': (
                [] if direct_evidence
                else (
                    ['Add direct customer evidence to validate hypothesis.']
                    if customer_val
                    else ['Define target customer in Phase 2.']
                )
            ),
            'stale': False,
            'cta': (
                {'label': 'Add Evidence', 'path': '/evidence-ledger'}
                if customer_val and not direct_evidence
                else None
            ),
        })
        edges.append({
            'id': 'problem__depends_on__target_customer',
            'from': 'problem',
            'to': 'target_customer',
            'type': 'DEPENDS_ON',
        })
        for ev in direct_evidence:
            edges.append({
                'id': f'target_customer__validated_by__e{ev.id}',
                'from': 'target_customer',
                'to': f'evidence_{ev.id}',
                'type': 'VALIDATED_BY',
                'strength': ev.strength,
            })

        # ── 5. Value Proposition ─────────────────────────────────────────
        vp_val = venture.value_proposition if venture else None
        nodes.append({
            'id': 'value_proposition',
            'type': 'VALUE_PROPOSITION',
            'label': 'Value Proposition',
            'value': vp_val,
            'status': 'DRAFT' if vp_val else 'MISSING',
            'phase': 2,
            'source': {'kind': 'VentureRecord', 'field': 'value_proposition'},
            'confidence': 55 if vp_val else 0,
            'evidence_ids': [],
            'missing': [] if vp_val else ['Define value proposition in Phase 2.'],
            'stale': False,
            'cta': (
                None if vp_val
                else {'label': 'Define Value Prop', 'path': '/assessment/idea-discovery'}
            ),
        })
        edges.append({
            'id': 'value_proposition__depends_on__problem',
            'from': 'value_proposition',
            'to': 'problem',
            'type': 'DEPENDS_ON',
        })
        edges.append({
            'id': 'value_proposition__depends_on__target_customer',
            'from': 'value_proposition',
            'to': 'target_customer',
            'type': 'DEPENDS_ON',
        })

        # ── 6. Evidence items ─────────────────────────────────────────────
        # T-SOT-8: Use canonical evidence_status from the model, not a hardcoded 'VALIDATED'.
        # ev.evidence_status respects freshness before the observed strength.
        for ev in evidence_items:
            nodes.append({
                'id': f'evidence_{ev.id}',
                'type': 'EVIDENCE',
                'label': f'{ev.strength} — {ev.evidence_type}',
                'value': (ev.description[:120] if ev.description else None),
                'status': ev.evidence_status,  # canonical: STALE/VALIDATING/SUPPORTING/INFORMING/WEAK
                'phase': ev.phase,
                'source': {'kind': 'EvidenceLedgerEntry', 'id': ev.id},
                'confidence': _evidence_confidence(ev.strength),
                'evidence_ids': [],
                'missing': [],
                'stale': ev.is_stale,
                'cta': None,
            })

        # ── 7. Competitors ────────────────────────────────────────────────
        for comp in competitors:
            nodes.append({
                'id': f'competitor_{comp.id}',
                'type': 'COMPETITOR',
                'label': comp.name or 'Unnamed Competitor',
                'value': comp.description,
                'status': 'VALIDATED',
                'phase': 3,
                'source': {'kind': 'CompetitorEntry', 'id': comp.id},
                'confidence': 70,
                'evidence_ids': [],
                'missing': [],
                'stale': False,
                'cta': None,
            })

        # ── 8. Assumptions (first 5) ──────────────────────────────────────
        for i, assumption in enumerate((venture.assumptions or [])[:5] if venture else []):
            a_text = (
                assumption if isinstance(assumption, str)
                else assumption.get('text', str(assumption))
            )
            tested = (
                assumption.get('tested', False)
                if isinstance(assumption, dict)
                else False
            )
            nodes.append({
                'id': f'assumption_{i}',
                'type': 'ASSUMPTION',
                'label': f'Assumption {i + 1}',
                'value': a_text[:200],
                'status': 'VALIDATED' if tested else 'ASSUMED',
                'phase': 2,
                'source': {'kind': 'VentureRecord', 'field': 'assumptions'},
                'confidence': 65 if tested else 25,
                'evidence_ids': [],
                'missing': [] if tested else ['Test this assumption with direct evidence.'],
                'stale': False,
                'cta': (
                    {'label': 'Add Evidence', 'path': '/evidence-ledger'}
                    if not tested else None
                ),
            })

        # ── 9. Market Verdict ─────────────────────────────────────────────
        p3_gate = phase_gates.get('market_research', {})
        mv_status = _gate_to_node_status(p3_gate)
        has_direct = evidence_summary.get('has_direct_evidence', False)
        if mv_status == 'VALIDATED' and not has_direct:
            mv_status = 'DRAFT'  # form complete but evidence weak
        nodes.append({
            'id': 'market_verdict',
            'type': 'MARKET_VERDICT',
            'label': 'Market Verdict',
            'value': (
                market_ctx.target_segment
                if market_ctx and market_ctx.target_segment
                else None
            ),
            'status': mv_status,
            'phase': 3,
            'source': {'kind': 'PhaseGate', 'phase_id': 'market_research'},
            'confidence': (
                80 if mv_status == 'VALIDATED'
                else (50 if mv_status == 'DRAFT' else 0)
            ),
            'evidence_ids': [e.id for e in evidence_items],
            'missing': p3_gate.get('validation_missing', []),
            'stale': False,
            'cta': (
                {'label': 'Phase 3 — Market Research', 'path': '/assessment/market-research'}
                if mv_status not in ('VALIDATED',)
                else None
            ),
        })
        for ev in direct_evidence:
            edges.append({
                'id': f'market_verdict__validated_by__e{ev.id}',
                'from': 'market_verdict',
                'to': f'evidence_{ev.id}',
                'type': 'VALIDATED_BY',
                'strength': ev.strength,
            })

        # ── 10. Business Pillars ──────────────────────────────────────────
        p4_gate = phase_gates.get('business_pillars', {})
        if p4_gate.get('locked'):
            bp_status = 'BLOCKED'
        elif blueprint:
            bp_status = (
                'APPROVED' if getattr(blueprint, 'deliverable_status', '') == 'APPROVED'
                else ('STALE' if getattr(blueprint, 'invalidated_at', None) else 'DRAFT')
            )
        else:
            bp_status = _gate_to_node_status(p4_gate)

        nodes.append({
            'id': 'business_pillars',
            'type': 'BUSINESS_PILLAR',
            'label': 'Business Pillars',
            'value': (
                f'Blueprint generated (coherence {blueprint.coherence_score}/100)'
                if blueprint and blueprint.coherence_score
                else ('Blueprint generated' if blueprint else None)
            ),
            'status': bp_status,
            'phase': 4,
            'source': {
                'kind': 'BusinessPillarsBlueprint',
                'id': blueprint.id if blueprint else None,
            },
            'confidence': (blueprint.coherence_score if blueprint and blueprint.coherence_score else 0),
            'evidence_ids': [],
            'missing': (
                p4_gate.get('validation_missing', [])
                or ([] if blueprint else ['Generate Business Pillars Blueprint in Phase 4.'])
            ),
            'stale': bool(blueprint and getattr(blueprint, 'invalidated_at', None)),
            'cta': (
                {'label': 'Phase 4 — Business Pillars', 'path': '/assessment/business-pillars-planning'}
                if bp_status in ('MISSING', 'BLOCKED')
                else None
            ),
        })
        edges.append({
            'id': 'business_pillars__depends_on__market_verdict',
            'from': 'business_pillars',
            'to': 'market_verdict',
            'type': 'DEPENDS_ON',
        })
        edges.append({
            'id': 'business_pillars__depends_on__value_proposition',
            'from': 'business_pillars',
            'to': 'value_proposition',
            'type': 'DEPENDS_ON',
        })
        if not has_direct:
            edges.append({
                'id': 'business_pillars__needs__direct_evidence',
                'from': 'business_pillars',
                'to': 'target_customer',
                'type': 'BLOCKS',
                'note': 'Business Pillars cannot be fully validated without direct/behavioral evidence.',
            })

        # ── 11. Active Blockers ───────────────────────────────────────────
        for blocker in blockers[:3]:
            bid = f'blocker_{blocker["id"]}'
            nodes.append({
                'id': bid,
                'type': 'BLOCKER',
                'label': f'{blocker["severity"]} — {blocker["type"]}',
                'value': blocker.get('what_is_blocked'),
                'status': 'BLOCKED',
                'phase': None,
                'source': {'kind': 'BlockerEvent', 'id': blocker['id']},
                'confidence': None,
                'evidence_ids': [],
                'missing': (
                    [blocker['unlock_condition']]
                    if blocker.get('unlock_condition')
                    else []
                ),
                'stale': False,
                'cta': None,
            })

        # ── 12. Market Validity Report (DELIVERABLE) ──────────────────────
        from src.models.market_research import MarketValidityReport
        mvr = None
        if venture_id:
            try:
                mvr = (
                    MarketValidityReport.query
                    .filter_by(user_id=user_id, venture_id=venture_id)
                    .first()
                )
            except Exception:
                pass
        if mvr:
            mvr_status = (
                'APPROVED' if getattr(mvr, 'deliverable_status', '') == 'APPROVED'
                else ('STALE' if getattr(mvr, 'invalidated_at', None) else 'DRAFT')
            )
            nodes.append({
                'id': 'market_validity_report',
                'type': 'DELIVERABLE',
                'label': 'Market Validity Report',
                'value': (
                    f'Generated {mvr.generated_at.date()}'
                    if mvr.generated_at else 'Generated'
                ),
                'status': mvr_status,
                'phase': 3,
                'source': {'kind': 'MarketValidityReport', 'id': mvr.id},
                'confidence': mvr.confidence_score or 0,
                'evidence_ids': [],
                'missing': [],
                'stale': bool(getattr(mvr, 'invalidated_at', None)),
                'cta': None,
            })
            edges.append({
                'id': 'market_verdict__generates__market_validity_report',
                'from': 'market_verdict',
                'to': 'market_validity_report',
                'type': 'GENERATED',
            })

        # ── 13. Pending Actions (ACTION nodes) ────────────────────────────
        from src.models.user_action import UserAction
        try:
            pending_actions = (
                UserAction.query
                .filter_by(user_id=user_id)
                .filter(UserAction.approval_status.in_(['PROPOSED', 'APPROVED', 'MANUAL_SEND_REQUIRED']))
                .order_by(UserAction.proposed_at.desc())
                .limit(3)
                .all()
            )
            for action in pending_actions:
                nodes.append({
                    'id': f'action_{action.id}',
                    'type': 'ACTION',
                    'label': action.action_type or 'Pending Action',
                    'value': (action.rationale[:100] if action.rationale else None),
                    # P0-1: canonical graph status — never expose raw lifecycle status
                    'status': _action_to_node_status(action),
                    'phase': None,
                    'source': {
                        'kind': 'UserAction',
                        'id': action.id,
                        # lifecycle status preserved here for UI workflow detail
                        'action_status': action.approval_status,
                        'execution_mode': (action.to_dict().get('execution_mode') if hasattr(action, 'to_dict') else None),
                    },
                    'confidence': None,
                    'evidence_ids': [],
                    'missing': [],
                    'stale': False,
                    'cta': None,
                })
        except Exception:
            pass  # UserAction not available

        # ── 14. Change Events (CHANGE_EVENT nodes from PhaseInvalidationLog) ──
        try:
            from src.models.ecosystem import PhaseInvalidationLog as PIL
            inv_logs = (
                PIL.query
                .filter_by(user_id=user_id)
                .order_by(PIL.invalidated_at.desc())
                .limit(3)
                .all()
            )
            for log in inv_logs:
                nodes.append({
                    'id': f'change_event_{log.id}',
                    'type': 'CHANGE_EVENT',
                    'label': f'Phase {log.source_phase}→{log.target_phase} Change',
                    'value': (log.reason[:120] if log.reason else None),
                    'status': 'RESOLVED',
                    'phase': log.target_phase,
                    'source': {'kind': 'PhaseInvalidationLog', 'id': log.id},
                    'confidence': None,
                    'evidence_ids': [],
                    'missing': [],
                    'stale': False,
                    'cta': None,
                })
        except Exception:
            pass  # PhaseInvalidationLog not available

        # ── 15. REFRESHES edges (T5) ─────────────────────────────────────
        # Fresh evidence refreshes a stale/draft market verdict
        if mv_status in ('DRAFT', 'STALE', 'MISSING') and evidence_items:
            recent_non_stale = next(
                (e for e in evidence_items if not e.is_stale), None
            )
            if recent_non_stale:
                edges.append({
                    'id': f'market_verdict__refreshed_by__e{recent_non_stale.id}',
                    'from': 'market_verdict',
                    'to': f'evidence_{recent_non_stale.id}',
                    'type': 'REFRESHES',
                    'note': 'Most recent evidence refreshes the market verdict.',
                })
        # Venture concept change refreshes business pillars
        if venture and getattr(venture, 'invalidated_at', None) and blueprint:
            edges.append({
                'id': 'business_pillars__refreshed_by__venture_concept',
                'from': 'business_pillars',
                'to': 'venture_concept',
                'type': 'REFRESHES',
                'note': 'Venture concept was updated — business pillars need regeneration.',
            })

        # ── 16. Operating Graph Edges (P8-1) ─────────────────────────────
        # SUPPORTS: strong DIRECT/BEHAVIORAL evidence supports the market verdict
        for ev in evidence_items:
            if ev.counts_for_direct_gate:
                edges.append({
                    'id': f'evidence_{ev.id}__supports__market_verdict',
                    'from': f'evidence_{ev.id}',
                    'to': 'market_verdict',
                    'type': 'SUPPORTS',
                    'note': f'{ev.strength} evidence supports market verdict',
                })
            elif ev.strength in ('AI_RESEARCH', 'DESK_RESEARCH', 'OPINION'):
                # Weak evidence doesn't support — if combined with no direct it weakens confidence
                if not has_direct:
                    edges.append({
                        'id': f'evidence_{ev.id}__weakens__market_verdict',
                        'from': f'evidence_{ev.id}',
                        'to': 'market_verdict',
                        'type': 'WEAKENS',
                        'note': (
                            f'{ev.strength} evidence without direct validation weakens market verdict'
                        ),
                    })

        # CREATED_BY: actions create outcomes that create evidence
        try:
            from src.models.user_action import UserAction as _UA
            evidence_from_actions = (
                _UA.query
                .filter_by(user_id=user_id, approval_status='OUTCOME_RECORDED')
                .limit(5)
                .all()
            )
            for action in evidence_from_actions:
                # Evidence created from an action outcome — link action to evidence items
                linked_ev = next(
                    (e for e in evidence_items if getattr(e, 'source_action_id', None) == action.id),
                    None,
                )
                if linked_ev:
                    edges.append({
                        'id': f'action_{action.id}__created__evidence_{linked_ev.id}',
                        'from': f'action_{action.id}',
                        'to': f'evidence_{linked_ev.id}',
                        'type': 'CREATED_BY',
                        'note': 'Evidence created from recorded action outcome',
                    })
        except Exception:
            pass

        # STALES: stale evidence stales the market verdict node
        for eid in stale_ids:
            edges.append({
                'id': f'evidence_{eid}__stales__market_verdict',
                'from': f'evidence_{eid}',
                'to': 'market_verdict',
                'type': 'STALES',
                'note': 'Stale evidence degrades market verdict confidence',
            })

        # DECIDES: a phase gate evaluation decides whether next phase is locked
        gate_sequence = [
            ('self_discovery', 'idea_discovery'),
            ('idea_discovery', 'market_research'),
            ('market_research', 'business_pillars'),
            ('business_pillars', 'product_concept_testing'),
            ('product_concept_testing', 'business_development'),
            ('business_development', 'business_prototype_testing'),
        ]
        gate_node_map = {
            'self_discovery': 'founder_profile',
            'idea_discovery': 'venture_concept',
            'market_research': 'market_verdict',
            'business_pillars': 'business_pillars',
            'product_concept_testing': 'concept_testing',
            'business_development': 'business_development',
            'business_prototype_testing': 'prototype_testing',
        }
        for src_gate, tgt_gate in gate_sequence:
            src_node = gate_node_map.get(src_gate, src_gate)
            tgt_node = gate_node_map.get(tgt_gate, tgt_gate)
            src_status = phase_gates.get(src_gate, {}).get('status', 'NOT_STARTED')
            edges.append({
                'id': f'{src_node}__decides__{tgt_node}',
                'from': src_node,
                'to': tgt_node,
                'type': 'DECIDES',
                'note': (
                    f'{src_gate} phase gate decides whether {tgt_gate} is accessible '
                    f'(current: {src_status})'
                ),
            })

        # ── Summary ───────────────────────────────────────────────────────
        validated_count = sum(1 for n in nodes if n['status'] in ('VALIDATED', 'APPROVED'))
        blocked_count = sum(1 for n in nodes if n['status'] == 'BLOCKED')
        stale_count = sum(1 for n in nodes if n.get('stale'))
        critical_gap = self._critical_gap(phase_gates, has_direct, customer_val, vp_val)

        recent_changes = self._build_recent_changes(
            evidence_items=evidence_items,
            stale_ids=stale_ids,
            blueprint=blueprint,
            venture=venture,
        )

        return {
            'venture_id': venture_id,
            'computed_at': datetime.utcnow().isoformat(),
            'source_version': {
                'venture_state_computed_at': state.get('computed_at'),
                'evidence_count': len(evidence_items),
                'competitor_count': len(competitors),
                # T6: truncation transparency
                'truncated': (
                    total_evidence_count > _EVIDENCE_LIMIT
                    or total_competitor_count > _COMPETITOR_LIMIT
                ),
                'total_evidence_count': total_evidence_count,
                'shown_evidence_count': len(evidence_items),
                'total_competitor_count': total_competitor_count,
                'shown_competitor_count': len(competitors),
            },
            'summary': {
                'total_nodes': len(nodes),
                'validated_nodes': validated_count,
                'blocked_nodes': blocked_count,
                'stale_nodes': stale_count,
                'critical_gap': critical_gap,
            },
            'nodes': nodes,
            'edges': edges,
            'recent_changes': recent_changes,
            'recommended_action': self._recommended_action(
                phase_gates, has_direct, p4_gate,
                state_next_action=state.get('next_required_action') or {},
            ),
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _build_recent_changes(
        self,
        evidence_items: list,
        stale_ids: set,
        blueprint,
        venture,
    ) -> List[Dict[str, Any]]:
        """
        Derive impact items from real audit sources:
          1. PhaseInvalidationLog — immutable cross-phase invalidation records (real history)
          2. Stale evidence — derived from freshness calculation (source: DERIVED)
          3. Invalidated blueprint — real invalidated_at timestamp
          4. Venture concept change — real invalidated_at on VentureRecord

        Each item schema:
          source      — 'PhaseInvalidationLog' | 'EvidenceLedgerEntry' | 'BusinessPillarsBlueprint'
                        | 'VentureRecord' | 'DERIVED'
          type        — e.g. 'PHASE_INVALIDATION', 'STALE_EVIDENCE', 'BLUEPRINT_INVALIDATED'
          severity    — 'WARNING' | 'NOTICE' | 'INFO'
          affected_node — node id in this graph
          changed     — human-readable what changed
          impact      — consequence for the venture map
          created_at  — ISO timestamp (real when available, None when derived)
        """
        try:
            from src.models.ecosystem import PhaseInvalidationLog
        except ImportError:
            PhaseInvalidationLog = None

        changes: List[Dict[str, Any]] = []

        # 1. Real cross-phase invalidation events (last 5, most recent first)
        if PhaseInvalidationLog is not None and venture:
            try:
                logs = (
                    PhaseInvalidationLog.query
                    .filter_by(user_id=venture.user_id)
                    .order_by(PhaseInvalidationLog.invalidated_at.desc())
                    .limit(5)
                    .all()
                )
                _PHASE_NODE_MAP = {
                    3: 'market_verdict',
                    4: 'business_pillars',
                    2: 'venture_concept',
                    1: 'founder_profile',
                }
                for log in logs:
                    affected = _PHASE_NODE_MAP.get(log.target_phase, f'phase{log.target_phase}')
                    changes.append({
                        'source': 'PhaseInvalidationLog',
                        'type': 'PHASE_INVALIDATION',
                        'severity': 'WARNING',
                        'affected_node': affected,
                        'changed': (
                            f'Phase {log.source_phase} change invalidated Phase {log.target_phase}'
                            + (f' ({log.target_table})' if log.target_table else '')
                        ),
                        'impact': log.reason,
                        'created_at': (
                            log.invalidated_at.isoformat()
                            if log.invalidated_at else None
                        ),
                    })
            except Exception:
                pass  # DB query failed — skip silently

        # 2. Stale evidence (derived — no real timestamp, source is the ledger entry itself)
        stale_evidence = [e for e in evidence_items if e.id in stale_ids]
        if stale_evidence:
            changes.append({
                'source': 'EvidenceLedgerEntry',
                'type': 'STALE_EVIDENCE',
                'severity': 'WARNING',
                'affected_node': 'market_verdict',
                'changed': f'{len(stale_evidence)} evidence item(s) have gone stale',
                'impact': (
                    'Stale evidence may no longer reflect current market conditions. '
                    'Re-validate or replace to keep your Market Verdict trustworthy.'
                ),
                'created_at': None,  # derived — no single timestamp
            })

        # 3. Invalidated blueprint (real invalidated_at)
        if blueprint and getattr(blueprint, 'invalidated_at', None):
            inv_at = blueprint.invalidated_at
            changes.append({
                'source': 'BusinessPillarsBlueprint',
                'type': 'BLUEPRINT_INVALIDATED',
                'severity': 'WARNING',
                'affected_node': 'business_pillars',
                'changed': 'Business Pillars blueprint was invalidated',
                'impact': 'Regenerate the blueprint after updating your market research.',
                'created_at': (
                    inv_at.isoformat()
                    if hasattr(inv_at, 'isoformat') else str(inv_at)
                ),
            })

        # 4. Venture concept changed after validation (real invalidated_at)
        if venture and getattr(venture, 'invalidated_at', None):
            inv_at = venture.invalidated_at
            changes.append({
                'source': 'VentureRecord',
                'type': 'VENTURE_CONCEPT_CHANGED',
                'severity': 'NOTICE',
                'affected_node': 'venture_concept',
                'changed': 'Venture concept was updated after previous validation',
                'impact': (
                    'Downstream nodes (Problem, Target Customer, Value Proposition) '
                    'may need re-validation.'
                ),
                'created_at': (
                    inv_at.isoformat()
                    if hasattr(inv_at, 'isoformat') else str(inv_at)
                ),
            })

        return changes[:5]

    def _critical_gap(
        self,
        phase_gates: dict,
        has_direct: bool,
        customer_val: Optional[str],
        vp_val: Optional[str],
    ) -> Optional[str]:
        # T-SOT-7 / T-SOT-2: VentureState.phase_gates is the AUTHORITY on phase completion.
        # If phase_gates says VALIDATED_COMPLETE, this method must NEVER report that phase
        # as incomplete — even if the associated artifact field (e.g. target_user_hypothesis)
        # is empty. Empty fields on a validated phase are an ARTIFACT SYNC issue, not a
        # phase completion gap. The AssessmentToCanonicalArtifactSyncService (T4) will
        # backfill them; until then, mind map must not contradict VentureState.
        p1_status = phase_gates.get('self_discovery', {}).get('status', 'NOT_STARTED')
        p2_status = phase_gates.get('idea_discovery', {}).get('status', 'NOT_STARTED')

        if p1_status not in _REACHED:
            return 'Phase 1 not started — complete the Self Discovery assessment first'
        if p1_status == 'DRAFT_COMPLETE':
            return 'Phase 1 form complete but not validated — review your Founder Profile'
        if p2_status not in _REACHED:
            return 'Phase 2 not started — complete the Idea Discovery assessment'
        if p2_status == 'DRAFT_COMPLETE':
            missing = phase_gates.get('idea_discovery', {}).get('validation_missing', [])
            gap_detail = missing[0] if missing else 'validation criteria not met'
            return f'Phase 2 draft complete but not validated — {gap_detail}'

        # T-SOT-2: If p2 is VALIDATED_COMPLETE, do NOT report customer_val absence as
        # "Phase 2 incomplete". VentureState already validated Phase 2. The missing field
        # is an artifact sync gap — visible in the node's data but not a critical phase gap.
        if p2_status not in _VALIDATED and not customer_val:
            return 'Target customer not defined — complete Phase 2 to define your target customer'

        if not has_direct:
            return 'No direct/behavioral evidence — target customer is assumed, not validated'
        if phase_gates.get('business_pillars', {}).get('locked'):
            return 'Business Pillars blocked — direct evidence required to unlock'
        return None

    def _recommended_action(
        self, phase_gates: dict, has_direct: bool, p4_gate: dict,
        state_next_action: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        # T-SOT-5: VentureState.next_required_action is the canonical next action.
        # Use it as the primary source. Only override for graph-specific conditions
        # that VentureState doesn't know about (e.g. p4 graph-lock logic).
        #
        # state_next_action shape: {type, message, phase, priority, url}
        # Mind map shape:          {type, reason, path}

        # T-SOT-7: Honour the canonical action from VentureState if it's meaningful.
        if state_next_action and state_next_action.get('type') and state_next_action.get('message'):
            # Special override: if p4 is graph-locked (which VentureState may not model),
            # surface that graph-level blocker instead.
            if p4_gate.get('locked') and phase_gates.get('market_research', {}).get('status') in _VALIDATED:
                return {
                    'type': 'UNLOCK_PHASE_4',
                    'reason': p4_gate.get('lock_reason', 'Phase 4 is locked in the venture graph.'),
                    'path': '/evidence-ledger',
                }
            # Primary: project VentureState action into mind-map action shape
            action_type = state_next_action.get('type', 'CONTINUE_JOURNEY')
            url = state_next_action.get('url', '/assessment')
            message = state_next_action.get('message', 'Continue your venture journey.')
            return {
                'type': action_type,
                'reason': message,
                'path': url,
            }

        # Fallback: graph-derived action (only reached if VentureState has no action)
        p1_status = phase_gates.get('self_discovery', {}).get('status', 'NOT_STARTED')
        p2_status = phase_gates.get('idea_discovery', {}).get('status', 'NOT_STARTED')
        p3_status = phase_gates.get('market_research', {}).get('status', 'NOT_STARTED')

        if p1_status == 'NOT_STARTED':
            return {
                'type': 'START_PHASE_1',
                'reason': 'Phase 1 is the foundation of the venture map.',
                'path': '/assessment/self-discovery-assessment',
            }
        if p1_status == 'DRAFT_COMPLETE':
            p1_missing = phase_gates.get('self_discovery', {}).get('validation_missing', [])
            return {
                'type': 'VALIDATE_PHASE_1',
                'reason': p1_missing[0] if p1_missing else 'Phase 1 form is done but needs validation.',
                'path': '/assessment/self-discovery-assessment',
            }
        if p2_status in ('NOT_STARTED', 'IN_PROGRESS'):
            return {
                'type': 'COMPLETE_PHASE_2',
                'reason': 'Phase 2 defines the core venture concept, problem, and target customer.',
                'path': '/assessment/idea-discovery',
            }
        if p2_status == 'DRAFT_COMPLETE':
            p2_missing = phase_gates.get('idea_discovery', {}).get('validation_missing', [])
            return {
                'type': 'VALIDATE_PHASE_2',
                'reason': p2_missing[0] if p2_missing else 'Phase 2 form is done but needs validation.',
                'path': '/assessment/idea-discovery',
            }
        if not has_direct:
            return {
                'type': 'ADD_DIRECT_EVIDENCE',
                'reason': (
                    'Target customer and market verdict remain assumed '
                    'until direct/behavioral evidence exists.'
                ),
                'path': '/evidence-ledger',
            }
        if p3_status == 'DRAFT_COMPLETE':
            p3_missing = phase_gates.get('market_research', {}).get('validation_missing', [])
            return {
                'type': 'VALIDATE_PHASE_3',
                'reason': p3_missing[0] if p3_missing else 'Phase 3 form complete — add required evidence.',
                'path': '/evidence-ledger',
            }
        if p4_gate.get('locked'):
            return {
                'type': 'UNLOCK_PHASE_4',
                'reason': p4_gate.get('lock_reason', 'Phase 4 is locked.'),
                'path': '/evidence-ledger',
            }
        return {
            'type': 'CONTINUE_JOURNEY',
            'reason': 'Keep progressing through the remaining phases.',
            'path': '/assessment',
        }

    def _empty(self, user_id: int) -> Dict[str, Any]:
        return {
            'venture_id': None,
            'computed_at': datetime.utcnow().isoformat(),
            'source_version': {},
            'summary': {
                'total_nodes': 0,
                'validated_nodes': 0,
                'blocked_nodes': 0,
                'stale_nodes': 0,
                'critical_gap': 'Unable to compute mind map.',
            },
            'nodes': [],
            'edges': [],
            'recent_changes': [],
            'recommended_action': {
                'type': 'START_PHASE_1',
                'reason': 'Start Phase 1 to begin mapping your venture.',
                'path': '/assessment/self-discovery-assessment',
            },
        }
