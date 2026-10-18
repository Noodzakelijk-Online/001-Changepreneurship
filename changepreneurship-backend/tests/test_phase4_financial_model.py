from src.services.phase4_pillars_service import (
    Phase4PillarsService,
    _calculate_financial_model,
    _risk_register,
)
from src.services.assessment_response_contract import current_response_domain_error


def test_financial_model_calculates_margin_break_even_and_runway_from_venture_inputs():
    model = {
        'starting_cash_available': '12000',
        'year_1_revenue': '60000',
        'year_1_costs': '72000',
        'year_2_revenue': '96000',
        'year_2_costs': '84000',
        'year_3_revenue': '120000',
        'year_3_costs': '90000',
    }

    result = _calculate_financial_model({
        '_section_responses': {'venture-financial-model': model},
    })

    assert result['status'] == 'COMPUTED'
    assert result['break_even_year'] == 2
    assert result['estimated_runway_months'] == 12.0
    assert result['projections'][0]['operating_profit'] == -12000.0
    assert result['projections'][1]['operating_margin_percent'] == 12.5
    assert result['currency'] == 'EUR'


def test_financial_model_stays_uncomputed_until_all_required_amounts_exist():
    result = _calculate_financial_model({
        '_section_responses': {
            'venture-financial-model': {
                'starting_cash_available': '10000',
                'year_1_revenue': '20000',
            },
        },
    })

    assert result['status'] == 'INCOMPLETE'
    assert 'year_1_costs' in result['missing_inputs']
    assert 'year_3_costs' in result['missing_inputs']


def test_financial_model_does_not_use_invalid_amounts_or_personal_runway():
    result = _calculate_financial_model({
        'financial_runway_months': 24,
        '_section_responses': {
            'venture-financial-model': {
                'starting_cash_available': 'NaN',
                'year_1_revenue': '20',
            },
        },
    })

    assert result['status'] == 'INCOMPLETE'
    assert 'starting_cash_available' in result['missing_inputs']


def test_risk_register_keeps_only_complete_bounded_risk_entries():
    risks = [
        {'risk': 'Supplier delay', 'likelihood': '4', 'impact': '5', 'mitigation': 'Qualify a backup'},
        {'risk': 'Missing impact score', 'likelihood': '', 'impact': '2', 'mitigation': ''},
        {'risk': 'Out of range', 'likelihood': '9', 'impact': '2', 'mitigation': ''},
    ]

    assert _risk_register({'_section_responses': {'risk-register': risks}}) == [
        {
            'risk': 'Supplier delay',
            'likelihood': 4,
            'impact': 5,
            'mitigation': 'Qualify a backup',
        },
    ]


def test_phase4_numeric_and_risk_inputs_accept_partial_drafts_but_reject_invalid_values():
    assert current_response_domain_error(
        'business_pillars',
        'venture-financial-model',
        {'year_1_revenue': '10000'},
    ) is None
    assert current_response_domain_error(
        'business_pillars',
        'venture-financial-model',
        {'year_1_revenue': '-1'},
    )
    assert current_response_domain_error(
        'business_pillars',
        'risk-register',
        [{'risk': 'Supplier delay', 'likelihood': '', 'impact': '4', 'mitigation': ''}],
    ) is None
    assert current_response_domain_error(
        'business_pillars',
        'risk-register',
        [{'risk': 'Supplier delay', 'likelihood': '7', 'impact': '4', 'mitigation': ''}],
    )


def test_generated_phase4_blueprint_preserves_computed_model_and_typed_risks():
    pillars = {
        'value_proposition': 'Repair instead of replace',
        'customer_structure': 'Local households',
        'revenue_model': 'service fees',
        'cost_structure': 'Parts and technician time',
        'delivery_model': 'Local service visits',
        'market_positioning': 'Convenient and repair-first',
        'operations': 'Schedule technicians',
        'legal_structure': 'To be reviewed',
        'success_metrics': 'Repairs completed',
        'strategic_risks': 'serialized representation',
        '_section_responses': {
            'venture-financial-model': {
                'starting_cash_available': '12000',
                'year_1_revenue': '60000', 'year_1_costs': '72000',
                'year_2_revenue': '96000', 'year_2_costs': '84000',
                'year_3_revenue': '120000', 'year_3_costs': '90000',
            },
            'risk-register': [
                {'risk': 'Parts supplier delay', 'likelihood': '3', 'impact': '4', 'mitigation': 'Qualify a backup'},
            ],
        },
    }

    result = Phase4PillarsService().generate_blueprint(
        venture_record=type('Venture', (), {'id': 7})(),
        pillars=pillars,
        market_data=None,
        mvr=None,
    )

    assert result['financial_model']['status'] == 'COMPUTED'
    assert result['financial_model']['break_even_year'] == 2
    assert result['risk_register'] == [
        {
            'risk': 'Parts supplier delay',
            'likelihood': 3,
            'impact': 4,
            'mitigation': 'Qualify a backup',
        },
    ]
    assert 'Parts supplier delay' in result['major_risks']
