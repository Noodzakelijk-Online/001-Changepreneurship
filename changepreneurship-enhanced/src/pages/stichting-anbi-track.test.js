import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const panel = readFileSync(new URL('../components/venture/StichtingAnbiPanel.jsx', import.meta.url), 'utf8')
const toolkit = readFileSync(new URL('./StartupToolkitPage.jsx', import.meta.url), 'utf8')
const profile = readFileSync(new URL('./VentureProfilePage.jsx', import.meta.url), 'utf8')

test('StichtingAnbiPanel wires all 3 dedicated stichting API endpoints with literal paths', () => {
  assert.match(panel, /apiService\.post\('\/v1\/venture\/stichting\/anbi-check'/)
  assert.match(panel, /apiService\.post\('\/v1\/venture\/stichting\/subsidy-budget'/)
  assert.match(panel, /apiService\.post\('\/v1\/venture\/stichting\/beleidsplan-export'/)
})

test('StichtingAnbiPanel covers Dutch statutory Art. 2:285 BW, Art. 5b AWR >=90%, 3-role bestuur, subsidies and 019-FAB boundary in EN/NL', () => {
  assert.match(panel, /Art\. 2:285/)
  assert.match(panel, /Art\. 5b AWR/)
  assert.match(panel, /voorzitter/i)
  assert.match(panel, /secretaris/i)
  assert.match(panel, /penningmeester/i)
  assert.match(panel, />= 90%/)
  assert.match(panel, /Oranje Fonds/)
  assert.match(panel, /VSBfonds/)
  assert.match(panel, /RVO/)
  assert.match(panel, /SROI/)
  assert.match(panel, /019-FAB/)
})

test('StartupToolkitPage exposes COMMERCIAL vs STICHTING track switcher while preserving 4 canonical tabs', () => {
  assert.match(toolkit, /entityTrack/)
  assert.match(toolkit, /STICHTING/)
  assert.match(toolkit, /stichting_anbi/)
  assert.match(toolkit, /StichtingAnbiPanel/)
  assert.match(toolkit, /id:\s*'entity'/)
  assert.match(toolkit, /id:\s*'equity'/)
  assert.match(toolkit, /id:\s*'runway'/)
  assert.match(toolkit, /id:\s*'tasks'/)
})

test('VentureProfilePage surfaces Stichting ANBI Beleidsplan & Social-Impact KPI Scorecard when on STICHTING track', () => {
  assert.match(profile, /isStichtingVenture/)
  assert.match(profile, /Stichting ANBI Beleidsplan & Social-Impact KPI Scorecard/)
  assert.match(profile, /StichtingAnbiPanel/)
  assert.match(profile, /Grant Proposal & Stichting ANBI Beleidsplan/)
})

test('StichtingAnbiPanel requires non-empty board member names for 3-role bestuur checks', () => {
  assert.match(panel, /m\.role === 'voorzitter' && Boolean\(m\.name\?\.trim\(\)\)/)
  assert.match(panel, /m\.role === 'secretaris' && Boolean\(m\.name\?\.trim\(\)\)/)
  assert.match(panel, /m\.role === 'penningmeester' && Boolean\(m\.name\?\.trim\(\)\)/)
  assert.match(panel, /controlledFormState/)
  assert.match(panel, /controlledBudgetForm/)
  assert.match(panel, /controlledExportState/)
})

test('StartupToolkitPage preserves Stichting and Commercial state across tab and track switches', () => {
  assert.match(toolkit, /stichtingFormState/)
  assert.match(toolkit, /stichtingBudgetForm/)
  assert.match(toolkit, /stichtingExportState/)
  assert.match(toolkit, /commercialSnapshot/)
  assert.match(toolkit, /onFormStateChange=\{setStichtingFormState\}/)
  assert.match(toolkit, /onBudgetFormChange=\{setStichtingBudgetForm\}/)
  assert.match(toolkit, /onExportStateChange=\{setStichtingExportState\}/)
  assert.match(toolkit, /data-testid="track-btn-commercial"\s+onClick=\{\(\) => handleTrackSwitch\('COMMERCIAL'\)\}/)
  assert.match(toolkit, /data-testid="track-btn-stichting"\s+onClick=\{\(\) => handleTrackSwitch\('STICHTING'\)\}/)
})
