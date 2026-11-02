const record = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const amount = value => typeof value === 'number'
  ? Number.isFinite(value)
  : typeof value === 'string' && value.length <= 12000 && /^-?\d+(?:\.\d+)?$/.test(value);
const positive = value => typeof value === 'number' && Number.isFinite(value) && value > 0;

/** Validate the fields the billing surface consumes; never invent missing data. */
export function isBillingSnapshot(value) {
  if (!record(value) || !record(value.account) || !record(value.pricing) || !record(value.replenishment)) return false;
  if (!amount(value.account.balance) || !amount(value.account.monthly_spend)) return false;
  if (value.account.monthly_cap != null && !amount(value.account.monthly_cap)) return false;
  if (!positive(value.pricing.actual_cost_markup) || !positive(value.pricing.credit_value_eur)) return false;
  const replenishment = value.replenishment;
  if (typeof replenishment.available !== 'boolean') return false;
  if (replenishment.available && (
    replenishment.currency !== 'EUR'
    || !Number.isSafeInteger(replenishment.minimum_credits) || replenishment.minimum_credits <= 0
    || !Number.isSafeInteger(replenishment.maximum_credits) || replenishment.maximum_credits < replenishment.minimum_credits
  )) return false;
  return Array.isArray(value.usage) && value.usage.every(entry => record(entry)
    && (typeof entry.id === 'string' || Number.isSafeInteger(entry.id))
    && typeof entry.category === 'string' && entry.category.length > 0
    && typeof entry.status === 'string' && entry.status.length > 0
    && typeof entry.created_at === 'string' && Number.isFinite(Date.parse(entry.created_at))
    && amount(entry.billed_credits)
    && (entry.reversal_status == null || typeof entry.reversal_status === 'string')
    && (entry.reversed_credits == null || amount(entry.reversed_credits))
    && (entry.net_credited_credits == null || amount(entry.net_credited_credits))
    && (entry.description == null || typeof entry.description === 'string')
    && (entry.action_type == null || typeof entry.action_type === 'string'));
}
