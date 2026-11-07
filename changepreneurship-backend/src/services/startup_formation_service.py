"""
Startup Formation & Legal Entity Service
=========================================
Advises early-stage entrepreneurs on Dutch/EU legal entity selection,
liability protection, tax break-even points, and step-by-step KvK formation.

Non-legal disclaimer: Provides business analysis and diagnostic checklists,
not formal legal, notary, or tax advice.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Any


@dataclass
class FormationStep:
    id: str
    title: str
    description: str
    authority: str
    estimated_cost_eur: float
    estimated_days: int
    mandatory: bool
    status: str  # 'NOT_STARTED' | 'IN_PROGRESS' | 'COMPLETED'


@dataclass
class LegalEntityOption:
    entity_code: str  # 'EENMANSZAAK' | 'BV' | 'VOF' | 'STICHTING'
    name: str
    liability_type: str  # 'PERSONAL_UNLIMITED' | 'LIMITED_CORPORATE' | 'JOINT_AND_SEVERAL'
    setup_friction: str  # 'INSTANT' | 'LOW' | 'MEDIUM_NOTARY'
    annual_compliance_cost_est_eur: float
    tax_framework: str
    pros: List[str]
    cons: List[str]
    best_for: str


class StartupFormationService:
    """Diagnostic evaluator for startup legal formation and registration."""

    ENTITIES: Dict[str, LegalEntityOption] = {
        'EENMANSZAAK': LegalEntityOption(
            entity_code='EENMANSZAAK',
            name='Eenmanszaak (Sole Proprietorship)',
            liability_type='PERSONAL_UNLIMITED',
            setup_friction='INSTANT',
            annual_compliance_cost_est_eur=600.0,
            tax_framework='Inkomstenbelasting Box 1 (progressive 36.97% - 49.5%) with MKB-winstvrijstelling & startersaftrek.',
            pros=[
                'Setup within 1 hour at KvK (€80.10 fee, no civil-law notary required)',
                'Generous tax deductions in the first 3 years (startersaftrek, zelfstandigenaftrek)',
                '13.31% MKB-winstvrijstelling on operational profit',
                'Minimal administrative overhead for solo ventures',
            ],
            cons=[
                'Full personal liability for company obligations and debts',
                'Private assets (savings, home) are legally exposed to creditors',
                'Cannot issue equity shares to co-founders or investors',
                'Tax disadvantageous at higher profit levels (> €70,000 - €90,000 net profit)',
            ],
            best_for='Solo founders testing early services, consultancies, or low-liability validation before raising capital.',
        ),
        'BV': LegalEntityOption(
            entity_code='BV',
            name='Besloten Vennootschap (Private Limited Company)',
            liability_type='LIMITED_CORPORATE',
            setup_friction='MEDIUM_NOTARY',
            annual_compliance_cost_est_eur=2200.0,
            tax_framework='Vennootschapsbelasting (19% up to €200k, 25.8% above) + Box 2 dividend tax (24.5% - 33%).',
            pros=[
                'Corporate limited liability shields personal private assets',
                'Standard vehicle for raising pre-seed/seed funding from angel investors & VCs',
                'Can allocate equity, options (ESOP), and vesting schedules to co-founders and team',
                'Tax efficient for ventures generating net profit above €80,000 - €100,000',
                'Professional commercial stature with international enterprise clients',
            ],
            cons=[
                'Requires civil-law notary deed of incorporation (€400 - €1,000 one-off)',
                'Mandatory annual financial statements filing at KvK',
                'DGA customary salary requirement (gebruikelijkloonregeling, ~€56,000 benchmark unless startup dispensation granted)',
                'Higher yearly accounting and compliance maintenance costs',
            ],
            best_for='Multi-founder startups, software/SaaS, ventures with external capital, high commercial liability, or scalable IP.',
        ),
        'VOF': LegalEntityOption(
            entity_code='VOF',
            name='Vennootschap onder Firma (General Partnership)',
            liability_type='JOINT_AND_SEVERAL',
            setup_friction='LOW',
            annual_compliance_cost_est_eur=900.0,
            tax_framework='Each partner is taxed individually under Inkomstenbelasting Box 1 on their profit share.',
            pros=[
                'Fast multi-founder registration at KvK without notary incorporation deed',
                'Partners each benefit from individual entrepreneurial deductions',
                'Flexible partnership profit sharing agreement (VOF contract)',
            ],
            cons=[
                'Hoofdelijke aansprakelijkheid: each partner is 100% personally liable for actions/debts of other partners',
                'Severe personal risk if a co-founder incurs unauthorized company obligations',
                'Incompatible with venture capital or professional angel investment',
            ],
            best_for='Two or more trusted partners in low-liability, low-capital service businesses.',
        ),
        'STICHTING': LegalEntityOption(
            entity_code='STICHTING',
            name='Stichting (Foundation) / Coöperatie (Impact Entity)',
            liability_type='LIMITED_CORPORATE',
            setup_friction='MEDIUM_NOTARY',
            annual_compliance_cost_est_eur=1200.0,
            tax_framework='Exempt or corporate tax depending on commercial activity; ANBI tax-exempt status possible.',
            pros=[
                'Perfect alignment with social impact, non-profit, or civic missions',
                'Eligible for philanthropic grants, municipal subsidies, and gift tax exemptions',
                'Independent governance board protection',
            ],
            cons=[
                'Cannot distribute profits to founders or board members (strictly mission-bound)',
                'Cannot issue equity shares for financial returns',
            ],
            best_for='Mission-driven initiatives, civic platforms, and non-profit impact ventures.',
        ),
    }

    @classmethod
    def evaluate(cls, payload: Dict[str, Any]) -> Dict[str, Any]:
        founder_count = int(payload.get('founder_count') or 1)
        projected_profit = float(payload.get('projected_annual_profit_eur') or 0.0)
        liability_risk = (payload.get('liability_risk') or 'MEDIUM').upper()
        seeking_equity = bool(payload.get('seeking_equity_funding', False))
        is_social_impact = bool(payload.get('social_impact_priority', False))

        # Decision scoring logic
        recommendation_code = 'EENMANSZAAK'
        rationale: List[str] = []

        if is_social_impact and not seeking_equity and payload.get('for_profit') is False:
            recommendation_code = 'STICHTING'
            rationale.append("Mission-first social impact prioritized over commercial dividend distribution.")
        elif seeking_equity or founder_count > 1 or liability_risk == 'HIGH' or projected_profit >= 85000:
            recommendation_code = 'BV'
            if seeking_equity:
                rationale.append("External equity investors require a BV corporate structure with tradeable share classes.")
            if founder_count > 1:
                rationale.append("Multi-founder venture requires clear share allocations, vesting provisions, and personal liability ringfencing.")
            if liability_risk == 'HIGH':
                rationale.append("High commercial liability requires corporate shielding to safeguard personal assets.")
            if projected_profit >= 85000:
                rationale.append(f"Projected profit of €{projected_profit:,.0f} exceeds the BV corporate tax crossover threshold (~€80k-€90k).")
        else:
            recommendation_code = 'EENMANSZAAK'
            rationale.append("Solo founder with early-stage validation needs: minimal setup friction and maximum initial tax deductions.")

        rec_entity = cls.ENTITIES[recommendation_code]

        # Standard formation checklist for the recommended entity
        checklist = cls._build_checklist(recommendation_code)

        return {
            'recommended_entity': asdict(rec_entity),
            'recommendation_code': recommendation_code,
            'decision_rationale': rationale,
            'all_entity_options': [asdict(e) for e in cls.ENTITIES.values()],
            'formation_checklist': [asdict(s) for s in checklist],
            'tax_break_even_point_eur': 85000.0,
            'disclaimer': (
                "This assessment is a business decision tool. "
                "Consult a Dutch civil-law notary (notaris) and tax advisor (belastingadviseur) "
                "before executing formal incorporation deeds."
            ),
        }

    @classmethod
    def _build_checklist(cls, entity_code: str) -> List[FormationStep]:
        steps = [
            FormationStep(
                id='step_name_check',
                title='Venture Trade Name Clearance (Handelsnaamcheck)',
                description='Check the KvK commercial register and Benelux Trademarks Office (BOIP) for conflicting names.',
                authority='KvK / BOIP',
                estimated_cost_eur=0.0,
                estimated_days=1,
                mandatory=True,
                status='NOT_STARTED',
            ),
        ]

        if entity_code == 'BV':
            steps.extend([
                FormationStep(
                    id='step_shareholder_agreement',
                    title='Draft Founders & Shareholder Agreement (SHA)',
                    description='Formulate share percentages, 4-year reverse vesting schedule, decision rights, and drag/tag-along clauses.',
                    authority='Legal Counsel / Co-founders',
                    estimated_cost_eur=450.0,
                    estimated_days=5,
                    mandatory=True,
                    status='NOT_STARTED',
                ),
                FormationStep(
                    id='step_notary_incorporation',
                    title='Civil-Law Notary Deed of Incorporation (Oprichtingsakte)',
                    description='Execute the formal deed of incorporation and articles of association (statuten) at a notary.',
                    authority='Civil-Law Notary (Notaris)',
                    estimated_cost_eur=650.0,
                    estimated_days=7,
                    mandatory=True,
                    status='NOT_STARTED',
                ),
                FormationStep(
                    id='step_ubo_registration',
                    title='UBO Register Filing (Ultimate Beneficial Owners)',
                    description='Register all shareholders holding 25% or more equity in the National UBO Register.',
                    authority='KvK UBO Register',
                    estimated_cost_eur=0.0,
                    estimated_days=2,
                    mandatory=True,
                    status='NOT_STARTED',
                ),
            ])
        else:
            steps.append(
                FormationStep(
                    id='step_kvk_registration',
                    title='KvK In-Person Registration Appointment',
                    description='Register the venture at the local Chamber of Commerce (KvK) office with valid government ID.',
                    authority='Kamer van Koophandel (KvK)',
                    estimated_cost_eur=80.10,
                    estimated_days=2,
                    mandatory=True,
                    status='NOT_STARTED',
                )
            )

        steps.extend([
            FormationStep(
                id='step_bank_account',
                title='Dedicated Business Bank Account (Zakelijke Rekening)',
                description='Open a business bank account in the company name with IBAN to strictly separate personal and commercial cash flow.',
                authority='Licensed Bank (e.g. Bunq, ABN AMRO, ING, Rabobank)',
                estimated_cost_eur=120.0,
                estimated_days=3,
                mandatory=True,
                status='NOT_STARTED',
            ),
            FormationStep(
                id='step_tax_id_setup',
                title='Tax Identification & BTW/VAT Administration',
                description='Confirm receipt of RSIN/BTW-id from Belastingdienst; configure quarterly VAT filing ledger.',
                authority='Belastingdienst',
                estimated_cost_eur=0.0,
                estimated_days=10,
                mandatory=True,
                status='NOT_STARTED',
            ),
            FormationStep(
                id='step_ip_assignment',
                title='Intellectual Property (IP) Transfer Agreement',
                description='Formally assign all founder-authored code, designs, and domain names into company ownership.',
                authority='Internal Legal Record',
                estimated_cost_eur=0.0,
                estimated_days=2,
                mandatory=True,
                status='NOT_STARTED',
            ),
        ])

        return steps
