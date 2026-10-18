"""Concise sourced concepts and original, non-executing customer-care checks."""

CUSTOMER_SUCCESS_SOURCES = {
    'customer_success_and_support': {
        'title': 'Salesforce: What Is Customer Success?',
        'url': 'https://www.salesforce.com/small-business/what-is-customer-success/',
        'checked_on': '2026-09-20',
    },
}


def _entry(identity, name, definition, scope, question, example):
    return {
        'knowledge_id': identity, 'concept': name,
        'index_ids': ['sales_revenue_operations_and_customer_success__' + identity],
        'definition': definition, 'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question,
        'venture_phase': 'access', 'example': example, 'prerequisites': [],
        'related_concepts': [], 'components': ['customer_success'],
        'source_ids': ['customer_success_and_support'], 'content_version': 1,
    }


CUSTOMER_SUCCESS_CONCEPT_DETAILS = [
    _entry('customer_onboarding', 'Customer onboarding',
           'Initial guidance and learning that help a customer begin using an offering and obtaining value from it.',
           'Checks declared onboarding scope, responsibilities and progress observations. It does not accept a customer, configure an account, prove adoption or change the founder platform onboarding state.',
           'What must this customer be able to do, who helps them start, and what was actually observed?',
           'A synthetic workshop plan schedules orientation; neither that plan nor a paid invoice demonstrates that participants can use the service.'),
    _entry('customer_success', 'Customer success',
           'Proactive, ongoing work to help customers achieve their intended outcomes from a product or service.',
           'Checks a scoped customer outcome, relationship observations and declared assessment limits. It does not generate health scores, verify success, renew agreements or authorize contact or publication.',
           'Which customer outcome matters, and which bounded observations support or challenge the reported progress?',
           'A synthetic customer uses one feature but has not reached their intended outcome; activity and a proposed renewal remain separate claims.'),
    _entry('customer_support', 'Customer support',
           'Assistance responding to customer questions and problems with a product or service.',
           'Checks reported service issues, response ownership, observations and limits independently from planned handling. It does not create external tickets, send incident messages, issue refunds, export data or delete accounts.',
           'What was reported, what handling is proposed, and what evidence supports any claimed resolution?',
           'A synthetic deletion request concerns a customer of the venture; saving that handling report leaves the founder platform account and data unchanged.'),
]
