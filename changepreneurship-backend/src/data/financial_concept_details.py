"""Source-checked financial concepts, not executable formulas or expert approval.

Definitions are concise paraphrases; questions, examples and component links
are original Changepreneurship applications. The raw supplied index stays intact.
"""
from copy import deepcopy
from src.data.venture_component_specs import VENTURE_COMPONENT_SPECS
from src.data.experiment_concept_details import EXPERIMENT_CONCEPT_DETAILS, EXPERIMENT_SOURCES
from src.data.goal_concept_details import GOAL_CONCEPT_DETAILS, GOAL_SOURCES
from src.data.discovery_concept_details import DISCOVERY_CONCEPT_DETAILS, DISCOVERY_SOURCES
from src.data.value_concept_details import VALUE_CONCEPT_DETAILS, VALUE_SOURCES
from src.data.offering_concept_details import OFFERING_CONCEPT_DETAILS, OFFERING_SOURCES
from src.data.business_model_concept_details import BUSINESS_MODEL_CONCEPT_DETAILS, BUSINESS_MODEL_SOURCES
from src.data.market_concept_details import MARKET_CONCEPT_DETAILS, MARKET_SOURCES
from src.data.competition_concept_details import COMPETITION_CONCEPT_DETAILS, COMPETITION_SOURCES
from src.data.environment_concept_details import ENVIRONMENT_CONCEPT_DETAILS, ENVIRONMENT_SOURCES
from src.data.strategy_concept_details import STRATEGY_CONCEPT_DETAILS, STRATEGY_SOURCES
from src.data.advantage_concept_details import ADVANTAGE_CONCEPT_DETAILS, ADVANTAGE_SOURCES
from src.data.economic_concept_details import ECONOMIC_CONCEPT_DETAILS, ECONOMIC_SOURCES
from src.data.brand_concept_details import BRAND_CONCEPT_DETAILS, BRAND_SOURCES
from src.data.marketing_concept_details import MARKETING_CONCEPT_DETAILS, MARKETING_SOURCES
from src.data.channels_concept_details import CHANNELS_CONCEPT_DETAILS, CHANNELS_SOURCES
from src.data.sales_concept_details import SALES_CONCEPT_DETAILS, SALES_SOURCES
from src.data.customer_success_concept_details import CUSTOMER_SUCCESS_CONCEPT_DETAILS, CUSTOMER_SUCCESS_SOURCES
from src.data.value_streams_concept_details import VALUE_STREAMS_CONCEPT_DETAILS, VALUE_STREAMS_SOURCES
from src.data.operations_concept_details import OPERATIONS_CONCEPT_DETAILS, OPERATIONS_SOURCES
from src.data.supply_chain_concept_details import SUPPLY_CHAIN_CONCEPT_DETAILS, SUPPLY_CHAIN_SOURCES
from src.data.quality_concept_details import QUALITY_CONCEPT_DETAILS, QUALITY_SOURCES
from src.data.organisation_people_concept_details import ORGANISATION_PEOPLE_CONCEPT_DETAILS, ORGANISATION_PEOPLE_SOURCES
from src.data.capabilities_assets_concept_details import CAPABILITIES_ASSETS_CONCEPT_DETAILS, CAPABILITIES_ASSETS_SOURCES
from src.data.technology_architecture_concept_details import TECHNOLOGY_ARCHITECTURE_CONCEPT_DETAILS, TECHNOLOGY_ARCHITECTURE_SOURCES
from src.data.data_knowledge_concept_details import DATA_KNOWLEDGE_CONCEPT_DETAILS, DATA_KNOWLEDGE_SOURCES
from src.data.ip_innovation_concept_details import IP_INNOVATION_CONCEPT_DETAILS, IP_INNOVATION_SOURCES
from src.data.international_business_concept_details import (
    INTERNATIONAL_BUSINESS_CONCEPT_DETAILS, INTERNATIONAL_BUSINESS_SOURCES,
)
from src.data.ethics_impact_concept_details import (
    ETHICS_IMPACT_CONCEPT_DETAILS, ETHICS_IMPACT_SOURCES,
)
from src.data.macroeconomic_concept_details import (
    MACROECONOMIC_CONCEPT_DETAILS, MACROECONOMIC_SOURCES,
)
from src.data.planning_change_concept_details import (
    PLANNING_CHANGE_CONCEPT_DETAILS, PLANNING_CHANGE_SOURCES,
)
from src.data.external_relationship_concept_details import (
    EXTERNAL_RELATIONSHIP_CONCEPT_DETAILS, EXTERNAL_RELATIONSHIP_SOURCES,
)
from src.data.governance_decision_concept_details import (
    GOVERNANCE_DECISION_CONCEPT_DETAILS, GOVERNANCE_DECISION_SOURCES,
)
from src.data.performance_concept_details import PERFORMANCE_CONCEPT_DETAILS, PERFORMANCE_SOURCES
from src.data.risk_concept_details import RISK_CONCEPT_DETAILS, RISK_SOURCES
from src.data.security_privacy_concept_details import (
    SECURITY_PRIVACY_CONCEPT_DETAILS, SECURITY_PRIVACY_SOURCES,
)
from src.data.ownership_rights_concept_details import (
    OWNERSHIP_RIGHTS_CONCEPT_DETAILS, OWNERSHIP_RIGHTS_SOURCES,
)
from src.data.physical_footprint_concept_details import (
    PHYSICAL_FOOTPRINT_CONCEPT_DETAILS, PHYSICAL_FOOTPRINT_SOURCES,
)
from src.data.scaling_lifecycle_concept_details import (
    SCALING_LIFECYCLE_CONCEPT_DETAILS, SCALING_LIFECYCLE_SOURCES,
)
from src.data.legal_compliance_concept_details import (
    LEGAL_COMPLIANCE_CONCEPT_DETAILS, LEGAL_COMPLIANCE_SOURCES,
)
from src.data.negotiation_concept_details import (
    NEGOTIATION_CONCEPT_DETAILS, NEGOTIATION_SOURCES,
)
from src.data.game_theory_concept_details import (
    GAME_THEORY_CONCEPT_DETAILS, GAME_THEORY_SOURCES,
)
from src.data.behavioral_economics_concept_details import (
    BEHAVIORAL_ECONOMICS_CONCEPT_DETAILS, BEHAVIORAL_ECONOMICS_SOURCES,
)


_OPENSTAX = 'https://openstax.org/books/principles-managerial-accounting/pages/'
_BDC = 'https://www.bdc.ca/en/articles-tools/entrepreneur-toolkit/templates-business-guides/glossary/'
_GREEN_BOOK = 'https://www.gov.uk/government/publications/the-green-book--2/the-green-book-2026'
SOURCES = {
    **EXPERIMENT_SOURCES,
    **GOAL_SOURCES,
    **DISCOVERY_SOURCES,
    **VALUE_SOURCES,
    **OFFERING_SOURCES,
    **BUSINESS_MODEL_SOURCES,
    **MARKET_SOURCES,
    **COMPETITION_SOURCES,
    **ENVIRONMENT_SOURCES,
    **STRATEGY_SOURCES,
    **ADVANTAGE_SOURCES,
    **ECONOMIC_SOURCES,
    **BRAND_SOURCES,
    **MARKETING_SOURCES,
    **CHANNELS_SOURCES,
    **SALES_SOURCES,
    **CUSTOMER_SUCCESS_SOURCES,
    **VALUE_STREAMS_SOURCES,
    **OPERATIONS_SOURCES,
    **SUPPLY_CHAIN_SOURCES,
    **QUALITY_SOURCES,
    **ORGANISATION_PEOPLE_SOURCES,
    **CAPABILITIES_ASSETS_SOURCES,
    **TECHNOLOGY_ARCHITECTURE_SOURCES,
    **DATA_KNOWLEDGE_SOURCES,
    **IP_INNOVATION_SOURCES,
    **INTERNATIONAL_BUSINESS_SOURCES,
    **ETHICS_IMPACT_SOURCES,
    **MACROECONOMIC_SOURCES,
    **PLANNING_CHANGE_SOURCES,
    **EXTERNAL_RELATIONSHIP_SOURCES,
    **GOVERNANCE_DECISION_SOURCES,
    **PERFORMANCE_SOURCES,
    **RISK_SOURCES,
    **SECURITY_PRIVACY_SOURCES,
    **OWNERSHIP_RIGHTS_SOURCES,
    **PHYSICAL_FOOTPRINT_SOURCES,
    **SCALING_LIFECYCLE_SOURCES,
    **LEGAL_COMPLIANCE_SOURCES,
    **NEGOTIATION_SOURCES,
    **GAME_THEORY_SOURCES,
    **BEHAVIORAL_ECONOMICS_SOURCES,
    'cost_behavior': {'title': 'OpenStax: cost behavior', 'url': _OPENSTAX + '2-2-identify-and-apply-basic-cost-behavior-patterns'},
    'contribution': {'title': 'OpenStax: contribution margin', 'url': _OPENSTAX + '3-1-explain-contribution-margin-and-calculate-contribution-margin-per-unit-contribution-margin-ratio-and-total-contribution-margin'},
    'break_even': {'title': 'OpenStax: break-even analysis', 'url': _OPENSTAX + '3-2-calculate-a-break-even-point-in-units-and-dollars'},
    'operating_risk': {'title': 'OpenStax: margin of safety and operating leverage', 'url': _OPENSTAX + '3-5-calculate-and-interpret-a-companys-margin-of-safety-and-operating-leverage'},
    'cash_budget': {'title': 'OpenStax: financial budgets', 'url': _OPENSTAX + '7-3-prepare-financial-budgets'},
    'financial_statements': {'title': 'SEC: financial statements guide', 'url': 'https://www.sec.gov/about/reports-publications/beginners-guide-financial-statements'},
    'runway': {'title': 'BDC: cash runway', 'url': _BDC + 'cash-runway'},
    'liquidity': {'title': 'BDC: liquidity', 'url': _BDC + 'liquidity'},
    'working_capital': {'title': 'BDC: working capital', 'url': _BDC + 'working-capital'},
    'capital_appraisal': {
        'title': 'HM Treasury: The Green Book (2026)', 'url': _GREEN_BOOK,
        'checked_on': '2026-10-15',
        'access_scope': 'UK public-sector option appraisal; its social discount rate and public-value metrics are not venture-specific financial assumptions.',
    },
    'business_funding': {
        'title': 'U.S. Small Business Administration: investment capital',
        'url': 'https://www.sba.gov/loans/additional-funding-opportunities/investment-capital/',
        'checked_on': '2026-10-15',
        'access_scope': 'U.S. SBIC funding overview; product definitions do not determine eligibility, legal terms or suitability in another jurisdiction.',
    },
}


def _concept(knowledge_id, concept, definition, formula, scope, question, phase,
             example, prerequisites, related, components, source):
    return {
        'knowledge_id': knowledge_id, 'concept': concept, 'definition': definition,
        'formula': formula, 'formula_status': 'applicable' if formula else 'not_applicable',
        'formula_scope': scope, 'diagnostic_question': question, 'venture_phase': phase,
        'example': example, 'prerequisites': prerequisites, 'related_concepts': related,
        'components': components, 'source_ids': [source], 'content_version': 1,
    }


FINANCIAL_CONCEPT_DETAILS = [
    _concept('fixed_cost', 'Fixed cost',
        'A cost whose total stays constant over a specified activity range and period.',
        'total_fixed_cost = fixed_amount_for_period',
        'The relevant range and time horizon must be specified; fixed does not mean permanently unavoidable.',
        'Which payments or expenses stay unchanged if you sell fewer units this month?', 'value',
        'A 600 EUR monthly workspace cost is 600 EUR at both 20 and 40 sessions, within the same agreement.',
        ['Relevant-range assumption'], ['Variable cost', 'Contribution margin'],
        ['economic_model', 'finance_capital'], 'cost_behavior'),
    _concept('variable_cost', 'Variable cost',
        'A cost whose total changes with activity while its per-unit rate is constant in the modeled range.',
        'total_variable_cost = variable_cost_per_unit * activity_units',
        'Use a matching activity driver, period and relevant range.',
        'What additional costs arise for each unit delivered, including transaction fees?', 'value',
        'At 3 EUR consumables per session, 40 sessions use 120 EUR of consumables.',
        ['Cost driver', 'Relevant-range assumption'], ['Fixed cost', 'Contribution margin'],
        ['economic_model', 'operations_delivery'], 'cost_behavior'),
    _concept('cost_driver', 'Cost driver',
        'An activity that causes a cost to change.', None,
        'A causal relationship must be identified; there is no universal driver formula.',
        'Does this cost follow orders, hours, transactions or another measurable activity?', 'operations',
        'Courier expense may follow parcel count rather than customer count when one order uses two parcels.',
        [], ['Variable cost', 'Activity-based costing'],
        ['economic_model', 'operations_delivery'], 'cost_behavior'),
    _concept('relevant_range', 'Relevant-range assumption',
        'Cost behavior is treated as stable only within a stated activity interval.', None,
        'An assumption to verify, not a universal equation.',
        'At what volume would you need another person, machine or location?', 'value',
        'A studio fits 80 sessions monthly; modeling 160 with unchanged rent and staffing needs a new capacity assumption.',
        [], ['Fixed cost', 'Variable cost', 'Capacity'],
        ['economic_model', 'operations_delivery'], 'cost_behavior'),
    _concept('contribution_margin', 'Contribution margin',
        'Sales less variable costs, available to cover fixed costs and then operating profit.',
        'contribution_per_unit = price_per_unit - variable_cost_per_unit',
        'Per-unit amount is not gross margin or net profit; total contribution multiplies by units sold.',
        'After the costs of one additional sale, what remains to cover shared costs?', 'value',
        'A 20 EUR session with 8 EUR variable cost contributes 12 EUR; 100 sessions contribute 1,200 EUR.',
        ['Variable cost'], ['Fixed cost', 'Contribution-margin ratio', 'Break-even point'],
        ['economic_model', 'finance_capital'], 'contribution'),
    _concept('contribution_margin_ratio', 'Contribution-margin ratio',
        'The fraction of sales remaining after variable costs.',
        'contribution_margin_ratio = contribution_per_unit / price_per_unit',
        'Requires positive price; multiply by 100 for percent. It is not a markup on cost.',
        'How much of each sales euro remains before fixed costs?', 'value',
        'A 12 EUR contribution on a 20 EUR sale is 0.6, or 60%.',
        ['Contribution margin'], ['Break-even point', 'Margin of safety'],
        ['economic_model', 'finance_capital'], 'contribution'),
    _concept('break_even_point', 'Break-even point',
        'Sales at which the modeled operating result is zero.',
        'break_even_units = fixed_cost / contribution_per_unit',
        'Requires positive unit contribution. Whole-unit coverage rounds up; constant price and costs do not prove demand.',
        'Can you sell and deliver enough units to cover the stated costs?', 'value',
        '1,000 EUR fixed costs divided by 12 EUR contribution needs 84 whole units to cover costs.',
        ['Fixed cost', 'Contribution margin', 'Relevant-range assumption'], ['Cost-volume-profit analysis'],
        ['economic_model', 'finance_capital'], 'break_even'),
    _concept('cost_volume_profit_analysis', 'Cost-volume-profit analysis',
        'Analysis of how sales volume, price and cost assumptions affect operating profit.',
        'operating_result = (price_per_unit - variable_cost_per_unit) * units - fixed_cost',
        'Single offering or stable sales mix within the relevant range; not cash flow or a full tax model.',
        'Which price, volume or cost assumption would change the decision to proceed?', 'value',
        'At price 20, unit cost 8, volume 100 and fixed cost 1,000, the operating result is 200.',
        ['Fixed cost', 'Variable cost', 'Relevant-range assumption'], ['Break-even point', 'Operating leverage'],
        ['economic_model'], 'break_even'),
    _concept('margin_of_safety', 'Margin of safety',
        'The amount by which actual or planned sales exceed break-even sales.',
        'margin_of_safety = sales - break_even_sales',
        'Use the same period and currency. A negative amount is a sales shortfall, not a protective buffer.',
        'How far could sales fall before the modeled operating result becomes a loss?', 'value',
        'Sales of 2,400 EUR and break-even sales of 2,000 EUR leave a 400 EUR buffer.',
        ['Break-even point'], ['Operating leverage', 'Sensitivity analysis'],
        ['economic_model', 'risk_control_audit'], 'operating_risk'),
    _concept('operating_leverage', 'Operating leverage',
        'Sensitivity of operating profit to sales changes arising from the fixed-cost structure.',
        'degree_of_operating_leverage = total_contribution_margin / operating_profit',
        'Undefined at zero operating profit; near-zero or negative profit needs special interpretation. Assumes stable cost behavior.',
        'How vulnerable is operating profit to a small sales decline?', 'value',
        'Contribution of 1,200 EUR and operating profit of 200 EUR imply leverage of 6 at that sales level.',
        ['Contribution margin', 'Cost-volume-profit analysis'], ['Margin of safety', 'Fixed cost'],
        ['economic_model', 'risk_control_audit'], 'operating_risk'),
    _concept('revenue', 'Revenue',
        'Income earned from selling goods or services during a reporting period, before expenses.',
        'single_offering_sales = price_per_unit * units_sold',
        'This simplified sales formula is not a universal recognition rule; revenue need not be collected cash.',
        'What was earned, and what was actually collected in the same period?', 'viability',
        'Ten services invoiced at 100 EUR yield 1,000 EUR sales; five paid invoices yield only 500 EUR receipts.',
        ['Accounting period'], ['Expense', 'Profit', 'Accounts receivable'],
        ['economic_model', 'finance_capital'], 'financial_statements'),
    _concept('expense', 'Expense',
        'A cost recognized in the income statement for a reporting period.', None,
        'Recognition depends on the accounting basis; cash payment timing alone does not determine expense.',
        'Which costs belong to this period even when paid earlier or later?', 'viability',
        'A 1,200 EUR annual policy may be allocated as 100 EUR per month while cash is paid at the start.',
        ['Accounting period'], ['Revenue', 'Profit', 'Accrual accounting'],
        ['economic_model', 'finance_capital'], 'financial_statements'),
    _concept('profit', 'Profit',
        'The excess of recognized income over corresponding expenses in a period.',
        'profit = income - expenses',
        'Specify gross, operating or net scope; net profit includes applicable interest and taxes and is not cash.',
        'Which costs are included in this profit figure, and which are outside it?', 'viability',
        'Income of 1,000 EUR and all corresponding expenses of 850 EUR leave 150 EUR profit, not necessarily cash.',
        ['Revenue', 'Expense'], ['Operating profit', 'Net income', 'Cash-flow statement'],
        ['economic_model', 'finance_capital'], 'financial_statements'),
    _concept('cash_flow_statement', 'Cash-flow statement',
        'A financial statement explaining cash changes through operating, investing and financing activities.', None,
        'A reporting structure requiring classification and reconciliation; it is not identical to a cash forecast.',
        'What explains the change in cash independently of the reported profit?', 'viability',
        'Buying equipment and receiving a loan change cash even though neither is ordinary sales revenue.',
        ['Accounting period'], ['Profit', 'Cash budget', 'Working capital'],
        ['finance_capital'], 'financial_statements'),
    _concept('cash_budget', 'Cash budget',
        'A dated plan of cash receipts, payments and resulting balances.',
        'ending_cash = beginning_cash + cash_receipts - cash_payments',
        'Use actual expected cash timing, include all cash commitments and compare each balance with the required reserve.',
        'When will cash arrive, when must bills be paid, and where is the first shortfall?', 'viability',
        'Opening cash 1,000 EUR plus receipts 100 EUR minus payments 300 EUR leaves 800 EUR after one month.',
        [], ['Burn rate', 'Runway', 'Liquidity'],
        ['finance_capital'], 'cash_budget'),
    _concept('burn_rate', 'Burn rate',
        'Net cash used per unit of time; distinct from gross cash spending.',
        'monthly_net_burn = monthly_cash_payments - monthly_cash_receipts',
        'State included flows and period. Zero or negative net burn does not establish unlimited future cash availability.',
        'How much cash is consumed each month after receipts, and are those flows representative?', 'viability',
        'Monthly payments of 300 EUR and receipts of 100 EUR consume 200 EUR net cash.',
        ['Cash budget'], ['Runway', 'Liquidity'],
        ['finance_capital', 'founder_readiness'], 'runway'),
    _concept('runway', 'Runway',
        'The time available before cash is exhausted under a stated spending assumption.',
        'cash_runway_months = available_cash / monthly_net_burn',
        'Requires positive net burn and consistent flows. A reserve threshold or horizon-capped plan is a distinct calculation.',
        'How long can available cash sustain the assumed net outflow before more cash is needed?', 'viability',
        '1,000 EUR available cash at 200 EUR monthly net burn gives five months to zero, not five months above a 200 EUR reserve.',
        ['Burn rate'], ['Cash budget', 'Liquidity'],
        ['finance_capital', 'founder_readiness'], 'runway'),
    _concept('liquidity', 'Liquidity',
        'The ability to obtain usable cash in time to meet short-term obligations.', None,
        'No single universal equation establishes liquidity; asset convertibility and payment timing matter.',
        'Can usable cash be accessed before each obligation is due?', 'viability',
        'A venture can own valuable equipment yet lack cash for a bill due tomorrow.',
        [], ['Working capital', 'Cash budget', 'Solvency'],
        ['finance_capital', 'risk_control_audit'], 'liquidity'),
    _concept('working_capital', 'Working capital',
        'Current assets remaining after current liabilities are deducted.',
        'working_capital = current_assets - current_liabilities',
        'Use comparable balance-sheet dates and classification. Positive working capital does not ensure cash is immediately available.',
        'Are short-term assets sufficient and liquid enough for the obligations they must cover?', 'viability',
        'Current assets of 12,000 EUR minus current liabilities of 7,000 EUR give 5,000 EUR working capital.',
        ['Current assets', 'Current liabilities'], ['Liquidity', 'Cash conversion cycle'],
        ['finance_capital'], 'working_capital'),
    _concept('time_value_of_money', 'Time value of money',
        'A lens for comparing monetary costs and outcomes that occur at different times, with the assumptions and uncertainty kept visible.',
        None,
        'No rate, forecast or calculation is supplied. The Green Book concerns UK public appraisal; its social discount rate is not a venture default.',
        'Which cash-flow dates, assumptions and uncertainties matter when comparing this commitment with later outcomes?', 'viability',
        'A founder compares a tool payment today with uncertain receipts over a stated planning horizon; the receipts remain assumptions.',
        ['Cash budget'], ['Present value', 'Net present value', 'Capital budgeting'],
        ['finance_capital', 'economic_model'], 'capital_appraisal'),
    _concept('present_value', 'Present value',
        'A future monetary amount expressed at a chosen comparison date under an explicit discounting assumption.',
        None,
        'No amount, period or discount rate is calculated or prescribed. Public-sector social discount rates do not transfer automatically to a venture decision.',
        'What date and explicit assumptions would be needed to compare this future amount with a cost today?', 'viability',
        'A forecast receipt in a later year is labelled with its date and uncertainty rather than treated as cash available now.',
        ['Time value of money'], ['Net present value', 'Cash budget'],
        ['finance_capital', 'economic_model'], 'capital_appraisal'),
    _concept('net_present_value', 'Net present value',
        'A comparison of the present-valued benefits and costs within a defined proposal boundary and time horizon.',
        None,
        'No cash flows or discount rate are estimated and no proceed/reject recommendation is generated; the result depends on the boundary and assumptions.',
        'Which costs, outcomes, dates and uncertainty would need to be included before this comparison could be meaningful?', 'viability',
        'A proposed equipment purchase is considered alongside its dated, uncertain incremental receipts and ongoing costs.',
        ['Present value', 'Incremental cash flow'], ['Time value of money', 'Capital budgeting'],
        ['finance_capital', 'economic_model'], 'capital_appraisal'),
    _concept('capital_budgeting', 'Capital budgeting',
        'Structured appraisal of long-term commitments by making their costs, timing, expected outcomes, risks and alternatives explicit.',
        None,
        'A decision-support lens, not an approval rule: forecasts, constraints, non-financial impacts and responsible human judgment remain necessary.',
        'What alternatives, dated cash-flow assumptions, capacity limits and risks shape this long-term commitment?', 'viability',
        'Before leasing equipment, a venture records the no-purchase alternative, forecast period, capacity needs and uncertain demand.',
        ['Cash budget', 'Incremental cash flow'], ['Time value of money', 'Net present value'],
        ['finance_capital', 'economic_model'], 'capital_appraisal'),
    _concept('incremental_cash_flow', 'Incremental cash flow',
        'Cash flows that differ between a proposed action and its stated baseline over the same time horizon.',
        None,
        'The baseline, dates, included cash effects and uncertainty must be stated; an estimate is not a realised receipt or a complete forecast.',
        'Which cash receipts or payments change because this option is chosen, compared with doing nothing or the next-best alternative?', 'viability',
        'A new delivery tool adds a licence payment but may change staffing and delivery costs relative to the current process.',
        ['Cash budget'], ['Capital budgeting', 'Net present value', 'Cost-volume-profit analysis'],
        ['finance_capital', 'economic_model'], 'capital_appraisal'),
    _concept('debt_financing', 'Debt financing',
        'Funding provided as a loan that creates repayment obligations and may include interest and other conditions.',
        None,
        'Terms, security, guarantees, eligibility, costs and legal effect depend on the instrument and jurisdiction; no lender or product is recommended.',
        'What repayment timing, total cost, conditions and downside would need review before treating this funding as feasible?', 'viability',
        'A loan offer remains a proposed obligation until its amount, repayment schedule, fees, security and conditions are reviewed.',
        ['Cash budget', 'Liquidity'], ['Equity financing', 'Working capital'],
        ['finance_capital', 'governance_decisions', 'legal_compliance'], 'business_funding'),
    _concept('equity_financing', 'Equity financing',
        'Funding exchanged for an ownership interest or other equity rights in a business.',
        None,
        'Ownership, voting, economic, information and transfer rights depend on legal documents and jurisdiction; no terms or suitability are assessed.',
        'Which ownership, governance and economic rights could change, and who must review the proposed terms?', 'viability',
        'A founder records an investor proposal as unagreed until ownership percentage, rights, conditions and approvals are reviewed.',
        ['Ownership'], ['Debt financing', 'Capital budgeting'],
        ['finance_capital', 'ownership_rights', 'governance_decisions', 'legal_compliance'], 'business_funding'),
]


def enrich_master_concepts(rows, *, details=None):
    """Overlay original source rows, never reinterpret an existing overlay."""
    if any(not isinstance(row, dict) or {'knowledge_status', 'knowledge_id', 'source_references'}.intersection(row) for row in rows):
        raise RuntimeError('Knowledge enrichment requires original source rows')
    details = FINANCIAL_CONCEPT_DETAILS + EXPERIMENT_CONCEPT_DETAILS + GOAL_CONCEPT_DETAILS + DISCOVERY_CONCEPT_DETAILS + VALUE_CONCEPT_DETAILS + OFFERING_CONCEPT_DETAILS + BUSINESS_MODEL_CONCEPT_DETAILS + MARKET_CONCEPT_DETAILS + COMPETITION_CONCEPT_DETAILS + ENVIRONMENT_CONCEPT_DETAILS + STRATEGY_CONCEPT_DETAILS + ADVANTAGE_CONCEPT_DETAILS + ECONOMIC_CONCEPT_DETAILS + BRAND_CONCEPT_DETAILS + MARKETING_CONCEPT_DETAILS + CHANNELS_CONCEPT_DETAILS + SALES_CONCEPT_DETAILS + CUSTOMER_SUCCESS_CONCEPT_DETAILS + VALUE_STREAMS_CONCEPT_DETAILS + OPERATIONS_CONCEPT_DETAILS + SUPPLY_CHAIN_CONCEPT_DETAILS + QUALITY_CONCEPT_DETAILS + ORGANISATION_PEOPLE_CONCEPT_DETAILS + CAPABILITIES_ASSETS_CONCEPT_DETAILS + TECHNOLOGY_ARCHITECTURE_CONCEPT_DETAILS + DATA_KNOWLEDGE_CONCEPT_DETAILS + IP_INNOVATION_CONCEPT_DETAILS + INTERNATIONAL_BUSINESS_CONCEPT_DETAILS + ETHICS_IMPACT_CONCEPT_DETAILS + MACROECONOMIC_CONCEPT_DETAILS + PLANNING_CHANGE_CONCEPT_DETAILS + EXTERNAL_RELATIONSHIP_CONCEPT_DETAILS + GOVERNANCE_DECISION_CONCEPT_DETAILS + PERFORMANCE_CONCEPT_DETAILS + RISK_CONCEPT_DETAILS + SECURITY_PRIVACY_CONCEPT_DETAILS + OWNERSHIP_RIGHTS_CONCEPT_DETAILS + PHYSICAL_FOOTPRINT_CONCEPT_DETAILS + SCALING_LIFECYCLE_CONCEPT_DETAILS + LEGAL_COMPLIANCE_CONCEPT_DETAILS + NEGOTIATION_CONCEPT_DETAILS + GAME_THEORY_CONCEPT_DETAILS + BEHAVIORAL_ECONOMICS_CONCEPT_DETAILS if details is None else details
    names = {row['concept'] for row in rows}
    component_ids = {row[0] for row in VENTURE_COMPONENT_SPECS}
    fields = {'knowledge_id', 'concept', 'definition', 'formula', 'formula_status',
              'formula_scope', 'diagnostic_question', 'venture_phase', 'example',
              'prerequisites', 'related_concepts', 'components', 'source_ids', 'content_version'}
    seen_names, seen_ids = set(), set()
    by_name, scoped_ids = {}, {}
    for entry in details:
        if not isinstance(entry, dict) or set(entry) - {'index_ids'} != fields:
            raise RuntimeError('Unexpected documented concept fields')
        name, identity = entry.get('concept'), entry.get('knowledge_id')
        if name not in names or name in seen_names or not identity or identity in seen_ids:
            raise RuntimeError('Invalid or duplicate documented concept identity')
        seen_names.add(name)
        seen_ids.add(identity)
        if 'index_ids' in entry:
            selected = entry['index_ids']
            valid_ids = {row['id'] for row in rows if row['concept'] == name}
            if (not isinstance(selected, list) or not selected
                    or any(not isinstance(value, str) or value not in valid_ids for value in selected)
                    or len(selected) != len(set(selected))):
                raise RuntimeError('Invalid documented source-index scope')
            scoped_ids[name] = set(selected)
        for field in ('definition', 'formula_scope', 'diagnostic_question', 'venture_phase', 'example'):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise RuntimeError('Incomplete documented concept content')
        status, formula = entry.get('formula_status'), entry.get('formula')
        if status not in {'applicable', 'not_applicable'} or (
            status == 'applicable' and (not isinstance(formula, str) or not formula.strip())
        ) or (status == 'not_applicable' and formula is not None):
            raise RuntimeError('Invalid documented formula status')
        for field in ('prerequisites', 'related_concepts'):
            values = entry.get(field)
            if not isinstance(values, list) or any(value not in names for value in values):
                raise RuntimeError('Unknown documented concept relationship')
        sources = entry.get('source_ids')
        if not isinstance(sources, list) or not sources or any(source not in SOURCES for source in sources):
            raise RuntimeError('Missing documented concept source')
        if (not isinstance(entry.get('components'), list) or not entry['components']
                or any(component not in component_ids for component in entry['components'])):
            raise RuntimeError('Missing documented component mapping')
        if type(entry.get('content_version')) is not int or entry['content_version'] < 1:
            raise RuntimeError('Invalid documented content version')
        enriched = deepcopy(entry)
        enriched.pop('index_ids', None)
        enriched['knowledge_status'] = 'source_checked'
        enriched['source_references'] = [
            {'id': source, 'checked_on': SOURCES[source].get('checked_on', '2026-09-05'), **deepcopy(SOURCES[source])} for source in sources
        ]
        by_name[name] = enriched
    return tuple({**deepcopy(row), 'knowledge_status': 'index_only',
                  **deepcopy(by_name.get(row['concept'], {}) if row['concept'] not in scoped_ids
                             or row['id'] in scoped_ids[row['concept']] else {})} for row in rows)
