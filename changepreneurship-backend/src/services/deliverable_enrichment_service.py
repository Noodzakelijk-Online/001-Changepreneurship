"""
Deliverable Enrichment Service — S2-1
========================================
CEO Section 5: "Every phase must produce concrete deliverables, not only summaries."

Enriches each phase deliverable with the full CEO contract fields:
  - confidence: LOW | MODERATE | HIGH
  - evidence_basis: list of evidence descriptions
  - blocked_by: list of active blockers
  - what_was_learned: key insights per phase
  - what_was_created: concrete artifacts produced
  - what_not_to_do_yet: gated actions not yet unlocked
  - next_actions: recommended actions based on deliverable state
  - editable_sections: sections user can edit/revise
  - export_options: available export formats
"""
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ── Status vocabulary (CEO Section 5) ────────────────────────────────────────
CANONICAL_DELIVERABLE_STATUSES = frozenset({
    'SPECULATIVE',
    'DRAFT',
    'CURRENT',
    'NEEDS_REVIEW',
    'OUTDATED',
    'APPROVED',
    'EXTERNAL_READY',
    'BLOCKED',
    'SUPERSEDED',
    'ARCHIVED',
})

_STATUS_VOCAB = {
    'MISSING':       'SPECULATIVE',   # no deliverable generated yet
    'INTERNAL':      'SPECULATIVE',   # alias for MISSING
    'DRAFT':         'DRAFT',
    'CURRENT':       'CURRENT',
    'NEEDS_REVIEW':  'NEEDS_REVIEW',
    'OUTDATED':      'OUTDATED',
    'APPROVED':      'APPROVED',
    'EXTERNAL_READY':'EXTERNAL_READY',
    'SPECULATIVE':   'SPECULATIVE',
    'BLOCKED':       'BLOCKED',
    'SUPERSEDED':    'SUPERSEDED',
    'ARCHIVED':      'ARCHIVED',
    # Legacy database values are presented through the canonical taxonomy.
    'STALE':         'OUTDATED',
    'INVALIDATED':   'OUTDATED',
}


def normalize_deliverable_status(status: str | None) -> str:
    """Map persisted/legacy labels to the ten-value founder-facing status set."""
    normalized = str(status or 'MISSING').strip().upper()
    mapped = _STATUS_VOCAB.get(normalized)
    if mapped in CANONICAL_DELIVERABLE_STATUSES:
        return mapped
    return normalized if normalized in CANONICAL_DELIVERABLE_STATUSES else 'NEEDS_REVIEW'

# ── Per-phase export options (static) ────────────────────────────────────────
_EXPORT_OPTIONS = {
    'phase_1': ['HTML_REPORT', 'PDF_SUMMARY'],
    'phase_2': ['HTML_REPORT', 'PDF_SUMMARY'],
    'phase_3': ['HTML_REPORT', 'PDF_SUMMARY', 'COMPETITOR_TABLE_CSV'],
    'phase_4': ['HTML_REPORT', 'PDF_SUMMARY'],
    'phase_5': ['HTML_REPORT', 'PDF_SUMMARY', 'TEST_RESULTS_CSV'],
    'phase_6': ['HTML_REPORT', 'PDF_SUMMARY', 'FINANCIAL_MODEL_CSV', 'PITCH_DECK_OUTLINE'],
    'phase_7': ['HTML_REPORT', 'PDF_SUMMARY', 'PROTOTYPE_TEST_RESULTS_CSV'],
}

# ── Per-phase editable sections (static) ────────────────────────────────────
_EDITABLE_SECTIONS = {
    'phase_1': ['personal_context', 'risk_tolerance', 'financial_readiness'],
    'phase_2': ['venture_description', 'assumptions', 'target_market'],
    'phase_3': ['competitor_list', 'market_context', 'pain_assessment'],
    'phase_4': ['value_proposition', 'revenue_model', 'customer_structure', 'cost_structure'],
    'phase_5': ['test_hypothesis', 'test_results', 'pricing_tests'],
    'phase_6': ['business_plan_sections', 'financial_model', 'operating_procedures'],
    'phase_7': ['prototype_summary', 'test_outcomes', 'post_journey_mode'],
}

# ── Per-phase "what not to do yet" (static guardrails per phase) ─────────────
_PHASE_GUARDRAILS = {
    'phase_1': [
        'Do not register a company or commit capital until Phase 4',
        'Do not quit employment until financial runway is validated',
        'Do not accept investor capital without completing the full journey',
    ],
    'phase_2': [
        'Do not launch a product based only on assumed demand',
        'Do not invest in technology before market validity is confirmed',
        'Do not build a team until venture direction is validated',
    ],
    'phase_3': [
        'Do not build the product before customer interviews confirm the pain',
        'Do not set final pricing without Phase 5 willingness-to-pay validation',
        'Do not enter competitive markets without a differentiation strategy',
    ],
    'phase_4': [
        'Do not raise funding before business model coherence is confirmed',
        'Do not hire operational staff before revenue model is validated',
        'Do not commit to legal structure without professional advice',
    ],
    'phase_5': [
        'Do not scale production before concept testing confirms demand',
        'Do not launch publicly until at least one pricing tier is validated',
        'Do not declare market fit based on a single test cycle',
    ],
    'phase_6': [
        'Do not present to investors without an approved operating plan',
        'Do not take on debt before financial model is stress-tested',
        'Do not outsource core functions until internal processes are documented',
    ],
    'phase_7': [
        'Do not launch to the public until prototype testing is complete',
        'Do not commit to a post-journey mode before reviewing all phase outputs',
        'Do not scale without documented repeatable processes',
    ],
}

# ── Per-phase "what was created" (static artifact labels) ────────────────────
_PHASE_ARTIFACTS = {
    'phase_1': ['Founder Readiness Profile', 'Dimension scores (13 dimensions)', 'Blocker assessment'],
    'phase_2': ['Venture Record', 'Validated venture description', 'Assumption registry'],
    'phase_3': ['Market Validity Report', 'Competitor map', 'Market context analysis'],
    'phase_4': ['Business Pillars Blueprint', '10-pillar business model', 'Strategic risk register'],
    'phase_5': ['Concept Test Result', 'Pricing test outcomes', 'Customer demand signal'],
    'phase_6': ['Venture Environment', 'Business development plan', 'Operating framework'],
    'phase_7': ['Prototype Test Report', 'Post-journey operating decision', '90-day roadmap seed'],
}


class DeliverableEnrichmentService:
    """
    Enriches a raw deliverable record with CEO Section 5 contract fields.
    Used by the /deliverables registry endpoint.
    """

    def enrich(
        self,
        phase_key: str,
        rec,
        state: dict,
        phase_gates: dict,
        evidence_items: Optional[List] = None,
    ) -> Dict[str, Any]:
        """
        Return the enriched deliverable dict for the given phase record.

        Args:
            phase_key:    e.g. 'phase_3'
            rec:          ORM row (or None if not generated)
            state:        Full venture state dict
            phase_gates:  phase_gates sub-dict from venture state
            evidence_items: list of EvidenceLedgerEntry.to_dict() (optional)

        Returns:
            Dict with all CEO Section 5 fields.
        """
        phase_id = int(phase_key.split('_')[1])
        report_data = getattr(rec, 'report_data', None) or \
                      getattr(rec, 'blueprint_data', None) or {}

        raw_status = getattr(rec, 'deliverable_status', 'DRAFT') if rec else 'MISSING'
        ceo_status = normalize_deliverable_status(raw_status)

        confidence_score = getattr(rec, 'confidence_score', None) if rec else None
        evidence_count = getattr(rec, 'evidence_count_at_generation', 0) if rec else 0

        confidence = self._compute_confidence(phase_key, report_data, confidence_score, evidence_count)
        evidence_basis = self._build_evidence_basis(phase_key, report_data, evidence_items or [])
        blocked_by = self._compute_blocked_by(phase_key, phase_id, phase_gates, report_data, ceo_status)
        what_was_learned = self._extract_what_was_learned(phase_key, report_data, rec)
        what_was_created = _PHASE_ARTIFACTS.get(phase_key, []) if rec else []
        what_not_to_do_yet = self._compute_guardrails(phase_key, ceo_status, blocked_by)
        next_actions = self._compute_next_actions(phase_key, ceo_status, blocked_by, phase_id, phase_gates)
        editable_sections = _EDITABLE_SECTIONS.get(phase_key, []) if rec else []
        export_options = _EXPORT_OPTIONS.get(phase_key, []) if ceo_status in ('APPROVED', 'EXTERNAL_READY', 'CURRENT', 'DRAFT') else []

        return {
            'confidence': confidence,
            'evidence_basis': evidence_basis,
            'blocked_by': blocked_by,
            'what_was_learned': what_was_learned,
            'what_was_created': what_was_created,
            'what_not_to_do_yet': what_not_to_do_yet,
            'next_actions': next_actions,
            'editable_sections': editable_sections,
            'export_options': export_options,
            'ceo_status': ceo_status,
        }

    # ── Confidence ────────────────────────────────────────────────────────────

    def _compute_confidence(
        self,
        phase_key: str,
        report_data: dict,
        confidence_score: Optional[int],
        evidence_count: int,
    ) -> str:
        """Derive LOW/MODERATE/HIGH from available numeric signals."""
        # Prefer stored confidence_score (0-100)
        if confidence_score is not None:
            if confidence_score >= 70:
                return 'HIGH'
            if confidence_score >= 45:
                return 'MODERATE'
            return 'LOW'

        # Phase-3 specific: use validity_score
        validity_score = report_data.get('validity_score')
        if validity_score is not None:
            if validity_score >= 70:
                return 'HIGH'
            if validity_score >= 45:
                return 'MODERATE'
            return 'LOW'

        # Phase-4 specific: use coherence_score
        coherence = report_data.get('coherence_score')
        if coherence is not None:
            if coherence >= 70:
                return 'HIGH'
            if coherence >= 45:
                return 'MODERATE'
            return 'LOW'

        # Fall back to evidence count heuristic
        if evidence_count >= 5:
            return 'HIGH'
        if evidence_count >= 2:
            return 'MODERATE'
        return 'LOW'

    # ── Evidence basis ────────────────────────────────────────────────────────

    def _build_evidence_basis(
        self,
        phase_key: str,
        report_data: dict,
        evidence_items: List,
    ) -> List[Dict]:
        """
        Build a list of evidence basis entries.
        Combines evidence from EvidenceLedgerEntry items + report_data signals.
        """
        basis = []

        # From EvidenceLedgerEntry items (passed in)
        for ev in (evidence_items or []):
            if isinstance(ev, dict):
                basis.append({
                    'type': ev.get('evidence_type') or ev.get('entry_type', 'UNKNOWN'),
                    'strength': ev.get('strength', 'UNKNOWN'),
                    'description': (ev.get('description') or ev.get('summary', ''))[:200],
                    'source': 'ledger',
                })

        # Phase-3: extract from report_data
        if phase_key == 'phase_3':
            ev_score = report_data.get('evidence_score', {})
            if ev_score.get('has_direct'):
                basis.append({'type': 'DIRECT', 'strength': 'HIGH', 'description': 'Direct customer evidence on record', 'source': 'report'})
            if ev_score.get('has_behavioral'):
                basis.append({'type': 'BEHAVIORAL', 'strength': 'HIGH', 'description': 'Behavioural evidence on record', 'source': 'report'})
            if ev_score.get('has_belief') and not ev_score.get('has_direct'):
                basis.append({'type': 'BELIEF', 'strength': 'MODERATE', 'description': 'Belief-level evidence on record', 'source': 'report'})

        # Phase-4: assumption validation as evidence
        if phase_key == 'phase_4':
            blueprint_data = report_data or {}
            validated = blueprint_data.get('validated_assumptions', [])
            for a in (validated or []):
                basis.append({
                    'type': 'ASSUMPTION_VALIDATED',
                    'strength': 'MODERATE',
                    'description': str(a)[:200],
                    'source': 'blueprint',
                })

        return basis[:10]  # cap at 10 for readability

    # ── Blocked by ────────────────────────────────────────────────────────────

    def _compute_blocked_by(
        self,
        phase_key: str,
        phase_id: int,
        phase_gates: dict,
        report_data: dict,
        ceo_status: str,
    ) -> List[str]:
        blocked_by = []

        if ceo_status in ('SPECULATIVE', 'BLOCKED'):
            blocked_by.append('Phase not completed — complete the phase form to generate this deliverable')
            return blocked_by

        # Pull from validation_gaps (phase 3)
        gaps = report_data.get('validation_gaps', [])
        if gaps:
            blocked_by.extend(gaps[:3])

        # Pull from phase gate
        _gate_key_map = {
            1: 'self_discovery', 2: 'idea_discovery', 3: 'market_research',
            4: 'business_pillars', 5: 'concept_testing', 6: 'business_development',
            7: 'prototype_testing',
        }
        gate_key = _gate_key_map.get(phase_id)
        gate = phase_gates.get(gate_key, {}) if gate_key else {}
        gate_status = gate.get('status', '')

        if gate_status in ('LOCKED', 'BLOCKED'):
            lock_reason = gate.get('lock_reason') or gate.get('validation_missing', '')
            if lock_reason:
                if isinstance(lock_reason, list):
                    blocked_by.extend(lock_reason[:2])
                else:
                    blocked_by.append(str(lock_reason)[:200])

        if gate.get('is_stale'):
            blocked_by.append('Deliverable is stale — venture context has changed since last generation')

        return blocked_by[:5]

    # ── What was learned ─────────────────────────────────────────────────────

    def _extract_what_was_learned(
        self,
        phase_key: str,
        report_data: dict,
        rec,
    ) -> List[str]:
        """Extract human-readable learning statements from report data."""
        learned = []

        if not rec or not report_data:
            return ['No data available — complete this phase to unlock insights']

        if phase_key == 'phase_1':
            # From FounderReadinessProfile dimension scores
            try:
                score_fields = [
                    ('financial_readiness_score', 'Financial readiness'),
                    ('time_capacity_score', 'Time capacity'),
                    ('motivation_quality_score', 'Motivation quality'),
                    ('skills_experience_score', 'Skills & experience'),
                    ('founder_idea_fit_score', 'Idea fit'),
                ]
                items = []
                for field, label in score_fields:
                    val = getattr(rec, field, None)
                    if val is not None:
                        items.append(f'{label}: {val}/100')
                if items:
                    learned.append('Dimension scores: ' + ', '.join(items[:3]))
            except Exception:
                pass

        elif phase_key == 'phase_3':
            validity_score = report_data.get('validity_score')
            if validity_score is not None:
                learned.append(f'Market validity score: {validity_score}/100')

            final_rec = report_data.get('final_recommendation', '')
            rec_labels = {
                'PROCEED_TO_PHASE4': 'Market shows sufficient validity to proceed to business planning',
                'MORE_VALIDATION_NEEDED': 'More customer evidence needed before the market is confirmed',
                'REVISE_IDEA': 'Venture idea may need revision based on market signals',
                'PIVOT_OR_STOP': 'Evidence suggests significant rethink is required',
            }
            if final_rec in rec_labels:
                learned.append(rec_labels[final_rec])

            pain = report_data.get('pain_assessment', '')
            if pain:
                learned.append(f'Pain intensity assessed as: {pain}')

            wtp = report_data.get('willingness_to_pay')
            if wtp is not None:
                learned.append('Willingness to pay: ' + ('confirmed' if wtp else 'not yet confirmed'))

            competitor_count = report_data.get('competitor_count', 0)
            if competitor_count:
                learned.append(f'{competitor_count} competitor(s) mapped')

        elif phase_key == 'phase_4':
            coherence = report_data.get('coherence_score')
            if coherence is not None:
                learned.append(f'Business model coherence score: {coherence}/100')

            ready = report_data.get('ready_for_concept_testing')
            if ready is True:
                learned.append('Business model is ready for concept testing')
            elif ready is False:
                learned.append('Business model needs further development before concept testing')

            # Count filled pillars
            pillars = report_data.get('pillars_summary', {}) or report_data.get('pillar_scores', {})
            if pillars:
                filled = sum(1 for v in pillars.values() if v)
                learned.append(f'{filled} of 10 business pillars defined')

        elif phase_key == 'phase_5':
            test_score = report_data.get('test_score') or report_data.get('concept_score')
            if test_score is not None:
                learned.append(f'Concept test score: {test_score}/100')

            demand = report_data.get('demand_signal', '') or report_data.get('demand_validation', '')
            if demand:
                learned.append(f'Demand signal: {demand}')

            pricing = report_data.get('pricing_validated')
            if pricing is not None:
                learned.append('Pricing validation: ' + ('passed' if pricing else 'not yet validated'))

        elif phase_key == 'phase_6':
            dev_score = report_data.get('development_score') or report_data.get('readiness_score')
            if dev_score is not None:
                learned.append(f'Development readiness score: {dev_score}/100')

            components = report_data.get('components_ready', [])
            if components:
                learned.append(f'{len(components)} venture component(s) ready')

        elif phase_key == 'phase_7':
            prototype_score = report_data.get('prototype_score') or report_data.get('validation_score')
            if prototype_score is not None:
                learned.append(f'Prototype test score: {prototype_score}/100')

            decision = report_data.get('decision', '') or report_data.get('recommendation', '')
            if decision:
                learned.append(f'Post-journey recommendation: {decision}')

            mode = report_data.get('operating_mode', '') or report_data.get('post_journey_mode', '')
            if mode:
                learned.append(f'Operating mode identified: {mode}')

        if not learned:
            learned.append('Phase completed — review full report for detailed findings')

        return learned[:6]

    # ── What not to do yet ────────────────────────────────────────────────────

    def _compute_guardrails(
        self,
        phase_key: str,
        ceo_status: str,
        blocked_by: List[str],
    ) -> List[str]:
        """
        Return the guardrail list for this phase.
        If phase is blocked/speculative, add a blocking note first.
        """
        guardrails = list(_PHASE_GUARDRAILS.get(phase_key, []))

        if ceo_status in ('SPECULATIVE', 'BLOCKED', 'DRAFT'):
            guardrails.insert(0, 'Do not use this deliverable as a decision basis — it is not yet validated')

        if blocked_by:
            guardrails.insert(0, f'Cannot proceed: {blocked_by[0]}')

        return guardrails[:5]

    # ── Next actions ─────────────────────────────────────────────────────────

    def _compute_next_actions(
        self,
        phase_key: str,
        ceo_status: str,
        blocked_by: List[str],
        phase_id: int,
        phase_gates: dict,
    ) -> List[Dict]:
        """
        Return 1-3 next action items for this deliverable.
        """
        actions = []

        if ceo_status == 'SPECULATIVE':
            actions.append({
                'type': 'COMPLETE_PHASE',
                'title': f'Complete Phase {phase_id} to generate this deliverable',
                'priority': 'HIGH',
                'url': f'/phase{phase_id}',
            })
            return actions

        if ceo_status == 'BLOCKED':
            actions.append({
                'type': 'RESOLVE_BLOCKER',
                'title': 'Resolve the blocker to unlock this deliverable',
                'priority': 'HIGH',
                'url': '/assessment',
            })
            return actions

        if ceo_status == 'DRAFT':
            actions.append({
                'type': 'APPROVE_DELIVERABLE',
                'title': 'Review and approve this deliverable',
                'priority': 'NORMAL',
                'url': f'/deliverables',
            })
            actions.append({
                'type': 'ADD_EVIDENCE',
                'title': 'Add direct evidence to strengthen confidence',
                'priority': 'NORMAL',
                'url': '/evidence',
            })

        if ceo_status == 'NEEDS_REVIEW':
            actions.append({
                'type': 'REVIEW_DELIVERABLE',
                'title': 'This deliverable needs review — venture context has changed',
                'priority': 'HIGH',
                'url': f'/deliverables',
            })

        if ceo_status == 'APPROVED':
            # Next phase
            next_phase_id = phase_id + 1
            if next_phase_id <= 7:
                actions.append({
                    'type': 'PROCEED_TO_NEXT_PHASE',
                    'title': f'Proceed to Phase {next_phase_id}',
                    'priority': 'NORMAL',
                    'url': f'/phase{next_phase_id}',
                })
            else:
                actions.append({
                    'type': 'POST_JOURNEY',
                    'title': 'Review post-journey operating plan',
                    'priority': 'NORMAL',
                    'url': '/post-journey',
                })

        if not actions:
            actions.append({
                'type': 'REVIEW',
                'title': 'Review deliverable and continue your journey',
                'priority': 'NORMAL',
                'url': '/deliverables',
            })

        return actions[:3]
