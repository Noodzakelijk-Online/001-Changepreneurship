"""
Audience-Tailored Startup Blueprint Document Service
====================================================
Generates audience-tailored startup blueprints and presentations
from canonical venture records across all validation and development phases.

Audience targets:
  - MENTOR_BRIEF: Concise overview, current hypotheses, risks, and guidance requests.
  - INVESTOR_PITCH_DECK: Narrative deck covering market opportunity, business model, financials, and traction.
  - BANK_BUSINESS_PLAN: Formal credit-oriented plan emphasizing cashflow, runway, margins, legal structure, and risk mitigation.
  - GRANT_PROPOSAL: Objective-driven proposal focusing on public/societal impact, innovation, workplan, and budget.
  - PARTNER_PROPOSAL: Collaboration brief covering shared customer reach, distribution channels, and operating synergies.
  - COFOUNDER_BRIEF: Strategic alignment brief for co-founders covering vision, role division, roadmap, and operating model.

Branding modes:
  - NO_BRANDING: Standard Changepreneurship platform styling and badge.
  - CO_BRANDED: Platform framing alongside partner/accelerator name.
  - WHITE_LABEL: Clean unbranded executive presentation for client/investor delivery.
"""
from datetime import datetime, timezone
from html import escape as escape_html
import json
import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

AUDIENCE_TARGETS: Dict[str, Dict[str, Any]] = {
    'MENTOR_BRIEF': {
        'label': 'Mentor Brief',
        'slug': 'mentor-brief',
        'purpose': 'A concise briefing to help a mentor understand the venture, its current assumptions, open risks, and where guidance would be highest leverage.',
        'sections': [
            'executive_summary',
            'founder_profile',
            'market_and_offer',
            'business_model',
            'execution_and_operations',
            'risk_controls',
            'guidance_requests_and_roadmap',
        ],
        'warning': 'This draft is prepared from founder inputs and preliminary validation evidence to facilitate advisory discussion.',
    },
    'INVESTOR_PITCH_DECK': {
        'label': 'Investor Pitch Deck & Brief',
        'slug': 'investor-pitch-deck',
        'purpose': 'An investor-oriented narrative covering the venture problem, market opportunity, unique advantage, business model, execution plan, and financial projections.',
        'sections': [
            'executive_summary',
            'market_opportunity',
            'value_proposition_and_offer',
            'business_model',
            'financial_projections',
            'go_to_market_and_channels',
            'risk_controls',
            'roadmap_and_milestones',
        ],
        'warning': 'This founder-input-based draft is not an investment offer, due diligence prospectus, or investor-validated forecast.',
    },
    'BANK_BUSINESS_PLAN': {
        'label': 'Bank Business Plan',
        'slug': 'bank-business-plan',
        'purpose': 'A structured overview of the venture, commercial model, legal structure, cash runway, margins, and operational controls for discussion with a lender.',
        'sections': [
            'executive_summary',
            'legal_and_governance',
            'commercial_model',
            'financial_projections',
            'cashflow_and_liquidity_controls',
            'operations_and_systems',
            'risk_controls',
        ],
        'warning': 'This draft is not a loan application, credit guarantee, tax opinion, or lender-approved forecast.',
    },
    'GRANT_PROPOSAL': {
        'label': 'Grant & Subsidy Proposal',
        'slug': 'grant-proposal',
        'purpose': 'A proposal-oriented summary of the venture, target beneficiaries, societal/economic impact, work plan, milestone deliverables, and budget projections.',
        'sections': [
            'executive_summary',
            'problem_and_impact',
            'target_beneficiaries',
            'solution_and_innovation',
            'financial_projections',
            'workplan_and_milestones',
            'governance_and_risks',
        ],
        'warning': 'No funder eligibility, impact certification, or subsidy award is inferred; verify specific grant program guidelines.',
    },
    'PARTNER_PROPOSAL': {
        'label': 'Strategic Partner Proposal',
        'slug': 'partner-proposal',
        'purpose': 'A collaboration briefing focused on mutual value creation, shared market reach, channel synergies, and operational responsibilities.',
        'sections': [
            'executive_summary',
            'partnership_opportunity',
            'shared_market_and_customers',
            'offer_and_channel_synergy',
            'operational_responsibilities',
            'collaboration_risks_and_governance',
        ],
        'warning': 'This document outlines an exploratory partnership framework; it does not constitute a binding commercial agreement.',
    },
    'COFOUNDER_BRIEF': {
        'label': 'Co-Founder & Team Alignment Brief',
        'slug': 'cofounder-brief',
        'purpose': 'A working brief for prospective co-founders and founding team members covering venture vision, product architecture, operations, and immediate execution roadmap.',
        'sections': [
            'executive_summary',
            'venture_vision',
            'problem_and_solution',
            'business_model_overview',
            'operational_setup',
            'founding_team_and_capabilities',
            'immediate_30_60_90_roadmap',
        ],
        'warning': 'Equity distribution, employment terms, intellectual property assignment, and corporate positions must be formalized in separate legal agreements.',
    },
}

VALID_BRANDING_MODES = {'NO_BRANDING', 'CO_BRANDED', 'WHITE_LABEL'}

# Kept strictly separate from AUDIENCE_TARGETS (which remains locked at 6 targets)
STICHTING_DOCUMENT_TEMPLATES: Dict[str, Dict[str, Any]] = {
    'ANBI_BELEIDSPLAN': {
        'label': 'Stichting & ANBI Beleidsplan',
        'slug': 'stichting-anbi-beleidsplan',
        'purpose': (
            'Multi-year statutory policy plan (actueel beleidsplan) aligned with '
            'Art. 2:285 BW and Art. 5b AWR / Art. 1a Uitvoeringsregeling AWR for '
            'Dutch Stichting & ANBI registration, municipal/fund subsidies, and '
            'public transparency publication.'
        ),
        'sections': [
            'executive_summary',
            'stichting_statuten_and_mission',
            'three_role_bestuur_and_beloningsbeleid',
            'algemeen_nut_spend_and_subsidy_plan',
            'sroi_impact_scorecard',
            'workplan_and_liquidation_governance',
        ],
        'warning': (
            'Prepared as a deterministic planning draft under pre-launch scope '
            '(019-FAB boundary). Verify statutory deeds with a civil-law notary '
            '(notaris) and ANBI eligibility with Belastingdienst.'
        ),
    },
}


def normalize_target_key(target: str) -> Optional[str]:
    """Normalize string target into canonical uppercase target key."""
    if not target or not isinstance(target, str):
        return None
    cleaned = target.strip().upper().replace('-', '_')
    if cleaned in AUDIENCE_TARGETS:
        return cleaned
    # Check if value matches slug or prefix
    for key, config in AUDIENCE_TARGETS.items():
        if cleaned == config['slug'].upper().replace('-', '_'):
            return key
        if cleaned in (key, key.replace('_PITCH_DECK', ''), key.replace('_BRIEF', ''), key.replace('_BUSINESS_PLAN', '')):
            return key
    return None


def normalize_branding_mode(branding: Optional[str]) -> str:
    """Normalize branding mode with fallback to NO_BRANDING."""
    if not branding or not isinstance(branding, str):
        return 'NO_BRANDING'
    cleaned = branding.strip().upper().replace('-', '_')
    return cleaned if cleaned in VALID_BRANDING_MODES else 'NO_BRANDING'


class AudienceDocumentService:
    """Assembles rich venture data across phases into audience-tailored blueprints."""

    def __init__(self, db_session=None):
        self.db = db_session

    def gather_venture_context(self, user_id: int) -> Dict[str, Any]:
        """Fetch all relevant venture records across phases 1 to 7."""
        from src.models.venture_record import VentureRecord
        from src.models.founder_profile import FounderReadinessProfile
        from src.models.market_research import MarketValidityReport, MarketContext
        from src.models.business_pillars import BusinessPillarsBlueprint, BusinessPillarsData
        from src.models.concept_testing import ConceptTestResult
        from src.models.business_development import VentureEnvironment, BusinessDevData
        from src.models.prototype_testing import PrototypeTestResult
        from src.models.vos_records import DocumentRecord

        venture = (
            VentureRecord.query
            .filter_by(user_id=user_id, is_active=True)
            .order_by(VentureRecord.version.desc(), VentureRecord.id.desc())
            .first()
        )
        venture_id = venture.id if venture else None

        founder_profile = (
            FounderReadinessProfile.query
            .filter_by(user_id=user_id)
            .order_by(FounderReadinessProfile.id.desc())
            .first()
        )

        mvr = (
            MarketValidityReport.query
            .filter_by(user_id=user_id, venture_id=venture_id)
            .order_by(MarketValidityReport.id.desc())
            .first()
        )
        market_ctx = (
            MarketContext.query
            .filter_by(user_id=user_id)
            .order_by(MarketContext.id.desc())
            .first()
        )

        blueprint = (
            BusinessPillarsBlueprint.query
            .filter_by(user_id=user_id, venture_id=venture_id)
            .order_by(BusinessPillarsBlueprint.id.desc())
            .first()
        )
        pillars_data = (
            BusinessPillarsData.query
            .filter_by(user_id=user_id)
            .first()
        )

        environment = (
            VentureEnvironment.query
            .filter_by(user_id=user_id, venture_id=venture_id)
            .order_by(VentureEnvironment.id.desc())
            .first()
        )
        business_dev = (
            BusinessDevData.query
            .filter_by(user_id=user_id)
            .first()
        )

        documents = (
            DocumentRecord.query
            .filter_by(user_id=user_id, venture_id=venture_id, phase=6)
            .order_by(DocumentRecord.id.desc())
            .all()
        )

        phase5_result = (
            ConceptTestResult.query
            .filter_by(user_id=user_id, venture_id=venture_id)
            .order_by(ConceptTestResult.generated_at.desc())
            .first()
            or ConceptTestResult.query.filter_by(user_id=user_id).order_by(ConceptTestResult.generated_at.desc()).first()
        )
        phase7_result = (
            PrototypeTestResult.query
            .filter_by(user_id=user_id, venture_id=venture_id)
            .order_by(PrototypeTestResult.generated_at.desc())
            .first()
            or PrototypeTestResult.query.filter_by(user_id=user_id).order_by(PrototypeTestResult.generated_at.desc()).first()
        )

        return {
            'venture': venture,
            'founder_profile': founder_profile,
            'mvr': mvr,
            'market_ctx': market_ctx,
            'blueprint': blueprint,
            'pillars_data': pillars_data,
            'environment': environment,
            'business_dev': business_dev,
            'documents': documents,
            'phase5_result': phase5_result,
            'phase7_result': phase7_result,
        }

    def generate_audience_document(
        self,
        user_id: int,
        target: str,
        branding: str = 'NO_BRANDING',
        brand_name: str = '',
    ) -> Dict[str, Any]:
        """
        Assemble the audience-specific startup blueprint document data.
        Returns a dict conforming to the audience document contract.
        """
        canonical_target = normalize_target_key(target)
        if not canonical_target:
            raise ValueError(f"Unsupported audience target: {target}. Must be one of: {list(AUDIENCE_TARGETS.keys())}")

        branding_mode = normalize_branding_mode(branding)
        cleaned_brand_name = str(brand_name or '').strip()[:120]
        config = AUDIENCE_TARGETS[canonical_target]

        ctx = self.gather_venture_context(user_id)
        venture = ctx['venture']
        founder = ctx['founder_profile']
        mvr = ctx['mvr']
        market_ctx = ctx['market_ctx']
        bp = ctx['blueprint']
        p_data = ctx['pillars_data']
        env = ctx['environment']
        bd_data = ctx['business_dev']

        # Determine venture name
        venture_name = 'Venture Blueprint'
        if venture:
            venture_name = (
                getattr(venture, 'idea_clarified', None)
                or getattr(venture, 'idea_raw', None)
                or 'Venture Blueprint'
            )
        venture_name = str(venture_name).strip()[:180] or 'Venture Blueprint'

        # Pull pillar and survey answers
        pillars = (p_data.pillars if p_data else {}) or {}
        bd_responses = (bd_data.responses if bd_data else {}) or {}
        bp_data = (bp.blueprint_data if bp else {}) or {}
        env_data = (env.environment_data if env else {}) or {}
        mvr_data = (mvr.report_data if mvr else {}) or {}

        # Brand label
        if branding_mode == 'NO_BRANDING':
            brand_label = ''
        elif branding_mode == 'CO_BRANDED':
            brand_label = f"Prepared with {cleaned_brand_name}" if cleaned_brand_name else "Co-branded draft"
        else:
            brand_label = f"Prepared for {cleaned_brand_name}" if cleaned_brand_name else "White-label draft"

        # Structured financials
        financial_model = bp_data.get('financial_model') or {}
        if not isinstance(financial_model, dict):
            financial_model = {'status': 'NOT_PROVIDED', 'missing_inputs': []}

        # Determine if venture is on the Stichting track
        is_stichting_track = (
            getattr(venture, 'entity_track', None) == 'STICHTING'
            or getattr(venture, 'legal_form', None) in ('stichting', 'stichting_anbi')
        )

        # Build tailored sections
        sections = self._build_sections(
            target=canonical_target,
            venture=venture,
            venture_name=venture_name,
            founder=founder,
            mvr_data=mvr_data,
            market_ctx=market_ctx,
            pillars=pillars,
            bp_data=bp_data,
            bd_responses=bd_responses,
            env_data=env_data,
            financial_model=financial_model,
            phase5_result=ctx.get('phase5_result'),
            phase7_result=ctx.get('phase7_result'),
        )

        if canonical_target == 'GRANT_PROPOSAL' and is_stichting_track:
            stichting_sections = self._build_stichting_beleidsplan_sections(
                venture=venture,
                venture_name=venture_name,
                pillars=pillars,
                bd_responses=bd_responses,
                financial_model=financial_model,
            )
            sections.extend(stichting_sections)

        warnings = [
            'Audience framing is assembled from verified venture inputs and preliminary validation evidence; it does not replace certified professional, tax, or legal review.',
        ]
        if config.get('warning'):
            warnings.append(config['warning'])
        if canonical_target == 'GRANT_PROPOSAL' and is_stichting_track:
            warnings.append(STICHTING_DOCUMENT_TEMPLATES['ANBI_BELEIDSPLAN']['warning'])

        target_label = (
            f"{config['label']} (Stichting / ANBI Beleidsplan)"
            if canonical_target == 'GRANT_PROPOSAL' and is_stichting_track
            else config['label']
        )

        now_utc = datetime.now(timezone.utc)
        return {
            'title': f"{venture_name} — {target_label}",
            'target': canonical_target,
            'target_label': target_label,
            'purpose': config['purpose'],
            'branding': branding_mode,
            'brand_name': cleaned_brand_name if branding_mode != 'NO_BRANDING' else '',
            'brand_label': brand_label,
            'generated_at': now_utc.isoformat(),
            'venture_name': venture_name,
            'user_id': user_id,
            'entity_track': 'STICHTING' if is_stichting_track else (getattr(venture, 'entity_track', None) or 'COMMERCIAL'),
            'legal_form': getattr(venture, 'legal_form', None),
            'sections': sections,
            'warnings': warnings,
            'review_status': 'DRAFT_FOR_FOUNDER_REVIEW',
            'financial_model': financial_model,
            'coherence_score': bp.coherence_score if bp else None,
            'readiness_score': env.readiness_score if env else None,
        }

    def generate_stichting_beleidsplan(
        self,
        user_id: int,
        branding: str = 'NO_BRANDING',
        brand_name: str = '',
        overrides: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Generate a dedicated Dutch Stichting & ANBI Beleidsplan document (0 credits)."""
        from src.services.stichting_anbi_service import StichtingAnbiService

        branding_mode = normalize_branding_mode(branding)
        cleaned_brand_name = str(brand_name or '').strip()[:120]
        template = STICHTING_DOCUMENT_TEMPLATES['ANBI_BELEIDSPLAN']
        opts = overrides if isinstance(overrides, dict) else {}

        ctx = self.gather_venture_context(user_id)
        venture = ctx['venture']
        bp = ctx['blueprint']
        p_data = ctx['pillars_data']
        env = ctx['environment']
        bd_data = ctx['business_dev']

        venture_name = str(opts.get('venture_name') or '').strip()
        if not venture_name and venture:
            venture_name = (
                getattr(venture, 'idea_clarified', None)
                or getattr(venture, 'idea_raw', None)
                or ''
            )
        venture_name = (venture_name or 'Stichting Initiative').strip()[:180]

        pillars = (p_data.pillars if p_data else {}) or {}
        bd_responses = (bd_data.responses if bd_data else {}) or {}
        bp_data = (bp.blueprint_data if bp else {}) or {}
        financial_model = bp_data.get('financial_model') or {}
        if not isinstance(financial_model, dict):
            financial_model = {'status': 'NOT_PROVIDED', 'missing_inputs': []}

        if branding_mode == 'NO_BRANDING':
            brand_label = ''
        elif branding_mode == 'CO_BRANDED':
            brand_label = f"Prepared with {cleaned_brand_name}" if cleaned_brand_name else "Co-branded draft"
        else:
            brand_label = f"Prepared for {cleaned_brand_name}" if cleaned_brand_name else "White-label draft"

        legal_form = str(
            opts.get('legal_form')
            or getattr(venture, 'legal_form', None)
            or 'stichting_anbi'
        ).strip().lower()

        anbi_check = opts.get('anbi_check')
        subsidy_budget = opts.get('subsidy_budget')
        if not isinstance(subsidy_budget, dict):
            subsidy_budget = StichtingAnbiService.build_subsidy_budget(opts)
        if not isinstance(anbi_check, dict):
            funding_summary = subsidy_budget.get('funding_summary', {})
            has_budget_spend = float(funding_summary.get('total_budget_eur') or 0) > 0
            anbi_eval_payload: Dict[str, Any] = {
                'legal_form': legal_form if legal_form in ('stichting', 'stichting_anbi') else 'stichting_anbi',
                'board_members': opts.get('board_members'),
                'has_liquidation_anbi_clause': bool(opts.get('has_liquidation_anbi_clause', True)),
                'has_beleidsplan': True,
                'has_publication_url': bool(opts.get('publication_url')),
                'integrity_declaration_confirmed': bool(opts.get('integrity_declaration_confirmed', True)),
            }
            if has_budget_spend:
                anbi_eval_payload['algemeen_nut_spend_eur'] = funding_summary['algemeen_nut_program_eur']
                anbi_eval_payload['total_spend_eur'] = funding_summary['total_budget_eur']
            elif opts.get('total_spend_eur') is not None or opts.get('algemeen_nut_spend_eur') is not None:
                anbi_eval_payload['algemeen_nut_spend_eur'] = opts.get('algemeen_nut_spend_eur')
                anbi_eval_payload['total_spend_eur'] = opts.get('total_spend_eur')
            elif opts.get('algemeen_nut_share_percent') is not None:
                anbi_eval_payload['algemeen_nut_share_percent'] = opts.get('algemeen_nut_share_percent')
            anbi_check = StichtingAnbiService.evaluate_anbi_readiness(anbi_eval_payload)

        beleidsplan_payload = StichtingAnbiService.build_beleidsplan_data(
            venture_name=venture_name,
            problem_statement=str(opts.get('mission_problem') or getattr(venture, 'problem_statement', None) or bd_responses.get('bd-s1-1') or ''),
            target_beneficiaries=str(opts.get('target_beneficiaries') or getattr(venture, 'target_user_hypothesis', None) or bd_responses.get('bd-s1-3') or pillars.get('customer_structure') or ''),
            value_proposition=str(opts.get('core_activities') or getattr(venture, 'value_proposition', None) or bd_responses.get('bd-s1-2') or pillars.get('value_proposition') or ''),
            legal_form=legal_form,
            anbi_check=anbi_check,
            subsidy_budget=subsidy_budget,
            board_members=opts.get('board_members'),
            publication_url=str(opts.get('publication_url') or ''),
            rsin=str(opts.get('rsin') or ''),
        )

        explicit_allocation_provided = bool(
            float(beleidsplan_payload['financial_and_subsidy_plan'].get('total_budget_eur') or 0) > 0
            or opts.get('algemeen_nut_share_percent') is not None
            or opts.get('total_spend_eur') is not None
            or opts.get('algemeen_nut_spend_eur') is not None
            or anbi_check.get('spend_allocation_provided')
        )

        sections = [
            {
                'key': 'executive_summary',
                'title': 'Executive Summary & Statutory Basis',
                'items': [
                    {'label': 'Foundation Name', 'value': venture_name, 'source': 'Active Venture Record'},
                    {'label': 'Legal Form', 'value': legal_form.upper(), 'source': 'Art. 2:285 BW'},
                    {'label': 'RSIN', 'value': beleidsplan_payload['anbi_publication_metadata']['rsin'], 'source': 'KvK / Belastingdienst'},
                    {'label': 'ANBI Transparency URL', 'value': beleidsplan_payload['anbi_publication_metadata']['publication_url'], 'source': 'Art. 1a Uitv.reg. AWR'},
                ],
            },
            *self._build_stichting_beleidsplan_sections(
                venture=venture,
                venture_name=venture_name,
                pillars=pillars,
                bd_responses=bd_responses,
                financial_model=financial_model,
                beleidsplan_payload=beleidsplan_payload,
                allocation_provided=explicit_allocation_provided,
            ),
        ]

        now_utc = datetime.now(timezone.utc)
        return {
            'title': beleidsplan_payload['title'],
            'target': 'ANBI_BELEIDSPLAN',
            'target_label': template['label'],
            'purpose': template['purpose'],
            'branding': branding_mode,
            'brand_name': cleaned_brand_name if branding_mode != 'NO_BRANDING' else '',
            'brand_label': brand_label,
            'generated_at': now_utc.isoformat(),
            'venture_name': venture_name,
            'user_id': user_id,
            'entity_track': 'STICHTING',
            'legal_form': legal_form,
            'sections': sections,
            'warnings': [template['warning']],
            'review_status': 'DRAFT_FOR_FOUNDER_REVIEW',
            'financial_model': financial_model,
            'stichting_metadata': beleidsplan_payload,
            'coherence_score': bp.coherence_score if bp else None,
            'readiness_score': env.readiness_score if env else None,
        }

    def _build_stichting_beleidsplan_sections(
        self,
        *,
        venture,
        venture_name: str,
        pillars: dict,
        bd_responses: dict,
        financial_model: dict,
        beleidsplan_payload: Optional[Dict[str, Any]] = None,
        allocation_provided: bool = False,
    ) -> List[Dict[str, Any]]:
        """Build Dutch Stichting & ANBI Beleidsplan + 3-role bestuur sections."""
        if beleidsplan_payload is None:
            from src.services.stichting_anbi_service import StichtingAnbiService
            beleidsplan_payload = StichtingAnbiService.build_beleidsplan_data(
                venture_name=venture_name,
                problem_statement=getattr(venture, 'problem_statement', None) or bd_responses.get('bd-s1-1') or '',
                target_beneficiaries=getattr(venture, 'target_user_hypothesis', None) or bd_responses.get('bd-s1-3') or pillars.get('customer_structure') or '',
                value_proposition=getattr(venture, 'value_proposition', None) or bd_responses.get('bd-s1-2') or pillars.get('value_proposition') or '',
                legal_form=getattr(venture, 'legal_form', None) or 'stichting_anbi',
            )

        mission = beleidsplan_payload['mission_and_activities']
        board = beleidsplan_payload['board_governance']
        fin = beleidsplan_payload['financial_and_subsidy_plan']
        sroi = beleidsplan_payload['sroi_scorecard']
        meta = beleidsplan_payload['anbi_publication_metadata']

        board_display = '\n'.join(
            f"- {m['role']}: {m['name']}" for m in board['members']
        )
        kpi_display = '\n'.join(
            f"- {k['metric']}: {k['target']} ({k['verification_method']})"
            for k in sroi.get('impact_kpis', [])
        )

        has_explicit_allocation = allocation_provided or float(fin.get('total_budget_eur') or 0) > 0
        compliance_label = (
            'Yes'
            if meta['anbi_90_percent_compliant']
            else ('No' if has_explicit_allocation else 'Pending')
        )

        return [
            {
                'key': 'stichting_statuten_and_mission',
                'title': 'Stichting Statuten & Public-Benefit Mission (Doelstelling)',
                'items': [
                    {'label': 'Public-Benefit Challenge', 'value': mission['mission_problem'], 'source': 'Art. 2:285 BW / Phase 2'},
                    {'label': 'Target Beneficiaries', 'value': mission['target_beneficiaries'], 'source': 'Art. 5b AWR'},
                    {'label': 'Concrete Activities & Programs', 'value': mission['core_activities'], 'source': 'Actueel Beleidsplan'},
                    {'label': 'Zero-Profit Distribution (Uitkeringsverbod)', 'value': board['uitkeringsverbod'], 'source': 'Art. 2:285 lid 3 BW'},
                ],
            },
            {
                'key': 'three_role_bestuur_and_beloningsbeleid',
                'title': 'Bestuur Governance (3 Roles) & Beloningsbeleid',
                'items': [
                    {'label': 'Statutory Board Structure', 'value': board_display, 'source': 'Art. 1a lid 1 sub c Uitv.reg. AWR'},
                    {'label': 'Remuneration Policy (Beloningsbeleid)', 'value': board['beloningsbeleid'], 'source': 'Art. 1a lid 1 sub e Uitv.reg. AWR'},
                    {'label': 'Liquidation Surplus Clause (Liquidatiesaldo)', 'value': board['liquidation_clause'], 'source': 'Art. 1a lid 1 sub f Uitv.reg. AWR'},
                ],
            },
            {
                'key': 'algemeen_nut_spend_and_subsidy_plan',
                'title': 'ANBI >= 90% Algemeen Nut Allocation & Subsidy Pipeline',
                'items': [
                    {'label': 'Algemeen Nut Spend Share', 'value': f"{meta['algemeen_nut_share_percent']}% (ANBI >= 90% compliant: {compliance_label})", 'source': 'Art. 5b AWR'},
                    {'label': 'Planned Subsidy & Donation Inflows', 'value': f"EUR {fin['total_funding_eur']:,.2f}", 'source': 'Subsidy & Grant Pipeline'},
                    {'label': 'Planned Year-1 Mission Budget', 'value': f"EUR {fin['total_budget_eur']:,.2f} (Program: EUR {fin['algemeen_nut_program_eur']:,.2f})", 'source': 'Pre-Launch Budget'},
                    {'label': 'Pre-Launch Scope Boundary', 'value': beleidsplan_payload['scope_boundary'], 'source': '019-FAB Boundary'},
                ],
                'structured_financials': financial_model,
            },
            {
                'key': 'sroi_impact_scorecard',
                'title': 'Social Return & Impact KPI Scorecard (SROI)',
                'items': [
                    {'label': 'Target Beneficiaries', 'value': sroi['target_beneficiaries_count'], 'source': 'Impact Scorecard'},
                    {'label': 'Cost per Beneficiary', 'value': f"EUR {sroi['cost_per_beneficiary_eur']:,.2f}" if sroi.get('cost_per_beneficiary_eur') is not None else 'Pending budget & beneficiary count', 'source': 'Impact Scorecard'},
                    {'label': 'SROI Ratio Estimate', 'value': f"{sroi['sroi_ratio']}:1" if sroi.get('sroi_ratio') is not None else 'Not estimated yet', 'source': 'Impact Scorecard'},
                    {'label': 'Impact KPIs', 'value': kpi_display, 'source': 'Impact Scorecard'},
                ],
            },
        ]

    def _build_sections(
        self,
        target: str,
        venture,
        venture_name: str,
        founder,
        mvr_data: dict,
        market_ctx,
        pillars: dict,
        bp_data: dict,
        bd_responses: dict,
        env_data: dict,
        financial_model: dict,
        phase5_result=None,
        phase7_result=None,
    ) -> List[Dict[str, Any]]:
        """Construct modular audience-tailored sections based on target requirements."""

        def item(label: str, val: Any, source: str = '') -> Dict[str, Any]:
            display_val = val if val not in (None, '') else 'Not provided yet'
            return {'label': label, 'value': display_val, 'source': source}

        p5_signal = getattr(phase5_result, 'adoption_signal', None)
        p5_decision = getattr(phase5_result, 'decision', None)
        p5_summary = f"{p5_signal} ({p5_decision})" if p5_signal else None
        p7_readiness = getattr(phase7_result, 'scale_readiness', None)
        p7_score = getattr(phase7_result, 'scale_score', None)
        p7_decision = getattr(phase7_result, 'decision', None)
        p7_summary = (
            f"{p7_readiness} · Score {p7_score}/100 ({p7_decision})"
            if p7_readiness is not None
            else None
        )

        # Values from Phase 1
        founder_type = getattr(founder, 'founder_type', None) or 'Not evaluated'
        readiness_lvl = getattr(founder, 'overall_readiness_level', None)
        founder_summary = (
            f"Founder Type: {founder_type} · Overall Readiness: {readiness_lvl}/5"
            if readiness_lvl is not None else f"Founder Type: {founder_type}"
        )

        # Values from Phase 2
        problem = getattr(venture, 'problem_statement', None) or bd_responses.get('bd-s1-1') or ''
        target_customer = getattr(venture, 'target_user_hypothesis', None) or bd_responses.get('bd-s1-3') or pillars.get('customer_structure') or ''
        val_prop = getattr(venture, 'value_proposition', None) or bd_responses.get('bd-s1-2') or pillars.get('value_proposition') or ''
        sector = getattr(venture, 'sector', None) or 'General'

        # Values from Phase 3
        validity_score = mvr_data.get('validity_score')
        validity_verdict = mvr_data.get('verdict') or mvr_data.get('final_recommendation') or 'Validation ongoing'
        pricing_note = bp_data.get('pricing_funding_assumptions') or ''

        # Values from Phase 4
        revenue_model = pillars.get('revenue_model') or bd_responses.get('bd-s2-1') or ''
        cost_logic = pillars.get('cost_structure') or bd_responses.get('bd-s2-3') or ''
        delivery_model = pillars.get('delivery_model') or bd_responses.get('bd-s3-2') or ''
        positioning = pillars.get('market_positioning') or bd_responses.get('bd-s1-4') or ''
        metrics = pillars.get('success_metrics') or ''
        risk_register = bp_data.get('risk_register') or []

        # Values from Phase 6
        legal_structure = bd_responses.get('bd-s4-1') or pillars.get('legal_structure') or 'Pending formation'
        key_processes = bd_responses.get('bd-s4-2') or pillars.get('operations') or ''
        tools_systems = bd_responses.get('bd-s4-3') or ''
        professional_support = bd_responses.get('bd-s4-4') or ''
        first_customers = bd_responses.get('bd-s3-1') or ''
        partnerships = bd_responses.get('bd-s3-4') or ''
        milestones = bd_responses.get('bd-s3-3') or ''
        top_risks = bd_responses.get('bd-s5-1') or bp_data.get('major_risks') or ''
        mitigations = bd_responses.get('bd-s5-2') or ''
        next_30 = bd_responses.get('bd-s5-3') or ''
        next_60 = bd_responses.get('bd-s5-4') or ''
        next_90 = bd_responses.get('bd-s5-5') or ''

        sections = []

        # ── 1. Executive Summary (common to all) ──────────────────────────────
        sections.append({
            'key': 'executive_summary',
            'title': 'Executive Summary',
            'items': [
                item('Venture Name', venture_name, 'Active Venture Record'),
                item('Core Problem', problem, 'Phase 2 · Problem Statement'),
                item('Value Proposition', val_prop, 'Phase 4 · Value Proposition'),
                item('Target Customer / Market', target_customer, 'Phase 2/4 · Target Segments'),
                item('Industry Sector', sector.replace('_', ' ').title(), 'Venture Profile'),
            ],
        })

        if target == 'MENTOR_BRIEF':
            sections.append({
                'key': 'founder_profile',
                'title': 'Founder Background & Readiness',
                'items': [
                    item('Founder Profile', founder_summary, 'Phase 1 · Founder Profile'),
                    item('Execution Strengths & Focus', getattr(founder, 'execution_archetype', None) or 'Hands-on founder', 'Phase 1 Profile'),
                    item('Primary Advisory Objectives', 'Clarifying strategic blindspots, risk validation, and go-to-market acceleration', 'Mentor Scope'),
                ],
            })
            sections.append({
                'key': 'market_and_offer',
                'title': 'Market Validation & Customer Discovery',
                'items': [
                    item('Target Audience', target_customer, 'Phase 3/4 Customer Structure'),
                    item('Validation Status', f"Validity Score: {validity_score}/100 — {validity_verdict}" if validity_score is not None else validity_verdict, 'Phase 3 Market Research'),
                    item('Concept Test Adoption Signal', p5_summary, 'Phase 5 Concept Testing'),
                    item('Prototype Scale Readiness', p7_summary, 'Phase 7 Prototype Testing'),
                    item('Unique Selling Proposition', positioning, 'Phase 4 Market Positioning'),
                    item('First Customer Approach', first_customers, 'Phase 6 Go-To-Market'),
                ],
            })
            sections.append({
                'key': 'business_model',
                'title': 'Business & Commercial Model',
                'items': [
                    item('Revenue Architecture', revenue_model, 'Phase 4 Revenue Model'),
                    item('Pricing & WTP Observations', pricing_note, 'Phase 3/4 Financial Assumptions'),
                    item('Cost Structure Logic', cost_logic, 'Phase 4 Cost Structure'),
                ],
            })
            sections.append({
                'key': 'execution_and_operations',
                'title': 'Operating Architecture & Key Tools',
                'items': [
                    item('Key Operating Processes', key_processes, 'Phase 6 Operations'),
                    item('Tooling & Infrastructure', tools_systems, 'Phase 6 Systems'),
                    item('Legal / Corporate Structure', legal_structure, 'Phase 6 Legal'),
                ],
            })
            sections.append({
                'key': 'risk_controls',
                'title': 'Known Risks & Mitigations',
                'items': [
                    item('Top Strategic Risks', top_risks, 'Phase 6 Risk Register'),
                    item('Current Mitigation Plan', mitigations, 'Phase 6 Risk Register'),
                ],
                'risk_register': risk_register,
            })
            sections.append({
                'key': 'guidance_requests_and_roadmap',
                'title': 'Immediate 30/60/90-Day Roadmap & Discussion Topics',
                'items': [
                    item('Next 30 Days Focus', next_30, 'Phase 6 Roadmap'),
                    item('Next 60 Days Milestones', next_60, 'Phase 6 Roadmap'),
                    item('Next 90 Days Objectives', next_90, 'Phase 6 Roadmap'),
                    item('Key Questions for Mentor', '1. Feasibility of first customer acquisition channels\n2. Capital efficiency and runway preservation\n3. Regulatory or partnership considerations', 'Advisory Alignment'),
                ],
            })

        elif target == 'INVESTOR_PITCH_DECK':
            sections.append({
                'key': 'market_opportunity',
                'title': 'Market Opportunity & Problem Space',
                'items': [
                    item('Problem Statement', problem, 'Phase 2 Venture Record'),
                    item('Target Market & User Segment', target_customer, 'Phase 3 Market Research'),
                    item('Validation Evidence', f"Market Validity Score: {validity_score}/100 ({validity_verdict})" if validity_score is not None else validity_verdict, 'Phase 3 Market Research'),
                    item('Concept & Prototype Proof', p7_summary or p5_summary, 'Phase 5/7 Real-World Evidence'),
                ],
            })
            sections.append({
                'key': 'value_proposition_and_offer',
                'title': 'Solution & Defensibility',
                'items': [
                    item('Value Proposition', val_prop, 'Phase 4 Value Proposition'),
                    item('Competitive Advantage & Moat', positioning, 'Phase 4 Positioning'),
                    item('Delivery Architecture', delivery_model, 'Phase 4 Delivery Model'),
                ],
            })
            sections.append({
                'key': 'business_model',
                'title': 'Business Model & Unit Economics',
                'items': [
                    item('Revenue Model', revenue_model, 'Phase 4 Business Model'),
                    item('Pricing Strategy', pricing_note, 'Phase 4 Financial Model'),
                    item('Cost Structure & Gross Margins', cost_logic, 'Phase 4 Cost Structure'),
                    item('Success KPIs', metrics, 'Phase 4 Metrics'),
                ],
            })
            sections.append({
                'key': 'financial_projections',
                'title': 'Financial Projections & Capital Efficiency',
                'items': [
                    item('Starting Capital Available', f"€{financial_model.get('starting_cash_available', 0):,.2f}" if financial_model.get('starting_cash_available') is not None else 'Not calculated', 'Phase 4 Financial Model'),
                    item('Estimated Runway', f"{financial_model.get('estimated_runway_months')} months" if financial_model.get('estimated_runway_months') is not None else 'No burn calculated', 'Phase 4 Financial Model'),
                    item('Projected Break-Even', f"Year {financial_model.get('break_even_year')}" if financial_model.get('break_even_year') else 'Beyond Year 3', 'Phase 4 Financial Model'),
                ],
                'structured_financials': financial_model,
            })
            sections.append({
                'key': 'go_to_market_and_channels',
                'title': 'Go-To-Market & Traction',
                'items': [
                    item('Early Adopter Strategy', first_customers, 'Phase 6 Go-To-Market'),
                    item('Acquisition Channels', delivery_model, 'Phase 6 Customer Acquisition'),
                    item('Strategic Partnerships', partnerships, 'Phase 6 Partnerships'),
                    item('Launch Milestones', milestones, 'Phase 6 Milestones'),
                ],
            })
            sections.append({
                'key': 'risk_controls',
                'title': 'Key Risks & Sensitivity Analysis',
                'items': [
                    item('Identified Risks', top_risks, 'Phase 6 Risk Register'),
                    item('Mitigations & Contingency', mitigations, 'Phase 6 Risk Register'),
                ],
                'risk_register': risk_register,
            })
            sections.append({
                'key': 'roadmap_and_milestones',
                'title': 'Execution Roadmap & Milestones',
                'items': [
                    item('Immediate Execution (30 Days)', next_30, 'Phase 6 Roadmap'),
                    item('Scaling Milestone (60 Days)', next_60, 'Phase 6 Roadmap'),
                    item('Expansion Target (90 Days)', next_90, 'Phase 6 Roadmap'),
                ],
            })

        elif target == 'BANK_BUSINESS_PLAN':
            sections.append({
                'key': 'legal_and_governance',
                'title': 'Legal Structure & Corporate Governance',
                'items': [
                    item('Corporate / Legal Form', legal_structure, 'Phase 6 Legal'),
                    item('Professional Advisory & Accounting', professional_support, 'Phase 6 Support'),
                    item('Operational Readiness Level', f"{env_data.get('readiness_score', 0)}/100 · {env_data.get('decision', 'IN_PROGRESS')}", 'Phase 6 Environment'),
                ],
            })
            sections.append({
                'key': 'commercial_model',
                'title': 'Commercial Model & Revenue Generation',
                'items': [
                    item('Revenue Streams', revenue_model, 'Phase 4 Revenue Model'),
                    item('Pricing Model & Billing', pricing_note, 'Phase 4 Financials'),
                    item('Cost Structure & Fixed/Variable Split', cost_logic, 'Phase 4 Cost Structure'),
                    item('Customer Base & Contracts', first_customers, 'Phase 6 Customers'),
                ],
            })
            sections.append({
                'key': 'financial_projections',
                'title': 'Three-Year Financial Projections',
                'items': [
                    item('Starting Capital Buffer', f"€{financial_model.get('starting_cash_available', 0):,.2f}" if financial_model.get('starting_cash_available') is not None else 'Not calculated', 'Phase 4 Model'),
                    item('Projected Break-Even Year', f"Year {financial_model.get('break_even_year')}" if financial_model.get('break_even_year') else 'Beyond Year 3', 'Phase 4 Model'),
                    item('Operating Runway Reserve', f"{financial_model.get('estimated_runway_months')} months" if financial_model.get('estimated_runway_months') is not None else 'Under review', 'Phase 4 Model'),
                ],
                'structured_financials': financial_model,
            })
            sections.append({
                'key': 'cashflow_and_liquidity_controls',
                'title': 'Cashflow, Working Capital & Liquidity Controls',
                'items': [
                    item('Liquidity Method', financial_model.get('runway_method', 'Starting venture cash divided by monthly operating burn.'), 'Financial Controls'),
                    item('Cash Runway Assessment', f"{financial_model.get('estimated_runway_months', 'N/A')} months buffer against year 1 burn", 'Risk Assessment'),
                    item('Funding Strategy', bd_responses.get('bd-s2-4') or 'Self-funded / debt financing exploration', 'Phase 6 Funding'),
                ],
            })
            sections.append({
                'key': 'operations_and_systems',
                'title': 'Operational Systems & Quality Assurance',
                'items': [
                    item('Core Operational Workflows', key_processes, 'Phase 6 Operations'),
                    item('IT Systems & Accounting Tools', tools_systems, 'Phase 6 Tools'),
                    item('Compliance & Audit Procedures', professional_support, 'Phase 6 Governance'),
                ],
            })
            sections.append({
                'key': 'risk_controls',
                'title': 'Risk Management & Solvency Protection',
                'items': [
                    item('Primary Solvency & Market Risks', top_risks, 'Phase 6 Risk Register'),
                    item('Mitigation Strategies', mitigations, 'Phase 6 Risk Register'),
                ],
                'risk_register': risk_register,
            })

        elif target == 'GRANT_PROPOSAL':
            sections.append({
                'key': 'problem_and_impact',
                'title': 'Societal Challenge & Innovation Opportunity',
                'items': [
                    item('Target Challenge', problem, 'Phase 2 Problem Statement'),
                    item('Societal / Economic Need', target_customer, 'Phase 3 Market Research'),
                    item('Innovation Impact', val_prop, 'Phase 4 Value Proposition'),
                ],
            })
            sections.append({
                'key': 'target_beneficiaries',
                'title': 'Target Beneficiaries & Ecosystem Reach',
                'items': [
                    item('Primary Beneficiaries', target_customer, 'Phase 4 Beneficiary Map'),
                    item('Market Reach Strategy', first_customers, 'Phase 6 Outreach'),
                    item('Collaborators & Partners', partnerships, 'Phase 6 Partnerships'),
                ],
            })
            sections.append({
                'key': 'solution_and_innovation',
                'title': 'Proposed Solution & Methodology',
                'items': [
                    item('Core Innovation Concept', val_prop, 'Phase 4 Value Proposition'),
                    item('Delivery Architecture', delivery_model, 'Phase 4 Delivery Model'),
                    item('Differentiating Advantage', positioning, 'Phase 4 Positioning'),
                ],
            })
            sections.append({
                'key': 'financial_projections',
                'title': 'Budget Feasibility & Financial Sustainability',
                'items': [
                    item('Starting Self-Contribution', f"€{financial_model.get('starting_cash_available', 0):,.2f}" if financial_model.get('starting_cash_available') is not None else 'Not specified', 'Phase 4 Financials'),
                    item('Sustainability Horizon', f"Self-sustaining by Year {financial_model.get('break_even_year')}" if financial_model.get('break_even_year') else 'Requires ongoing grant/revenue support', 'Financial Sustainability'),
                ],
                'structured_financials': financial_model,
            })
            sections.append({
                'key': 'workplan_and_milestones',
                'title': 'Work Plan, Milestones & Deliverables',
                'items': [
                    item('Phase 1 Deliverables (Month 1)', next_30, 'Phase 6 Workplan'),
                    item('Phase 2 Deliverables (Month 2)', next_60, 'Phase 6 Workplan'),
                    item('Phase 3 Deliverables (Month 3)', next_90, 'Phase 6 Workplan'),
                    item('Pilot & Launch Target', milestones, 'Phase 6 Launch Targets'),
                ],
            })
            sections.append({
                'key': 'governance_and_risks',
                'title': 'Project Governance & Risk Management',
                'items': [
                    item('Governance & Legal Setup', legal_structure, 'Phase 6 Legal'),
                    item('Project Risks & Quality Assurance', top_risks, 'Phase 6 Risk Register'),
                    item('Risk Mitigations', mitigations, 'Phase 6 Risk Register'),
                ],
                'risk_register': risk_register,
            })

        elif target == 'PARTNER_PROPOSAL':
            sections.append({
                'key': 'partnership_opportunity',
                'title': 'Strategic Collaboration Opportunity',
                'items': [
                    item('Joint Opportunity Focus', problem, 'Phase 2 Problem Space'),
                    item('Mutual Value Proposition', val_prop, 'Phase 4 Value Proposition'),
                    item('Strategic Fit', partnerships, 'Phase 6 Partnerships'),
                ],
            })
            sections.append({
                'key': 'shared_market_and_customers',
                'title': 'Shared Audience & Customer Benefits',
                'items': [
                    item('Target Audience Alignment', target_customer, 'Phase 4 Customer Structure'),
                    item('Customer Discovery Evidence', f"Validity Score: {validity_score}/100 ({validity_verdict})" if validity_score is not None else validity_verdict, 'Phase 3 Market Research'),
                    item('Shared Market Advantage', positioning, 'Phase 4 Positioning'),
                ],
            })
            sections.append({
                'key': 'offer_and_channel_synergy',
                'title': 'Channel Synergy & Distribution',
                'items': [
                    item('Distribution Architecture', delivery_model, 'Phase 4 Delivery Channels'),
                    item('Commercial Alignment', revenue_model, 'Phase 4 Revenue Model'),
                    item('Joint Go-To-Market Route', first_customers, 'Phase 6 Channel Strategy'),
                ],
            })
            sections.append({
                'key': 'operational_responsibilities',
                'title': 'Operational Roles & Governance',
                'items': [
                    item('Operating Workflows', key_processes, 'Phase 6 Operations'),
                    item('Shared Systems & Tools', tools_systems, 'Phase 6 Tools'),
                    item('Legal & Governance Foundation', legal_structure, 'Phase 6 Legal'),
                ],
            })
            sections.append({
                'key': 'collaboration_risks_and_governance',
                'title': 'Shared Risks & Joint Mitigations',
                'items': [
                    item('Collaboration Risks', top_risks, 'Phase 6 Risk Register'),
                    item('Risk Mitigations', mitigations, 'Phase 6 Risk Register'),
                ],
                'risk_register': risk_register,
            })

        elif target == 'COFOUNDER_BRIEF':
            sections.append({
                'key': 'venture_vision',
                'title': 'Venture Vision & Problem Space',
                'items': [
                    item('Core Mission', val_prop, 'Phase 4 Value Proposition'),
                    item('Customer Problem Being Solved', problem, 'Phase 2 Problem Statement'),
                    item('Target Segment', target_customer, 'Phase 4 Customer Segments'),
                ],
            })
            sections.append({
                'key': 'problem_and_solution',
                'title': 'Product Architecture & Differentiation',
                'items': [
                    item('Solution Architecture', delivery_model, 'Phase 4 Delivery Model'),
                    item('Unfair Competitive Advantage', positioning, 'Phase 4 Positioning'),
                    item('Market Validation Signal', f"Validity Score: {validity_score}/100 ({validity_verdict})" if validity_score is not None else validity_verdict, 'Phase 3 Validation'),
                ],
            })
            sections.append({
                'key': 'business_model_overview',
                'title': 'Business Model & Unit Economics',
                'items': [
                    item('Revenue Architecture', revenue_model, 'Phase 4 Revenue Model'),
                    item('Pricing & Cash Assumptions', pricing_note, 'Phase 4 Financials'),
                    item('Cost & Resource Requirements', cost_logic, 'Phase 4 Cost Structure'),
                    item('Capital Runway', f"{financial_model.get('estimated_runway_months', 'N/A')} months buffer" if financial_model.get('estimated_runway_months') else 'TBD', 'Phase 4 Financial Model'),
                ],
                'structured_financials': financial_model,
            })
            sections.append({
                'key': 'operational_setup',
                'title': 'Operating Setup & Infrastructure',
                'items': [
                    item('Core Processes', key_processes, 'Phase 6 Operations'),
                    item('Tooling & Tech Stack', tools_systems, 'Phase 6 Tools'),
                    item('Legal Form', legal_structure, 'Phase 6 Legal'),
                ],
            })
            sections.append({
                'key': 'founding_team_and_capabilities',
                'title': 'Founding Team Archetype & Complementary Needs',
                'items': [
                    item('Current Founder Archetype', founder_summary, 'Phase 1 Founder Profile'),
                    item('Co-Founder Role Needed', 'Complementary leadership in technical execution, product architecture, or commercial growth', 'Team Composition'),
                    item('Core Culture & Values', 'Data-driven validation, transparent execution, iterative learning', 'Founding Principles'),
                ],
            })
            sections.append({
                'key': 'immediate_30_60_90_roadmap',
                'title': 'Immediate 30/60/90-Day Execution Roadmap',
                'items': [
                    item('Month 1 Milestone (Sprint 1)', next_30, 'Phase 6 Roadmap'),
                    item('Month 2 Milestone (Sprint 2)', next_60, 'Phase 6 Roadmap'),
                    item('Month 3 Milestone (Sprint 3)', next_90, 'Phase 6 Roadmap'),
                ],
            })

        return sections

    def render_audience_html(self, doc_data: Dict[str, Any]) -> str:
        """Render a print-ready, professional HTML representation of the audience document."""
        title = escape_html(doc_data['title'], quote=True)
        target_label = escape_html(doc_data['target_label'], quote=True)
        purpose = escape_html(doc_data['purpose'], quote=True)
        venture_name = escape_html(doc_data['venture_name'], quote=True)
        brand_label = escape_html(doc_data.get('brand_label', ''), quote=True)
        branding_mode = doc_data.get('branding', 'NO_BRANDING')
        generated_at = escape_html(doc_data['generated_at'][:16].replace('T', ' '), quote=True)

        header_platform_tag = ''
        if branding_mode == 'NO_BRANDING':
            header_platform_tag = '<p style="font-size:11px;font-weight:700;color:#6366f1;text-transform:uppercase;letter-spacing:0.08em;margin:0 0 6px">CHANGEPRENEURSHIP PLATFORM · STARTUP BLUEPRINT</p>'
        elif branding_mode == 'CO_BRANDED':
            partner_name = escape_html(doc_data.get('brand_name', 'Partner'), quote=True)
            header_platform_tag = f'<p style="font-size:11px;font-weight:700;color:#6366f1;text-transform:uppercase;letter-spacing:0.08em;margin:0 0 6px">CHANGEPRENEURSHIP · PREPARED WITH {partner_name}</p>'
        else:  # WHITE_LABEL
            brand_display = escape_html(doc_data.get('brand_name', 'Executive Briefing'), quote=True)
            header_platform_tag = f'<p style="font-size:11px;font-weight:700;color:#475569;text-transform:uppercase;letter-spacing:0.08em;margin:0 0 6px">{brand_display}</p>'

        brand_badge = f'<span style="font-size:11px;font-weight:600;padding:3px 10px;border-radius:99px;background:#eef2ff;color:#4f46e5;border:1px solid #c7d2fe">{brand_label}</span>' if brand_label else ''

        # Render sections
        sections_html = ''
        for sec in doc_data.get('sections', []):
            sec_title = escape_html(sec['title'], quote=True)
            items_html = ''
            for itm in sec.get('items', []):
                itm_label = escape_html(itm['label'], quote=True)
                val = itm.get('value', '')
                source = escape_html(itm.get('source', ''), quote=True)
                source_html = f'<p style="font-size:10px;color:#9ca3af;margin:2px 0 0">Source: {source}</p>' if source else ''

                if isinstance(val, (dict, list)):
                    rendered_val = escape_html(json.dumps(val, indent=2, ensure_ascii=False), quote=True)
                    val_str = f'<pre style="white-space:pre-wrap;font-size:12px;color:#334155;background:#f8fafc;padding:8px;border-radius:6px;border:1px solid #e2e8f0;margin:4px 0">{rendered_val}</pre>'
                else:
                    safe_val = escape_html(str(val), quote=True).replace('\n', '<br />')
                    val_str = f'<p style="margin:4px 0;font-size:13px;color:#1e293b;line-height:1.5">{safe_val}</p>'

                items_html += f'''
                <div style="margin-bottom:14px;padding:12px 14px;background:#fdfdfe;border:1px solid #e2e8f0;border-radius:8px">
                  <p style="font-size:10.5px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:0.04em;margin:0 0 4px">{itm_label}</p>
                  {val_str}
                  {source_html}
                </div>'''

            # Check if section has structured financials table
            fin_table_html = ''
            fin_model = sec.get('structured_financials')
            if fin_model and fin_model.get('status') == 'COMPUTED' and fin_model.get('projections'):
                rows = ''
                for proj in fin_model['projections']:
                    y = proj['year']
                    rev = f"€{proj['revenue']:,.2f}"
                    cst = f"€{proj['costs']:,.2f}"
                    prf = f"€{proj['operating_profit']:,.2f}"
                    mrg = f"{proj.get('operating_margin_percent', '—')}%"
                    prf_col = '#059669' if proj['operating_profit'] >= 0 else '#d97706'
                    rows += f'''
                    <tr style="border-bottom:1px solid #e2e8f0">
                      <td style="padding:8px 10px;font-weight:600">Year {y}</td>
                      <td style="padding:8px 10px">{rev}</td>
                      <td style="padding:8px 10px">{cst}</td>
                      <td style="padding:8px 10px;font-weight:600;color:{prf_col}">{prf}</td>
                      <td style="padding:8px 10px">{mrg}</td>
                    </tr>'''

                fin_table_html = f'''
                <div style="margin:16px 0;overflow-x:auto">
                  <table style="width:100%;border-collapse:collapse;font-size:12px;background:#ffffff;border:1px solid #cbd5e1;border-radius:8px">
                    <thead>
                      <tr style="background:#f1f5f9;text-align:left;color:#475569;font-size:11px;text-transform:uppercase">
                        <th style="padding:8px 10px">Period</th>
                        <th style="padding:8px 10px">Revenue</th>
                        <th style="padding:8px 10px">Costs</th>
                        <th style="padding:8px 10px">Operating Result</th>
                        <th style="padding:8px 10px">Margin</th>
                      </tr>
                    </thead>
                    <tbody>{rows}</tbody>
                  </table>
                </div>'''

            # Check if section has structured risk register
            risk_table_html = ''
            risks = sec.get('risk_register')
            if risks and isinstance(risks, list):
                r_rows = ''
                for r in risks:
                    r_risk = escape_html(r.get('risk', ''), quote=True)
                    r_lik = r.get('likelihood', '—')
                    r_imp = r.get('impact', '—')
                    r_mit = escape_html(r.get('mitigation', ''), quote=True)
                    r_rows += f'''
                    <tr style="border-bottom:1px solid #f1f5f9">
                      <td style="padding:8px 10px;font-weight:500;color:#1e293b">{r_risk}</td>
                      <td style="padding:8px 10px;text-align:center">{r_lik}/5</td>
                      <td style="padding:8px 10px;text-align:center">{r_imp}/5</td>
                      <td style="padding:8px 10px;color:#475569">{r_mit}</td>
                    </tr>'''
                if r_rows:
                    risk_table_html = f'''
                    <div style="margin:16px 0;overflow-x:auto">
                      <table style="width:100%;border-collapse:collapse;font-size:11.5px;background:#ffffff;border:1px solid #e2e8f0;border-radius:8px">
                        <thead>
                          <tr style="background:#f8fafc;text-align:left;color:#64748b;font-size:10.5px;text-transform:uppercase">
                            <th style="padding:8px 10px">Risk Description</th>
                            <th style="padding:8px 10px;text-align:center">Likelihood</th>
                            <th style="padding:8px 10px;text-align:center">Impact</th>
                            <th style="padding:8px 10px">Mitigation Measure</th>
                          </tr>
                        </thead>
                        <tbody>{r_rows}</tbody>
                      </table>
                    </div>'''

            sections_html += f'''
            <section style="margin-bottom:28px">
              <h2 style="font-size:16px;font-weight:700;color:#0f172a;margin:0 0 12px;padding-bottom:6px;border-bottom:2px solid #e2e8f0">{sec_title}</h2>
              {items_html}
              {fin_table_html}
              {risk_table_html}
            </section>'''

        # Render warnings
        warnings_html = ''
        for w in doc_data.get('warnings', []):
            safe_w = escape_html(w, quote=True)
            warnings_html += f'<li style="margin-bottom:4px">{safe_w}</li>'

        footer_text = (
            f"Exported {generated_at} UTC · Changepreneurship Platform"
            if branding_mode != 'WHITE_LABEL'
            else f"Exported {generated_at} UTC · Executive Startup Blueprint"
        )

        return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{title}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; max-width: 860px; margin: 36px auto; padding: 0 28px; color: #0f172a; background: #ffffff; line-height: 1.45; }}
  @media print {{
    body {{ margin: 0; padding: 18px; max-width: 100%; }}
    .no-print {{ display: none !important; }}
    section {{ page-break-inside: avoid; }}
  }}
</style>
</head>
<body>
  <div class="no-print" style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:12px 16px;margin-bottom:24px;font-size:13px;color:#334155;display:flex;align-items:center;justify-content:space-between">
    <span>Print or save as PDF via your browser shortcut (<strong>Ctrl+P</strong> / Cmd+P).</span>
    <span style="font-size:12px;color:#64748b">Audience Export · {target_label}</span>
  </div>

  <header style="border-bottom:2px solid #cbd5e1;padding-bottom:18px;margin-bottom:28px">
    {header_platform_tag}
    <h1 style="font-size:24px;font-weight:800;color:#0f172a;margin:0 0 6px;letter-spacing:-0.02em">{title}</h1>
    <p style="font-size:14px;color:#475569;margin:0 0 12px;font-weight:500">{venture_name}</p>
    <div style="background:#f1f5f9;border-left:4px solid #6366f1;padding:10px 14px;border-radius:4px;margin-bottom:14px">
      <p style="font-size:12.5px;color:#334155;margin:0">{purpose}</p>
    </div>
    <div style="display:flex;align-items:center;flex-wrap:wrap;gap:8px">
      <span style="font-size:11px;font-weight:700;padding:3px 10px;border-radius:99px;background:#ecfdf5;color:#059669;border:1px solid #a7f3d0">FOUNDER REVIEW DRAFT</span>
      {brand_badge}
      <span style="font-size:12px;color:#64748b;margin-left:auto">Generated: {generated_at}</span>
    </div>
  </header>

  <main>
    {sections_html}

    <div style="margin-top:32px;background:#fefce8;border:1px solid #fef08a;border-radius:8px;padding:14px 18px;font-size:12px;color:#854d0e">
      <p style="font-weight:700;margin:0 0 6px;text-transform:uppercase;letter-spacing:0.04em;font-size:11px">Review & Compliance Disclaimers</p>
      <ul style="margin:0;padding-left:18px">
        {warnings_html}
      </ul>
    </div>
  </main>

  <footer style="margin-top:40px;padding-top:16px;border-top:1px solid #e2e8f0;font-size:11px;color:#94a3b8;display:flex;justify-content:space-between">
    <span>{footer_text}</span>
    <span>Target: {target_label}</span>
  </footer>
</body>
</html>'''

    def render_audience_markdown(self, doc_data: Dict[str, Any]) -> str:
        """Render a clean Markdown representation of the audience document."""
        title = doc_data['title']
        brand_label = doc_data.get('brand_label', '')
        branding = f"\n_{brand_label}_\n" if brand_label else ""
        purpose = doc_data['purpose']

        lines = [
            f"# {title}",
            branding,
            f"> {purpose}",
            "",
        ]

        for sec in doc_data.get('sections', []):
            lines.append(f"## {sec['title']}\n")
            for itm in sec.get('items', []):
                val = itm.get('value', '')
                source = f" _(Source: {itm['source']})_" if itm.get('source') else ""
                lines.append(f"- **{itm['label']}:** {val}{source}")
            lines.append("")

        lines.append("## Review & Compliance Notes\n")
        for w in doc_data.get('warnings', []):
            lines.append(f"- {w}")
        lines.append("")

        return "\n".join(lines)
