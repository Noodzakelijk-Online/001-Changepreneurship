"""Source-checked channel concepts with authored, non-executing applications."""

CHANNELS_SOURCES = {
    'channels_route': {
        'title': 'Monash Business School: Marketing Channels',
        'url': 'https://www.monash.edu/business/marketing/marketing-dictionary/m/marketing-channels',
        'checked_on': '2026-09-20',
    },
    'channels_conflict': {
        'title': 'Monash Business School: Channel Conflict',
        'url': 'https://www.monash.edu/business/marketing/marketing-dictionary/c/channel-conflict',
        'checked_on': '2026-09-20',
    },
    'channels_types': {
        'title': 'OpenStax Principles of Marketing: Types of Marketing Channels',
        'url': 'https://openstax.org/books/principles-marketing/pages/17-2-types-of-marketing-channels',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example, source):
    return {
        'knowledge_id': identity, 'concept': name, 'index_ids': ['marketing__' + identity],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'access', 'example': example, 'prerequisites': [],
        'related_concepts': [], 'components': ['channels_distribution'],
        'source_ids': [source], 'content_version': 1,
    }


CHANNELS_CONCEPT_DETAILS = [
    _entry('distribution_channel', 'Distribution channel',
           'The route connecting a producer and an end customer through which an offering and associated information or exchanges travel.',
           'Checks the declared route, audience, offer and responsibilities. It does not verify availability, execute transfers, connect a provider or establish access rights.',
           'For whom does this route provide access to which offer, and who owns the handoffs?',
           'A synthetic workshop has an online enquiry route and an in-person delivery route; naming either route does not show that people can use it.',
           'channels_route'),
    _entry('direct_channel', 'Direct channel',
           'A route in which the producer supplies the end user without an intermediary between them.',
           'Checks declared direct-route control and handoffs, and requests review of intermediary descriptions. It does not classify a provider account or certify ownership or rights.',
           'Who operates the direct route, and do the stated partner roles fit that description?',
           'A synthetic cooperative calls its collection point direct but also names a reseller; the discrepancy needs explanation, not automatic reclassification.',
           'channels_types'),
    _entry('indirect_channel', 'Indirect channel',
           'A route that uses at least one intermediary to make an offering available to an end user.',
           'Checks declared counterparties, operators, handoffs and access context for intermediary routes. It does not create an agreement, verify permission or grant a platform connection.',
           'Which intermediary handles which part of the route, and what supports its stated access and responsibilities?',
           'A synthetic distributor is named for one territory; that account does not grant another distributor access or establish delivery capacity.',
           'channels_types'),
    _entry('channel_conflict', 'Channel conflict',
           'Disagreement between participants within a marketing channel.',
           'Checks reported disagreement, dated observations, limits and an accountable proposed response. It does not resolve the dispute, create a graph relation or suspend a channel.',
           'What disagreement is reported, what was observed, and who will review the proposed response?',
           'A synthetic reseller reports conflicting customer ownership expectations; documenting a fallback does not execute a switch or decide whose claim is correct.',
           'channels_conflict'),
]
