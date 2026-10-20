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

export function reviewAiUsageQuote(quote, locale = 'en') {
  if (!quote || typeof quote !== 'object' || Array.isArray(quote)) return { valid: false };
  const maximumPrice = formatQuotePrice(quote.max_billed_price_eur, quote.currency, locale);
  const maximumCredits = formatQuoteCredits(quote.max_billed_credits, locale);
  const availableCredits = formatQuoteCredits(quote.credit_balance, locale);
  const monthlyCap = quote.monthly_cap === null ? null : formatQuoteCredits(quote.monthly_cap, locale);
  const monthlyRemaining = quote.monthly_cap === null ? null : formatQuoteCredits(quote.monthly_cap_remaining, locale);
  const flagsValid = ['sufficient_credits', 'within_monthly_cap', 'blocked_by_per_action_cap',
    'per_action_cap_exceeded', 'requires_per_action_cap_approval'].every(key => typeof quote[key] === 'boolean');
  const valid = maximumPrice !== null && maximumCredits !== null && availableCredits !== null
    && Object.hasOwn(quote, 'monthly_cap')
    && (quote.monthly_cap === null || (monthlyCap !== null && monthlyRemaining !== null))
    && flagsValid
    && typeof quote.approval_token === 'string' && quote.approval_token.trim().length > 0
    && quote.approval_token.length <= 16384;
  return { valid, maximumPrice, maximumCredits, availableCredits, monthlyCap, monthlyRemaining };
}
