import { formatReceiptCost } from './billingAmounts.js';

// Matches the bounded int-or-exact-decimal-string API contract. Fractional JSON
// numbers have already lost decimal precision, so do not invent exactness.
export function exactQuoteAmount(value) {
  if (typeof value === 'number') {
    return Number.isSafeInteger(value) && value >= 0 && !Object.is(value, -0)
      ? String(value) : null;
  }
  return typeof value === 'string' && value.length <= 12000 && /^\d+(?:\.\d+)?$/.test(value)
    ? value : null;
}

export function formatQuoteCredits(value, locale = 'en') {
  const exact = exactQuoteAmount(value);
  return exact === null ? null : locale === 'nl' ? exact.replace('.', ',') : exact;
}

export function formatQuotePrice(value, currency, locale = 'en') {
  const exact = exactQuoteAmount(value);
  if (currency !== 'EUR' || exact === null) return null;
  const display = formatReceiptCost({ actual_cost_eur_exact: exact });
  return locale === 'nl' ? display.replace('.', ',') : display;
}

function quoteAmountAtLeast(value, minimum) {
  const exact = exactQuoteAmount(value);
  const bound = exactQuoteAmount(minimum);
  if (exact === null || bound === null) return false;
  const [whole, fraction = ''] = exact.split('.');
  const [boundWhole, boundFraction = ''] = bound.split('.');
  const integer = whole.replace(/^0+/, '') || '0';
  const boundInteger = boundWhole.replace(/^0+/, '') || '0';
  // Compare bounded decimal strings, never rounded Number values or locale text.
  if (integer.length !== boundInteger.length) return integer.length > boundInteger.length;
  if (integer !== boundInteger) return integer > boundInteger;
  const scale = Math.max(fraction.length, boundFraction.length);
  return fraction.padEnd(scale, '0') >= boundFraction.padEnd(scale, '0');
}

export function reviewAiUsageQuote(quote, locale = 'en') {
  if (!quote || typeof quote !== 'object' || Array.isArray(quote)) return { valid: false };
  const maximumPrice = formatQuotePrice(quote.max_billed_price_eur, quote.currency, locale);
  const maximumCredits = formatQuoteCredits(quote.max_billed_credits, locale);
  const availableCredits = formatQuoteCredits(quote.credit_balance, locale);
  const monthlyCap = quote.monthly_cap === null ? null : formatQuoteCredits(quote.monthly_cap, locale);
  const monthlyRemaining = quote.monthly_cap === null ? null : formatQuoteCredits(quote.monthly_cap_remaining, locale);
  const flagsValid = ['sufficient_credits', 'within_monthly_cap', 'blocked_by_per_action_cap',
    'per_action_cap_exceeded', 'requires_per_action_cap_approval'].every(key => typeof quote[key] === 'boolean');
  // The server remains authoritative. Never turn its denial into approval,
  // but reject positive eligibility flags contradicted by its own quote data.
  const eligibilityConsistent = (quote.sufficient_credits !== true
      || quoteAmountAtLeast(quote.credit_balance, quote.max_billed_credits))
    && (quote.within_monthly_cap !== true || quote.monthly_cap === null
      || quoteAmountAtLeast(quote.monthly_cap_remaining, quote.max_billed_credits))
    && (quote.blocked_by_per_action_cap !== false || quote.per_action_cap_exceeded !== true
      || quote.requires_per_action_cap_approval === true);
  const valid = maximumPrice !== null && maximumCredits !== null && availableCredits !== null
    && Object.hasOwn(quote, 'monthly_cap')
    && (quote.monthly_cap === null || (monthlyCap !== null && monthlyRemaining !== null))
    && flagsValid && eligibilityConsistent
    && typeof quote.approval_token === 'string' && quote.approval_token.trim().length > 0
    && quote.approval_token.length <= 16384;
  return { valid, maximumPrice, maximumCredits, availableCredits, monthlyCap, monthlyRemaining };
}
