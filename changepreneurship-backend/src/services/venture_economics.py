"""Private single-offering cost-volume-price analysis, not evidence of demand.

Formula provenance (checked 2026-09-04):
https://legacy.sba.gov/business-guide/plan-your-business/calculate-your-startup-costs/break-even-point
https://openstax.org/books/principles-managerial-accounting/pages/3-2-calculate-a-break-even-point-in-units-and-dollars
"""
from decimal import Decimal, ROUND_CEILING, localcontext
import re


ECONOMIC_INPUTS = (
    ("unit_label", "What is one unit of this offering (for example, one service session)?", True),
    ("currency", "Which three-letter currency code applies to every amount (for example, EUR)?", True),
    ("price_per_unit", "Selling price per unit, excluding collected sales tax", True),
    ("variable_cost_per_unit", "Variable cost per unit, including per-sale fees", True),
    ("monthly_fixed_cost", "Total fixed costs for one month", True),
    ("monthly_sales_units", "Expected units sold in the same month", True),
)
_NUMBER = re.compile(r"[0-9]{1,13}(?:\.[0-9]{1,6})?\Z")
_NUMERIC_KEYS = tuple(key for key, _, _ in ECONOMIC_INPUTS[2:])
_LIMIT = Decimal("1000000000000")


def _display(value: Decimal) -> str:
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def evaluate_economics(values: dict[str, str]) -> dict:
    """Return a bounded, exact decimal scenario and a relevant next action.

    Inputs are plain decimal strings, not executable formulas. Deliberately
    reject grouping separators and exponents rather than guess their meaning.
    Decimal strings in the response avoid a JSON/JavaScript precision loss.
    """
    errors = {}
    amounts = {}
    for key in _NUMERIC_KEYS:
        text = values.get(key, "")
        if not isinstance(text, str) or not _NUMBER.fullmatch(text):
            errors[key] = "Enter a nonnegative number using a decimal point, no grouping separators, and at most six decimal places."
            continue
        amount = Decimal(text)
        if amount > _LIMIT:
            errors[key] = "Enter a value no greater than 1,000,000,000,000."
        else:
            amounts[key] = amount
    currency = values.get("currency", "")
    if not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency):
        errors["currency"] = "Enter the same three-letter currency code for all amounts, for example EUR."
    unit = values.get("unit_label", "")
    if not isinstance(unit, str) or not unit.strip() or len(unit) > 80:
        errors["unit_label"] = "Describe one unit in 1 to 80 characters."
    notes = [
        "This is a single-offering monthly scenario, not verified demand or a guarantee of profit.",
        "Use one currency, a consistent unit and the same month throughout. Keep price and per-unit cost constant within the modeled volume.",
        "Include all relevant costs, including owner compensation where applicable. This is not a cash-flow, financing or tax calculation.",
    ]
    if errors:
        return {
            "status": "needs_input", "field_errors": errors, "calculated_metrics": {},
            "decision": "Correct the missing or invalid scenario inputs before relying on a calculation.",
            "action_card": {"title": "Complete the economic scenario inputs", "why_now": "The calculation needs a consistent price, cost, unit and monthly sales assumption.", "status": "blocked"},
            "analysis_notes": notes, "applied_concepts": [],
        }

    with localcontext() as context:
        context.prec = 48
        price, cost, fixed, units = (amounts[key] for key in _NUMERIC_KEYS)
        contribution = price - cost
        revenue = price * units
        variable = cost * units
        result = contribution * units - fixed
        if contribution > 0:
            whole_units = int((fixed / contribution).to_integral_value(rounding=ROUND_CEILING))
        elif contribution == 0 and fixed == 0:
            whole_units = 0
        else:
            whole_units = None
        metrics = {
            "contribution_per_unit": _display(contribution),
            "monthly_revenue": _display(revenue),
            "monthly_variable_cost": _display(variable),
            "monthly_operating_result": _display(result),
            "minimum_whole_units_to_cover_costs": str(whole_units) if whole_units is not None else None,
        }

    if contribution <= 0:
        status = "needs_review"
        decision = "Each unit leaves no positive amount to cover fixed costs. Review the price and cost assumptions before planning growth."
        title = "Review price and variable costs"
        why = "More volume cannot repair a nonpositive amount left per unit; grants or other funding would need a separate, explicit model."
    elif result < 0:
        status = "needs_review"
        decision = f"At the supplied assumptions, the monthly operating result is {_display(result)} {currency.upper()}. Covering the stated costs requires at least {whole_units} whole units per month."
        title = "Test the sales volume needed to cover costs"
        why = "The expected sales volume does not cover the supplied monthly costs. Check demand and delivery capacity before relying on higher sales."
    else:
        status = "ready_for_review"
        decision = f"At the supplied assumptions, the monthly operating result is {_display(result)} {currency.upper()}. This scenario covers the stated costs, but its price, costs and sales still need evidence."
        title = "Validate the price, costs and sales assumptions"
        why = "An internally consistent calculation does not show that customers will pay, enough units will sell or costs are complete."
    return {
        "status": status, "field_errors": {}, "calculated_metrics": metrics,
        "decision": decision, "action_card": {"title": title, "why_now": why, "status": "ready"},
        "analysis_notes": notes, "scenario_currency": currency.upper(), "scenario_unit": unit,
        # These concepts describe the exact inputs and outputs used by this
        # bounded scenario. Revenue here is only price × volume, not recognized
        # revenue or cash received; the operating result is not net profit.
        "applied_concepts": [
            "fixed_cost", "variable_cost", "revenue", "contribution_margin",
            "break_even_point", "cost_volume_profit_analysis",
        ],
    }
