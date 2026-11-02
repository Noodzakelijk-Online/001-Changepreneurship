import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { SALES_ENUMS, SALES_LABELS, SALES_TOPICS } from './salesCopy.js'
import { discoveryDraftView, discoverySectionFields, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
import { dependencyInputFromComponents, dependencySourceContext, strategyDependencyOptionsValid } from './strategyDependencies.js'
const fields = ['title', ...Object.keys(SALES_LABELS)].map(key => ({ key, kind: SALES_ENUMS[key] ? 'select' : 'text', label: key, ...(SALES_ENUMS[key] ? { options: Object.entries(SALES_ENUMS[key]).map(([value, labels]) => ({ value, label: labels[0] })) } : {}) }))
const input = { key: 'sales_register', register_type: 'sales', dependency_options: [], dependency_connections_writable: true, dependency_malformed_count: 0, sections: [{ key: 'record_and_scope', label: 'Sales', fields }, { key: 'review_and_connections', label: 'Review', fields: [{ key: 'dependency_relation_ids', kind: 'component_relation_links', label: 'Connections' }] }] }
test('sales preserves all25 original bilingual topics and separate partial records', () => {
 assert.equal(SALES_TOPICS.length, 25)
 assert.equal(new Set(SALES_TOPICS).size, 25)
 assert.equal(isDiscoverySchema(input), true)
 for (const key of SALES_TOPICS) assert.equal(SALES_LABELS[key].length, 2)
 const register = { items: [{ id: 'sale', ...Object.fromEntries(SALES_TOPICS.map(key => [key, 'Reported '+key])), record_type: 'unknown' }, { id: 'partial', title: 'Unfinished', record_type: 'unknown' }] }
 assert.equal(discoveryDraftView(register, input).needsRepair, false)
 const changed = updateDiscoveryItem(register, 'sale', 'title', 'Revised')
 for (const key of SALES_TOPICS) assert.equal(changed.items[0][key], register.items[0][key])
 assert.deepEqual(changed.items[1], register.items[1])
})
test('sales isolates owned dependencies and retains malformed original facts', () => {
 assert.deepEqual(dependencySourceContext('sales'), { component: 'sales_operations', register: 'sales_register' })
 assert.equal(strategyDependencyOptionsValid(input, 'sales'), true)
 assert.equal(strategyDependencyOptionsValid(input, 'channels'), false)
 assert.equal(dependencyInputFromComponents([{ id: 'sales_operations', inputs: [input] }], 'sales'), input)
 assert.equal(dependencyInputFromComponents([{ id: 'channels_distribution', inputs: [input] }], 'sales'), null)
 for (const patch of [{ payment_state: ['reported_received'] }, { price_approval_status: 'authorized' }, { contact_scope: null }, { evidence_links: null }, { opaque_original: { keep: true } }, { dependency_relation_ids: ['same', 'same'] }]) {
 const register = { items: [{ id: 'sale', ...patch }] }
 assert.equal(discoveryDraftView(register, input).needsRepair, true)
 assert.deepEqual(discoveryDraftView(register, input).register, register)
 for (const [key, value] of Object.entries(patch)) assert.deepEqual(updateDiscoveryItem(register, 'sale', 'title', 'Revised').items[0][key], value)
 }
})
test('sales progressively discloses optional sales formats without hiding saved answers', () => {
 const section = { key: 'record_and_scope', fields: ['title','accountable_party','audience_context','offer_scope','commercial_purpose','record_type','sales_model','self_service_sales','inside_sales','field_sales','enterprise_sales','partner_sales'].map(key => ({ key })) }
 assert.equal(discoverySectionFields('sales', section, {}).optional.length, 5)
 assert.equal(discoverySectionFields('sales', section, { enterprise_sales: 'Existing account' }).showOptional, true)
})
test('sales review guards record-local conditions and performs no commercial execution', () => {
 const ui = readFileSync(new URL('../components/venture/DiscoveryRegisterShell.jsx', import.meta.url), 'utf8') + readFileSync(new URL('../components/venture/discoveryKinds/SalesKind.jsx', import.meta.url), 'utf8')
 const output = readFileSync(new URL('../components/venture/SalesReview.jsx', import.meta.url), 'utf8')
 assert.match(ui, /SALES_ENUMS/)
 assert.match(ui, /sources-\$\{item.id\}/)
 assert.match(output, /if \(!isSalesReview\(review\)\)/)
 assert.match(output, /sales-price-/)
 assert.match(output, /sales-discount-/)
 assert.match(output, /sales-payment-/)
 assert.doesNotMatch(output, /apiService|Number\(|parseFloat|JSON.stringify|private_kernel|applied_concepts/)
})
