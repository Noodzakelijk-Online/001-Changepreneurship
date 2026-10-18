"""Private discovery concepts: short paraphrases and original venture applications.

Source checking describes this reference content, not the truth of a founder's
claims. Examples, prerequisites and operational boundaries are authored here;
neither cited organizations nor their methods certify this implementation.
"""

DISCOVERY_SOURCES = {
    'discovery_problem_framing': {
        'title': 'ASQ: Problem Solving, define the problem and verify causes',
        'url': 'https://asq.org/quality-resources/problem-solving',
        'checked_on': '2026-09-20',
    },
    'discovery_root_causes': {
        'title': 'ASQ: Root Cause Analysis, approaches and corrective-action boundary',
        'url': 'https://asq.org/quality-resources/root-cause-analysis',
        'checked_on': '2026-09-20',
    },
    'discovery_interviews': {
        'title': 'NSF I-Corps: About Teams, customer discovery through stakeholder conversations',
        'url': 'https://www.nsf.gov/funding/initiatives/i-corps/about-teams',
        'checked_on': '2026-09-20',
    },
    'discovery_observation': {
        'title': 'Strategyzer, Kurt Bostelaar: distinguish customer reports from experiments',
        'url': 'https://www.strategyzer.com/library/how-to-capture-customer-jobs-pains-gains-that-arent-subjective',
        'checked_on': '2026-09-20',
    },
    'discovery_customer_profile': {
        'title': 'Strategyzer, Alex Osterwalder: customer jobs, pains and gains',
        'url': 'https://www.strategyzer.com/library/achieve-product-market-fit-with-our-brand-new-value-proposition-designer-canvas',
        'checked_on': '2026-09-20',
    },
    'discovery_buying_roles': {
        'title': 'OpenStax Principles of Marketing 4.2: participants in the B2B purchase process',
        'url': 'https://openstax.org/books/principles-marketing/pages/4-2-buyers-and-buying-situations-in-a-b2b-market',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, prerequisites,
           related, components, source):
    return {
        'knowledge_id': identity, 'concept': name, 'definition': definition,
        'formula': None, 'formula_status': 'not_applicable', 'formula_scope': scope,
        'diagnostic_question': question, 'venture_phase': 'foundation',
        'example': example, 'prerequisites': prerequisites, 'related_concepts': related,
        'components': components, 'source_ids': [source], 'content_version': 1,
    }


DISCOVERY_CONCEPT_DETAILS = [
    _entry('problem_statement', 'Problem statement',
           'A specific account of an unwanted situation, its context and its consequences, separated from a proposed remedy.',
           'No universal equation. A filled description records a claim; it does not establish its frequency, cause or market importance.',
           'Who encounters what difficulty, when does it occur, and what observable consequence makes it worth investigating?',
           'Volunteer coordinators report unfilled weekend shifts; an app is one possible response, not the problem itself.',
           [], ['Problem framing', 'Root-cause analysis', 'Problem validation'],
           ['problem_opportunity'], 'discovery_problem_framing'),
    _entry('root_cause_analysis', 'Root-cause analysis',
           'Investigation of underlying contributors to a problem so corrective action can address more than its visible symptoms.',
           'Candidate causes remain hypotheses until investigated. Similar wording is not causal evidence, and multiple contributors may coexist.',
           'What supports this proposed cause rather than an alternative explanation or a restatement of the symptom?',
           'An empty shift roster is observed; late schedule publication is a suspected contributor to investigate, not an established cause.',
           ['Problem statement'], ['Problem validation', 'Variance analysis'],
           ['problem_opportunity'], 'discovery_root_causes'),
    _entry('problem_validation', 'Problem validation',
           'Checking a stated problem against relevant observations and reported experience before relying on it for a venture decision.',
           'This operational definition has no universal pass score. A source attachment or supportive report is not representative demand, causal proof or product-market fit.',
           'Which observations support, challenge or leave this claim unresolved, and what would change your next decision?',
           'Coordinator interviews report scheduling delays, but attendance records suggest transport is also involved; keep both findings visible.',
           ['Problem statement'], ['Customer discovery', 'Sampling bias', 'Problem–solution fit'],
           ['problem_opportunity'], 'discovery_observation'),
    _entry('customer_discovery', 'Customer discovery',
           'Learning about a potential venture through conversations with prospective customers, partners and other relevant stakeholders.',
           'A learning process without a universal equation or interview-count threshold. Declared findings need traceable evidence and do not certify willingness to buy.',
           'Whose recent experience have you investigated, what challenged your assumptions, and whose perspective is still missing?',
           'Discuss a recent shift change with a volunteer, coordinator and funding partner instead of assuming one interview represents all three.',
           ['Problem statement'], ['Buying centre', 'Customer need', 'Sampling bias'],
           ['customer_system'], 'discovery_interviews'),
    _entry('jobs_to_be_done', 'Jobs to Be Done',
           'What a customer is trying to accomplish in a particular situation, including practical, social or emotional aims.',
           'No universal equation. Recording a desired outcome does not prove the proposed product is necessary or preferred.',
           'What is the person trying to achieve, apart from using your proposed solution?',
           'A coordinator wants dependable weekend coverage; maintaining another roster is not necessarily the desired outcome.',
           ['Customer discovery'], ['Customer pain point', 'Customer gain'],
           ['customer_system'], 'discovery_customer_profile'),
    _entry('customer_pain_point', 'Customer pain point',
           'An unwanted difficulty, cost or risk experienced or anticipated while pursuing a customer goal.',
           'No universal equation. Founder-entered severity and frequency remain reported judgments until supported by observations.',
           'Which difficulty affects this role, how often does it arise, and how is it handled today?',
           'A volunteer repeatedly calls several people to arrange a replacement; investigate the effort before assuming its importance.',
           ['Jobs to Be Done'], ['Customer gain', 'Switching costs'],
           ['customer_system'], 'discovery_customer_profile'),
    _entry('customer_gain', 'Customer gain',
           'A beneficial result a customer expects or values when accomplishing a goal.',
           'No universal equation. Expected benefit is distinct from a delivered outcome or a verified promise.',
           'What observable improvement would this person value, and how would they recognize it?',
           'A coordinator values confirmed coverage before Friday; the venture has not yet demonstrated that result.',
           ['Jobs to Be Done'], ['Customer pain point', 'Customer need'],
           ['customer_system'], 'discovery_customer_profile'),
    _entry('buying_centre', 'Buying centre',
           'The people and roles participating in an organizational purchasing decision, including users, influencers, buyers and approvers.',
           'Roles can overlap or be absent. The application records declared funding and beneficiary roles separately; it does not infer purchasing authority or require every beneficiary to pay.',
           'Who uses, approves, arranges and funds the purchase, and whose agreement could prevent adoption?',
           'A volunteer uses a service, a coordinator approves adoption and a foundation funds it; one role cannot stand in for all their priorities.',
           ['Customer discovery'], ['Buyer behaviour', 'Customer need'],
           ['customer_system'], 'discovery_buying_roles'),
]
