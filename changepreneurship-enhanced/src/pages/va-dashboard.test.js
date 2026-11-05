import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const page = readFileSync(new URL('./VADashboardPage.jsx', import.meta.url), 'utf8')
const app = readFileSync(new URL('../App.jsx', import.meta.url), 'utf8')
const nav = readFileSync(new URL('../lib/experienceNavigation.js', import.meta.url), 'utf8')

test('VA Dashboard page defines all required tabs including 22 scanners, speed, AI models, and healing', () => {
  assert.match(page, /id:\s*'scanners'/)
  assert.match(page, /id:\s*'speed'/)
  assert.match(page, /id:\s*'ai'/)
  assert.match(page, /id:\s*'healing'/)
  assert.match(page, /id:\s*'roadmap'/)
})

test('VA Dashboard page implements autonomous self-check, self-heal, and self-improve handlers', () => {
  assert.match(page, /handleRunSelfCheck/)
  assert.match(page, /handleRunSelfHeal/)
  assert.match(page, /handleRunSelfImprove/)
  assert.match(page, /\/api\/v1\/system\/diagnostics\/run/)
  assert.match(page, /\/api\/v1\/system\/diagnostics\/self-heal/)
  assert.match(page, /\/api\/v1\/system\/ai-evaluation/)
  assert.match(page, /\/api\/v1\/system\/resources/)
})

test('VA Dashboard page renders gopsutil/psutil resource telemetry indicators', () => {
  assert.match(page, /gopsutil \/ psutil/)
  assert.match(page, /resources\.map\(\(m\)/)
  assert.match(page, /m\.value/)
  assert.match(page, /m\.unit/)
})

test('VA Dashboard is wired in App routes and experienceNavigation', () => {
  assert.match(app, /import\('\.\/pages\/VADashboardPage\.jsx'\)/)
  assert.match(app, /<Route path="\/va-dashboard" element={<VADashboardPage \/>} \/>/)
  assert.match(app, /<Route path="\/system-health" element={<Navigate to="\/va-dashboard" replace \/>} \/>/)
  assert.match(nav, /\/va-dashboard/)
  assert.match(nav, /VA Kwaliteit & Scanners/)
})
