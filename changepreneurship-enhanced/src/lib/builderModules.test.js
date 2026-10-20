import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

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
