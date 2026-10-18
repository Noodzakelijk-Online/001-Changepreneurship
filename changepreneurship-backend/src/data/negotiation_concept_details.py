"""Source-scoped negotiation concepts kept inside the venture Brain."""

NEGOTIATION_SOURCES = {
    'pon_negotiation_preparation': {
        'title': 'Harvard Law School Program on Negotiation: A Negotiation Preparation Checklist',
        'url': 'https://www.pon.harvard.edu/daily/negotiation-skills-daily/negotiation-preparation-checklist/',
        'checked_on': '2026-10-14', 'access_scope': 'public_university_guidance',
    },
    'pon_principled_negotiation': {
        'title': 'Harvard Law School Program on Negotiation: Principled Negotiation',
        'url': 'https://www.pon.harvard.edu/daily/negotiation-skills-daily/principled-negotiation-focus-interests-create-value/',
        'checked_on': '2026-10-14', 'access_scope': 'public_university_guidance',
    },
    'pon_contingent_agreement': {
        'title': 'Harvard Law School Program on Negotiation: Contingent Agreements',
        'url': 'https://www.pon.harvard.edu/daily/dealmaking-daily/contingent-contract/',
        'checked_on': '2026-10-14', 'access_scope': 'public_university_guidance',
    },
}

_NEGOTIATION_SCOPE = (
    'Private decision context only. No negotiation score, deal recommendation, '
    'legal or contract advice, inferred counterpart position, contact permission '
    'or agreement execution. Treat reported terms and alternatives as founder-owned '
    'claims and retain their scope, source and review status.'
)


def _entry(identity, concept, definition, question, example, index_id, components,
           source_ids, related=(), prerequisites=()):
    return {
        'knowledge_id': identity,
        'concept': concept,
        'index_ids': [index_id],
        'definition': definition,
        'formula': None,
        'formula_status': 'not_applicable',
        'formula_scope': _NEGOTIATION_SCOPE,
        'diagnostic_question': question,
        'venture_phase': 'governance',
        'example': example,
        'prerequisites': list(prerequisites),
        'related_concepts': list(related),
        'components': list(components),
        'source_ids': list(source_ids),
        'content_version': 1,
    }


_INDEX_PREFIX = 'negotiation_influence_and_communication__'
_RELATIONSHIP = 'external_relationships'
_COMMERCIAL = 'sales_operations'
_PROCUREMENT = 'supply_chain'
_GOVERNANCE = 'governance_decisions'
_OWNERSHIP = 'ownership_rights'

NEGOTIATION_CONCEPT_DETAILS = [
    _entry(
        'negotiation_position', 'Position',
        'A stated outcome or demand in a negotiation; it may not reveal the underlying need or concern.',
        'What outcome has been stated, and which underlying reasons have actually been confirmed rather than inferred?',
        'A prospective partner asks for weekly reports. The request is recorded separately from any confirmed reason, such as oversight or confidentiality.',
        _INDEX_PREFIX + 'position',
        [_RELATIONSHIP, _COMMERCIAL, _PROCUREMENT, _GOVERNANCE],
        ['pon_principled_negotiation'], related=['Interest', 'Negotiation'],
    ),
    _entry(
        'negotiation_interest', 'Interest',
        'A need, concern, priority or motivation that helps explain a party’s stated position; it must be confirmed, not inferred.',
        'What concern or priority has each party itself described, and what remains unknown?',
        'A supplier requests a longer lead time. The venture records only the supplier’s reported reason after it is stated, not a guessed capacity issue.',
        _INDEX_PREFIX + 'interest',
        [_RELATIONSHIP, _COMMERCIAL, _PROCUREMENT, _GOVERNANCE],
        ['pon_principled_negotiation'], related=['Position', 'Integrative negotiation'],
    ),
    _entry(
        'negotiation_batna', 'BATNA',
        'The founder-described best course of action if the current negotiation ends without agreement.',
        'What specific course would the venture pursue if no agreement is reached, and what evidence supports its feasibility?',
        'A venture records a second sourcing route as a possible no-deal option; the record does not verify that route or select a supplier.',
        _INDEX_PREFIX + 'batna',
        [_RELATIONSHIP, _COMMERCIAL, _PROCUREMENT, _OWNERSHIP, _GOVERNANCE],
        ['pon_negotiation_preparation', 'pon_principled_negotiation'],
        related=['Reservation value', 'ZOPA', 'Negotiation preparation'],
    ),
    _entry(
        'negotiation_reservation_value', 'Reservation value',
        'A party’s reported least-favorable acceptable outcome for a stated issue, considered against its no-deal alternative.',
        'Has the founder explicitly stated an acceptable boundary for this issue, or would recording one require an unsupported inference?',
        'A founder-reported maximum delivery delay is kept as a proposed boundary; the system does not infer it from cash, capacity or prior choices.',
        _INDEX_PREFIX + 'reservation_value',
        [_RELATIONSHIP, _COMMERCIAL, _PROCUREMENT, _OWNERSHIP],
        ['pon_negotiation_preparation'],
        related=['BATNA', 'Aspiration point', 'ZOPA'], prerequisites=['BATNA'],
    ),
    _entry(
        'negotiation_aspiration_point', 'Aspiration point',
        'A founder-reported preferred outcome for a stated negotiation issue, distinct from a minimum acceptable boundary.',
        'Which outcome is preferred, and how is it distinguished from the no-deal alternative and the minimum acceptable boundary?',
        'A venture records a preferred service level separately from its minimum acceptable service; neither is presented as market-validated.',
        _INDEX_PREFIX + 'aspiration_point',
        [_RELATIONSHIP, _COMMERCIAL, _PROCUREMENT, _OWNERSHIP],
        ['pon_negotiation_preparation'],
        related=['Reservation value', 'ZOPA'],
    ),
    _entry(
        'negotiation_zopa', 'ZOPA',
        'A possible agreement range where parties’ reported acceptable outcomes overlap across comparable issues; unknown party boundaries cannot be presumed.',
        'Are the parties’ stated boundaries comparable on the same issue and scope, or is any apparent overlap still unknown?',
        'Only after both parties report comparable delivery windows can a potential overlap be described; Changepreneurship does not calculate or declare a deal.',
        _INDEX_PREFIX + 'zopa',
        [_RELATIONSHIP, _COMMERCIAL, _PROCUREMENT, _OWNERSHIP],
        ['pon_negotiation_preparation'],
        related=['BATNA', 'Reservation value', 'Aspiration point'],
        prerequisites=['Reservation value'],
    ),
    _entry(
        'negotiation_objective_criterion', 'Objective criterion',
        'A reference standard that parties may agree to use when considering a disputed term; its authority and relevance still require review.',
        'Which shared reference is proposed, who recognizes it, and what scope or date limits its relevance?',
        'A published benchmark is linked to a proposed service term with its publication date and limitations; it is not treated as a legal requirement.',
        _INDEX_PREFIX + 'objective_criterion',
        [_RELATIONSHIP, _COMMERCIAL, _PROCUREMENT, _OWNERSHIP, _GOVERNANCE],
        ['pon_negotiation_preparation', 'pon_principled_negotiation'],
        related=['Negotiation preparation'],
    ),
    _entry(
        'negotiation_contingent_agreement', 'Contingent agreement',
        'A proposed conditional arrangement whose terms depend on a stated future event or observation.',
        'What future event would change the proposed terms, how would it be observed, and what still needs human or legal review?',
        'A proposed service review after a delivery milestone remains a plan until the parties report an agreement and its terms.',
        _INDEX_PREFIX + 'contingent_agreement',
        [_RELATIONSHIP, _COMMERCIAL, _PROCUREMENT, 'planning_projects_change'],
        ['pon_contingent_agreement'], related=['Negotiation', 'Trade-off'],
    ),
    _entry(
        'negotiation_integrative', 'Integrative negotiation',
        'An approach that explores different underlying priorities and possible trade-offs across issues to look for potential joint value.',
        'Which issues may matter differently to each party, and what has each party confirmed rather than assumed?',
        'Parties may value timing and support differently; a possible trade-off is recorded as an option, not as mutual benefit or agreement.',
        _INDEX_PREFIX + 'integrative_negotiation',
        [_RELATIONSHIP, _COMMERCIAL, _PROCUREMENT, _OWNERSHIP, _GOVERNANCE],
        ['pon_principled_negotiation'],
        related=['Interest', 'Trade-off', 'Logrolling'],
    ),
]
