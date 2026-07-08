"""
EvidenceImpactService — S7-1
============================
Maps evidence entries to claims/gates and produces human-readable impact statements.

CEO requirement: Evidence must control what is validated, blocked, speculative, external-ready.
Impact must say things like:
  "This evidence validates target customer"
  "This evidence is insufficient for pricing"
  "This evidence changed Phase 4 from draft to validated"

MUST NOT produce raw list of evidence detached from decisions.
"""

# ── Claim keys per phase ───────────────────────────────────────────────────
# Maps (phase, evidence_type) → canonical claim_key
_PHASE_CLAIMS = {
    1: {
        'general':             'problem_is_real',
        'founder_reflection':  'founder_fit',
        'pain_point':          'problem_is_real',
        'customer_interview':  'target_customer_exists',
    },
    2: {
        'general':             'value_zone_identified',
        'market_research':     'market_opportunity_exists',
        'customer_interview':  'customer_wants_solution',
        'product_experiment':  'solution_approach_viable',
    },
    3: {
        'general':             'market_size_validated',
        'market_research':     'market_size_validated',
        'customer_interview':  'target_customer_confirmed',
        'competitor_analysis': 'competitive_landscape_clear',
        'survey':              'customer_demand_signal',
    },
    4: {
        'general':             'value_proposition_lands',
        'customer_interview':  'customer_wants_outcome',
        'product_experiment':  'solution_differentiated',
        'prototype_test':      'product_concept_validated',
    },
    5: {
        'general':             'business_model_viable',
        'financial_projection':'revenue_model_clear',
        'customer_interview':  'willingness_to_pay_confirmed',
        'market_research':     'market_accessible',
    },
    6: {
        'general':             'operations_ready',
        'team_assessment':     'team_capacity_confirmed',
        'partnership':         'key_partners_confirmed',
        'market_research':     'go_to_market_viable',
    },
    7: {
        'general':             'prototype_works',
        'prototype_test':      'delivery_viable',
        'customer_interview':  'customer_satisfied',
        'revenue_evidence':    'revenue_model_works',
    },
}

# ── Claim labels ───────────────────────────────────────────────────────────
_CLAIM_LABELS = {
    'problem_is_real':            'Problem is real',
    'founder_fit':                'Founder fit with the problem',
    'value_zone_identified':      'Value zone identified',
    'market_opportunity_exists':  'Market opportunity exists',
    'customer_wants_solution':    'Customer wants solution',
    'solution_approach_viable':   'Solution approach is viable',
    'market_size_validated':      'Market size validated',
    'target_customer_confirmed':  'Target customer profile confirmed',
    'competitive_landscape_clear':'Competitive landscape understood',
    'customer_demand_signal':     'Customer demand signal exists',
    'value_proposition_lands':    'Value proposition lands with customers',
    'customer_wants_outcome':     'Customer desires the outcome',
    'solution_differentiated':    'Solution is differentiated',
    'product_concept_validated':  'Product concept validated',
    'business_model_viable':      'Business model is viable',
    'revenue_model_clear':        'Revenue model is clear',
    'willingness_to_pay_confirmed':'Willingness to pay confirmed',
    'market_accessible':          'Market is accessible',
    'operations_ready':           'Operations are ready to scale',
    'team_capacity_confirmed':    'Team capacity confirmed',
    'key_partners_confirmed':     'Key partners confirmed',
    'go_to_market_viable':        'Go-to-market approach is viable',
    'prototype_works':            'Prototype functions as expected',
    'delivery_viable':            'Delivery process is viable',
    'customer_satisfied':         'Customer satisfaction confirmed',
    'revenue_model_works':        'Revenue model generates real money',
    'target_customer_exists':     'Target customer segment exists',
}

# ── Strength → validation power ───────────────────────────────────────────
_STRENGTH_POWER = {
    'BEHAVIORAL':   ('validates',      'HIGH'),
    'DIRECT':       ('supports',       'HIGH'),
    'INDIRECT':     ('informs',        'MODERATE'),
    'AI_RESEARCH':  ('partially informs', 'LOW'),
    'DESK_RESEARCH':('partially informs', 'LOW'),
    'OPINION':      ('weakly supports','LOW'),
    'BELIEF':       ('does not validate','INSUFFICIENT'),
}

# ── Insufficient-for sentences ─────────────────────────────────────────────
_INSUFFICIENT_FOR = {
    'BELIEF':       'BELIEF-level evidence cannot validate any claim. Add direct evidence.',
    'OPINION':      'OPINION-level evidence is insufficient for phase gate validation.',
    'DESK_RESEARCH':'Desk research alone cannot validate customer behavior.',
    'AI_RESEARCH':  'AI-generated research cannot substitute for real customer conversations.',
}


class EvidenceImpactService:
    """
    Computes claim-level impact for an evidence entry.
    Produces human-readable impact that the frontend can display.
    """

    def compute_impact(
        self,
        evidence_type: str,
        strength: str,
        phase: int | None,
        description: str = '',
        phase_gate_status: str | None = None,
    ) -> dict:
        """
        Return a dict describing the impact of this evidence on claims and gates.

        Keys:
          claim_key         — canonical claim this evidence speaks to
          claim_label       — human-readable claim name
          validation_verb   — "validates" / "supports" / "informs" / etc.
          strength_level    — HIGH / MODERATE / LOW / INSUFFICIENT
          impact_sentence   — human-readable 1-line impact statement
          gate_impact       — None or "PHASE_X_GATE: strengthened | not_yet_sufficient"
          what_still_needed — string explaining what stronger evidence would achieve, or None
          is_sufficient     — bool: whether this alone can validate a claim
        """
        phase_num = int(phase) if phase else None

        # Find claim key
        claim_key = self._claim_key(evidence_type, phase_num)
        claim_label = _CLAIM_LABELS.get(claim_key, claim_key.replace('_', ' ').title())

        # Strength assessment
        verb, level = _STRENGTH_POWER.get(strength, ('provides data about', 'LOW'))

        # Build impact sentence
        if level == 'INSUFFICIENT':
            impact_sentence = (
                f'{_INSUFFICIENT_FOR.get(strength, f"{strength} evidence is insufficient")} '
                f'It does not advance the "{claim_label}" claim.'
            )
            is_sufficient = False
        else:
            impact_sentence = (
                f'This evidence {verb} the claim: "{claim_label}"'
            )
            if phase_num:
                impact_sentence += f' (Phase {phase_num})'
            impact_sentence += '.'
            is_sufficient = level == 'HIGH'

        # Gate impact
        gate_impact = None
        if phase_num:
            if level == 'HIGH':
                gate_impact = f'Phase {phase_num} gate: this evidence strengthens the phase score.'
            elif level == 'MODERATE':
                gate_impact = (
                    f'Phase {phase_num} gate: this evidence informs the phase but '
                    'direct/behavioral evidence is still needed to validate.'
                )
            else:
                gate_impact = (
                    f'Phase {phase_num} gate: this evidence alone cannot advance the phase gate. '
                    'Stronger evidence is required.'
                )

        # What still needed
        what_still_needed = None
        if not is_sufficient:
            if strength in ('BELIEF', 'OPINION'):
                what_still_needed = 'Add 1–2 direct customer interviews to validate this claim.'
            elif strength in ('DESK_RESEARCH', 'AI_RESEARCH', 'INDIRECT'):
                what_still_needed = 'Conduct direct customer conversations to strengthen this claim to validated level.'

        return {
            'claim_key':        claim_key,
            'claim_label':      claim_label,
            'validation_verb':  verb,
            'strength_level':   level,
            'impact_sentence':  impact_sentence,
            'gate_impact':      gate_impact,
            'what_still_needed': what_still_needed,
            'is_sufficient':    is_sufficient,
            'phase':            phase_num,
        }

    def compute_evidence_list_claims(
        self,
        evidence_items: list[dict],
        max_items: int = 8,
    ) -> list[dict]:
        """
        Given a list of evidence dicts (each with evidence_type, strength, phase, description),
        return a claim-annotated list.

        Each output dict has: original fields + impact (from compute_impact).
        """
        result = []
        for item in evidence_items[:max_items]:
            impact = self.compute_impact(
                evidence_type=item.get('evidence_type', 'general'),
                strength=item.get('strength', 'BELIEF'),
                phase=item.get('phase'),
                description=item.get('description', ''),
            )
            result.append({**item, 'impact': impact})
        return result

    @staticmethod
    def _claim_key(evidence_type: str, phase: int | None) -> str:
        """Map (evidence_type, phase) to a canonical claim key."""
        if phase and phase in _PHASE_CLAIMS:
            phase_map = _PHASE_CLAIMS[phase]
            et = (evidence_type or 'general').lower().replace(' ', '_')
            return phase_map.get(et) or phase_map.get('general', f'phase_{phase}_claim')
        return 'general_business_validation'
