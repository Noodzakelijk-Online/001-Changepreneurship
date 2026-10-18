"""Source-scoped strategic-interaction concepts kept inside the venture Brain."""

GAME_THEORY_SOURCES = {
    'stanford_game_theory_2026': {
        'title': 'Stanford Encyclopedia of Philosophy: Game Theory (Summer 2026 Edition)',
        'url': 'https://plato.stanford.edu/archives/sum2026/entries/game-theory/',
        'checked_on': '2026-10-15',
        'access_scope': 'academic_reference_for_formal_models_not_behavioral_prediction_or_legal_advice',
    },
    'yale_econ159_lecture4': {
        'title': 'Open Yale Courses: ECON 159, Lecture 4 — Best Responses in Soccer and Business Partnerships',
        'url': 'https://oyc.yale.edu/economics/econ-159/lecture-4',
        'checked_on': '2026-10-15',
        'access_scope': 'open_university_lecture_not_evidence_about_this_venture_or_its_counterparties',
    },
    'yale_econ159_lecture5': {
        'title': 'Open Yale Courses: ECON 159, Lecture 5 — Nash Equilibrium: Bad Fashion and Bank Runs',
        'url': 'https://oyc.yale.edu/economics/econ-159/lecture-5',
        'checked_on': '2026-10-15',
        'access_scope': 'open_university_lecture_not_a_prediction_of_actual_human_behavior',
    },
}

_SCOPE = (
    'Internal decision context only. A formal game is a model, not a prediction '
    'of actual people or proof of their preferences. Do not infer another party’s '
    'payoffs, intentions or strategy. No scoring, ranking, negotiation advice, '
    'manipulative design, collusion, competition-law determination or action '
    'authorization; use only founder-described choices and verified context.'
)

_INDEX = 'game_theory_and_behavioural_economics__'
_STAKEHOLDERS = 'stakeholder_system'
_COMPETITION = 'competition_ecosystem'
_RELATIONSHIPS = 'external_relationships'
_STRATEGY = 'strategic_choices'
_GOVERNANCE = 'governance_decisions'
_OPERATIONS = 'operations_delivery'


def _entry(identity, concept, definition, question, example, components, sources,
           related=(), index_id=None):
    result = {
        'knowledge_id': identity,
        'concept': concept,
        'definition': definition,
        'formula': None,
        'formula_status': 'not_applicable',
        'formula_scope': _SCOPE,
        'diagnostic_question': question,
        'venture_phase': 'strategy',
        'example': example,
        'prerequisites': [],
        'related_concepts': list(related),
        'components': list(components),
        'source_ids': list(sources),
        'content_version': 1,
    }
    if index_id:
        result['index_ids'] = [_INDEX + index_id]
    return result


GAME_THEORY_CONCEPT_DETAILS = [
    _entry(
        'game_theory_formal_interaction', 'Game theory',
        'A formal way to represent interdependent choices where an outcome for one party can depend on the choices of others.',
        'Which choices are actually interdependent, and what information about other parties is observed rather than assumed?',
        'A venture records that a shared delivery standard depends on choices by both itself and a partner; it does not claim to know the partner’s incentives.',
        [_STAKEHOLDERS, _COMPETITION, _RELATIONSHIPS, _GOVERNANCE],
        ['stanford_game_theory_2026'],
        related=['Player', 'Strategy', 'Payoff'], index_id='game_theory',
    ),
    _entry(
        'game_theory_player', 'Player',
        'A party whose available choices are represented in a particular strategic-interaction model; the model boundary determines who is included.',
        'Which people or organizations are directly part of this decision, and who is affected but should not be treated as a decision-maker in the model?',
        'A supplier is included in a sourcing-choice model only for choices it has actually described; affected workers are separately retained for impact review.',
        [_STAKEHOLDERS, _COMPETITION, _RELATIONSHIPS, _GOVERNANCE],
        ['stanford_game_theory_2026'],
        related=['Game theory', 'Strategy', 'Payoff'], index_id='player',
    ),
    _entry(
        'game_theory_strategy', 'Strategy',
        'A specified plan of choices for a modelled situation, including how choices may depend on information or earlier events.',
        'What choice or contingent plan has the founder actually selected, and which unobserved events or other-party choices would change it?',
        'A venture records its own proposed response if a delivery milestone is missed, while leaving the partner’s response unknown.',
        [_COMPETITION, _RELATIONSHIPS, _STRATEGY, _GOVERNANCE],
        ['stanford_game_theory_2026'],
        related=['Game theory', 'Player', 'Best response', 'Payoff'], index_id='strategy',
    ),
    _entry(
        'game_theory_payoff', 'Payoff',
        'A model-specific representation of how a party ranks outcomes; ordinal values express ordering and do not automatically measure money or welfare.',
        'Whose outcome ranking is represented, what source supports it, and are numbers being mistaken for comparable amounts or real-world utility?',
        'A founder labels timely delivery as preferable to a delay for the venture, without assigning an unsupported monetary value or attributing the same ranking to a supplier.',
        [_COMPETITION, _RELATIONSHIPS, _STRATEGY, _STAKEHOLDERS],
        ['stanford_game_theory_2026'],
        related=['Game theory', 'Player', 'Strategy'], index_id='payoff',
    ),
    _entry(
        'game_theory_dominant_strategy', 'Dominant strategy',
        'A choice that yields an at-least-as-preferred modelled outcome for a party under every specified choice of the other parties, with strict dominance requiring a better outcome throughout.',
        'Are all relevant opposing choices and the party’s own outcome ranking explicitly specified, or is “dominant” being used as an unsupported business superlative?',
        'A founder compares two declared responses across every listed partner response; missing cases prevent a dominance claim.',
        [_COMPETITION, _STRATEGY],
        ['stanford_game_theory_2026', 'yale_econ159_lecture5'],
        related=['Dominated strategy', 'Best response', 'Payoff'], index_id='dominant_strategy',
    ),
    _entry(
        'game_theory_dominated_strategy', 'Dominated strategy',
        'A choice that is worse under the specified model than another available choice for the party across the relevant opposing choices.',
        'Does the alternative remain worse across every modelled case, including ties, missing information and choices excluded from the boundary?',
        'A team labels an option dominated only within a documented set of comparable outcomes and keeps excluded conditions visible.',
        [_COMPETITION, _STRATEGY],
        ['stanford_game_theory_2026', 'yale_econ159_lecture5'],
        related=['Dominant strategy', 'Best response', 'Payoff'], index_id='dominated_strategy',
    ),
    _entry(
        'game_theory_best_response', 'Best response',
        'A party’s most-preferred available choice given a specified set of other parties’ choices and the model’s outcome rankings.',
        'Which choices and preferences are stated or evidenced, and does the result depend on treating an unverified belief as fact?',
        'The founder notes which of its own listed options ranks highest under a disclosed partner scenario, then marks that scenario as unverified.',
        [_COMPETITION, _RELATIONSHIPS, _STRATEGY, _GOVERNANCE],
        ['yale_econ159_lecture4', 'yale_econ159_lecture5'],
        related=['Strategy', 'Payoff', 'Nash equilibrium'], index_id='best_response',
    ),
    _entry(
        'game_theory_nash_equilibrium', 'Nash equilibrium',
        'A profile of choices where each party’s choice is a best response to the other specified choices; it need not be unique, efficient, fair or observed in practice.',
        'Are the model’s choices mutually best responses under explicit assumptions, and what alternative equilibria or evidence limits remain?',
        'A founder describes a conditional, hypothetical set of mutually reinforcing choices and records that it is not a forecast or recommended outcome.',
        [_COMPETITION, _RELATIONSHIPS, _STRATEGY, _STAKEHOLDERS],
        ['stanford_game_theory_2026', 'yale_econ159_lecture5'],
        related=['Best response', 'Strategy', 'Payoff'], index_id='nash_equilibrium',
    ),
    _entry(
        'game_theory_prisoners_dilemma', 'Prisoner\u2019s dilemma',
        'A model in which individually preferred choices can produce a jointly worse outcome than mutual cooperation under the specified payoff structure.',
        'Does the real decision actually have the model’s payoff structure and information conditions, or is the dilemma analogy obscuring other choices or affected groups?',
        'A venture uses the analogy only to discuss a jointly costly response pattern; it does not label a real partner uncooperative or recommend retaliation.',
        [_COMPETITION, _RELATIONSHIPS, _STAKEHOLDERS, _GOVERNANCE],
        ['stanford_game_theory_2026', 'yale_econ159_lecture5'],
        related=['Dominant strategy', 'Dominated strategy', 'Repeated game', 'Cooperation'],
        index_id='prisoner_s_dilemma',
    ),
    _entry(
        'game_theory_coordination_game', 'Coordination game',
        'A model where parties benefit from choosing compatible actions, while more than one coordinated outcome may be possible.',
        'Which choices need to align, who has actually agreed to them, and could a proposed focal option exclude or disadvantage an affected group?',
        'A venture and partner record a proposed shared data format as a coordination need, but do not treat it as agreed or universally preferable.',
        [_STAKEHOLDERS, _RELATIONSHIPS, _OPERATIONS, _GOVERNANCE],
        ['stanford_game_theory_2026'],
        related=['Game theory', 'Nash equilibrium', 'Cooperation'], index_id='coordination_game',
    ),
]
