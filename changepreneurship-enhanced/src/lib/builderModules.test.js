import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createBuilderResource } from '../components/venture/builderModules.js'

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8')

test('Builder retains draft ownership and blocks compose while a specialist module is unavailable', () => {
  const page = read('../pages/VentureBuilderPage.jsx')
  assert.match(page, /const \[drafts, setDrafts\] = useState\(\{\}\)/)
  assert.match(page, /useModuleResource\(discoveryResource\)/)
  assert.match(page, /draft\.stale \|\| !editorReady\) return/)
  assert.match(page, /disabled=\{navigationPaused \|\| draft\.stale \|\| !editorReady\}/)
  assert.doesNotMatch(page.match(/const navigationPaused = .*/)?.[0] || '', /editorReady|Module/)
  assert.match(page, /expectedKind=\{discoveryKind\}/)
  assert.match(page, /discoveryKind=\{discoveryInput\?\.register_type \|\| null\}/)
  assert.doesNotMatch(page, /import (?:VentureFoundations|\{ GoalReview \}) from/)
  assert.match(page, /foundationVisited && <LoadedModule resource=\{foundationsModule\}/)
})

test('module boundary does not reload the page, initialize drafts or invoke provider APIs', () => {
  const boundary = read('../components/venture/LoadedModule.jsx')
  assert.match(boundary, /ModuleRenderBoundary/)
  assert.match(boundary, /resource\.reportError\(error\)/)
  assert.match(boundary, /resource\.retry\(\)/)
  assert.doesNotMatch(boundary, /location\.reload|localStorage|sessionStorage|apiService|setDrafts|createComponentDrafts/)
  const hook = read('./useModuleResource.js')
  assert.match(hook, /useSyncExternalStore\(resource\?\.subscribe/)
})

test('Builder loaders do not invoke the alternate callback on a successful primary load', async () => {
  const calls = []
  const module = { default() {} }
  const resource = createBuilderResource(
    async () => { calls.push('primary'); return module },
    async () => { calls.push('fallback'); return module },
    ['default'],
  )
  await resource.load()
  await resource.load()
  assert.deepEqual(calls, ['primary'])
  assert.equal(resource.getSnapshot().module, module)
})

test('Builder export validation uses one explicit alternate callback before exhausting recovery', async () => {
  const calls = []
  const resource = createBuilderResource(
    async () => { calls.push('primary'); return { default() {} } },
    async () => { calls.push('fallback'); return {} },
    ['default', 'GoalReview'],
  )
  await resource.load()
  assert.equal(resource.getSnapshot().status, 'error')
  await resource.retry()
  await resource.retry()
  assert.deepEqual(calls, ['primary', 'fallback'])
  assert.equal(resource.getSnapshot().canRetry, false)
})

test('literal Builder imports stay in separate callbacks so Vite cannot merge conditional preload calls', () => {
  const source = readFileSync(new URL('../components/venture/builderModules.js', import.meta.url), 'utf8')
  for (const name of ['VentureGoals', 'VentureFoundations']) {
    assert.ok(source.includes(`() => import('./${name}'), () => import('./${name}?builder-retry=1')`))
  }
  assert.doesNotMatch(source, /\?\s*import\(/)
})
