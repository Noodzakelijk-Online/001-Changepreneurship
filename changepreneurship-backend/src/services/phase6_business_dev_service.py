"""
Phase 6 Business Development Service ΓÇö Sprint 12
=================================================
CEO Section 6: "Can we build the necessary business components so the venture can actually function?"

Responsibilities:
- Assess operational readiness from collected responses
- Generate the Personalized Venture Environment (Phase 6 deliverable)
- Recommend: proceed to prototype / revise components / seek professional support / pause

CEO deliverable components:
  - Venture summary
  - Business plan summary
  - Financial model overview
  - Go-to-market approach
  - Operations plan
  - Risk register
  - 30/60/90-day roadmap
  - Component status list

Phase 6 blocks progress if:
  - critical documents incomplete
  - financial model incoherent
  - legal/tax risk unresolved
  - operations impossible for founder capacity
  - business components contradict earlier evidence
"""
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# ΓöÇΓöÇ Constants ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

REQUIRED_FOR_SUBMIT = (
    'bd-s1-1',  # venture summary
    'bd-s1-2',  # core value proposition
    'bd-s2-1',  # revenue model
    'bd-s3-1',  # first customer / launch approach
    'bd-s4-1',  # legal / structure decision
)

# Component readiness weights for overall score
COMPONENT_WEIGHTS = {
    'venture_summary':   15,
    'financial_model':   20,
    'go_to_market':      20,
    'operations':        15,
    'legal_compliance':  15,
    'risk_register':     10,
    'roadmap':           5,
}

READINESS_THRESHOLDS = {
    'HIGH':     75,
    'MODERATE': 50,
    'LOW':      25,
}

VALID_DECISIONS = (
    'PROCEED_TO_PROTOTYPE',
    'REVISE_COMPONENTS',
    'SEEK_PROFESSIONAL_SUPPORT',
    'PAUSE_AND_VALIDATE',
)

DECISION_RATIONALE = {
    'PROCEED_TO_PROTOTYPE': (
        'Venture components are sufficiently coherent and complete. '
        'You are ready to begin controlled real-world prototype testing.'
    ),
    'REVISE_COMPONENTS': (
        'Some components are incomplete or contradictory. '
        'Revise the flagged areas before moving to prototype testing.'
    ),
    'SEEK_PROFESSIONAL_SUPPORT': (
        'Legal, financial, or operational gaps require professional input. '
        'Address these with qualified advisors before proceeding.'
    ),
    'PAUSE_AND_VALIDATE': (
        'Core assumptions or components are still unresolved. '
        'Pause and validate key decisions before building further infrastructure.'
    ),
}


class Phase6BusinessDevService:
    """Assesses Phase 6 responses and generates the Personalized Venture Environment."""

    @staticmethod
    def mark_generated_documents_stale(user_id: int, venture_id: int | None) -> None:
        """Invalidate Phase 6 projections when their Phase 4/6 source changes."""
        from src.models.vos_records import DocumentRecord

        query = DocumentRecord.query.filter_by(
            user_id=user_id,
            phase=6,
            status='GENERATED',
        ).filter(DocumentRecord.document_type.in_((
            'PITCH_DECK', 'FINANCIAL_MODEL', 'SOP',
        )))
        if venture_id is not None:
            query = query.filter(
                (DocumentRecord.venture_id == venture_id)
                | (DocumentRecord.venture_id.is_(None))
            )
        else:
            query = query.filter(DocumentRecord.venture_id.is_(None))
        documents = query.all()
        for document in documents:
            document.status = 'STALE'
            document.stale_reason = 'Phase 4 or Phase 6 source inputs changed after generation.'

    # ΓöÇΓöÇ Readiness assessment ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

    def assess_readiness(self, responses: dict) -> dict:
        """
        Score venture readiness from 0-100 across components.

        Returns:
          readiness_score:  0-100
          readiness_level:  HIGH | MODERATE | LOW | CRITICAL
          components:       dict of component_name ΓåÆ {score, status, notes}
          blockers:         list of identified blockers
          recommendation:   short recommendation
        """
        components = {}
        blockers   = []

        # Venture summary (15pts)
        summary_score = 0
        if _filled(responses, 'bd-s1-1'): summary_score += 8
        if _filled(responses, 'bd-s1-2'): summary_score += 7
        components['venture_summary'] = {
            'score': summary_score,
            'max': 15,
            'status': _status(summary_score, 15),
        }
        if summary_score < 8:
            blockers.append('Venture summary incomplete')

        # Financial model (20pts)
        fin_score = 0
        if _filled(responses, 'bd-s2-1'): fin_score += 7
        if _filled(responses, 'bd-s2-2'): fin_score += 7
        if _filled(responses, 'bd-s2-3'): fin_score += 6
        components['financial_model'] = {
            'score': fin_score,
            'max': 20,
            'status': _status(fin_score, 20),
        }
        if fin_score < 7:
            blockers.append('Revenue model not defined')

        # Go-to-market (20pts)
        gtm_score = 0
        if _filled(responses, 'bd-s3-1'): gtm_score += 8
        if _filled(responses, 'bd-s3-2'): gtm_score += 7
        if _filled(responses, 'bd-s3-3'): gtm_score += 5
        components['go_to_market'] = {
            'score': gtm_score,
            'max': 20,
            'status': _status(gtm_score, 20),
        }
        if gtm_score < 8:
            blockers.append('Customer acquisition approach not defined')

        # Operations (15pts)
        ops_score = 0
        if _filled(responses, 'bd-s4-2'): ops_score += 8
        if _filled(responses, 'bd-s4-3'): ops_score += 7
        components['operations'] = {
            'score': ops_score,
            'max': 15,
            'status': _status(ops_score, 15),
        }

        # Legal / compliance (15pts)
        legal_score = 0
        if _filled(responses, 'bd-s4-1'): legal_score += 10
        if _filled(responses, 'bd-s4-4'): legal_score += 5
        components['legal_compliance'] = {
            'score': legal_score,
            'max': 15,
            'status': _status(legal_score, 15),
        }
        legal_text = (responses.get('bd-s4-1') or '').lower()
        if any(w in legal_text for w in ('unresolved', 'unclear', 'unsure', 'unknown', 'no idea')):
            blockers.append('Legal/tax structure unresolved')

        # Risk register (10pts)
        risk_score = 0
        if _filled(responses, 'bd-s5-1'): risk_score += 5
        if _filled(responses, 'bd-s5-2'): risk_score += 5
        components['risk_register'] = {
            'score': risk_score,
            'max': 10,
            'status': _status(risk_score, 10),
        }

        # Roadmap (5pts)
        road_score = 0
        if _filled(responses, 'bd-s5-3'): road_score += 5
        components['roadmap'] = {
            'score': road_score,
            'max': 5,
            'status': _status(road_score, 5),
        }

        total = sum(c['score'] for c in components.values())
        max_total = sum(c['max'] for c in components.values())
        readiness_score = int(total / max_total * 100)

        if readiness_score >= READINESS_THRESHOLDS['HIGH']:
            level = 'HIGH'
        elif readiness_score >= READINESS_THRESHOLDS['MODERATE']:
            level = 'MODERATE'
        elif readiness_score >= READINESS_THRESHOLDS['LOW']:
            level = 'LOW'
        else:
            level = 'CRITICAL'

        return {
            'readiness_score': readiness_score,
            'readiness_level': level,
            'components':      components,
            'blockers':        blockers,
            'recommendation':  self._recommendation(level, blockers),
        }

    # ΓöÇΓöÇ Generate deliverable ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

    def generate_environment(
        self,
        venture,
        responses: dict,
        phase4_blueprint: dict | None = None,
        phase5_result: dict | None = None,
    ) -> dict:
        """Generate the full Personalized Venture Environment deliverable."""
        readiness = self.assess_readiness(responses)
        decision  = self._decide(readiness['readiness_level'], readiness['blockers'])
        bp = phase4_blueprint if isinstance(phase4_blueprint, dict) else {}
        p5 = phase5_result if isinstance(phase5_result, dict) else {}
        tools_raw = str(responses.get('bd-s4-3') or '').strip()
        recommended_tools = [t.strip() for t in tools_raw.replace('\n', ',').split(',') if t.strip()][:8]

        return {
            'upstream_links': {
                'venture_idea': getattr(venture, 'idea_clarified', None) or getattr(venture, 'idea_raw', None),
                'sector': getattr(venture, 'sector', None),
                'phase4_revenue_model': bp.get('revenue_model'),
                'phase4_coherence_ready': bp.get('ready_for_concept_testing'),
                'phase5_adoption_signal': p5.get('adoption_signal'),
                'phase5_decision': p5.get('decision'),
            },
            'recommended_tools': recommended_tools,
            'venture_summary': {
                'description':       responses.get('bd-s1-1', ''),
                'value_proposition': responses.get('bd-s1-2', ''),
                'target_customer':   responses.get('bd-s1-3', ''),
                'unique_advantage':  responses.get('bd-s1-4', ''),
            },
            'financial_model': {
                'revenue_model':     responses.get('bd-s2-1', ''),
                'pricing_approach':  responses.get('bd-s2-2', ''),
                'cost_assumptions':  responses.get('bd-s2-3', ''),
                'runway_funding':    responses.get('bd-s2-4', ''),
            },
            'go_to_market': {
                'first_customers':   responses.get('bd-s3-1', ''),
                'acquisition_channels': responses.get('bd-s3-2', ''),
                'launch_milestones': responses.get('bd-s3-3', ''),
                'partnerships':      responses.get('bd-s3-4', ''),
            },
            'operations': {
                'legal_structure':   responses.get('bd-s4-1', ''),
                'key_processes':     responses.get('bd-s4-2', ''),
                'tools_systems':     responses.get('bd-s4-3', ''),
                'professional_support': responses.get('bd-s4-4', ''),
            },
            'risk_register': {
                'top_risks':         responses.get('bd-s5-1', ''),
                'mitigation_plan':   responses.get('bd-s5-2', ''),
            },
            'roadmap': {
                'next_30_days':      responses.get('bd-s5-3', ''),
                'next_60_days':      responses.get('bd-s5-4', ''),
                'next_90_days':      responses.get('bd-s5-5', ''),
            },
            'component_status':    readiness['components'],
            'readiness_score':     readiness['readiness_score'],
            'readiness_level':     readiness['readiness_level'],
            'blockers':            readiness['blockers'],
            'decision':            decision,
            'decision_rationale':  DECISION_RATIONALE.get(decision, ''),
            'operational_ready':   decision == 'PROCEED_TO_PROTOTYPE',
            'generated_at':        datetime.utcnow().isoformat(),
        }

    def generate_documents(
        self,
        venture,
        responses: dict,
        environment: dict,
        phase4_blueprint: dict | None = None,
        source_records: list | None = None,
    ) -> dict:
        """Project saved Phase 6 inputs into three reviewable VOS documents.

        This is a document projection, not another venture-component engine.
        The established Phase 4 blueprint is the sole source for numerical
        projections; narrative Phase 6 answers are never parsed into invented
        figures, evidence claims, or investment asks.
        """
        responses = responses if isinstance(responses, dict) else {}
        phase4_blueprint = phase4_blueprint if isinstance(phase4_blueprint, dict) else {}
        venture_name = (
            getattr(venture, 'idea_clarified', None)
            or getattr(venture, 'idea_raw', None)
            or 'Venture'
        )
        venture_name = str(venture_name).strip()[:180] or 'Venture'
        sources = source_records if isinstance(source_records, list) else []

        def answer(question_id):
            value = responses.get(question_id)
            if isinstance(value, str):
                return value.strip()[:5000] or None
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return value
            if isinstance(value, (list, dict)):
                return value
            return None

        def section(key, title, items):
            normalized = [
                {'label': label, 'value': value, 'source': source}
                for label, value, source in items
            ]
            present = sum(value not in (None, '', [], {}) for _label, value, _source in items)
            return {
                'key': key,
                'title': title,
                'items': normalized,
                'provided_items': present,
                'total_items': len(normalized),
                'completeness': 'PROVIDED' if present == len(normalized) else ('PARTIAL' if present else 'NOT_PROVIDED'),
            }

        def slide_item(label_key, label, question_id, source):
            return {
                'label_key': label_key,
                'label': label,
                'value': answer(question_id),
                'source': source,
                # Phase 6 answers are founder-provided input, not independent
                # evidence. Do not imply an evidence link that was not supplied.
                'evidence_ids': [],
            }

        def pitch_slide(key, title, subtitle, items, source_records=None):
            present = sum(item['value'] not in (None, '', [], {}) for item in items)
            return {
                'key': key,
                'title_key': f'phase6.pitchDeck.slide.{key}',
                'subtitle_key': f'phase6.pitchDeck.subtitle.{key}',
                'title': title,
                'subtitle': subtitle,
                'items': items,
                'source_records': source_records if source_records is not None else sources,
                'evidence_ids': sorted({
                    evidence_id
                    for item in items
                    for evidence_id in item['evidence_ids']
                }),
                'completeness': 'PROVIDED' if present == len(items) else ('PARTIAL' if present else 'NOT_PROVIDED'),
            }

        common = {
            'schema_version': 1,
            'source_records': sources,
            'generated_at': environment.get('generated_at'),
            'readiness': {
                'score': environment.get('readiness_score'),
                'level': environment.get('readiness_level'),
                'decision': environment.get('decision'),
                'blockers': environment.get('blockers') or [],
            },
        }

        pitch_sections = [
            section('venture', 'Venture', [
                ('Venture name', venture_name, 'Active venture record'),
                ('Summary', answer('bd-s1-1'), 'Phase 6 · Venture summary'),
                ('Value proposition', answer('bd-s1-2'), 'Phase 6 · Value proposition'),
                ('Target customer', answer('bd-s1-3'), 'Phase 6 · Target customer'),
            ]),
            section('market_and_offer', 'Market and offer', [
                ('Unique advantage', answer('bd-s1-4'), 'Phase 6 · Unique advantage'),
                ('First customers', answer('bd-s3-1'), 'Phase 6 · First customers'),
                ('Acquisition channels', answer('bd-s3-2'), 'Phase 6 · Acquisition channels'),
                ('Partnerships', answer('bd-s3-4'), 'Phase 6 · Partnerships'),
            ]),
            section('business_model', 'Business model', [
                ('Revenue model', answer('bd-s2-1'), 'Phase 6 · Revenue model'),
                ('Pricing approach', answer('bd-s2-2'), 'Phase 6 · Pricing approach'),
                ('Cost assumptions', answer('bd-s2-3'), 'Phase 6 · Cost assumptions'),
            ]),
            section('execution', 'Execution and risks', [
                ('Launch milestones', answer('bd-s3-3'), 'Phase 6 · Launch milestones'),
                ('Key processes', answer('bd-s4-2'), 'Phase 6 · Key processes'),
                ('Top risks', answer('bd-s5-1'), 'Phase 6 · Top risks'),
                ('Mitigation plan', answer('bd-s5-2'), 'Phase 6 · Mitigation plan'),
            ]),
        ]

        pitch_slides = [
            pitch_slide('overview', 'Your venture', 'The venture in the founder’s own words.', [
                slide_item('ventureSummary', 'Summary', 'bd-s1-1', 'Phase 6 · Venture summary'),
                slide_item('valueProposition', 'Value proposition', 'bd-s1-2', 'Phase 6 · Value proposition'),
            ]),
            pitch_slide('customer', 'Who it serves', 'The intended customer and the need being addressed.', [
                slide_item('targetCustomer', 'Target customer', 'bd-s1-3', 'Phase 6 · Target customer'),
                slide_item('firstCustomers', 'First customers', 'bd-s3-1', 'Phase 6 · First customers'),
            ]),
            pitch_slide('offer', 'The offer', 'What makes the offer distinct, as currently described.', [
                slide_item('uniqueAdvantage', 'Unique advantage', 'bd-s1-4', 'Phase 6 · Unique advantage'),
                slide_item('partnerships', 'Partnerships', 'bd-s3-4', 'Phase 6 · Partnerships'),
            ]),
            pitch_slide('businessModel', 'Business model', 'Commercial assumptions are shown as supplied, not validated.', [
                slide_item('revenueModel', 'Revenue model', 'bd-s2-1', 'Phase 6 · Revenue model'),
                slide_item('pricingApproach', 'Pricing approach', 'bd-s2-2', 'Phase 6 · Pricing approach'),
                slide_item('costAssumptions', 'Cost assumptions', 'bd-s2-3', 'Phase 6 · Cost assumptions'),
            ]),
            pitch_slide('goToMarket', 'Reaching the market', 'The founder’s current route to early customers.', [
                slide_item('acquisitionChannels', 'Acquisition channels', 'bd-s3-2', 'Phase 6 · Acquisition channels'),
                slide_item('launchMilestones', 'Launch milestones', 'bd-s3-3', 'Phase 6 · Launch milestones'),
            ]),
            pitch_slide('operations', 'Making it work', 'Operating choices and support still to resolve.', [
                slide_item('keyProcesses', 'Key processes', 'bd-s4-2', 'Phase 6 · Key processes'),
                slide_item('toolsSystems', 'Tools and systems', 'bd-s4-3', 'Phase 6 · Tools and systems'),
                slide_item('professionalSupport', 'Professional support', 'bd-s4-4', 'Phase 6 · Professional support'),
            ]),
            pitch_slide('risksAndNextSteps', 'Risks and next steps', 'Open risks and the founder’s own near-term plan.', [
                slide_item('topRisks', 'Top risks', 'bd-s5-1', 'Phase 6 · Top risks'),
                slide_item('mitigationPlan', 'Mitigation plan', 'bd-s5-2', 'Phase 6 · Mitigation plan'),
                slide_item('next30Days', 'Next 30 days', 'bd-s5-3', 'Phase 6 · Next 30 days'),
                slide_item('next60Days', 'Next 60 days', 'bd-s5-4', 'Phase 6 · Next 60 days'),
                slide_item('next90Days', 'Next 90 days', 'bd-s5-5', 'Phase 6 · Next 90 days'),
            ]),
        ]

        financial_model = phase4_blueprint.get('financial_model')
        if not isinstance(financial_model, dict):
            financial_model = {'status': 'NOT_PROVIDED', 'missing_inputs': []}
        financial_sections = [
            section('commercial_assumptions', 'Commercial assumptions', [
                ('Revenue model', answer('bd-s2-1'), 'Phase 6 · Revenue model'),
                ('Pricing approach', answer('bd-s2-2'), 'Phase 6 · Pricing approach'),
                ('Cost assumptions', answer('bd-s2-3'), 'Phase 6 · Cost assumptions'),
                ('Funding and runway notes', answer('bd-s2-4'), 'Phase 6 · Funding and runway'),
            ]),
            {
                'key': 'structured_projection',
                'title': 'Structured projection',
                'projection': financial_model,
                'source': 'Phase 4 Business Pillars Blueprint',
                'completeness': financial_model.get('status', 'NOT_PROVIDED'),
            },
            section('cash_and_controls', 'Cash, controls and review', [
                ('Starting cash assumption', financial_model.get('starting_cash_available'), 'Phase 4 structured model'),
                ('Break-even year', financial_model.get('break_even_year'), 'Phase 4 structured model'),
                ('Estimated runway months', financial_model.get('estimated_runway_months'), 'Phase 4 structured model'),
                ('Legal structure', answer('bd-s4-1'), 'Phase 6 · Legal structure'),
                ('Professional support', answer('bd-s4-4'), 'Phase 6 · Professional support'),
            ]),
        ]
        financial_warnings = []
        if financial_model.get('status') != 'COMPUTED':
            financial_warnings.append(
                'No complete structured Phase 4 projection is available. Narrative assumptions are shown as entered; no numeric forecast has been inferred.'
            )
        if not answer('bd-s2-4'):
            financial_warnings.append('Funding and runway notes were not provided in Phase 6.')

        sop_sections = [
            section('operating_setup', 'Operating setup', [
                ('Legal structure', answer('bd-s4-1'), 'Phase 6 · Legal structure'),
                ('Key processes', answer('bd-s4-2'), 'Phase 6 · Key processes'),
                ('Tools and systems', answer('bd-s4-3'), 'Phase 6 · Tools and systems'),
                ('Professional support', answer('bd-s4-4'), 'Phase 6 · Professional support'),
            ]),
            section('risk_controls', 'Risk controls', [
                ('Top risks', answer('bd-s5-1'), 'Phase 6 · Top risks'),
                ('Mitigation plan', answer('bd-s5-2'), 'Phase 6 · Mitigation plan'),
            ]),
            section('founder_roadmap', 'Founder-provided 30/60/90-day roadmap', [
                ('Next 30 days', answer('bd-s5-3'), 'Phase 6 · Next 30 days'),
                ('Next 60 days', answer('bd-s5-4'), 'Phase 6 · Next 60 days'),
                ('Next 90 days', answer('bd-s5-5'), 'Phase 6 · Next 90 days'),
            ]),
        ]

        def content(document_type, sections, warnings=None):
            return {
                **common,
                'document_type': document_type,
                'title': venture_name,
                'sections': sections,
                'warnings': warnings or [],
                'review_status': 'DRAFT_FOR_FOUNDER_REVIEW',
            }

        return {
            'PITCH_DECK': {
                'title': f'{venture_name} — Pitch deck',
                'document_content': {
                    **content('PITCH_DECK', pitch_sections, [
                        'This is a founder-input-based presentation draft, not an investor-validated pitch or fundraising offer.',
                        'Founder statements are not independently verified; no external evidence is linked unless explicitly shown.',
                    ]),
                    'slides': pitch_slides,
                },
            },
            'FINANCIAL_MODEL': {
                'title': f'{venture_name} — Financial model',
                'document_content': content('FINANCIAL_MODEL', financial_sections, financial_warnings),
            },
            'SOP': {
                'title': f'{venture_name} — Operating procedures and roadmap',
                'document_content': content('SOP', sop_sections, [
                    'This document organizes founder-provided operating notes. It does not certify legal, tax, safety, or regulatory compliance.',
                ]),
            },
        }

    # ΓöÇΓöÇ Validate ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

    def validate_for_submit(self, responses: dict) -> tuple[bool, str]:
        for qid in REQUIRED_FOR_SUBMIT:
            val = responses.get(qid, '')
            if not val or (isinstance(val, str) and not val.strip()):
                return False, f"Required question not answered: {qid}"
        return True, ''

    # ΓöÇΓöÇ Helpers ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

    @staticmethod
    def _decide(level: str, blockers: list) -> str:
        if level == 'HIGH' and len(blockers) == 0:
            return 'PROCEED_TO_PROTOTYPE'
        if level in ('HIGH', 'MODERATE') and len(blockers) <= 1:
            return 'REVISE_COMPONENTS'
        legal_issues = any('legal' in b.lower() or 'tax' in b.lower() for b in blockers)
        if legal_issues:
            return 'SEEK_PROFESSIONAL_SUPPORT'
        if level in ('LOW', 'CRITICAL'):
            return 'PAUSE_AND_VALIDATE'
        return 'REVISE_COMPONENTS'

    @staticmethod
    def _recommendation(level: str, blockers: list) -> str:
        if level == 'HIGH' and not blockers:
            return 'Venture infrastructure is ready. Proceed to Prototype Testing.'
        if level == 'HIGH':
            return 'Strong foundation. Address remaining blockers before prototype testing.'
        if level == 'MODERATE':
            return 'Good progress. Fill gaps in financial model and go-to-market before proceeding.'
        if level == 'LOW':
            return 'Several key components missing. Focus on revenue model and first-customer strategy.'
        return 'Critical gaps identified. Pause and address foundational components first.'


# ΓöÇΓöÇ Helpers ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ

def _filled(responses: dict, key: str) -> bool:
    val = responses.get(key)
    return bool(val and str(val).strip())


def _status(score: int, max_score: int) -> str:
    pct = score / max_score if max_score else 0
    if pct >= 0.9:
        return 'COMPLETE'
    if pct >= 0.5:
        return 'PARTIAL'
    return 'MISSING'
