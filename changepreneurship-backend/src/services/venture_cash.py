"""Private constant-month cash scenario, not an accounting or funding service.

Formula sources checked 2026-09-05:
https://openstax.org/books/principles-managerial-accounting/pages/7-3-prepare-financial-budgets
https://www.bdc.ca/en/articles-tools/entrepreneur-toolkit/templates-business-guides/glossary/cash-runway
The reserve threshold and month-zero treatment are explicit product assumptions.
"""
from decimal import Decimal, localcontext
import re

from src.services.venture_economics import _display


CASH_INPUTS = (
    ('currency', 'Which three-letter currency code applies to all cash amounts?', True),
    ('opening_cash', 'Unrestricted cash available before the initial payment', True),
    ('monthly_cash_receipts', 'Cash expected to be received each month', True),
    ('monthly_cash_payments', 'Total cash to be paid each month, including taxes and debt payments', True),
    ('one_off_payment', 'Additional one-off cash payment at the start (enter 0 if none)', True),
    ('minimum_cash_reserve', 'Minimum cash reserve you want to retain', True),
    ('planning_months', 'Number of months to plan (whole number from 1 to 60)', True),
)
_NUMBER = re.compile(r'[0-9]{1,13}(?:\.[0-9]{1,6})?\Z')
_MONEY_KEYS = tuple(key for key, _, _ in CASH_INPUTS[1:-1])


def evaluate_cash(values: dict[str, str]) -> dict:
    errors, amounts = {}, {}
    for key in _MONEY_KEYS:
        value = values.get(key, '')
        if not isinstance(value, str) or not _NUMBER.fullmatch(value):
            errors[key] = 'Enter a nonnegative number with a decimal point, no grouping separators, and at most six decimal places.'
        elif Decimal(value) > Decimal('1000000000000'):
            errors[key] = 'Enter a value no greater than 1,000,000,000,000.'
        else:
            amounts[key] = Decimal(value)
    months = values.get('planning_months', '')
    if not isinstance(months, str) or not re.fullmatch(r'[1-9][0-9]?', months) or int(months) > 60:
        errors['planning_months'] = 'Enter a whole number of months from 1 to 60.'
    currency = values.get('currency', '')
    if not isinstance(currency, str) or not re.fullmatch(r'[A-Za-z]{3}', currency):
        errors['currency'] = 'Enter the same three-letter currency code for all amounts, for example EUR.'
    notes = [
        'This is a constant monthly cash scenario based on your assumptions, not proof of funding, profitability or solvency.',
        'Use unrestricted cash only. Exclude unreceived funding from opening cash. Enter expected receipts explicitly; sales or profit are not automatically cash receipts.',
        'Include owner payments, taxes, debt payments and other cash commitments when due. Do not count the initial payment again in monthly payments.',
        'Month 0 is immediately after the initial payment. Later balances are month-end totals; check actual payment dates because receipts may arrive after bills are due.',
        'A balance equal to your reserve meets the threshold. No breach within this planning period does not mean unlimited runway.',
    ]
    if errors:
        return {
            'status': 'needs_input', 'field_errors': errors, 'calculated_metrics': {},
            'decision': 'Correct the missing or invalid cash inputs before relying on this scenario.',
            'action_card': {'title': 'Complete the cash scenario inputs', 'why_now': 'Cash timing and amounts must be explicit.', 'status': 'blocked'},
            'analysis_notes': notes, 'applied_concepts': [],
        }
    horizon = int(months)
    with localcontext() as context:
        context.prec = 48
        opening, receipts, payments, initial_payment, reserve = (amounts[key] for key in _MONEY_KEYS)
        initial = opening - initial_payment
        net = receipts - payments
        ending = initial + horizon * net
        gap = max(Decimal(0), reserve - min(initial, ending))
        # Bounded enumeration avoids rounding near a threshold and never
        # projects a months count beyond the founder's selected horizon.
        breach = next((month for month in range(horizon + 1) if initial + month * net < reserve), None)
        funded = horizon if breach is None else max(0, breach - 1)
        metrics = {
            'cash_after_initial_payment': _display(initial),
            'monthly_net_cash_change': _display(net),
            'ending_cash': _display(ending),
            'peak_reserve_shortfall': _display(gap),
            'funded_whole_months_in_plan': str(funded),
            'first_month_below_reserve': str(breach) if breach is not None else None,
        }
    if breach == 0:
        decision = f'The initial payment leaves cash below your reserve immediately. The largest reserve shortfall in this plan is {_display(gap)} {currency.upper()}, even if later balances recover.'
        title, why = 'Resolve the immediate cash shortfall', 'Review the initial commitment and available cash before relying on later receipts.'
    elif breach is not None:
        decision = f'Under these assumptions, cash first falls below your reserve at the end of month {breach}. The largest reserve shortfall is {_display(gap)} {currency.upper()}.'
        title, why = 'Plan for the upcoming cash shortfall', 'Validate collection dates and payment commitments, then review timing or funding options before the shortfall.'
    else:
        decision = f'Under these assumptions, cash stays at or above your reserve at the start and each month-end for {horizon} months. Ending cash is {_display(ending)} {currency.upper()}; the assumptions still need evidence.'
        title, why = 'Validate cash timing and commitments', 'Check receipt evidence and actual payment dates; month-end coverage alone does not establish ability to pay every bill.'
    return {
        'status': 'needs_review' if breach is not None else 'ready_for_review',
        'field_errors': {}, 'calculated_metrics': metrics,
        'metric_labels': {
            'cash_after_initial_payment': 'Cash after initial payment (month 0)',
            'monthly_net_cash_change': 'Monthly net cash change',
            'ending_cash': 'Cash at the end of the plan',
            'peak_reserve_shortfall': 'Largest shortfall against your reserve',
            'funded_whole_months_in_plan': 'Whole months at or above reserve before the first breach (within this plan)',
            'first_month_below_reserve': 'First month below reserve (0 means immediately)',
        },
        'metric_notes': {'first_month_below_reserve': 'No breach within the selected planning period'},
        'scenario_currency': currency.upper(), 'scenario_period': f'{horizon} months; initial payment at month 0',
        'decision': decision, 'action_card': {'title': title, 'why_now': why, 'status': 'ready'},
        'analysis_notes': notes, 'applied_concepts': ['cash_budget', 'burn_rate', 'runway'],
    }
