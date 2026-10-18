"""Private decision references; selecting an option never executes a strategy."""

STRATEGY_SOURCES = {
    'strategy_hbs': {
        'title': 'Harvard Business School Institute for Strategy and Competitiveness: Strategy Explained',
        'url': 'https://www.isc.hbs.edu/strategy/Pages/strategy-explained.aspx',
        'checked_on': '2026-09-20',
    },
    'strategy_opportunity': {
        'title': 'Federal Reserve Bank of St. Louis: Money and Missed Opportunities (2019)',
        'url': 'https://www.stlouisfed.org/publications/page-one-economics/2019/10/01/money-and-missed-opportunities',
        'checked_on': '2026-09-20',
    },
    'strategy_make_buy': {
        'title': 'OpenStax: Principles of Accounting, Volume 2, section 10.3',
        'url': 'https://openstax.org/books/principles-managerial-accounting/pages/10-3-evaluate-and-determine-whether-to-make-or-buy-a-component',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, related, sources):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'strategy', 'example': example,
        'prerequisites': [], 'related_concepts': related,
        'components': ['strategic_choices'], 'source_ids': sources, 'content_version': 1,
    }


STRATEGY_CONCEPT_DETAILS = [
    _entry('strategic_choice', 'Strategic choice',
           'A deliberate decision about the direction, scope and activities through which an organisation pursues its intended position and outcomes.',
           'Changepreneurship checks the recorded decision, owner, alternatives, selection reason and reviewed context. It does not choose a winner, establish strategic fit or execute the choice.',
           'Which course of action do you prefer, why, and which observations or dependencies could change that preference?',
           'A synthetic volunteer-scheduling venture prefers a narrow pilot while retaining a broader rollout as an alternative, without claiming the pilot has been authorised.',
           ['Strategic trade-offs', 'Opportunity cost'], ['strategy_hbs']),
    _entry('strategic_trade_offs', 'Strategic trade-offs',
           'Deliberate limits and sacrifices made when a strategic direction requires declining other activities, positions or benefits.',
           'Checks explicit exclusions and sacrifices associated with a reported choice. Does not establish that the choices are coherent, exhaustive, ethical or superior.',
           'What will you not do, and what is sacrificed by selecting this direction?',
           'The founder records that serving one pilot group postpones a proposed expansion; postponement is a declared boundary, not an automatic cancellation.',
           ['Strategic choice', 'Opportunity cost'], ['strategy_hbs']),
    _entry('opportunity_cost', 'Opportunity cost',
           'The value forgone by not pursuing the most valuable alternative available to a chosen course of action.',
           'Checks qualitative accounts of alternatives, scarce resources and sacrifices. Does not identify the best forgone alternative, calculate a monetary amount or estimate expected returns.',
           'Which other use of these resources would you forgo, and what benefit would that alternative offer?',
           'A synthetic founder records that time spent building a custom scheduler cannot also be spent testing an existing service; neither benefit is assigned an invented value.',
           ['Strategic choice', 'Strategic trade-offs', 'Make-or-buy decision'], ['strategy_opportunity']),
    _entry('make_or_buy_decision', 'Make-or-buy decision',
           'A choice between providing a required good or service internally and obtaining it from another party, considering relevant costs and qualitative consequences.',
           'Checks declared internal/external delivery choices, resources, dependencies and risks. Does not perform differential-cost analysis, select a supplier, transfer risk or create an agreement.',
           'What changes in capability, control, resources and dependency if this work is done internally or obtained externally?',
           'A synthetic venture compares building its own scheduling module with using an existing service, while recording uncertain support and switching conditions.',
           ['Opportunity cost', 'Strategic choice'], ['strategy_make_buy']),
]
