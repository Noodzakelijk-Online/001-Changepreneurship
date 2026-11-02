import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { auditBuilderGraph, parseBuilderEntries } from './check-builder-modules.mjs'

const registrySources = Object.fromEntries(['discoveryKinds.js', 'builderModules.js'].map(registry => [registry,
  readFileSync(new URL('../src/components/venture/' + registry, import.meta.url), 'utf8'),
]))
const ENTRIES = parseBuilderEntries(registrySources)

function fixture(expectedEntries = ENTRIES) {
  const manifest = { 'index.html': { file: 'main.js' }, 'src/pages/VentureBuilderPage.jsx': { file: 'builder.js' } }
  const graph = {
    'main.js': { imports: [], modules: ['src/contexts/AuthContext.jsx', 'node_modules/react/index.js', '\0node_modules/react/index.js?commonjs-proxy'] },
    'builder.js': { imports: ['main.js'], modules: ['src/components/venture/discoveryKinds.js'] },
  }
  expectedEntries.forEach((entry, index) => {
    manifest[entry] = { file: `primary${index}.js` }
    manifest[entry + '?builder-retry=1'] = { file: `retry${index}.js` }
    graph[`primary${index}.js`] = { imports: ['main.js'], modules: [entry] }
    graph[`retry${index}.js`] = { imports: ['main.js'], modules: [entry + '?builder-retry=1'] }
  })
  return { manifest, graph, expectedEntries }
}
const check = ({ manifest, graph, expectedEntries }) => auditBuilderGraph(manifest, graph, () => Buffer.from('synthetic'), expectedEntries)

test('current literal registries supply all 31 pairs, including later feature families', () => {
  assert.equal(ENTRIES.length, 31)
  for (const name of ['SupplyChain', 'VentureIdentity', 'TechnologyArchitecture', 'IndustryModules']) {
    assert.ok(ENTRIES.includes(`src/components/venture/discoveryKinds/${name}Kind.jsx`))
  }
  assert.ok(ENTRIES.includes('src/components/venture/VentureGoals.jsx'))
  assert.ok(ENTRIES.includes('src/components/venture/VentureFoundations.jsx'))
})

test('a newly registered kind becomes mandatory in the emitted bundle graph', () => {
  const sources = { ...registrySources, 'discoveryKinds.js': registrySources['discoveryKinds.js']
    + "\nconst added = [import('./discoveryKinds/FutureKind'), import('./discoveryKinds/FutureKind?builder-retry=1')]" }
  const entries = parseBuilderEntries(sources)
  const stale = fixture()
  stale.expectedEntries = entries
  assert.throws(() => check(stale), /number of recovery entries/)
  assert.equal(check(fixture(entries)).entryPairs, ENTRIES.length + 1)
})

test('registry parsing ignores comment and string examples without executing source', () => {
  const sources = { ...registrySources, 'discoveryKinds.js': registrySources['discoveryKinds.js']
    + '\n// import("./discoveryKinds/CommentKind")\n/* import("./missing") */\n'
    + 'const example = "import(\'./discoveryKinds/StringKind\')";\n'
    + 'const exampleTemplate = `import("./discoveryKinds/TemplateKind")`;\n'
    + 'throw new Error("Registry audit must never execute app code");' }
  assert.deepEqual(parseBuilderEntries(sources), ENTRIES)
})

test('comment-separated import calls are covered and explicit JSX paths normalize to the same entries', () => {
  const sources = Object.fromEntries(Object.entries(registrySources).map(([name, source]) => [name,
    source.replaceAll("import('./", "import /* registry entry */ ('./")
      .replaceAll("VentureGoals'", "VentureGoals.jsx'")
      .replaceAll("VentureGoals?builder-retry=1'", "VentureGoals.jsx?builder-retry=1'"),
  ]))
  assert.deepEqual(parseBuilderEntries(sources), ENTRIES)
  assert.throws(() => parseBuilderEntries({ ...registrySources, 'discoveryKinds.js': registrySources['discoveryKinds.js'] + '\nimport /* computed */ (dynamicPath)' }), /one literal path/)
})

test('registry parsing rejects computed, missing, duplicate and out-of-scope import pairs', () => {
  for (const extra of [
    "import(dynamicPath)",
    "import('./discoveryKinds/' + name)",
    "import(`./discoveryKinds/${name}`)",
    "import('./discoveryKinds/FutureKind')",
    "import('./discoveryKinds/FutureKind?builder-retry=1')",
    "import('./LegacyVentureDiscovery')",
    "import('../outside')",
    "import('./discoveryKinds/../outside')",
    "import('./discoveryKinds/FutureKind?raw')",
    "import('./discoveryKinds/FutureKind', { with: {} })",
    '`example ${import("./discoveryKinds/FutureKind")}`',
  ]) {
    assert.throws(() => parseBuilderEntries({ ...registrySources, 'discoveryKinds.js': registrySources['discoveryKinds.js'] + '\n' + extra }))
  }
  assert.throws(() => parseBuilderEntries({ 'discoveryKinds.js': registrySources['discoveryKinds.js'] }), /Missing Builder registry/)
  assert.throws(() => parseBuilderEntries({ ...registrySources, 'builderModules.js': '' }), /no literal imports/)
  assert.throws(() => parseBuilderEntries({ ...registrySources, 'builderModules.js': "import('./discoveryKinds/FutureKind')" }), /outside allowlist/)
})

test('accepts exact bounded pairs and distinguishes legitimate CommonJS proxy modules', () => {
  const result = check(fixture())
  assert.equal(result.entryPairs, ENTRIES.length)
  assert.equal(result.retryModules, ENTRIES.length)
  assert.equal(result.recoveryOnly.files, ENTRIES.length)
  assert.equal(result.recoveryOnly.raw, ENTRIES.length * Buffer.byteLength('synthetic'))
})
test('rejects missing or unknown recovery pairs and missing originals', () => {
  for (const alter of [
    data => delete data.manifest[ENTRIES[0] + '?builder-retry=1'],
    data => { data.manifest['evil?builder-retry=1'] = data.manifest[ENTRIES[0] + '?builder-retry=1']; delete data.manifest[ENTRIES[0] + '?builder-retry=1'] },
    data => delete data.manifest[ENTRIES[0]],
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
  const alias = fixture(); alias.manifest[ENTRIES[0] + '?builder-retry=1'].file = 'primary0.js'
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
  data.manifest[ENTRIES[0] + '?builder-retry=1'].file = 'retry1.js'
  assert.throws(() => check(data), /source does not match/)
})
test('static cycles terminate without implying execution or failing valid shared eager state', () => {
  const data = fixture(); data.graph['main.js'].imports.push('builder.js')
  assert.equal(check(data).entryPairs, ENTRIES.length)
})

test('the pure graph auditor requires an explicit, unique allowlisted registry contract', () => {
  for (const entries of [undefined, [], ['src/pages/Other.jsx'], [ENTRIES[0], ENTRIES[0]], [null]]) {
    const data = fixture()
    data.expectedEntries = entries
    assert.throws(() => check(data), /unique allowlisted Builder registry/)
  }
})
