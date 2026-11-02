import test from 'node:test'
import assert from 'node:assert/strict'
import { isBillingSnapshot } from './billingSnapshot.js'

const snapshot = () => ({ account: { balance: '49.975', monthly_spend: 0 },
  pricing: { actual_cost_markup: 2.5, credit_value_eur: 0.1 },
  replenishment: { available: false }, usage: [] })

test('billing accepts exact decimal balances and an explicitly empty receipt list', () => {
  assert.equal(isBillingSnapshot(snapshot()), true)
  assert.equal(isBillingSnapshot({ ...snapshot(), account: { balance: 0, monthly_spend: '0' } }), true)
  assert.equal(isBillingSnapshot({ ...snapshot(), account: { balance: '-2.5', monthly_spend: '0' } }), true)
})

test('billing rejects incomplete snapshots and never coerces malformed amounts to zero', () => {
  for (const invalid of [null, {}, { ...snapshot(), usage: {} },
    { ...snapshot(), pricing: {} }, { ...snapshot(), account: {} },
    { ...snapshot(), replenishment: { available: 'false' } },
    { ...snapshot(), account: { balance: true, monthly_spend: 0 } }]) {
    assert.equal(isBillingSnapshot(invalid), false)
  }
})

test('billing validates receipt fields before they can reach React or financial display', () => {
  const entry = { id: 1, category: 'CREDIT_PURCHASE', status: 'CHARGED', description: 'Purchase',
    billed_credits: '-100', actual_cost_eur_exact: '10.001', created_at: '2026-10-20T00:00:00Z',
    reversal_status: 'REVERSED', reversed_credits: '100', net_credited_credits: '0' }
  assert.equal(isBillingSnapshot({ ...snapshot(), usage: [entry] }), true)
  for (const field of ['category', 'status', 'description', 'billed_credits', 'created_at',
    'reversal_status', 'reversed_credits', 'net_credited_credits']) {
    assert.equal(isBillingSnapshot({ ...snapshot(), usage: [{ ...entry, [field]: {} }] }), false, field)
  }
})
