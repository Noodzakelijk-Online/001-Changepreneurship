"""
Dutch Stichting & ANBI Venture-Building Service ([FEAT-STG-01])
================================================================
Deterministic pre-launch evaluation, governance verification, >= 90% algemeen nut
spend allocator, subsidy/grant budget planner, SROI scorecard, and ANBI Beleidsplan
assembler for Dutch foundations (stichtingen).

Boundaries & Invariants:
- 0 AI credits: pure deterministic Python / Decimal arithmetic.
- Pre-launch scope boundary (019-FAB): prepares statuten, 3-role bestuur,
  ANBI beleidsplan, and pre-launch subsidy budgets; stops cleanly before ongoing
  post-launch daily bookkeeping, VAT return filing, payroll, or invoicing.
- Non-legal planning guidance: consult a Dutch civil-law notary (notaris) and
  Belastingdienst ANBI specialist before executing statutory deeds or filings.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, List, Optional


ANBI_PUBLIC_BENEFIT_MIN_PERCENT = Decimal('90.00')
REQUIRED_BOARD_ROLES = ('voorzitter', 'secretaris', 'penningmeester')
VALID_ENTITY_TRACKS = frozenset({'COMMERCIAL', 'STICHTING'})
VALID_LEGAL_FORMS = frozenset({
    'eenmanszaak',
    'bv',
    'vof',
    'stichting',
    'stichting_anbi',
})
STICHTING_LEGAL_FORMS = frozenset({'stichting', 'stichting_anbi'})

STICHTING_VALIDATION_ERRORS = frozenset({
    'Payload must be a JSON object',
    'algemeen_nut_share_percent must be between 0 and 100',
    'total_spend_eur cannot be negative',
    'algemeen_nut_spend_eur cannot be negative',
    'algemeen_nut_spend_eur cannot exceed total_spend_eur',
    'Board members list is invalid',
    'Subsidy sources list is invalid',
    'Spend items must be non-negative numbers',
    'legal_form must be stichting or stichting_anbi for stichting endpoints',
    'entity_track must be COMMERCIAL or STICHTING',
    'legal_form must be eenmanszaak, bv, vof, stichting, or stichting_anbi',
    'target_format must be json, html, markdown, or pdf',
    'branding must be NO_BRANDING, CO_BRANDED, or WHITE_LABEL',
})

PRE_LAUNCH_SCOPE_BOUNDARY = (
    'Pre-launch venture-building scope only (019-FAB boundary): covers statuten '
    'preparation, 3-role bestuur governance, ANBI beleidsplan, and Day-1 subsidy '
    'budgets. Ongoing daily bookkeeping, BTW/VAT filings, payroll, and operational '
    'invoicing belong in post-launch accounting (019-FAB).'
)

NON_LEGAL_DISCLAIMER = (
    'Deterministic planning checklist based on Art. 2:285 BW and Art. 5b AWR. '
    'Not formal notary, legal, or Belastingdienst tax advice; verify statutory '
    'deeds with a Dutch civil-law notary (notaris).'
)

SUBSIDY_SOURCE_CATALOG: Dict[str, Dict[str, Any]] = {
    'MUNICIPAL_SUBSIDY': {
        'label': 'Municipal Subsidy (Gemeente / Wmo / Cultuur)',
        'label_nl': 'Gemeentelijke Subsidie (Wmo / Participatie / Cultuur)',
        'typical_lead_days': 90,
        'co_financing_common': False,
    },
    'ORANJE_FONDS': {
        'label': 'Oranje Fonds (Social Cohesion & Volunteering)',
        'label_nl': 'Oranje Fonds (Sociale Cohesie & Vrijwilligers)',
        'typical_lead_days': 75,
        'co_financing_common': True,
    },
    'VSBFONDS': {
        'label': 'VSBfonds (People, Society & Culture)',
        'label_nl': 'VSBfonds (Mens & Maatschappij / Kunst & Cultuur)',
        'typical_lead_days': 60,
        'co_financing_common': True,
    },
    'RVO_EU_GRANT': {
        'label': 'RVO / ZonMw / EU Public Innovation Grant',
        'label_nl': 'RVO / ZonMw / Europese Subsidie',
        'typical_lead_days': 120,
        'co_financing_common': True,
    },
    'PHILANTHROPIC_FUND': {
        'label': 'Philanthropic Vermogensfonds (e.g. Kansfonds, Cultuurfonds)',
        'label_nl': 'Vermogensfonds (bijv. Kansfonds, Cultuurfonds)',
        'typical_lead_days': 60,
        'co_financing_common': True,
    },
    'PRIVATE_DONATIONS': {
        'label': 'Private Donations & ANBI Gift Agreements (Periodieke Giften)',
        'label_nl': 'Particuliere Giften & Periodieke Schenkingen',
        'typical_lead_days': 14,
        'co_financing_common': False,
    },
    'MISSION_EARNED_INCOME': {
        'label': 'Mission-Aligned Earned Revenue (ANBI Commercial Boundary)',
        'label_nl': 'Maatschappelijke Opbrengsten (binnen ANBI-grenzen)',
        'typical_lead_days': 30,
        'co_financing_common': False,
    },
}


@dataclass(frozen=True)
class StatutoryCheckItem:
    id: str
    title: str
    title_nl: str
    citation: str
    passed: bool
    mandatory_for_anbi: bool
    detail: str
    remediation: str


def _to_decimal(value: Any, *, field_name: str = 'value', default: Optional[Decimal] = None) -> Decimal:
    if value is None or value == '':
        if default is not None:
            return default
        raise ValueError(field_name)
    if isinstance(value, bool):
        raise ValueError(field_name)
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(field_name) from exc


def _quantize_2(value: Decimal) -> Decimal:
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def normalize_entity_track(raw_track: Any, legal_form: Any = None) -> Optional[str]:
    """Normalize optional entity_track ('COMMERCIAL' | 'STICHTING') with validation."""
    if raw_track not in (None, ''):
        if not isinstance(raw_track, str):
            raise ValueError('entity_track must be COMMERCIAL or STICHTING')
        cleaned = raw_track.strip().upper()
        if cleaned not in VALID_ENTITY_TRACKS:
            raise ValueError('entity_track must be COMMERCIAL or STICHTING')
        return cleaned
    if legal_form not in (None, ''):
        norm_form = normalize_legal_form(legal_form)
        return 'STICHTING' if norm_form in STICHTING_LEGAL_FORMS else 'COMMERCIAL'
    return None


def normalize_legal_form(raw_form: Any) -> Optional[str]:
    """Normalize optional legal_form with validation."""
    if raw_form in (None, ''):
        return None
    if not isinstance(raw_form, str):
        raise ValueError('legal_form must be eenmanszaak, bv, vof, stichting, or stichting_anbi')
    cleaned = raw_form.strip().lower()
    if cleaned not in VALID_LEGAL_FORMS:
        raise ValueError('legal_form must be eenmanszaak, bv, vof, stichting, or stichting_anbi')
    return cleaned


class StichtingAnbiService:
    """Deterministic evaluator and planner for Dutch Stichting & ANBI ventures."""

    NOTARY_STATUTEN_CHECKLIST: List[Dict[str, Any]] = [
        {
            'id': 'stg_statuten_purpose',
            'title': 'Statutory Public-Benefit Purpose Clause (Doelomschrijving)',
            'title_nl': 'Statutaire Doelomschrijving (>= 90% Algemeen Nut)',
            'authority': 'Notaris & Belastingdienst ANBI',
            'citation': 'Art. 2:285 lid 1 BW & Art. 5b lid 1 AWR',
            'estimated_cost_eur': 0.0,
            'estimated_days': 3,
            'mandatory': True,
            'description': 'Draft an explicit mission statement demonstrating at least 90% general public benefit (algemeen nut).',
        },
        {
            'id': 'stg_uitkeringsverbod',
            'title': 'Zero-Dividend & No-Profit-Distribution Clause (Uitkeringsverbod)',
            'title_nl': 'Winstuitkeringsverbod & Geen Aandeelhouders',
            'authority': 'Notaris (Statuten)',
            'citation': 'Art. 2:285 lid 3 BW',
            'estimated_cost_eur': 0.0,
            'estimated_days': 1,
            'mandatory': True,
            'description': 'Confirm the foundation has no members/shareholders and prohibits profit distributions to founders or board members.',
        },
        {
            'id': 'stg_three_role_bestuur',
            'title': '3-Role Bestuur & Independent Control (Beschikkingsmachtscriterium)',
            'title_nl': 'Driekoppig Bestuur (Voorzitter, Secretaris, Penningmeester)',
            'authority': 'Notaris & KvK',
            'citation': 'Art. 1a lid 1 sub c Uitvoeringsregeling AWR',
            'estimated_cost_eur': 0.0,
            'estimated_days': 5,
            'mandatory': True,
            'description': 'Appoint separate Voorzitter, Secretaris, and Penningmeester; ensure no single individual or family holds majority asset control.',
        },
        {
            'id': 'stg_beloningsbeleid',
            'title': 'Board Remuneration Policy (Beloningsbeleid)',
            'title_nl': 'Bestuurders Beloningsbeleid (Alleen Onkosten / Vacatiegeld)',
            'authority': 'Belastingdienst ANBI',
            'citation': 'Art. 1a lid 1 sub e Uitvoeringsregeling AWR',
            'estimated_cost_eur': 0.0,
            'estimated_days': 1,
            'mandatory': True,
            'description': 'Document that statutory board members act unpaid, receiving only actual expenses and non-excessive attendance allowances (vacatiegeld).',
        },
        {
            'id': 'stg_liquidation_clause',
            'title': 'ANBI Liquidation Surplus Clause (Bestemming Liquidatiesaldo)',
            'title_nl': 'Liquidatiebepaling naar Soortgelijke ANBI',
            'authority': 'Notaris & Belastingdienst ANBI',
            'citation': 'Art. 1a lid 1 sub f Uitvoeringsregeling AWR',
            'estimated_cost_eur': 0.0,
            'estimated_days': 1,
            'mandatory': True,
            'description': 'Mandate in statuten that any positive balance upon dissolution transfers to another ANBI with a comparable public-benefit purpose.',
        },
        {
            'id': 'stg_notary_incorporation',
            'title': 'Civil-Law Notary Deed of Incorporation (Oprichtingsakte)',
            'title_nl': 'Notariële Oprichtingsakte Stichting',
            'authority': 'Civil-Law Notary (Notaris)',
            'citation': 'Art. 2:286 BW',
            'estimated_cost_eur': 750.0,
            'estimated_days': 7,
            'mandatory': True,
            'description': 'Execute the formal notarial deed of incorporation and statuten (required by Dutch law for all stichtingen).',
        },
        {
            'id': 'stg_kvk_pseudo_ubo',
            'title': 'KvK Registration & Pseudo-UBO Bestuur Filing',
            'title_nl': 'KvK-Inschrijving & Pseudo-UBO Registratie Bestuurders',
            'authority': 'Kamer van Koophandel (KvK)',
            'citation': 'Handelsregisterwet & Art. 10a Handelsregisterbesluit',
            'estimated_cost_eur': 80.10,
            'estimated_days': 3,
            'mandatory': True,
            'description': 'File the notary deed at KvK, obtain RSIN, and register statutory board directors as pseudo-UBOs (no equity owners exist).',
        },
        {
            'id': 'stg_anbi_beleidsplan_pub',
            'title': 'Publish Actueel Beleidsplan & Submit Belastingdienst ANBI Application',
            'title_nl': 'Publiceer Actueel Beleidsplan & Dien ANBI-Aanvraag in',
            'authority': 'Belastingdienst (Kantoor Eindhoven ANBI)',
            'citation': 'Art. 1a lid 1 sub a & j Uitvoeringsregeling AWR',
            'estimated_cost_eur': 0.0,
            'estimated_days': 14,
            'mandatory': True,
            'description': 'Publish RSIN, board names, beloningsbeleid, and current multi-year beleidsplan on a public URL before submitting the ANBI request.',
        },
    ]

    @classmethod
    def evaluate_anbi_readiness(cls, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate Dutch Stichting & ANBI statutory compliance deterministically (0 credits)."""
        if not isinstance(payload, dict):
            raise ValueError('Payload must be a JSON object')

        raw_legal_form = payload.get('legal_form')
        legal_form = normalize_legal_form(raw_legal_form) or 'stichting_anbi'
        if legal_form not in STICHTING_LEGAL_FORMS:
            raise ValueError('legal_form must be stichting or stichting_anbi for stichting endpoints')

        seeking_anbi = payload.get('seeking_anbi')
        if seeking_anbi is None:
            seeking_anbi = legal_form == 'stichting_anbi'
        else:
            seeking_anbi = bool(seeking_anbi)

        # Spend allocation (>= 90.00% algemeen nut check)
        total_spend_raw = payload.get('total_spend_eur')
        algemeen_nut_spend_raw = payload.get('algemeen_nut_spend_eur')
        share_raw = payload.get('algemeen_nut_share_percent')

        spend_allocation_provided = False
        total_spend = Decimal('0.00')
        algemeen_nut_spend = Decimal('0.00')

        if total_spend_raw not in (None, '') or algemeen_nut_spend_raw not in (None, ''):
            total_spend = _to_decimal(total_spend_raw, field_name='total_spend_eur cannot be negative', default=Decimal('0.00'))
            algemeen_nut_spend = _to_decimal(
                algemeen_nut_spend_raw,
                field_name='algemeen_nut_spend_eur cannot be negative',
                default=Decimal('0.00'),
            )
            if total_spend < Decimal('0'):
                raise ValueError('total_spend_eur cannot be negative')
            if algemeen_nut_spend < Decimal('0'):
                raise ValueError('algemeen_nut_spend_eur cannot be negative')
            if algemeen_nut_spend > total_spend:
                raise ValueError('algemeen_nut_spend_eur cannot exceed total_spend_eur')
            if total_spend > Decimal('0'):
                share_pct = _quantize_2((algemeen_nut_spend / total_spend) * Decimal('100'))
                spend_allocation_provided = True
            else:
                share_pct = Decimal('0.00')
        elif share_raw not in (None, ''):
            share_pct = _quantize_2(
                _to_decimal(share_raw, field_name='algemeen_nut_share_percent must be between 0 and 100')
            )
            if share_pct < Decimal('0') or share_pct > Decimal('100'):
                raise ValueError('algemeen_nut_share_percent must be between 0 and 100')
            spend_allocation_provided = True
        else:
            share_pct = Decimal('0.00')

        algemeen_nut_passes = spend_allocation_provided and share_pct >= ANBI_PUBLIC_BENEFIT_MIN_PERCENT

        # 3-role bestuur governance evaluation
        board_members = payload.get('board_members')
        roles_filled = {
            'voorzitter': bool(payload.get('has_voorzitter', False)),
            'secretaris': bool(payload.get('has_secretaris', False)),
            'penningmeester': bool(payload.get('has_penningmeester', False)),
        }
        distinct_named_members = set()
        any_board_salary_flag = bool(payload.get('board_paid_salary', False))
        family_cluster_count = 0

        if board_members is not None:
            if not isinstance(board_members, list):
                raise ValueError('Board members list is invalid')
            roles_filled = {
                'voorzitter': False,
                'secretaris': False,
                'penningmeester': False,
            }
            for member in board_members:
                if not isinstance(member, dict):
                    raise ValueError('Board members list is invalid')
                role_norm = str(member.get('role') or '').strip().lower()
                name_norm = str(member.get('name') or '').strip().lower()
                if name_norm:
                    distinct_named_members.add(name_norm)
                    if role_norm in roles_filled:
                        roles_filled[role_norm] = True
                if bool(member.get('receives_salary', False)):
                    any_board_salary_flag = True
                if bool(member.get('is_family_related', False)):
                    family_cluster_count += 1

        all_three_roles_filled = all(roles_filled.values())
        if board_members is not None:
            all_three_roles_filled = all_three_roles_filled and len(distinct_named_members) >= 3

        single_person_majority_control = bool(payload.get('single_person_majority_control', False))
        if board_members is not None and len(board_members) > 0 and family_cluster_count * 2 > len(board_members):
            single_person_majority_control = True
        independent_control_passes = all_three_roles_filled and not single_person_majority_control

        uitkeringsverbod_passes = bool(payload.get('uitkeringsverbod_confirmed', True)) and not bool(
            payload.get('seeking_equity_or_dividends', False)
        )
        beloningsbeleid_passes = not any_board_salary_flag
        liquidation_clause_passes = bool(payload.get('has_liquidation_anbi_clause', False))
        beleidsplan_passes = bool(payload.get('has_beleidsplan', False))
        publication_passes = bool(payload.get('has_publication_url', False))
        integrity_passes = bool(payload.get('integrity_declaration_confirmed', False))

        checks = [
            StatutoryCheckItem(
                id='algemeen_nut_90_pct',
                title='>= 90% Algemeen Nut Public-Benefit Allocation',
                title_nl='>= 90% Algemeen Nut Besteding & Doelstelling',
                citation='Art. 5b lid 1 AWR',
                passed=algemeen_nut_passes,
                mandatory_for_anbi=True,
                detail=(
                    f'Calculated public-benefit share: {float(share_pct):.2f}% '
                    f'(minimum required: 90.00%).'
                ),
                remediation=(
                    'Allocate at least 90.00% of total mission & operating budget to algemeen nut activities.'
                    if not algemeen_nut_passes else 'Meets the >= 90% ANBI threshold.'
                ),
            ),
            StatutoryCheckItem(
                id='uitkeringsverbod',
                title='Statutory Zero-Profit-Distribution (Uitkeringsverbod)',
                title_nl='Statutair Winstuitkeringsverbod',
                citation='Art. 2:285 lid 3 BW',
                passed=uitkeringsverbod_passes,
                mandatory_for_anbi=True,
                detail='Foundations cannot have shareholders or distribute profits to founders/board.',
                remediation=(
                    'Remove equity/dividend provisions and confirm statutory uitkeringsverbod.'
                    if not uitkeringsverbod_passes else 'No profit-distribution conflict detected.'
                ),
            ),
            StatutoryCheckItem(
                id='three_role_bestuur',
                title='3-Role Bestuur (Voorzitter, Secretaris, Penningmeester)',
                title_nl='Driekoppig Bestuur (Voorzitter, Secretaris, Penningmeester)',
                citation='Art. 1a lid 1 sub c Uitvoeringsregeling AWR',
                passed=all_three_roles_filled,
                mandatory_for_anbi=True,
                detail=(
                    f"Roles assigned — Voorzitter: {roles_filled['voorzitter']}, "
                    f"Secretaris: {roles_filled['secretaris']}, "
                    f"Penningmeester: {roles_filled['penningmeester']}."
                ),
                remediation=(
                    'Assign three distinct persons to Voorzitter, Secretaris, and Penningmeester.'
                    if not all_three_roles_filled else 'All three statutory governance roles assigned.'
                ),
            ),
            StatutoryCheckItem(
                id='beschikkingsmacht',
                title='No Single-Person / Family Majority Control (Beschikkingsmacht)',
                title_nl='Onafhankelijk Bestuur (Beschikkingsmachtscriterium)',
                citation='Art. 1a lid 1 sub c Uitvoeringsregeling AWR',
                passed=not single_person_majority_control,
                mandatory_for_anbi=True,
                detail='No individual or family group may exercise decisive control over foundation assets.',
                remediation=(
                    'Ensure independent voting majority across at least 3 unrelated board members.'
                    if single_person_majority_control else 'Independent governance control preserved.'
                ),
            ),
            StatutoryCheckItem(
                id='beloningsbeleid',
                title='Unpaid Statutory Board (Beloningsbeleid)',
                title_nl='Onbezoldigd Bestuur (Alleen Onkosten / Vacatiegeld)',
                citation='Art. 1a lid 1 sub e Uitvoeringsregeling AWR',
                passed=beloningsbeleid_passes,
                mandatory_for_anbi=True,
                detail='Board members may receive expense reimbursements and non-excessive vacatiegeld, not salaries for board duties.',
                remediation=(
                    'Remove board director salary and restrict compensation to expenses/vacatiegeld.'
                    if not beloningsbeleid_passes else 'Beloningsbeleid conforms to ANBI rules.'
                ),
            ),
            StatutoryCheckItem(
                id='liquidation_clause',
                title='ANBI Liquidation Surplus Clause (Liquidatiesaldo)',
                title_nl='Bestemming Liquidatiesaldo naar ANBI',
                citation='Art. 1a lid 1 sub f Uitvoeringsregeling AWR',
                passed=liquidation_clause_passes,
                mandatory_for_anbi=True,
                detail='Remaining liquidation surplus must transfer to an ANBI with a similar public-benefit mission.',
                remediation=(
                    'Include the mandatory ANBI liquidation clause in the notarial statuten.'
                    if not liquidation_clause_passes else 'Liquidation surplus clause included.'
                ),
            ),
            StatutoryCheckItem(
                id='beleidsplan_and_publication',
                title='Current Beleidsplan & Public ANBI Transparency URL',
                title_nl='Actueel Beleidsplan & Publicatieplicht (RSIN / Bestuur / Budget)',
                citation='Art. 1a lid 1 sub a & j Uitvoeringsregeling AWR',
                passed=beleidsplan_passes and publication_passes,
                mandatory_for_anbi=True,
                detail='ANBI status requires an up-to-date multi-year policy plan (beleidsplan) published online.',
                remediation=(
                    'Export the ANBI beleidsplan and publish statutory transparency data on a public URL.'
                    if not (beleidsplan_passes and publication_passes) else 'Beleidsplan and publication URL ready.'
                ),
            ),
            StatutoryCheckItem(
                id='integrity_declaration',
                title='Board Integrity Verification (Integriteitseis)',
                title_nl='Integriteitsverklaring Bestuurders (Geen Veroordelingen)',
                citation='Art. 5b lid 1 sub b AWR / Art. 1a lid 1 sub d Uitv.reg. AWR',
                passed=integrity_passes,
                mandatory_for_anbi=True,
                detail='Board and policymaking persons must meet statutory integrity requirements.',
                remediation=(
                    'Confirm board integrity declaration prior to Belastingdienst ANBI submission.'
                    if not integrity_passes else 'Integrity declaration confirmed.'
                ),
            ),
        ]

        passed_count = sum(1 for c in checks if c.passed)
        compliance_score = int(round((passed_count / len(checks)) * 100))
        anbi_eligible = all(c.passed for c in checks)
        blockers = [
            {
                'id': c.id,
                'title': c.title,
                'citation': c.citation,
                'remediation': c.remediation,
            }
            for c in checks if not c.passed
        ]

        sbbi_alternative = (
            not anbi_eligible
            and uitkeringsverbod_passes
            and all_three_roles_filled
            and bool(payload.get('social_interest_sbbi', False))
        )

        if anbi_eligible:
            readiness_status = 'ANBI_READY'
        elif sbbi_alternative:
            readiness_status = 'SBBI_ELIGIBLE'
        else:
            readiness_status = 'NEEDS_REMEDIATION'

        return {
            'entity_track': 'STICHTING',
            'legal_form': legal_form,
            'seeking_anbi': seeking_anbi,
            'readiness_status': readiness_status,
            'anbi_eligible': anbi_eligible,
            'sbbi_alternative': sbbi_alternative,
            'compliance_score': compliance_score,
            'algemeen_nut_share_percent': float(share_pct),
            'algemeen_nut_minimum_percent': float(ANBI_PUBLIC_BENEFIT_MIN_PERCENT),
            'algemeen_nut_compliant': algemeen_nut_passes,
            'spend_allocation_provided': spend_allocation_provided,
            'board_governance': {
                'roles_filled': roles_filled,
                'all_three_roles_filled': all_three_roles_filled,
                'independent_control': independent_control_passes,
                'single_person_majority_control': single_person_majority_control,
                'unpaid_board_compliant': beloningsbeleid_passes,
            },
            'checks': [asdict(c) for c in checks],
            'blockers': blockers,
            'notary_statuten_checklist': cls.NOTARY_STATUTEN_CHECKLIST,
            'credit_cost': 0,
            'scope_boundary': PRE_LAUNCH_SCOPE_BOUNDARY,
            'disclaimer': NON_LEGAL_DISCLAIMER,
        }

    @classmethod
    def build_subsidy_budget(cls, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Build deterministic non-profit subsidy/grant budget, >=90% mission check & SROI scorecard (0 credits)."""
        if not isinstance(payload, dict):
            raise ValueError('Payload must be a JSON object')

        sources_input = payload.get('subsidy_sources')
        parsed_sources: List[Dict[str, Any]] = []
        total_funding = Decimal('0.00')

        if sources_input is not None:
            if not isinstance(sources_input, list):
                raise ValueError('Subsidy sources list is invalid')
            for idx, item in enumerate(sources_input):
                if not isinstance(item, dict):
                    raise ValueError('Subsidy sources list is invalid')
                source_type = str(item.get('source_type') or 'MUNICIPAL_SUBSIDY').strip().upper()
                catalog_info = SUBSIDY_SOURCE_CATALOG.get(source_type, SUBSIDY_SOURCE_CATALOG['MUNICIPAL_SUBSIDY'])
                amount = _to_decimal(
                    item.get('amount_eur'),
                    field_name='Spend items must be non-negative numbers',
                    default=Decimal('0.00'),
                )
                if amount < Decimal('0'):
                    raise ValueError('Spend items must be non-negative numbers')
                amount_q = _quantize_2(amount)
                total_funding += amount_q
                parsed_sources.append({
                    'id': str(item.get('id') or f'src_{idx + 1}'),
                    'source_type': source_type,
                    'funder_name': str(item.get('funder_name') or catalog_info['label'])[:120],
                    'amount_eur': float(amount_q),
                    'status': str(item.get('status') or 'PLANNED').strip().upper(),
                    'typical_lead_days': catalog_info['typical_lead_days'],
                    'co_financing_common': catalog_info['co_financing_common'],
                })
        else:
            flat_source_map = (
                ('municipal_subsidy_eur', 'MUNICIPAL_SUBSIDY', 'Municipal Subsidy (Gemeente)'),
                ('oranje_fonds_eur', 'ORANJE_FONDS', 'Oranje Fonds'),
                ('vsbfonds_eur', 'VSBFONDS', 'VSBfonds'),
                ('rvo_grant_eur', 'RVO_EU_GRANT', 'RVO / EU Innovation Grant'),
                ('philanthropic_grants_eur', 'PHILANTHROPIC_FUND', 'Philanthropic Funds'),
                ('private_donations_eur', 'PRIVATE_DONATIONS', 'Private Donations'),
                ('earned_mission_revenue_eur', 'MISSION_EARNED_INCOME', 'Mission-Aligned Earned Revenue'),
            )
            for field_key, source_type, default_name in flat_source_map:
                amt = _to_decimal(
                    payload.get(field_key),
                    field_name='Spend items must be non-negative numbers',
                    default=Decimal('0.00'),
                )
                if amt < Decimal('0'):
                    raise ValueError('Spend items must be non-negative numbers')
                amt_q = _quantize_2(amt)
                if amt_q > Decimal('0'):
                    total_funding += amt_q
                    catalog_info = SUBSIDY_SOURCE_CATALOG[source_type]
                    parsed_sources.append({
                        'id': field_key,
                        'source_type': source_type,
                        'funder_name': default_name,
                        'amount_eur': float(amt_q),
                        'status': 'PLANNED',
                        'typical_lead_days': catalog_info['typical_lead_days'],
                        'co_financing_common': catalog_info['co_financing_common'],
                    })

        program_spend = _quantize_2(
            _to_decimal(
                payload.get('algemeen_nut_program_eur'),
                field_name='Spend items must be non-negative numbers',
                default=Decimal('0.00'),
            )
        )
        fundraising_cost = _quantize_2(
            _to_decimal(
                payload.get('fundraising_cost_eur'),
                field_name='Spend items must be non-negative numbers',
                default=Decimal('0.00'),
            )
        )
        overhead_cost = _quantize_2(
            _to_decimal(
                payload.get('governance_overhead_eur'),
                field_name='Spend items must be non-negative numbers',
                default=Decimal('0.00'),
            )
        )
        cash_reserve = _quantize_2(
            _to_decimal(
                payload.get('cash_reserve_eur'),
                field_name='Spend items must be non-negative numbers',
                default=Decimal('0.00'),
            )
        )

        if any(val < Decimal('0') for val in (program_spend, fundraising_cost, overhead_cost, cash_reserve)):
            raise ValueError('Spend items must be non-negative numbers')

        total_budget = program_spend + fundraising_cost + overhead_cost
        if total_budget > Decimal('0'):
            algemeen_nut_ratio = _quantize_2((program_spend / total_budget) * Decimal('100'))
            anbi_90_compliant = algemeen_nut_ratio >= ANBI_PUBLIC_BENEFIT_MIN_PERCENT
        else:
            algemeen_nut_ratio = Decimal('0.00')
            anbi_90_compliant = False

        funding_gap = max(Decimal('0.00'), total_budget - total_funding)
        surplus_reserve = max(Decimal('0.00'), total_funding - total_budget)

        monthly_burn = _quantize_2(total_budget / Decimal('12')) if total_budget > Decimal('0') else Decimal('0.00')
        monthly_funding_inflow = _quantize_2(total_funding / Decimal('12')) if total_funding > Decimal('0') else Decimal('0.00')
        net_monthly_deficit = monthly_burn - monthly_funding_inflow
        if net_monthly_deficit <= Decimal('0'):
            runway_months: Optional[float] = 999.0
            runway_status = 'FUNDED'
        elif cash_reserve <= Decimal('0'):
            runway_months = 0.0
            runway_status = 'CRITICAL'
        else:
            runway_months = float((cash_reserve / net_monthly_deficit).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))
            if runway_months >= 12.0:
                runway_status = 'COMFORTABLE'
            elif runway_months >= 6.0:
                runway_status = 'CAUTION'
            else:
                runway_status = 'CRITICAL'

        # Single-funder concentration risk
        max_source_share_pct = Decimal('0.00')
        dominant_funder = None
        if total_funding > Decimal('0') and parsed_sources:
            top_source = max(parsed_sources, key=lambda s: s['amount_eur'])
            max_source_share_pct = _quantize_2((Decimal(str(top_source['amount_eur'])) / total_funding) * Decimal('100'))
            dominant_funder = top_source['funder_name']

        concentration_risk = max_source_share_pct > Decimal('70.00')

        # SROI & Social Impact KPI Scorecard
        target_beneficiaries = int(max(0, int(payload.get('target_beneficiaries_count') or 0)))
        estimated_social_value = _quantize_2(
            _to_decimal(
                payload.get('estimated_social_value_eur'),
                field_name='Spend items must be non-negative numbers',
                default=Decimal('0.00'),
            )
        )
        if estimated_social_value < Decimal('0'):
            raise ValueError('Spend items must be non-negative numbers')

        cost_per_beneficiary: Optional[float] = None
        if target_beneficiaries > 0 and total_budget > Decimal('0'):
            cost_per_beneficiary = float(_quantize_2(total_budget / Decimal(target_beneficiaries)))

        sroi_ratio: Optional[float] = None
        if total_budget > Decimal('0') and estimated_social_value > Decimal('0'):
            sroi_ratio = float(_quantize_2(estimated_social_value / total_budget))

        raw_kpis = payload.get('impact_kpis')
        impact_kpis: List[Dict[str, Any]] = []
        if isinstance(raw_kpis, list):
            for kpi in raw_kpis[:10]:
                if isinstance(kpi, dict) and str(kpi.get('metric') or '').strip():
                    impact_kpis.append({
                        'metric': str(kpi['metric']).strip()[:120],
                        'target': str(kpi.get('target') or 'TBD').strip()[:80],
                        'verification_method': str(kpi.get('verification_method') or 'Annual impact report').strip()[:120],
                    })
        if not impact_kpis:
            impact_kpis = [
                {
                    'metric': 'Direct beneficiaries reached (12 months)',
                    'target': str(target_beneficiaries) if target_beneficiaries > 0 else 'Set target count',
                    'verification_method': 'Participant intake & anonymized attendance log',
                },
                {
                    'metric': 'Public-benefit expenditure share (Art. 5b AWR)',
                    'target': '>= 90.00%',
                    'verification_method': 'Annual financial statement & ANBI public disclosure',
                },
                {
                    'metric': 'Multi-funder resilience (no single grant > 70%)',
                    'target': '<= 70.00% max single source',
                    'verification_method': 'Pre-launch subsidy pipeline diversification ledger',
                },
            ]

        warnings: List[str] = []
        if total_budget > Decimal('0') and not anbi_90_compliant:
            warnings.append(
                f'Algemeen nut share is {float(algemeen_nut_ratio):.2f}%, below the 90.00% ANBI statutory minimum (Art. 5b AWR).'
            )
        if concentration_risk and dominant_funder:
            warnings.append(
                f'Funding concentration warning: {dominant_funder} represents {float(max_source_share_pct):.1f}% of planned inflows (>70%).'
            )
        if funding_gap > Decimal('0'):
            warnings.append(
                f'Unfunded Year-1 mission budget gap of EUR {float(funding_gap):,.2f} remains before launch.'
            )

        return {
            'entity_track': 'STICHTING',
            'equity_applicable': False,
            'dividend_distribution_prohibited': True,
            'funding_summary': {
                'total_funding_eur': float(total_funding),
                'total_budget_eur': float(total_budget),
                'algemeen_nut_program_eur': float(program_spend),
                'fundraising_cost_eur': float(fundraising_cost),
                'governance_overhead_eur': float(overhead_cost),
                'funding_gap_eur': float(funding_gap),
                'surplus_reserve_eur': float(surplus_reserve),
                'algemeen_nut_share_percent': float(algemeen_nut_ratio),
                'anbi_90_percent_compliant': anbi_90_compliant,
                'monthly_burn_eur': float(monthly_burn),
                'runway_months': runway_months,
                'runway_status': runway_status,
                'max_single_source_share_percent': float(max_source_share_pct),
                'concentration_risk': concentration_risk,
            },
            'subsidy_sources': parsed_sources,
            'subsidy_catalog': SUBSIDY_SOURCE_CATALOG,
            'sroi_scorecard': {
                'target_beneficiaries_count': target_beneficiaries,
                'cost_per_beneficiary_eur': cost_per_beneficiary,
                'estimated_social_value_eur': float(estimated_social_value),
                'sroi_ratio': sroi_ratio,
                'impact_kpis': impact_kpis,
            },
            'warnings': warnings,
            'credit_cost': 0,
            'scope_boundary': PRE_LAUNCH_SCOPE_BOUNDARY,
            'disclaimer': NON_LEGAL_DISCLAIMER,
        }

    @classmethod
    def build_beleidsplan_data(
        cls,
        *,
        venture_name: str,
        problem_statement: str = '',
        target_beneficiaries: str = '',
        value_proposition: str = '',
        legal_form: str = 'stichting_anbi',
        anbi_check: Optional[Dict[str, Any]] = None,
        subsidy_budget: Optional[Dict[str, Any]] = None,
        board_members: Optional[List[Dict[str, Any]]] = None,
        publication_url: str = '',
        rsin: str = '',
    ) -> Dict[str, Any]:
        """Construct structured Dutch ANBI Beleidsplan data (statutory multi-year policy plan)."""
        anbi_summary = anbi_check or cls.evaluate_anbi_readiness({'legal_form': legal_form})
        budget_summary = subsidy_budget or cls.build_subsidy_budget({})
        funding = budget_summary['funding_summary']
        sroi = budget_summary['sroi_scorecard']

        normalized_board: List[Dict[str, str]] = []
        if isinstance(board_members, list):
            for member in board_members:
                if isinstance(member, dict) and str(member.get('name') or '').strip():
                    normalized_board.append({
                        'name': str(member.get('name', '')).strip()[:100],
                        'role': str(member.get('role', 'Bestuurslid')).strip().title()[:60],
                    })
        if not normalized_board:
            normalized_board = [
                {'name': 'To be appointed (Voorzitter)', 'role': 'Voorzitter (Chair)'},
                {'name': 'To be appointed (Secretaris)', 'role': 'Secretaris (Secretary)'},
                {'name': 'To be appointed (Penningmeester)', 'role': 'Penningmeester (Treasurer)'},
            ]

        has_budget_spend = float(funding.get('total_budget_eur') or 0) > 0
        algemeen_nut_share = (
            funding['algemeen_nut_share_percent']
            if has_budget_spend
            else anbi_summary['algemeen_nut_share_percent']
        )
        anbi_90_compliant = (
            funding['anbi_90_percent_compliant']
            if has_budget_spend
            else anbi_summary['algemeen_nut_compliant']
        )

        return {
            'document_type': 'STICHTING_ANBI_BELEIDSPLAN',
            'title': f'{venture_name} — Stichting & ANBI Beleidsplan',
            'legal_form': legal_form,
            'entity_track': 'STICHTING',
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'statutory_basis': [
                'Art. 2:285 BW (Stichting)',
                'Art. 5b AWR & Art. 1a Uitvoeringsregeling AWR (ANBI)',
            ],
            'anbi_publication_metadata': {
                'rsin': str(rsin or 'Pending KvK/Belastingdienst issuance').strip()[:40],
                'publication_url': str(publication_url or 'Pending public ANBI webpage').strip()[:200],
                'algemeen_nut_share_percent': algemeen_nut_share,
                'anbi_90_percent_compliant': anbi_90_compliant,
            },
            'board_governance': {
                'members': normalized_board,
                'beloningsbeleid': (
                    'Statutory board members receive no salary for board duties; only actual '
                    'documented expenses and non-excessive attendance allowances (vacatiegeld) '
                    'are reimbursed in accordance with Art. 1a lid 1 sub e Uitvoeringsregeling AWR.'
                ),
                'uitkeringsverbod': (
                    'The foundation has no shareholders or members and prohibits any distribution '
                    'of profits to founders or board members (Art. 2:285 lid 3 BW).'
                ),
                'liquidation_clause': (
                    'Upon dissolution, any positive liquidation balance transfers to an ANBI '
                    'with a comparable general public-benefit objective (Art. 1a lid 1 sub f).'
                ),
            },
            'mission_and_activities': {
                'mission_problem': problem_statement or 'Public-benefit challenge to be finalized in Phase 2.',
                'target_beneficiaries': target_beneficiaries or 'General public / target community beneficiaries.',
                'core_activities': value_proposition or 'Concrete public-benefit programs and open knowledge deliverables.',
            },
            'financial_and_subsidy_plan': funding,
            'subsidy_sources': budget_summary['subsidy_sources'],
            'sroi_scorecard': sroi,
            'scope_boundary': PRE_LAUNCH_SCOPE_BOUNDARY,
            'disclaimer': NON_LEGAL_DISCLAIMER,
        }
