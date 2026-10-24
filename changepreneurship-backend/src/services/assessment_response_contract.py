"""Authoritative server-side contracts for the active Phase 2-4 forms."""
from __future__ import annotations

from typing import Any

from src.services.phase5_concept_service import (
    REQUIRED_FOR_SUBMIT as PHASE5_REQUIRED_FOR_SUBMIT,
)
from src.services.phase6_business_dev_service import (
    REQUIRED_FOR_SUBMIT as PHASE6_REQUIRED_FOR_SUBMIT,
)
from src.services.phase7_prototype_service import (
    REQUIRED_FOR_SUBMIT as PHASE7_REQUIRED_FOR_SUBMIT,
)
from src.services.sector_taxonomy import SECTOR_IDS


MAX_CURRENT_RESPONSE_TEXT_CHARS = 10_000
EMPTY_RESPONSE_STRINGS = frozenset({'None', 'null'})


def _matrix(rows, columns):
    return {
        'kind': 'matrix',
        'rows': tuple(rows),
        'columns': tuple(columns),
        'minimum': 1,
        'maximum': 5,
    }


def _text():
    return {
        'kind': 'text',
        'max_chars': MAX_CURRENT_RESPONSE_TEXT_CHARS,
    }


def _choice(*values):
    return {'kind': 'choice', 'values': frozenset(values)}


def _integer_input(*, minimum=0):
    return {'kind': 'integer_input', 'minimum': minimum}


PHASE_RESPONSE_CONTRACTS = {
    'idea_discovery': {
        'passion-work-matrix': _matrix(
            (
                'creative-work',
                'analytical-work',
                'technical-work',
                'people-work',
                'operational-work',
            ),
            ('passion', 'skill', 'potential'),
        ),
        'cause-alignment': {
            'kind': 'ranking',
            'options': {
                'environmental': 'Environmental Sustainability',
                'education': 'Education & Learning',
                'healthcare': 'Health & Wellness',
                'social-justice': 'Social Justice & Equality',
                'economic-empowerment': 'Economic Empowerment',
                'technology-innovation': 'Technology Innovation',
                'community-building': 'Community Building',
                'personal-development': 'Personal Development',
            },
        },
        'current-skills': _matrix(
            (
                'leadership',
                'sales-marketing',
                'financial-management',
                'product-development',
                'operations',
                'strategic-thinking',
                'communication',
                'problem-solving',
            ),
            ('current', 'importance', 'willingness'),
        ),
        'problem-experiences': _text(),
        'problem-observation': _text(),
        'value-proposition': _text(),
        'target-customer': _text(),
        'opportunity-criteria': {
            'kind': 'integer',
            'minimum': 1,
            'maximum': 10,
        },
        'sector_family': _choice(*sorted(SECTOR_IDS)),
    },
    'market_research': {
        'competitor-identification': {
            'kind': 'entries',
            'maximum': 5,
        },
        'competitive-advantage': _text(),
        'market-positioning': _choice(
            'premium', 'value', 'cost', 'niche', 'innovation',
        ),
        'primary-persona': _text(),
        'customer-journey': _text(),
        'customer-validation': _choice(
            'interviews', 'surveys', 'focus-groups', 'mvp-testing',
            'landing-page',
        ),
        'stakeholder-ecosystem': {
            'kind': 'categories',
            'fields': (
                'customers',
                'suppliers',
                'regulators',
                'community',
                'investors',
            ),
        },
        'problem-type': _choice('technical', 'adaptive', 'hybrid'),
        'problem-urgency': {
            'kind': 'integer',
            'minimum': 1,
            'maximum': 10,
        },
        'problem-frequency': _choice(
            'daily', 'weekly', 'monthly', 'quarterly', 'rare',
        ),
        'validation-methods': _text(),
        'success-metrics': _text(),
        'validation-timeline': _choice(
            '1-month', '3-months', '6-months', '12-months',
        ),
    },
    'business_pillars': {
        'target-segments': {'kind': 'entries', 'maximum': 3},
        'segment-priority': _text(),
        'value-proposition-canvas': _text(),
        'unique-selling-proposition': _text(),
        'business-model-canvas': _text(),
        'revenue-model': _choice(
            'subscription', 'transaction', 'product-sales', 'service-fees',
            'advertising', 'freemium',
        ),
        'financial-projections': _text(),
        'venture-financial-model': {
            'kind': 'venture_financial_model',
            'required': False,
            'fields': frozenset({
                'starting_cash_available',
                'year_1_revenue', 'year_1_costs',
                'year_2_revenue', 'year_2_costs',
                'year_3_revenue', 'year_3_costs',
            }),
        },
        'risk-register': {
            'kind': 'risk_register',
            'required': False,
            'maximum': 10,
            'fields': frozenset({'risk', 'likelihood', 'impact', 'mitigation'}),
        },
        'funding-strategy': _choice(
            'bootstrap', 'friends-family', 'angel-investors',
            'venture-capital', 'bank-loan', 'crowdfunding',
        ),
        'key-resources': {
            'kind': 'categories',
            'fields': (
                'human-resources',
                'physical-resources',
                'intellectual-resources',
                'financial-resources',
            ),
        },
        'key-partnerships': _text(),
        'customer-acquisition': _text(),
        'marketing-channels': _choice(
            'digital-marketing', 'direct-sales', 'partnerships', 'referrals',
            'events', 'pr-media',
        ),
        'launch-timeline': _choice(
            '3-months', '6-months', '12-months', '18-months',
        ),
    },
    'product_concept_testing': {
        **{
            question_id: _text()
            for question_id in (
                'pct-s1-1', 'pct-s1-2', 'pct-s1-3', 'pct-s1-4',
                'pct-s2-1', 'pct-s2-3', 'pct-s2-4',
                'pct-s3-1', 'pct-s3-3', 'pct-s3-4',
                'pct-s4-1', 'pct-s4-2', 'pct-s4-4',
            )
        },
        'pct-s2-2': _integer_input(minimum=1),
        'pct-s3-2': _choice(
            'STRONG', 'MODERATE', 'POLITE', 'CONFUSED', 'NEGATIVE',
        ),
        'pct-s3-5': _integer_input(minimum=0),
        'pct-s4-3': _choice('STRONG', 'MODERATE', 'WEAK', 'VERY_WEAK'),
    },
    'business_development': {
        question_id: _text()
        for question_id in (
            'bd-s1-1', 'bd-s1-2', 'bd-s1-3', 'bd-s1-4',
            'bd-s2-1', 'bd-s2-2', 'bd-s2-3', 'bd-s2-4',
            'bd-s3-1', 'bd-s3-2', 'bd-s3-3', 'bd-s3-4',
            'bd-s4-1', 'bd-s4-2', 'bd-s4-3', 'bd-s4-4',
            'bd-s5-1', 'bd-s5-2', 'bd-s5-3', 'bd-s5-4', 'bd-s5-5',
        )
    },
    'business_prototype_testing': {
        'pt-s1-1': _choice(
            'paying_customers', 'pilot_contracts', 'signed_agreements',
            'active_users', 'signups', 'partnerships',
            'interest_expressed', 'meetings_held', 'none',
        ),
        'pt-s1-2': _integer_input(minimum=0),
        'pt-s2-1': _integer_input(minimum=1),
        'pt-s2-2': _integer_input(minimum=0),
        'pt-s3-1': _choice(
            'fully_delivered', 'mostly_delivered',
            'partially_delivered', 'not_delivered',
        ),
        'pt-s3-2': _text(),
        'pt-s4-1': _choice(
            'above_plan', 'on_plan', 'below_plan', 'no_revenue_yet',
        ),
        'pt-s4-2': _choice('under_budget', 'on_budget', 'over_budget'),
        'pt-s5-1': _choice(
            'very_satisfied', 'satisfied', 'neutral', 'dissatisfied',
        ),
        'pt-s5-2': _choice(
            'yes_repeat_customers', 'yes_referrals', 'no', 'unknown',
        ),
        'pt-s6-1': _choice(
            'completed_all', 'completed_most',
            'completed_some', 'completed_little',
        ),
        'pt-s6-2': _choice(
            'adapted_quickly', 'adapted_with_support',
            'struggled_to_adapt',
        ),
    },
}

PHASE_REQUIRED_QUESTION_IDS = {
    'idea_discovery': tuple(PHASE_RESPONSE_CONTRACTS['idea_discovery']),
    'market_research': tuple(PHASE_RESPONSE_CONTRACTS['market_research']),
    'business_pillars': tuple(
        question_id
        for question_id, contract in PHASE_RESPONSE_CONTRACTS['business_pillars'].items()
        if contract.get('required', True)
    ),
    'product_concept_testing': tuple(PHASE5_REQUIRED_FOR_SUBMIT),
    'business_development': tuple(PHASE6_REQUIRED_FOR_SUBMIT),
    'business_prototype_testing': tuple(PHASE7_REQUIRED_FOR_SUBMIT),
}


def is_substantive_response_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        normalized = value.strip()
        return bool(normalized) and normalized not in EMPTY_RESPONSE_STRINGS
    if isinstance(value, dict):
        return any(is_substantive_response_value(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(is_substantive_response_value(item) for item in value)
    # Numeric zero and booleans are present values, even though a question's
    # domain validator may reject them.
    return True


def _valid_text(value, *, max_chars=MAX_CURRENT_RESPONSE_TEXT_CHARS):
    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value) <= max_chars
    )


def draft_response_domain_error(phase_id, question_id, value):
    """Validate an autosaved draft without treating it as a complete answer.

    Matrix controls emit one cell at a time. Persist only the supplied, valid
    subset; completion_contract_gaps still requires the full strict matrix.
    Unknown rows/columns and invalid ratings remain errors even in empty drafts.
    """
    contract = PHASE_RESPONSE_CONTRACTS.get(phase_id, {}).get(question_id)
    if contract is None:
        return 'question is not part of the active questionnaire'
    if contract['kind'] != 'matrix':
        if not is_substantive_response_value(value):
            return None
        return current_response_domain_error(phase_id, question_id, value)

    if value is None:
        return None
    if not isinstance(value, dict) or set(value) - set(contract['rows']):
        return 'matrix draft rows must use only active questionnaire rows'
    allowed_columns = set(contract['columns'])
    for row in value.values():
        if not isinstance(row, dict) or set(row) - allowed_columns:
            return 'matrix draft columns must use only active questionnaire columns'
        if any(
            type(rating) is not int
            or not contract['minimum'] <= rating <= contract['maximum']
            for rating in row.values()
        ):
            return 'matrix ratings must be integers from 1 to 5'
    return None


def current_response_domain_error(phase_id, question_id, value):
    """Return a stable validation reason for one non-empty current answer."""
    contract = PHASE_RESPONSE_CONTRACTS.get(phase_id, {}).get(question_id)
    if contract is None:
        return 'question is not part of the active questionnaire'

    kind = contract['kind']
    if kind == 'text':
        if not _valid_text(value, max_chars=contract['max_chars']):
            return 'answer must be bounded non-empty text'
        return None

    if kind == 'integer':
        if (
            type(value) is not int
            or not contract['minimum'] <= value <= contract['maximum']
        ):
            return (
                f"answer must be an integer from {contract['minimum']} "
                f"to {contract['maximum']}"
            )
        return None

    if kind == 'integer_input':
        if type(value) is int:
            number = value
        elif isinstance(value, str) and value.isascii() and value.isdigit():
            number = int(value)
        else:
            return 'answer must be a whole-number input'
        if number < contract['minimum']:
            return f"answer must be at least {contract['minimum']}"
        return None

    if kind == 'venture_financial_model':
        if not isinstance(value, dict) or set(value) - contract['fields']:
            return 'financial model must contain only supported venture inputs'
        for amount in value.values():
            if amount in (None, ''):
                continue
            if isinstance(amount, bool):
                return 'financial model amounts must be non-negative numbers'
            try:
                number = float(amount)
            except (TypeError, ValueError, OverflowError):
                return 'financial model amounts must be non-negative numbers'
            if number < 0 or number != number or number == float('inf'):
                return 'financial model amounts must be finite and non-negative'
        return None

    if kind == 'risk_register':
        if not isinstance(value, list) or len(value) > contract['maximum']:
            return 'risk register must contain no more than 10 entries'
        for entry in value:
            if not isinstance(entry, dict) or set(entry) != contract['fields']:
                return 'risk entries must contain risk, likelihood, impact, and mitigation'
            for field in ('risk', 'mitigation'):
                text = entry[field]
                if text not in (None, '') and (
                    not isinstance(text, str) or len(text) > MAX_CURRENT_RESPONSE_TEXT_CHARS
                ):
                    return 'risk descriptions and mitigations must be bounded text'
            for field in ('likelihood', 'impact'):
                score = entry[field]
                if score in (None, ''):
                    continue
                if not isinstance(score, str) or not score.isascii() or not score.isdigit() or not 1 <= int(score) <= 5:
                    return 'risk likelihood and impact must be whole numbers from 1 to 5'
        return None

    if kind == 'choice':
        if not isinstance(value, str) or value not in contract['values']:
            return 'answer must be one of the active questionnaire choices'
        return None

    if kind == 'matrix':
        if not isinstance(value, dict) or set(value) != set(contract['rows']):
            return 'matrix rows must exactly match the active questionnaire'
        expected_columns = set(contract['columns'])
        for row_id in contract['rows']:
            row = value.get(row_id)
            if not isinstance(row, dict) or set(row) != expected_columns:
                return 'matrix columns must exactly match the active questionnaire'
            if any(
                type(rating) is not int
                or not contract['minimum'] <= rating <= contract['maximum']
                for rating in row.values()
            ):
                return 'matrix ratings must be integers from 1 to 5'
        return None

    if kind == 'ranking':
        options = contract['options']
        if not isinstance(value, list) or not 1 <= len(value) <= len(options):
            return 'ranking must contain one or more active choices'
        seen = set()
        for index, entry in enumerate(value, start=1):
            if not isinstance(entry, dict) or set(entry) != {
                'value', 'label', 'rank',
            }:
                return 'ranking entries must contain value, label, and rank'
            option_value = entry.get('value')
            if option_value not in options or option_value in seen:
                return 'ranking choices must be unique active options'
            if entry.get('label') != options[option_value]:
                return 'ranking labels must match the active questionnaire'
            if type(entry.get('rank')) is not int or entry['rank'] != index:
                return 'ranking positions must be sequential integers'
            seen.add(option_value)
        return None

    if kind == 'categories':
        if not isinstance(value, dict) or set(value) != set(contract['fields']):
            return 'category fields must exactly match the active questionnaire'
        if any(not _valid_text(value[field]) for field in contract['fields']):
            return 'every category must contain bounded non-empty text'
        return None

    if kind == 'entries':
        if not isinstance(value, list) or not 1 <= len(value) <= contract['maximum']:
            return 'entry collection exceeds the active questionnaire limit'
        entered = 0
        for entry in value:
            if not isinstance(entry, dict) or set(entry) != {
                'title', 'description',
            }:
                return 'entries must contain only title and description'
            title = entry.get('title')
            description = entry.get('description')
            if not is_substantive_response_value(entry):
                continue
            if not _valid_text(title) or not _valid_text(description):
                return 'entered items require bounded title and description text'
            entered += 1
        if entered == 0:
            return 'at least one complete entry is required'
        return None

    return 'unsupported active questionnaire contract'


def completion_contract_gaps(phase_id, response_map):
    required_question_ids = PHASE_REQUIRED_QUESTION_IDS.get(phase_id)
    if required_question_ids is None:
        return (), ()
    missing = []
    invalid = []
    for question_id in required_question_ids:
        value = response_map.get(question_id)
        if not is_substantive_response_value(value):
            missing.append(question_id)
        elif current_response_domain_error(phase_id, question_id, value):
            invalid.append(question_id)
    return tuple(missing), tuple(invalid)


def completion_response_map(phase_id, response_map):
    required_question_ids = PHASE_REQUIRED_QUESTION_IDS.get(phase_id)
    if required_question_ids is None:
        return {
            question_id: value
            for question_id, value in response_map.items()
            if is_substantive_response_value(value)
        }
    return {
        question_id: response_map[question_id]
        for question_id in required_question_ids
        if (
            question_id in response_map
            and is_substantive_response_value(response_map[question_id])
        )
    }


def unexpected_question_ids(phase_id, question_ids):
    contracts = PHASE_RESPONSE_CONTRACTS.get(phase_id)
    if contracts is None:
        return ()
    return tuple(sorted(set(question_ids) - set(contracts)))
