import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const page = readFileSync(new URL('./StartupToolkitPage.jsx', import.meta.url), 'utf8')
const app = readFileSync(new URL('../App.jsx', import.meta.url), 'utf8')
const nav = readFileSync(new URL('../lib/experienceNavigation.js', import.meta.url), 'utf8')

test('StartupToolkitPage defines all 4 entrepreneurial blueprint tabs', () => {
  assert.match(page, /id:\s*'entity'/)
  assert.match(page, /id:\s*'equity'/)
  assert.match(page, /id:\s*'runway'/)
  assert.match(page, /id:\s*'tasks'/)
})

test('StartupToolkitPage connects to venture formation and unit economics endpoints', () => {
  assert.match(page, /\/api\/v1\/venture\/legal-entity-recommendation/)
  assert.match(page, /\/api\/v1\/venture\/equity-split/)
  assert.match(page, /\/api\/v1\/venture\/unit-economics-simulator/)
  assert.match(page, /\/api\/v1\/vos\/contacts/)
  assert.match(page, /\/api\/v1\/vos\/tasks/)
})

test('StartupToolkitPage contains Dutch legal entity frameworks and vesting logic', () => {
  assert.match(page, /EENMANSZAAK|Eenmanszaak/)
  assert.match(page, /BV|Besloten Vennootschap/)
  assert.match(page, /VOF|Vennootschap onder firma/)
  assert.match(page, /Stichting/)
  assert.match(page, /reverse vesting/i)
  assert.match(page, /1-year cliff|1 jaar cliff/i)
})

test('StartupToolkit is wired into App routes and experience navigation', () => {
  assert.match(app, /import\('\.\/pages\/StartupToolkitPage\.jsx'\)/)
  assert.match(app, /<Route path="\/startup-toolkit" element={<StartupToolkitPage \/>} \/>/)
  assert.match(nav, /\/startup-toolkit/)
  assert.match(nav, /Ondernemersblauwdruk & Toolkit/)
})
