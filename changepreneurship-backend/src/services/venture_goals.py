"""Dated founder-reported objectives, comparisons and advisory decision triggers.

No forecast is inferred from a single observation. Source currency is checked
separately from whether a reported number reaches a declared target.
"""
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
import re

from src.data.venture_component_specs import VENTURE_COMPONENT_SPECS
from src.services.foundation_evidence import FoundationEvidence


class GoalRegisterError(ValueError):
    pass


GOAL_INPUTS = (('goal_register', 'Goals and decision conditions', True),)
CATEGORIES = ('strategic', 'operational', 'financial', 'customer', 'product', 'impact', 'capability')
TEXT_FIELDS = {'id', 'title', 'category', 'horizon', 'priority', 'owner', 'kind',
               'target_date', 'review_on', 'success_criteria', 'failure_criteria',
               'continue_when', 'pivot_when', 'stop_when', 'decision_signal', 'signal_reason',
               'unit', 'direction', 'baseline', 'target', 'actual', 'observed_on',
               'measurement_scope', 'source_reference', 'milestone_status', 'completed_on'}
REQUIRED = ('title', 'category', 'horizon', 'priority', 'owner', 'kind', 'target_date',
            'review_on', 'success_criteria', 'failure_criteria', 'continue_when',
            'pivot_when', 'stop_when', 'measurement_scope')


def utc_today():
    return datetime.now(timezone.utc).date()


def validate_register(value):
    """Validate storage shape, while allowing unfinished founder answers."""
    if value is None:
        return {'trade_off_rule': '', 'goals': []}
    if (not isinstance(value, dict) or set(value) - {'trade_off_rule', 'goals'}
            or not isinstance(value.get('trade_off_rule', ''), str)
            or len(value.get('trade_off_rule', '')) > 2000
            or not isinstance(value.get('goals'), list) or len(value['goals']) > 50):
        raise GoalRegisterError('Invalid goal register')
    goals, ids = [], set()
    for item in value['goals']:
        if (not isinstance(item, dict)
                or set(item) - (TEXT_FIELDS | {'dependencies', 'components', 'evidence_links'})
                or any(not isinstance(item[key], str) or len(item[key]) > 2000 for key in TEXT_FIELDS & item.keys())):
            raise GoalRegisterError('Invalid goal fields')
        goal = {key: item.get(key, '').strip() for key in TEXT_FIELDS}
        identity = goal['id']
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,80}', identity) or identity in ids:
            raise GoalRegisterError('Invalid goal identity')
        ids.add(identity)
        for field, limit in (('dependencies', 49), ('components', 44)):
            links = item.get(field, [])
            if (not isinstance(links, list) or len(links) > limit
                    or any(not isinstance(link, str) for link in links)
                    or len(set(links)) != len(links)):
                raise GoalRegisterError('Invalid goal relationships')
            goal[field] = list(links)
        if any(link not in {spec[0] for spec in VENTURE_COMPONENT_SPECS} for link in goal['components']):
            raise GoalRegisterError('Unknown linked component')
        try:
            goal['evidence_links'] = FoundationEvidence.validate_links(item.get('evidence_links', []))
        except ValueError as exc:
            raise GoalRegisterError('Invalid goal evidence links') from exc
        goals.append(goal)
    graph = {goal['id']: goal['dependencies'] for goal in goals}
    visited, visiting = set(), set()

    def visit(identity):
        if identity not in ids or identity in visiting:
            raise GoalRegisterError('Unknown or cyclic goal dependency')
        if identity in visited:
            return
        visiting.add(identity)
        for dependency in graph[identity]:
            visit(dependency)
        visiting.remove(identity)
        visited.add(identity)

    for identity in ids:
        visit(identity)
    return {'trade_off_rule': value.get('trade_off_rule', '').strip(), 'goals': goals}


def _date(value):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('Use a calendar date')
    return date.fromisoformat(value)


def _number(value):
    if not re.fullmatch(r'-?\d{1,18}(?:\.\d{1,6})?', value):
        raise ValueError('Use a finite decimal with at most 18 whole and 6 fractional digits')
    try:
        return Decimal(value)
    except InvalidOperation as exc:
        raise ValueError('Invalid number') from exc


def _render(number):
    result = format(number, 'f')
    return result.rstrip('0').rstrip('.') if '.' in result else result


def evaluate_goals(values, *, evidence_by_id=None, today=None):
    today = today or utc_today()
    try:
        register = validate_register(values.get('goal_register'))
    except GoalRegisterError:
        # Historical/generic edits cannot turn malformed stored data into a
        # successful review, or prevent other components from loading.
        register = {'trade_off_rule': '', 'goals': []}
    rows = []
    for goal in register['goals']:
        errors = {key: 'Add this detail.' for key in REQUIRED if not goal[key]}
        enums = {'category': CATEGORIES, 'horizon': ('long_term', 'next_stage', 'current_cycle'),
                 'priority': ('high', 'medium', 'low'), 'kind': ('metric', 'milestone'),
                 'decision_signal': ('none', 'continue', 'pivot', 'stop')}
        for key, allowed in enums.items():
            if goal[key] not in allowed:
                errors[key] = 'Choose one of the available options.'
        dates = {}
        for key in ('target_date', 'review_on'):
            try:
                dates[key] = _date(goal[key])
            except ValueError:
                errors[key] = 'Use a valid calendar date.'
        observation = goal['actual'] if goal['kind'] == 'metric' else goal['milestone_status'] == 'done'
        if observation:
            for key in ('observed_on',):
                try:
                    dates[key] = _date(goal[key])
                    if dates[key] > today:
                        raise ValueError()
                except ValueError:
                    errors[key] = 'Use the actual observation date, not a future date.'
            if not goal['source_reference']:
                errors['source_reference'] = 'Identify the observation source.'
        if dates.get('observed_on') and dates.get('review_on') and dates['review_on'] < dates['observed_on']:
            errors['review_on'] = 'The review cannot precede the reported observation.'
        reached, deviation, completion_date = False, None, None
        if goal['kind'] == 'metric':
            if not goal['unit']:
                errors['unit'] = 'Define the measurement unit.'
            if goal['direction'] not in ('at_least', 'at_most'):
                errors['direction'] = 'Choose whether a higher or lower number is desired.'
            numbers = {}
            for key in ('baseline', 'target', 'actual'):
                if key == 'actual' and not goal[key]:
                    continue
                try:
                    numbers[key] = _number(goal[key])
                except ValueError:
                    errors[key] = 'Use a decimal number (up to 18 whole and 6 fractional digits).'
            if 'actual' in numbers and 'target' in numbers and goal['direction'] in ('at_least', 'at_most'):
                with localcontext() as context:
                    context.prec = 40
                    deviation = _render(numbers['actual'] - numbers['target'])
                reached = (numbers['actual'] >= numbers['target'] if goal['direction'] == 'at_least'
                           else numbers['actual'] <= numbers['target'])
        elif goal['kind'] == 'milestone':
            if goal['milestone_status'] not in ('pending', 'done'):
                errors['milestone_status'] = 'Choose whether the event has occurred.'
            reached = goal['milestone_status'] == 'done'
            if reached:
                try:
                    completed = _date(goal['completed_on'])
                    completion_date = completed
                    if completed > today or (dates.get('observed_on') and completed > dates['observed_on']):
                        raise ValueError()
                except ValueError:
                    errors['completed_on'] = 'Completion must be dated no later than its observation.'
        if goal['decision_signal'] != 'none' and not goal['signal_reason']:
            errors['signal_reason'] = 'Explain why the condition has been triggered.'
        source = FoundationEvidence.review(goal, evidence_by_id or {})
        issues = []
        if errors:
            issues.append('needs_input')
        if goal['decision_signal'] in ('stop', 'pivot', 'continue'):
            issues.append('decision_triggered')
        if dates.get('review_on') and dates['review_on'] <= today:
            issues.append('review_due')
        if source['evidence_status'] != 'current' or not observation:
            issues.append('needs_evidence')
        if dates.get('target_date') and dates['target_date'] < today and not reached:
            issues.append('overdue')
        dated_result = completion_date if goal['kind'] == 'milestone' else dates.get('observed_on')
        if reached and dates.get('target_date') and dated_result and dated_result > dates['target_date']:
            issues.append('timing_review')
        rows.append({'id': goal['id'], 'title': goal['title'], 'owner': goal['owner'],
                     'priority': goal['priority'], 'components': goal['components'],
                     'target_date': goal['target_date'], 'review_on': goal['review_on'],
                     'issues': issues, 'field_errors': errors, 'reported_target_reached': reached if not errors and observation else None,
                     'deviation': deviation if not errors else None,
                     'deviation_unit': 'percentage points' if goal['unit'].casefold() in ('%', 'percent', 'percentage') else goal['unit'],
                     'evidence_status': source['evidence_status'], 'decision_signal': goal['decision_signal'],
                     'signal_reason': goal['signal_reason']})
    by_id = {row['id']: row for row in rows}
    # Recursively propagate unresolved prerequisites, including earlier dates
    # and source changes. Register ordering never determines dependency status.
    dependency_map = {goal['id']: goal['dependencies'] for goal in register['goals']}
    readiness = {}

    def unresolved(identity):
        if identity in readiness:
            return readiness[identity]
        row = by_id[identity]
        readiness[identity] = bool(row['issues'] or row['reported_target_reached'] is not True or
                                   any(unresolved(item) for item in dependency_map[identity]))
        return readiness[identity]
    for identity in by_id:
        unresolved(identity)
    for goal, row in zip(register['goals'], rows):
        row['blocked_by'] = [identity for identity in goal['dependencies'] if unresolved(identity)]
        if row['blocked_by']:
            row['issues'].append('dependency_blocked')
        row['state'] = row['issues'][0] if row['issues'] else 'reported_target_reached' if row['reported_target_reached'] else 'in_progress'
    fields = {}
    if not rows:
        fields['goal_register'] = 'Add at least one goal with a named owner and review conditions.'
    elif not register['trade_off_rule'] or any(row['field_errors'] for row in rows):
        fields['goal_register'] = 'Complete the goal details and the rule for conflicting priorities.'
    severity = {'decision_triggered': 0, 'overdue': 1, 'timing_review': 1, 'review_due': 2,
                'needs_evidence': 3, 'dependency_blocked': 4, 'needs_input': 5}
    ranked = sorted(rows, key=lambda row: (
        -1 if row['decision_signal'] in ('stop', 'pivot') else min((severity[item] for item in row['issues']), default=6),
        {'high': 0, 'medium': 1, 'low': 2}.get(row['priority'], 3), row['target_date'] or '9999-12-31', row['id']))
    focus = ranked[0] if ranked else None
    urgent = focus and focus['decision_signal'] in ('stop', 'pivot')
    decision = ('Review the reported decision condition before making new commitments.' if urgent else
                'Review the goal observations, dates and unresolved dependencies before deciding what to do next.')
    applied = ['goal', 'objective', 'management_control']
    if any(goal['kind'] == 'metric' for goal in register['goals']):
        applied.extend(['target', 'key_performance_indicator', 'baseline'])
    if any(row['deviation'] is not None for row in rows):
        applied.append('variance_analysis')
    if any(goal['kind'] == 'milestone' for goal in register['goals']):
        applied.append('milestone')
    return {'status': 'needs_input' if fields else 'needs_review', 'field_errors': fields,
            'decision': decision, 'calculated_metrics': {},
            'action_card': {'title': 'Complete the goal register' if fields else 'Review ' + focus['title'],
                            'why_now': decision, 'status': 'blocked' if fields else 'ready'},
            'goal_review': {'goals': rows, 'evaluated_on': today.isoformat(),
                            'trade_off_rule': register['trade_off_rule'], 'next_goal_id': focus['id'] if focus else None,
                            'launch_authorized': False},
            'analysis_notes': ['Observations and triggered conditions are founder-reported, not independently verified.',
                               'Actual minus target is a signed gap in the measurement unit, not a relative percentage change.',
                               'No forecast or on-track claim is inferred from one observation. A reached target does not complete the venture.',
                               'A stop, continue or pivot signal requests an accountable decision; it does not execute that decision.'],
            'applied_concepts': [] if fields else applied}
