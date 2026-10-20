"""Source-scoped behavioral decision concepts kept inside the venture Brain."""

BEHAVIORAL_ECONOMICS_SOURCES = {
    'simon_bounded_rationality_1955': {
        'title': 'Herbert A. Simon: A Behavioral Model of Rational Choice (1955)',
        'url': 'https://digitalcollections.library.cmu.edu/node/48694',
        'checked_on': '2026-10-15',
        'access_scope': 'original Carnegie Mellon archive copy; bounded decision process, not a diagnosis of an individual',
    },
    'tversky_kahneman_heuristics_1974': {
        'title': 'Tversky & Kahneman: Judgment under Uncertainty—Heuristics and Biases (1974)',
        'url': 'https://pubmed.ncbi.nlm.nih.gov/17835457/',
        'checked_on': '2026-10-15',
        'access_scope': 'original Science article metadata and abstract; selected judgment heuristics under uncertainty',
    },
    'kahneman_tversky_prospect_theory_1979': {
        'title': 'Kahneman & Tversky: Prospect Theory—An Analysis of Decision under Risk (1979)',
        'url': 'https://web.mit.edu/curhan/www/docs/Articles/15341_Readings/Behavioral_Decision_Theory/Kahneman_Tversky_1979_Prospect_theory.pdf',
        'checked_on': '2026-10-15',
        'access_scope': 'original Econometrica article; descriptive account of specified risky-choice settings, not a universal preference model',
    },
    'tversky_kahneman_framing_1981': {
        'title': 'Tversky & Kahneman: The Framing of Decisions and the Psychology of Choice (1981)',
        'url': 'https://doi.org/10.1126/science.7455683',
        'checked_on': '2026-10-15',
        'access_scope': 'original Science article record and abstract; findings do not predict a particular founder or customer',
    },
    'tversky_kahneman_reference_dependence_1991': {
        'title': 'Tversky & Kahneman: Loss Aversion in Riskless Choice—A Reference-Dependent Model (1991)',
        'url': 'https://academic.oup.com/qje/article-abstract/106/4/1039/1873382',
        'checked_on': '2026-10-15',
        'access_scope': 'original Quarterly Journal of Economics article; reference-dependent theory and qualified experimental results',
    },
    'samuelson_zeckhauser_status_quo_1988': {
        'title': 'Samuelson & Zeckhauser: Status Quo Bias in Decision Making (1988)',
        'url': 'https://doi.org/10.1007/BF00055564',
        'checked_on': '2026-10-15',
        'access_scope': 'original Journal of Risk and Uncertainty article record and abstract; experimental finding, not a label for an individual',
    },
    'kahneman_knetsch_thaler_endowment_1990': {
        'title': 'Kahneman, Knetsch & Thaler: Experimental Tests of the Endowment Effect and the Coase Theorem (1990)',
        'url': 'https://doi.org/10.1086/261737',
        'checked_on': '2026-10-15',
        'access_scope': 'original Journal of Political Economy article record; selected experimental markets and consumption goods',
    },
}

_SCOPE = (
    'Internal descriptive context only. These are bounded models and findings, '
    'not diagnoses, personality traits, predictions or universal laws. Do not '
    'infer a founder or counterparty preference from a label. Use only choices '
    'the founder describes and evidence actually available; record alternative '
    'explanations and uncertainty. No scoring, profiling, manipulative framing, '
    'dark patterns, exploitative sales tactics or action authorization.'
)

_INDEX = 'game_theory_and_behavioural_economics__'
_GOVERNANCE = 'governance_decisions'
_STRATEGY = 'strategic_choices'
_ASSUMPTIONS = 'assumptions_evidence'
_CUSTOMERS = 'customer_system'
_MARKET = 'market_demand'
_BRAND = 'brand_narrative'
_ETHICS = 'ethics_impact_sustainability'
_ECONOMIC = 'economic_model'
_FINANCE = 'finance_capital'
_CHANGE = 'planning_projects_change'


def _entry(identity, concept, definition, question, example, components, sources,
           related=()):
    return {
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
        'index_ids': [_INDEX + identity.removeprefix('behavioral_economics_')],
    }


BEHAVIORAL_ECONOMICS_CONCEPT_DETAILS = [
    _entry(
        'behavioral_economics_bounded_rationality', 'Bounded rationality',
        'A behavioral account of choice that recognizes limits in available knowledge, computation and the decision process rather than assuming complete information and exhaustive calculation.',
        'What information, time, capacity or calculation limits shaped this decision, and what relevant evidence or options may still be missing?',
        'A founder records that a supplier choice used three available quotes by a deadline and leaves wider-market coverage explicitly unknown.',
        [_GOVERNANCE, _STRATEGY, _ASSUMPTIONS, _CHANGE],
        ['simon_bounded_rationality_1955'],
        related=['Behavioural economics', 'Availability heuristic'],
    ),
    _entry(
        'behavioral_economics_behavioural_economics', 'Behavioural economics',
        'An empirical approach to economic choice that studies how observed judgment and decision processes may differ from idealized assumptions; the cited foundational studies cover specific tasks, not every person or setting.',
        'Which observed choice or decision condition is relevant here, and what would be inference rather than evidence about the people involved?',
        'A venture compares how two clearly stated price presentations were understood in a documented test, without generalizing that response to all customers.',
        [_GOVERNANCE, _STRATEGY, _ASSUMPTIONS, _CUSTOMERS, _ETHICS],
        ['tversky_kahneman_heuristics_1974', 'kahneman_tversky_prospect_theory_1979', 'tversky_kahneman_framing_1981'],
        related=['Bounded rationality', 'Prospect theory', 'Framing effect'],
    ),
    _entry(
        'behavioral_economics_prospect_theory', 'Prospect theory',
        'A descriptive model of choices among specified risky prospects in which outcomes are evaluated as gains or losses relative to a reference point and probabilities are represented by decision weights.',
        'Are outcomes, probabilities and the reference point explicitly stated, and is this a model of the described choice rather than a forecast?',
        'A financing scenario records the founder’s stated baseline, possible gains and losses, and uncertainty without treating the model as an investment recommendation.',
        [_GOVERNANCE, _STRATEGY, _ECONOMIC, _FINANCE, _ASSUMPTIONS],
        ['kahneman_tversky_prospect_theory_1979'],
        related=['Reference dependence', 'Loss aversion'],
    ),
    _entry(
        'behavioral_economics_reference_dependence', 'Reference dependence',
        'A descriptive choice pattern in which the evaluation of an outcome depends in part on a reference state, such as a current position or an explicitly stated expectation.',
        'What reference point did the decision-maker actually state, how was it established, and would the comparison change under another plausible baseline?',
        'A pricing review records the price the respondent named as their current alternative; it does not assume that this is a stable or shared reference point.',
        [_GOVERNANCE, _STRATEGY, _ECONOMIC, _FINANCE, _CUSTOMERS],
        ['kahneman_tversky_prospect_theory_1979', 'tversky_kahneman_reference_dependence_1991'],
        related=['Prospect theory', 'Loss aversion', 'Status-quo bias', 'Endowment effect'],
    ),
    _entry(
        'behavioral_economics_loss_aversion', 'Loss aversion',
        'Within reference-dependent models, losses relative to a reference point can weigh more heavily than comparable gains; magnitude and presence are context-dependent, not a universal numerical ratio.',
        'Was a loss explicitly perceived relative to a stated baseline, and have other explanations for the choice been kept open?',
        'A founder reports concern about giving up a current income stream; the record keeps that report separate from any claim that the founder is loss-averse.',
        [_GOVERNANCE, _STRATEGY, _ECONOMIC, _FINANCE, _CHANGE],
        ['kahneman_tversky_prospect_theory_1979', 'tversky_kahneman_reference_dependence_1991'],
        related=['Reference dependence', 'Prospect theory', 'Endowment effect'],
    ),
    _entry(
        'behavioral_economics_framing_effect', 'Framing effect',
        'A descriptive shift in preference observed when materially equivalent decision options are presented in different ways; wording and perceived equivalence must be inspected rather than presumed.',
        'Are the alternatives genuinely equivalent in outcomes and conditions, and can they be presented neutrally with the same material information?',
        'An onboarding test presents the same price and terms in two balanced wordings, reports the observed sample and avoids a misleading default or urgency cue.',
        [_GOVERNANCE, _STRATEGY, _CUSTOMERS, _BRAND, _ETHICS],
        ['tversky_kahneman_framing_1981', 'kahneman_tversky_prospect_theory_1979'],
        related=['Prospect theory', 'Behavioural economics'],
    ),
    _entry(
        'behavioral_economics_anchoring', 'Anchoring',
        'A numerical judgment heuristic in which an initial value can influence a later estimate; the influence does not establish that the estimate is wrong or reveal the person’s preferences.',
        'Was an initial number present, who supplied it, and what independent range or evidence would make the estimate less dependent on that starting value?',
        'A cost estimate notes that a vendor quote came first and compares it with separately gathered quotes and a documented bottom-up calculation.',
        [_GOVERNANCE, _STRATEGY, _ASSUMPTIONS, _ECONOMIC, _FINANCE],
        ['tversky_kahneman_heuristics_1974'],
        related=['Availability heuristic', 'Bounded rationality'],
    ),
    _entry(
        'behavioral_economics_availability_heuristic', 'Availability heuristic',
        'A judgment shortcut in which the ease of recalling examples or scenarios can influence perceived frequency or plausibility; ease of recall is not a measured event rate.',
        'Is this estimate based on easy-to-recall examples, and what complete denominator, time period or independent record could test it?',
        'Several vivid customer anecdotes are kept distinct from the count and sampling method of a broader demand test.',
        [_ASSUMPTIONS, _MARKET, _STRATEGY, _GOVERNANCE],
        ['tversky_kahneman_heuristics_1974'],
        related=['Representativeness heuristic', 'Bounded rationality'],
    ),
    _entry(
        'behavioral_economics_representativeness_heuristic', 'Representativeness heuristic',
        'A judgment shortcut in which similarity to a category or process can influence probability judgments; resemblance alone does not supply a base rate or establish likelihood.',
        'Is the conclusion based on resemblance, and what relevant base rate, comparison group and counterexample should accompany it?',
        'A founder’s familiar customer profile is treated as a hypothesis and checked against the full observed sample rather than used to exclude dissimilar respondents.',
        [_ASSUMPTIONS, _MARKET, _CUSTOMERS, _STRATEGY],
        ['tversky_kahneman_heuristics_1974'],
        related=['Availability heuristic', 'Bounded rationality'],
    ),
    _entry(
        'behavioral_economics_status_quo_bias', 'Status-quo bias',
        'A disproportionate tendency to retain an existing option has been observed in particular decision experiments; retaining the status quo may also be informed or constrained, so the pattern is not presumed for an individual.',
        'What current option is genuinely available, what switching costs or obligations apply, and has the decision-maker explained why they prefer or retain it?',
        'A venture notes that a process stayed unchanged after a review, along with the recorded operational constraints; it does not label the team resistant to change.',
        [_GOVERNANCE, _STRATEGY, _CHANGE, _ETHICS],
        ['samuelson_zeckhauser_status_quo_1988', 'tversky_kahneman_reference_dependence_1991'],
        related=['Reference dependence', 'Loss aversion'],
    ),
    _entry(
        'behavioral_economics_endowment_effect', 'Endowment effect',
        'In particular experimental settings, ownership or an assigned endowment has been associated with different willingness to trade or give up an item; the result is context-specific and not a valuation rule.',
        'Was possession or an initial allocation assigned, and are the compared buyer, seller and chooser decisions otherwise meaningfully comparable?',
        'A founder distinguishes documented build cost and user evidence from their personal attachment to an early feature before deciding whether to retain it.',
        [_GOVERNANCE, _STRATEGY, _CHANGE, _ECONOMIC, _ETHICS],
        ['kahneman_knetsch_thaler_endowment_1990', 'tversky_kahneman_reference_dependence_1991'],
        related=['Reference dependence', 'Loss aversion', 'Status-quo bias'],
    ),
]
