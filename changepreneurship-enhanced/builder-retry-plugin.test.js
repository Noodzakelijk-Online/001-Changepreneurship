import test from 'node:test'
import assert from 'node:assert/strict'
import path from 'node:path'
import builderRetryPlugin, { isRetryableBuilderFile, withoutRetry } from './builder-retry-plugin.js'

const root = path.resolve('retry-test-root')
const file = relative => path.join(root, relative)

test('removing the retry marker preserves other query parameters in either order', () => {
  assert.equal(withoutRetry('x.js?builder-retry=1&raw'), 'x.js?raw')
  assert.equal(withoutRetry('x.js?raw&builder-retry=1'), 'x.js?raw')
  assert.equal(withoutRetry('x.js?builder-retry=1'), 'x.js')
  assert.equal(withoutRetry(undefined), undefined)
})

test('fallback namespace is limited to feature code and pure helpers, never singletons', () => {
  for (const relative of ['src/components/venture/GoalSources.jsx', 'src/components/venture/discoveryKinds/CustomerSuccessKind.jsx', 'src/lib/customerSuccessReview.js']) assert.equal(isRetryableBuilderFile(file(relative), root), true)
  for (const relative of ['src/contexts/I18nContext.jsx', 'src/services/api.js', 'src/components/venture/discoveryKinds.js', 'src/components/venture/builderModules.js', 'src/lib/moduleResource.js', 'src/lib/useModuleResource.js', 'src/components/venture/VentureDiscovery.css', '../outside.js', 'node_modules/react/index.js']) assert.equal(isRetryableBuilderFile(file(relative), root), false)
})

test('resolver propagates one fixed namespace through feature imports and preserves shared clients', async () => {
  const plugin = builderRetryPlugin()
  plugin.configResolved({ root })
  const context = { resolve: async source => ({ id: file(source) }) }
  const importer = file('src/components/venture/discoveryKinds/CustomerSuccessKind.jsx?builder-retry=1')
  assert.equal(await plugin.resolveId.call(context, 'src/lib/customerSuccessReview.js'), null)
  assert.equal((await plugin.resolveId.call(context, 'src/lib/customerSuccessReview.js', importer)).id, file('src/lib/customerSuccessReview.js?builder-retry=1'))
  assert.equal((await plugin.resolveId.call(context, 'src/contexts/I18nContext.jsx', importer)).id, file('src/contexts/I18nContext.jsx'))
  assert.equal((await plugin.resolveId.call(context, 'src/components/venture/GoalSources.jsx?builder-retry=1', importer)).id, file('src/components/venture/GoalSources.jsx?builder-retry=1'))
})
