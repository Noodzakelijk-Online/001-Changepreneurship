import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

import {
  THEME_LIGHT,
  THEME_OBSIDIAN,
  THEME_STORAGE_KEY,
  applyDocumentTheme,
  resolveInitialTheme,
  toggleThemeValue,
} from '../../contexts/themeState.js'
import {
  MATRIX_THIRTEEN_ORDER,
  buildReadinessSankeyData,
  buildTelemetryHeroMetrics,
  buildThirteenDimensionStrip,
} from './telemetryMatrixState.js'

const appCss = readFileSync(new URL('../../App.css', import.meta.url), 'utf8')
const headerSrc = readFileSync(new URL('../layout/WorkspaceHeader.jsx', import.meta.url), 'utf8')
const profileSrc = readFileSync(new URL('../../pages/VentureProfilePage.jsx', import.meta.url), 'utf8')
const dashboardSrc = readFileSync(new URL('../dashboard/UnifiedDashboard.jsx', import.meta.url), 'utf8')
const financialSrc = readFileSync(new URL('../../pages/FinancialRecordsPage.jsx', import.meta.url), 'utf8')
const landingSrc = readFileSync(new URL('../LandingPage.jsx', import.meta.url), 'utf8')
const insightsJsxSrc = readFileSync(new URL('../../pages/AIInsightsPage.jsx', import.meta.url), 'utf8')

test('themeState defaults to Obsidian Navy, respects Light preference, and toggles DOM classes cleanly', () => {
  assert.equal(resolveInitialTheme(null), THEME_OBSIDIAN)
  assert.equal(resolveInitialTheme({ getItem: () => null }), THEME_OBSIDIAN)
  assert.equal(resolveInitialTheme({ getItem: key => (key === THEME_STORAGE_KEY ? 'light' : null) }), THEME_LIGHT)
  assert.equal(toggleThemeValue(THEME_OBSIDIAN), THEME_LIGHT)
  assert.equal(toggleThemeValue(THEME_LIGHT), THEME_OBSIDIAN)

  const classes = new Set()
  const mockDoc = {
    documentElement: {
      dataset: {},
      classList: {
        add: (...items) => items.forEach(i => classes.add(i)),
        remove: (...items) => items.forEach(i => classes.delete(i)),
      },
    },
  }
  applyDocumentTheme(THEME_OBSIDIAN, mockDoc)
  assert.equal(classes.has('dark'), true)
  assert.equal(classes.has('cp-obsidian'), true)
  assert.equal(mockDoc.documentElement.dataset.theme, 'obsidian')

  applyDocumentTheme(THEME_LIGHT, mockDoc)
  assert.equal(classes.has('dark'), false)
  assert.equal(classes.has('cp-obsidian'), false)
  assert.equal(mockDoc.documentElement.dataset.theme, 'light')
})

test('telemetryMatrixState builds 5 hero metrics, Sankey edges, and 13-dimension strip', () => {
  const dimensions = {
    financial_readiness: { score: 69, level: 1, status_label: 'Adequate' },
    idea_clarity: { score: 80, level: 1, status_label: 'Adequate' },
    legal_employment: { score: 20, level: 4, status_label: 'Hard Block' },
    health_energy: { score: 60, level: 1, status_label: 'Adequate' },
    market_validity: { score: null, level: null },
  }

  const metrics = buildTelemetryHeroMetrics({
    founderMatrix: {
      dimensions,
      overall_readiness_level: 4,
      recommended_route: 'STABILIZE',
    },
    enablementHealth: {
      overall_status_label: 'Hard Block',
      runway: {
        effective_months: 7.65,
        safe_experiment_window_months: 4.65,
        status_label: 'Adequate',
        provenance_label: 'Ledger-backed (V3)',
      },
      idea_clarity: {
        score: 80,
        status_label: 'Adequate',
        provenance_label: 'Raw thesis (V0)',
        direct_evidence_count: 0,
      },
      evidence_provenance: { total_count: 0, counterparty_backed_count: 0, status_label: 'Unknown' },
      dynamic_blockers: [{ code: 'COFOUNDER_IP_ASSIGNMENT_MISSING', severity: 4 }],
    },
    venture: { status: 'RAW' },
    deliverables: { phase1: { recommended_route: 'STABILIZE' } },
  })

  assert.equal(metrics.length, 5)
  assert.equal(metrics[1].value, '4.7m')
  assert.equal(metrics[2].value, '80 · Adequate')
  assert.equal(metrics[4].value, '1')

  const sankey = buildReadinessSankeyData(dimensions)
  assert.equal(sankey.assessedTotal, 4)
  assert.equal(sankey.unassessedCount, 1)
  assert.equal(sankey.tiers[1].count, 3)
  assert.equal(sankey.tiers[4].count, 1)

  const strip = buildThirteenDimensionStrip(dimensions, {
    financial_readiness: { label: 'Financial Readiness' },
  })
  assert.equal(strip.length, MATRIX_THIRTEEN_ORDER.length)
  assert.equal(strip[0].assessed, true)
  assert.equal(strip[7].assessed, false)
  assert.equal(strip[7].statusLabel, 'Unassessed')
})

test('Obsidian theme stylesheet, header switcher, and VentureProfilePage telemetry wiring are connected', () => {
  assert.match(appCss, /@import\s+"\.\/styles\/obsidianTheme\.css"/)
  assert.match(headerSrc, /cp-theme-toggle/)
  assert.match(profileSrc, /<TelemetryOverviewStrip/)
  assert.match(profileSrc, /<ReadinessSankeyPanel/)
  assert.match(profileSrc, /onHealthLoaded=\{setEnablementHealth\}/)
  assert.match(dashboardSrc, /<DashboardTelemetryStrip/)
  assert.match(dashboardSrc, /<PhasePipelineStrip/)
  assert.match(financialSrc, /<RunwayBurndownChart/)
  assert.match(insightsJsxSrc, /useTheme/)
})

test('lazy page stylesheets include .dark Obsidian Navy parity and LandingPage uses inline Tailwind instead of unimported cp-faq/cp-closing classes', () => {
  const lazyCssFiles = [
    '../../pages/VentureBuilderPage.css',
    '../assessment/guidedAssessment.css',
    '../assessment/phase1Guided.css',
    '../../pages/AIInsightsPage.css',
    '../../pages/LoginPage.css',
    '../../pages/onboardingGuided.css',
    '../../pages/ProjectResourcesPage.css',
    './VentureDiscovery.css',
    './VentureComponentConnections.css',
    './VentureComponentHistory.css',
  ]
  for (const relPath of lazyCssFiles) {
    const css = readFileSync(new URL(relPath, import.meta.url), 'utf8')
    assert.match(css, /\.dark\b/, `${relPath} is missing .dark Obsidian Navy parity`)
  }
  assert.doesNotMatch(landingSrc, /className="cp-(faq|closing|button)/)
})
