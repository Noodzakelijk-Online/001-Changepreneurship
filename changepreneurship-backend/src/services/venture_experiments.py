"""Private binary-result review; never verifies source data or launch readiness."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, localcontext
import re

from src.services.venture_economics import _display


EXPERIMENT_INPUTS = (
    ('experiment_total', 'Total observations in this completed test', False),
    ('experiment_successes', 'Observations with the desired outcome', False),
    ('experiment_target_percent', 'Minimum desired outcome percentage chosen before the test', False),
    ('experiment_source', 'Where are these observations recorded?', False),
    ('experiment_scope', 'Who was sampled, when, and what counted as the desired outcome?', False),
    ('experiment_design', 'How was this test designed?', False),
)
EXPERIMENT_DESIGNS = [
    {'value': 'exploratory', 'label': 'Exploratory or unsure'},
    {'value': 'fixed_random_independent', 'label': 'Fixed random and independent sample'},
]


def evaluate_experiment(values):
    # No forced numerical interpretation of interviews, documents or future tests.
    if not any(values.get(key) for key, *_ in EXPERIMENT_INPUTS):
        return {}
    errors, counts = {}, {}
    for key in ('experiment_total', 'experiment_successes'):
        value = values.get(key, '')
        minimum = 1 if key == 'experiment_total' else 0
        if (not isinstance(value, str) or not re.fullmatch(r'[0-9]{1,7}', value)
                or not minimum <= int(value) <= 1000000):
            errors[key] = f'Enter a whole number from {minimum} to 1,000,000.'
        else:
            counts[key] = int(value)
    if len(counts) == 2 and counts['experiment_successes'] > counts['experiment_total']:
        errors['experiment_successes'] = 'Desired outcomes cannot exceed total observations.'
    target = values.get('experiment_target_percent', '')
    if (not isinstance(target, str) or not re.fullmatch(r'[0-9]{1,3}(?:\.[0-9]{1,6})?', target)
            or not Decimal(0) < Decimal(target) < Decimal(100)):
        errors['experiment_target_percent'] = 'Enter a percentage greater than 0 and less than 100, with at most six decimal places.'
    for key in ('experiment_source', 'experiment_scope'):
        value = values.get(key, '')
        if not isinstance(value, str) or not value.strip() or len(value) > 2000:
            errors[key] = 'Provide between 1 and 2,000 characters of source or sample context.'
    design = values.get('experiment_design')
    if design not in ('exploratory', 'fixed_random_independent'):
        errors['experiment_design'] = 'Choose the actual test design; use exploratory if unsure.'
    notes = [
        'The source, observations and sampling design are founder-reported and not independently verified.',
        'A desired outcome must be defined consistently for one specified population and period. Intent to buy is not a purchase; duplicate visits are not independent people.',
        'The minimum target is your decision threshold, not one chosen by Changepreneurship. If it or the stopping rule changed after seeing results, use exploratory.',
        'These results do not prove causation, demand in other populations, profitability or readiness to launch. Confidence and operating status are not automatically changed.',
    ]
    if errors:
        return {'status': 'needs_input', 'field_errors': errors, 'calculated_metrics': {},
                'decision': 'Complete or correct the observed test details before interpreting this result.',
                'action_card': {'title': 'Complete the observed test details', 'why_now': 'The counts, target and collection method must refer to the same test.', 'status': 'blocked'},
                'analysis_notes': notes, 'applied_concepts': []}
    with localcontext() as context:
        context.prec = 48
        n = Decimal(counts['experiment_total'])
        p = Decimal(counts['experiment_successes']) / n
        threshold = Decimal(target) / 100
        lower = upper = None
        outcome = 'design_review_required'
        applied = ['sample', 'sampling_bias']
        title = 'Review the sampling before generalizing this result'
        decision = 'The observed rate describes this test only. The declared design does not support a wider-population range.'
        why = 'Check recruitment, repeated observations and missing responses; plan a fresh test before making a wider claim.'
        if design == 'fixed_random_independent':
            z = Decimal('1.959963984540054')
            denominator = 1 + z * z / n
            center = (p + z * z / (2 * n)) / denominator
            radius = z * (p * (1 - p) / n + z * z / (4 * n * n)).sqrt() / denominator
            lower, upper = max(Decimal(0), center - radius), min(Decimal(1), center + radius)
            applied = ['sample', 'confidence_interval']
            if lower > threshold:
                outcome = 'above_target'
                title = 'Review the encouraging result before a larger commitment'
                decision = 'The estimated range is above your minimum target under the declared sampling assumptions. Treat this as a reason to review the evidence, not permission to scale.'
                why = 'Check the source data and whether the sampled people and conditions match your next decision.'
            elif upper < threshold:
                outcome = 'below_target'
                title = 'Revisit the assumption or offering before committing more'
                decision = 'The estimated range is below your minimum target under the declared sampling assumptions.'
                why = 'Inspect unsuccessful outcomes and alternative explanations before choosing a revised test.'
            else:
                outcome = 'inconclusive'
                title = 'Plan a fresh test that can distinguish the alternatives'
                decision = 'The estimated range includes your minimum target. This test does not resolve whether the target is met.'
                why = 'Choose the next sample size and stopping rule before collecting new observations; do not keep checking until a favorable result appears.'
            notes.append('The approximate 95% range accounts for sampling uncertainty only, under independent observations with a common outcome probability and the declared fixed design. It does not correct bias or measurement errors. It is not a 95% probability that this particular interval contains the true rate.')
            notes.append('Range endpoints are rounded outward to three decimal places for display. The decision compares unrounded endpoints with your exact target.')
        metrics = {'observed_success_percent': _display((p * 100).quantize(Decimal('.001'), rounding=ROUND_HALF_UP)),
                   'minimum_target_percent': _display(Decimal(target)),
                   'plausible_lower_percent': _display((lower * 100).quantize(Decimal('.001'), rounding=ROUND_FLOOR)) if lower is not None else None,
                   'plausible_upper_percent': _display((upper * 100).quantize(Decimal('.001'), rounding=ROUND_CEILING)) if upper is not None else None,
                   'total_observations': str(int(n))}
    return {'status': 'needs_review', 'experiment_outcome': outcome,
            'decision': decision, 'action_card': {'title': title, 'why_now': why, 'status': 'ready'},
            'calculated_metrics': metrics, 'metric_context': 'Outcome rates in percent; counts refer to this completed test only.',
            'metric_labels': {'observed_success_percent': 'Observed desired outcomes (%)',
                              'minimum_target_percent': 'Your minimum target (%)',
                              'plausible_lower_percent': 'Estimated 95% range: lower end (%)',
                              'plausible_upper_percent': 'Estimated 95% range: upper end (%)',
                              'total_observations': 'Total observations'},
            'metric_notes': {'plausible_lower_percent': 'Not estimated for this sampling design',
                             'plausible_upper_percent': 'Not estimated for this sampling design'},
            'analysis_notes': notes, 'applied_concepts': applied}
