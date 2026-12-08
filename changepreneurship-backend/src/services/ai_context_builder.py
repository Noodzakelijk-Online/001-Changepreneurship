"""
AI Context Builder — Sprint S7-1
==================================
Structured AI input contract.

Every AI generation must receive:
  - VentureState (phase gates, blockers, evidence summary)
  - EvidenceLedger summary (types, strengths, counts)
  - Action history context
  - Source version (for cache-busting and labeling)

AI output MUST NOT:
  - Mark a phase as validated
  - Remove a hard blocker
  - Create evidence without a user/action outcome
  - Claim external execution happened

AI output MUST label:
  - fact (from canonical DB records)
  - assumption (AI inference, not confirmed)
  - missing_evidence (gaps identified from ledger)
  - recommendation (AI guidance, not truth)
  - draft (generated text, requires user approval)

AI output MUST cite:
  - evidence_ids that support claims
  - deliverable_ids referenced
  - action_ids referenced
  - or "no_evidence_found" when no data supports a claim

This module provides:
  - build_venture_context(user_id) → structured dict for any AI prompt
  - format_context_for_prompt(ctx) → string to inject into system/user prompt
  - label_ai_output(raw_text) → returns output with mandatory governance labels
"""
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# Maximum items to include in AI context (prevent token bloat)
_MAX_EVIDENCE_ITEMS  = 10
_MAX_ACTIONS_HISTORY = 5
_MAX_RISK_ITEMS      = 5


class SensitiveDataConsentRequired(PermissionError):
    """Founder context must not be read until sensitive-data consent is active."""


class AIContextBuilder:
    """
    Builds structured canonical context for AI generation.

    The context includes founder operating signals and user-authored evidence
    descriptions, which may be sensitive. Enforce SENSITIVE_DATA consent here
    as well as at provider routes so future internal callers cannot bypass it.
    """

    def build_venture_context(self, user_id: int) -> dict:
        """
        Build the full structured context dict for user_id.

        Returns:
          {
            source_version:  str (hash of inputs for cache/labeling),
            venture_state:   { phase_gates, evidence_summary, blockers, next_action },
            evidence:        { total, validated, direct_behavioral, items[10] },
            actions:         { recent[5] },
            vos:             { assumptions, risks, decisions (counts) },
            governance:      { disclaimer, rules },
            generated_at:    ISO,
          }
        """
        from src.models.data_consent_log import (
            CATEGORY_SENSITIVE,
            get_user_consent_status,
        )

        consent = get_user_consent_status(user_id, for_update=True)
        if not consent.get(CATEGORY_SENSITIVE, False):
            raise SensitiveDataConsentRequired(
                'SENSITIVE_DATA consent is required before reading founder AI context'
            )

        ctx = {
            'source_version':         None,
            'venture_state':          self._get_venture_state(user_id),
            'evidence':               self._get_evidence(user_id),
            'actions':                self._get_action_history(user_id),
            'vos':                    self._get_vos_summary(user_id),
            'venture_tree_knowledge': self._get_venture_tree_knowledge(user_id),
            'knowledge_graph':        self._get_knowledge_graph_slice(user_id),
            'governance':             _GOVERNANCE_RULES,
            'generated_at':           datetime.now(timezone.utc).isoformat(),
        }

        # Derive source version from state
        try:
            sv = ctx['venture_state'].get('source_version', {})
            ctx['source_version'] = sv.get('inputs_hash') if isinstance(sv, dict) else str(sv)
        except Exception:
            pass

        return ctx

    def format_context_for_prompt(self, ctx: dict) -> str:
        """
        Convert context dict to a compact, AI-readable prompt section.
        Inject this into the system prompt before any AI generation.
        """
        lines = [
            '=== VENTURE OPERATING CONTEXT (canonical — do not override) ===',
            '',
        ]

        # Phase gates
        phase_gates = ctx.get('venture_state', {}).get('phase_gates', {})
        if phase_gates:
            lines.append('PHASE GATE STATUS:')
            for key, gate in phase_gates.items():
                status = gate.get('status', 'UNKNOWN')
                lines.append(f'  {key}: {status}')
            lines.append('')

        # Blockers
        blockers = ctx.get('venture_state', {}).get('blockers', [])
        if blockers:
            lines.append('HARD BLOCKERS (cannot be removed by AI):')
            for b in blockers:
                lines.append(f'  • {b}')
            lines.append('')

        # Evidence summary
        ev = ctx.get('evidence', {})
        lines.append('EVIDENCE LEDGER SUMMARY:')
        lines.append(f'  Total evidence items: {ev.get("total", 0)}')
        lines.append(f'  Validated: {ev.get("validated", 0)}')
        lines.append(f'  Direct/Behavioral: {ev.get("direct_behavioral", 0)}')
        if ev.get('items'):
            lines.append('  Recent evidence (max 10):')
            for item in ev.get('items', [])[:_MAX_EVIDENCE_ITEMS]:
                lines.append(
                    f'    [id:{item.get("id")}] {item.get("strength","?")} — '
                    f'{item.get("description","")[:80]}'
                )
        lines.append('')

        # VOS summary
        vos = ctx.get('vos', {})
        if vos:
            lines.append('VOS OPERATING RECORDS:')
            lines.append(f'  Assumptions untested: {vos.get("assumptions_untested", 0)}')
            lines.append(f'  Assumptions validated: {vos.get("assumptions_validated", 0)}')
            lines.append(f'  Open risks (critical): {vos.get("risks_open_critical", 0)}')
            lines.append(f'  Open decisions: {vos.get("decisions_open", 0)}')
            lines.append('')

        # Next required action from venture state
        next_action = ctx.get('venture_state', {}).get('next_required_action', {})
        if next_action:
            lines.append('NEXT REQUIRED ACTION (from VentureState — not AI opinion):')
            lines.append(f'  Type: {next_action.get("type") or next_action.get("action_type") or "?"}')
            lines.append(f'  Label: {next_action.get("title") or next_action.get("label") or next_action.get("message") or "?"}')
            lines.append(f'  Phase: {next_action.get("phase_id", "?")}')
            lines.append('')

        # Founder matrix modifiers from venture state
        founder_matrix = ctx.get('venture_state', {}).get('founder_matrix', {}) or {}
        if founder_matrix:
            lines.append('FOUNDER OPERATING MATRIX (from VentureState — routing constraint):')
            lines.append(f'  Primary overlay: {founder_matrix.get("primary_overlay", "unknown")}')
            lines.append(f'  Support style: {founder_matrix.get("support_style", "standard")}')
            if founder_matrix.get('routing_modifiers'):
                lines.append(f'  Routing modifiers: {", ".join(founder_matrix.get("routing_modifiers", []))}')
            if founder_matrix.get('safety_modifiers'):
                lines.append(f'  Safety modifiers: {", ".join(founder_matrix.get("safety_modifiers", []))}')
            lines.append('')

        # Canonical do-not-do warnings
        not_ready_for = ctx.get('venture_state', {}).get('not_ready_for', []) or []
        if not_ready_for:
            lines.append('CANONICAL DO-NOT-DO WARNINGS (from VentureState — do not override):')
            for warning in not_ready_for[:_MAX_RISK_ITEMS]:
                lines.append(
                    f'  {warning.get("code", "UNKNOWN")}: {warning.get("reason", "")} '
                    f'Cleared by: {warning.get("cleared_by", "")}'
                )
            lines.append('')

        # Venture Master Tree & Playbook Knowledge (bounded <= 2500 chars)
        vtk = ctx.get('venture_tree_knowledge') or {}
        if vtk:
            kb_lines = [
                'VENTURE MASTER TREE & PLAYBOOK KNOWLEDGE:',
                f"  Entry route: {vtk.get('entry_route', 'new_venture')} | "
                f"Safety tier: {vtk.get('safety_tier', 'N1')} | "
                f"Track A: {vtk.get('founder_completion_pct', 0)}% | "
                f"Track B: {vtk.get('business_completion_pct', 0)}%",
            ]
            if vtk.get('business_types'):
                kb_lines.append(f"  Business types: {', '.join(vtk['business_types'][:4])}")
            for warn in (vtk.get('top_failure_warnings') or [])[:4]:
                kb_lines.append(
                    f"  Warning [{warn.get('severity', '').upper()} @ {warn.get('node_id')}]: "
                    f"{warn.get('title')} — {warn.get('advice')}"
                )
            for pb in (vtk.get('relevant_playbooks') or [])[:3]:
                pats = '; '.join(pb.get('patterns', [])[:2])
                kb_lines.append(f"  Playbook {pb.get('node_id')}: {pats}")
                if pb.get('formulas'):
                    kb_lines.append(f"    Formulas: {'; '.join(pb['formulas'][:2])}")
            obp = vtk.get('online_blueprint_progress') or {}
            if obp:
                kb_lines.append(
                    f"  Online Launch Blueprint: {obp.get('current_step_id', 'OB-01')} "
                    f"({obp.get('current_step_title', '')}) | "
                    f"Steps: {obp.get('completed_steps', 0)}/{obp.get('total_steps', 10)} | "
                    f"Checks: {obp.get('completed_checks', 0)}/{obp.get('total_checks', 0)}"
                )
                if obp.get('next_unchecked_items'):
                    kb_lines.append(
                        f"    Next Online Gates: {'; '.join(obp['next_unchecked_items'][:3])}"
                    )
                if obp.get('active_step_formulas'):
                    kb_lines.append(
                        f"    Online Formulas: {'; '.join(obp['active_step_formulas'][:2])}"
                    )
            kb_block = '\n'.join(kb_lines)[:2500]
            lines.append(kb_block)
            lines.append('')

        # Canonical Knowledge & Propagation Graph (X -> Y -> Z, live formulas & drift)
        kg = ctx.get('knowledge_graph') or {}
        if kg:
            kg_lines = [
                f"KNOWLEDGE GRAPH (X->Y->Z v{kg.get('version', '3.0')} | "
                f"Populated facts: {kg.get('populated_facts_count', 0)}/{kg.get('total_facts_count', 0)}):",
            ]
            for af in (kg.get('active_facts') or [])[:6]:
                kg_lines.append(f"  Fact {af.get('id')} ({af.get('title')}): {af.get('summary')} -> {af.get('downstream_count', 0)} consumers")
            for fx in (kg.get('computed_formulas') or [])[:4]:
                kg_lines.append(f"  Formula [{fx.get('severity', 'info').upper()}] {fx.get('title')}: {fx.get('result')}")
            for con in (kg.get('cross_phase_contradictions') or [])[:3]:
                kg_lines.append(f"  Contradiction [{con.get('severity', 'warning').upper()}]: {con.get('title')}")
            for st in (kg.get('stale_nodes') or [])[:4]:
                kg_lines.append(f"  Stale Review Needed @ {st.get('node_id')}: {st.get('reason')}")
            lines.append('\n'.join(kg_lines)[:2500])
            lines.append('')

        # Operating model & Governance
        lines.append('AI EXECUTION MODEL (mandatory):')
        lines.append(f'  - {_GOVERNANCE_RULES["operating_model"]}')
        lines.append('')
        lines.append('AI GOVERNANCE RULES (mandatory — apply to all output):')
        for rule in _GOVERNANCE_RULES['rules']:
            lines.append(f'  - {rule}')
        lines.append('')
        lines.append(f'Source version: {ctx.get("source_version", "unknown")}')
        lines.append(f'Context generated: {ctx.get("generated_at", "")}')
        lines.append('=== END VENTURE CONTEXT ===')

        return '\n'.join(lines)

    def label_ai_output(self, raw_output: dict, ctx: dict) -> dict:
        """
        Wrap AI-generated output with mandatory governance envelope.
        This ensures every AI response is labeled as AI interpretation, not truth.
        """
        return {
            'ai_output': raw_output,
            'governance': {
                'label': 'AI_INTERPRETATION',
                'disclaimer': _GOVERNANCE_RULES['disclaimer'],
                'cannot_override': _GOVERNANCE_RULES['cannot_override'],
                'source_version': ctx.get('source_version'),
                'evidence_count': ctx.get('evidence', {}).get('total', 0),
                'blockers_remain': bool(ctx.get('venture_state', {}).get('blockers')),
                'not_ready_for_count': len(ctx.get('venture_state', {}).get('not_ready_for', []) or []),
                'founder_matrix': {
                    'primary_overlay': (
                        ctx.get('venture_state', {}).get('founder_matrix', {}) or {}
                    ).get('primary_overlay'),
                    'routing_modifiers': (
                        ctx.get('venture_state', {}).get('founder_matrix', {}) or {}
                    ).get('routing_modifiers', []),
                    'safety_modifiers': (
                        ctx.get('venture_state', {}).get('founder_matrix', {}) or {}
                    ).get('safety_modifiers', []),
                },
                'generated_at': ctx.get('generated_at'),
            },
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_venture_tree_knowledge(self, user_id: int) -> dict:
        try:
            from src.services.venture_tree_engine import VentureTreeEngine
            return VentureTreeEngine().build_ai_knowledge_slice(user_id)
        except Exception:
            logger.warning('[AIContext] could not load VentureTreeKnowledge for user_id=%d', user_id)
            return {}

    def _get_knowledge_graph_slice(self, user_id: int) -> dict:
        try:
            from src.services.knowledge_graph_engine import KnowledgeGraphEngine
            return KnowledgeGraphEngine().build_ai_graph_slice(user_id)
        except Exception:
            logger.warning('[AIContext] could not load KnowledgeGraph slice for user_id=%d', user_id)
            return {}

    def _get_venture_state(self, user_id: int) -> dict:
        try:
            from src.services.venture_state_service import VentureStateService
            state = VentureStateService().get_or_compute(user_id)
            # Return compact subset — not the full blob
            return {
                'source_version':      state.get('source_version', {}),
                'phase_gates':         state.get('phase_gates', {}),
                'evidence_summary':    state.get('evidence_summary', {}),
                'blockers':            state.get('blockers', []),
                'not_ready_for':       state.get('not_ready_for', []),
                'founder_matrix':      state.get('founder_matrix', {}),
                'next_required_action': state.get('next_required_action', {}),
                'current_phase':       state.get('current_phase'),
            }
        except Exception:
            logger.warning('[AIContext] could not load VentureState for user_id=%d', user_id)
            return {}

    def _get_evidence(self, user_id: int) -> dict:
        try:
            from src.models.ecosystem import EvidenceLedgerEntry
            all_items = EvidenceLedgerEntry.query.filter_by(user_id=user_id).order_by(
                EvidenceLedgerEntry.id.desc()
            ).limit(50).all()

            validated = [e for e in all_items if getattr(e, 'validated', False)]
            direct_beh = [
                e for e in all_items
                if (e.strength or '').upper() in ('DIRECT', 'BEHAVIORAL')
            ]
            return {
                'total':            len(all_items),
                'validated':        len(validated),
                'direct_behavioral': len(direct_beh),
                'items': [
                    {
                        'id':          e.id,
                        'strength':    e.strength,
                        'description': (e.description or '')[:100],
                        'collected_at': str(e.collected_at) if e.collected_at else None,
                    }
                    for e in all_items[:_MAX_EVIDENCE_ITEMS]
                ],
            }
        except Exception:
            logger.warning('[AIContext] could not load evidence for user_id=%d', user_id)
            return {'total': 0, 'validated': 0, 'direct_behavioral': 0, 'items': []}

    def _get_action_history(self, user_id: int) -> dict:
        try:
            from src.models.user_action import UserAction
            actions = UserAction.query.filter_by(user_id=user_id).order_by(
                UserAction.id.desc()
            ).limit(_MAX_ACTIONS_HISTORY).all()
            return {
                'recent': [
                    {
                        'id':          a.id,
                        'action_type': a.action_type,
                        'status':      a.approval_status,
                        'outcome_type': getattr(a, 'outcome_type', None),
                    }
                    for a in actions
                ],
            }
        except Exception:
            return {'recent': []}

    def _get_vos_summary(self, user_id: int) -> dict:
        try:
            from src.models.ecosystem import EvidenceLedgerEntry
            from src.models.vos_records import (
                AssumptionRecord, RiskRecord, DecisionRecord
            )
            from src.services.assumption_tracker import (
                evidence_supports_validation,
            )
            assumptions = AssumptionRecord.query.filter_by(user_id=user_id).all()
            linked_ids = {
                evidence_id
                for assumption in assumptions
                for evidence_id in (assumption.evidence_ids or [])
                if isinstance(evidence_id, int)
                and not isinstance(evidence_id, bool)
                and evidence_id > 0
            }
            evidence_by_id = {}
            if linked_ids:
                evidence_by_id = {
                    entry.id: entry
                    for entry in EvidenceLedgerEntry.query.filter(
                        EvidenceLedgerEntry.user_id == user_id,
                        EvidenceLedgerEntry.id.in_(linked_ids),
                    ).all()
                }

            def has_validating_evidence(assumption) -> bool:
                if assumption.status != 'VALIDATED':
                    return False
                entries = [
                    evidence_by_id[evidence_id]
                    for evidence_id in (assumption.evidence_ids or [])
                    if evidence_id in evidence_by_id
                    and evidence_by_id[evidence_id].venture_id in (
                        None,
                        assumption.venture_id,
                    )
                ]
                return evidence_supports_validation(entries)

            risks       = RiskRecord.query.filter_by(user_id=user_id, status='OPEN').all()
            decisions   = DecisionRecord.query.filter_by(user_id=user_id, status='OPEN').all()
            return {
                'assumptions_total':     len(assumptions),
                'assumptions_untested':  sum(1 for a in assumptions if a.status == 'UNTESTED'),
                'assumptions_validated': sum(
                    1 for assumption in assumptions
                    if has_validating_evidence(assumption)
                ),
                'assumptions_invalidated': sum(1 for a in assumptions if a.status == 'INVALIDATED'),
                'risks_open':            len(risks),
                'risks_open_critical':   sum(1 for r in risks if r.severity >= 4),
                'decisions_open':        len(decisions),
            }
        except Exception:
            return {}


# ---------------------------------------------------------------------------
# Governance constants — injected into every AI output
# ---------------------------------------------------------------------------
_GOVERNANCE_RULES = {
    'operating_model': (
        'AI performs the heavy lifting (research synthesis, structuring, drafting plans, '
        'modeling numbers, and preparing next-step deliverables) while keeping the founder '
        'in the loop for top-level direction, personal boundaries, and strategic approvals — '
        'because the business is built for the founder.'
    ),
    'disclaimer': (
        'This output was generated by AI and is an interpretation only. '
        'It does not replace canonical VentureState, Evidence Ledger, or Phase Gate decisions. '
        'All validation, blocking, and unlocking decisions are made deterministically by the system.'
    ),
    'cannot_override': [
        'phase gate status',
        'hard blockers',
        'evidence ledger records',
        'venture state source of truth',
        'user approval decisions',
    ],
    'rules': [
        'AI cannot mark a phase as validated.',
        'AI cannot remove a hard blocker.',
        'AI cannot create evidence without a user action or outcome.',
        'AI cannot claim an external action was executed without system confirmation.',
        'AI output is labeled as INTERPRETATION, not product truth.',
        'All AI claims must cite evidence_ids, deliverable_ids, or state "no_evidence_found".',
        'Missing evidence remains missing after AI recommendation.',
    ],
}


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------
ai_context_builder = AIContextBuilder()
