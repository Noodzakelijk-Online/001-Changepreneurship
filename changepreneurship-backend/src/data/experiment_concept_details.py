"""Original concept applications with primary statistical source provenance.

These three units are knowledge, not proof that a founder's evidence is valid.
"""

EXPERIMENT_SOURCES = {
    'sampling': {'title': 'OpenStax: data and sampling', 'url': 'https://openstax.org/books/introductory-statistics-2e/pages/1-2-data-sampling-and-variation-in-data-and-sampling'},
    'interval': {'title': 'NIST: confidence intervals for a proportion', 'url': 'https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm'},
}

EXPERIMENT_CONCEPT_DETAILS = [
    {
        'knowledge_id': 'sample', 'concept': 'Sample',
        'definition': 'The observed subset of a population, whose selection determines which wider conclusions are defensible.',
        'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': 'A sample is a collection, not a formula. Count outcomes only within its declared inclusion rules.',
        'diagnostic_question': 'Who was included, who was excluded, and what counted as a completed desired outcome?',
        'venture_phase': 'market',
        'example': 'Twenty signups among 100 invited people describes those observations; it does not describe everyone in the market.',
        'prerequisites': ['Population'], 'related_concepts': ['Observation', 'Sampling bias', 'Confidence interval'],
        'components': ['assumptions_evidence', 'customer_system', 'performance_learning'],
        'source_ids': ['sampling'], 'content_version': 1,
    },
    {
        'knowledge_id': 'sampling_bias', 'concept': 'Sampling bias',
        'definition': 'Systematic distortion caused by a sample that does not adequately represent the population of interest.',
        'formula': None, 'formula_status': 'not_applicable',
        'formula_scope': 'Increasing a selectively recruited sample does not by itself remove its selection problem.',
        'diagnostic_question': 'Could recruitment, missing responses or repeated participants change the apparent result?',
        'venture_phase': 'market',
        'example': 'Enthusiastic friends joining a trial cannot establish the signup rate of unfamiliar potential customers.',
        'prerequisites': ['Sample'], 'related_concepts': ['Selection bias', 'Measurement bias'],
        'components': ['assumptions_evidence', 'customer_system', 'performance_learning'],
        'source_ids': ['sampling'], 'content_version': 1,
    },
    {
        'knowledge_id': 'confidence_interval', 'concept': 'Confidence interval',
        'definition': 'An interval estimate expressing sampling uncertainty under a specified statistical model and coverage procedure.',
        'formula': 'Wilson limits = (p_hat + z^2/(2*n) +/- z*sqrt(p_hat*(1-p_hat)/n + z^2/(4*n^2))) / (1 + z^2/n)',
        'formula_status': 'applicable',
        'formula_scope': 'Here only: two-sided approximate 95% binary proportion interval; z=1.959963984540054. Assumes independent trials with a common probability and a fixed sampling design. Not an exact interval or a correction for selection bias.',
        'diagnostic_question': 'Does sampling uncertainty cross the minimum result needed, even when the observed rate looks favorable?',
        'venture_phase': 'market',
        'example': 'One success out of one observation still leaves a broad interval, roughly 21% to 100%; it cannot establish a reliable majority.',
        'prerequisites': ['Sample', 'Binomial distribution'], 'related_concepts': ['Sampling bias', 'Statistical power'],
        'components': ['assumptions_evidence', 'performance_learning'],
        'source_ids': ['interval'], 'content_version': 1,
    },
]
