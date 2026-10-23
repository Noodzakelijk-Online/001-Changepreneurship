import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import {
  CONNECTION_PAGE_SIZE,
  connectedAccountsPath,
  connectionPagination,
  pageAfterConnectionRemoval,
} from './connectedAccountPagination.js'

const connectedPageSource = readFileSync(new URL('./ConnectedAccountsPage.jsx', import.meta.url), 'utf8')
const privacyPageSource = readFileSync(new URL('./PrivacyPage.jsx', import.meta.url), 'utf8')

test('connected-account request paths always include a bounded page size', () => {
  assert.equal(CONNECTION_PAGE_SIZE, 20)
  assert.equal(
    connectedAccountsPath('/v1/connections', 2, { activeOnly: true }),
    '/v1/connections?page=2&per_page=20&active_only=true',
  )
  assert.equal(
    connectedAccountsPath('/v1/privacy/connected-accounts', -10),
    '/v1/privacy/connected-accounts?page=1&per_page=20',
  )
})

test('server pagination metadata is normalized without inventing more pages', () => {
  assert.deepEqual(connectionPagination({
    page: 2,
    per_page: 20,
    total: 21,
    total_pages: 2,
    has_next: false,
    has_previous: true,
  }), {
    page: 2,
    perPage: 20,
    total: 21,
    totalPages: 2,
    hasNext: false,
    hasPrevious: true,
  })
  assert.deepEqual(connectionPagination(null, 3), {
    page: 3,
    perPage: 20,
    total: 0,
    totalPages: 0,
    hasNext: false,
    hasPrevious: false,
  })
})

test('revoking the final visible item backs up one page only when needed', () => {
  assert.equal(pageAfterConnectionRemoval(3, 1), 2)
  assert.equal(pageAfterConnectionRemoval(3, 2), 3)
  assert.equal(pageAfterConnectionRemoval(1, 1), 1)
})

test('both pages consume metadata and discard stale connection-list responses', () => {
  for (const source of [connectedPageSource, privacyPageSource]) {
    assert.match(source, /connectionPagination\(res\.data\?\.pagination, requestedPage\)/)
    assert.match(source, /requestSequence !== .*LoadSequence\.current|requestSequence !== loadSequence\.current/)
    assert.match(source, /aria-live="polite"/)
  }
  assert.match(connectedPageSource, /\{ activeOnly: true \}/)
  assert.match(connectedPageSource, /pageAfterConnectionRemoval\(page, connections\.length\)/)
  assert.match(connectedPageSource, /loadConnections\(failedPage \?\? page\)/)
  assert.match(connectedPageSource, /setConnections\(prev => prev\.filter\(connection => connection\.id !== id\)\)/)
  assert.doesNotMatch(connectedPageSource, /loadSequence\.current = requestSequence\s+setPage\(requestedPage\)/)
  assert.match(privacyPageSource, /aria-label=\{t\('privacy\.connections\.pagination'\)\}/)
  assert.match(privacyPageSource, /loadConnections\(failedConnectionsPage \?\? connectionsPage\)/)
  assert.doesNotMatch(privacyPageSource, /connectionsLoadSequence\.current = requestSequence\s+setConnectionsPage\(requestedPage\)/)
})
