import test from 'node:test'
import assert from 'node:assert/strict'
import { auditBuilderGraph, EXPECTED_ENTRIES } from './check-builder-modules.mjs'

function fixture() {
  const manifest = { 'index.html': { file: 'main.js' }, 'src/pages/VentureBuilderPage.jsx': { file: 'builder.js' } }
  const graph = {
    'main.js': { imports: [], modules: ['src/contexts/AuthContext.jsx', 'node_modules/react/index.js', '\0node_modules/react/index.js?commonjs-proxy'] },
    'builder.js': { imports: ['main.js'], modules: ['src/components/venture/discoveryKinds.js'] },
  }
  EXPECTED_ENTRIES.forEach((entry, index) => {
    manifest[entry] = { file: `primary${index}.js` }
    manifest[entry + '?builder-retry=1'] = { file: `retry${index}.js` }
    graph[`primary${index}.js`] = { imports: ['main.js'], modules: [entry] }
    graph[`retry${index}.js`] = { imports: ['main.js'], modules: [entry + '?builder-retry=1'] }
  })
  return { manifest, graph }
}
const check = ({ manifest, graph }) => auditBuilderGraph(manifest, graph, () => Buffer.from('synthetic'))

test('accepts exact bounded pairs and distinguishes legitimate CommonJS proxy modules', () => {
  const result = check(fixture())
  assert.equal(result.entryPairs, 12)
  assert.equal(result.retryModules, 12)
  assert.equal(result.recoveryOnly.files, 12)
  assert.equal(result.recoveryOnly.raw, 108)
})
test('rejects missing or unknown recovery pairs and missing originals', () => {
  for (const alter of [
    data => delete data.manifest[EXPECTED_ENTRIES[0] + '?builder-retry=1'],
    data => { data.manifest['evil?builder-retry=1'] = data.manifest[EXPECTED_ENTRIES[0] + '?builder-retry=1']; delete data.manifest[EXPECTED_ENTRIES[0] + '?builder-retry=1'] },
    data => delete data.manifest[EXPECTED_ENTRIES[0]],
  ]) { const data = fixture(); alter(data); assert.throws(() => check(data)) }
})
test('rejects a fallback sharing a poisoned initially-lazy JS dependency', () => {
  const data = fixture()
  data.graph['lazy.js'] = { imports: [], modules: ['src/lib/sourceRecords.js'] }
  data.graph['primary0.js'].imports.push('lazy.js')
  data.graph['retry0.js'].imports.push('lazy.js')
  assert.throws(() => check(data), /initially lazy/)
})
test('rejects recovery singletons, foreign source files and orphan source IDs', () => {
  for (const id of ['src/contexts/AuthContext.jsx?builder-retry=1', 'src/lib/moduleResource.js?builder-retry=1', 'node_modules/react/index.js?builder-retry=1', 'src/pages/Other.jsx?builder-retry=1', 'src/lib/missing.js?builder-retry=1']) {
    const data = fixture(); data.graph['retry0.js'].modules.push(id)
    assert.throws(() => check(data))
  }
})
test('rejects eager fallback loading and aliased primary/recovery URLs', () => {
  const eager = fixture(); eager.graph['builder.js'].imports.push('retry0.js')
  assert.throws(() => check(eager), /eagerly/)
  const alias = fixture(); alias.manifest[EXPECTED_ENTRIES[0] + '?builder-retry=1'].file = 'primary0.js'
  assert.throws(() => check(alias), /aliases primary/)
})
test('rejects duplicate exact singleton instances and missing graph dependencies', () => {
  const duplicate = fixture(); duplicate.graph['builder.js'].modules.push('src/contexts/AuthContext.jsx')
  assert.throws(() => check(duplicate), /multiple chunks/)
  const missing = fixture(); missing.graph['primary0.js'].imports.push('missing.js')
  assert.throws(() => check(missing), /Missing static dependency/)
})
test('rejects a recovery manifest pair redirected to a different feature', () => {
  const data = fixture()
  data.manifest[EXPECTED_ENTRIES[0] + '?builder-retry=1'].file = 'retry1.js'
  assert.throws(() => check(data), /source does not match/)
})
test('static cycles terminate without implying execution or failing valid shared eager state', () => {
  const data = fixture(); data.graph['main.js'].imports.push('builder.js')
  assert.equal(check(data).entryPairs, 12)
})
