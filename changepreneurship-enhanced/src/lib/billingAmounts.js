/** Format stored receipt amounts without converting exact decimals to Number. */
export function formatReceiptCost(entry) {
  const exact = entry.actual_cost_eur_exact;
  if (exact !== undefined && exact !== null) {
    if (typeof exact !== 'string' || exact.length > 12000 || !/^\d+(?:\.\d+)?$/.test(exact)) {
      return 'Cost unavailable';
    }
    const [whole, fraction = ''] = exact.split('.');
    return `€${whole}.${fraction.padEnd(2, '0')}`;
  }
  const legacy = entry.actual_cost_eur;
  if (typeof legacy !== 'number' || !Number.isFinite(legacy) || legacy < 0) {
    return 'Cost unavailable';
  }
  // Historical float storage cannot recover exact provider precision.
  return `Approx. €${Number.isInteger(legacy) ? legacy.toFixed(2) : String(legacy)}`;
}
