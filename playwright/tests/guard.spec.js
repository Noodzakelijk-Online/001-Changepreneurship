// @ts-check
/**
 * Truth Purge Guard Tests — S0/S1 enforcement.
 *
 * These tests scan source files to enforce architectural rules:
 *   - No usePhaseGates import anywhere in frontend
 *   - No EvidenceItem.query in live backend src (outside migration scripts)
 *   - No bad src.models.evidence import in backend routes/services
 *   - No FE gate decisions from AssessmentContext in forbidden components
 *   - No /assessment/phases used as product state source in frontend
 */
import { test, expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

const FE_SRC = '/workspace/changepreneurship-enhanced/src'
const BE_SRC = '/workspace/changepreneurship-backend/src'

/** Recursively collect all files under a directory, optionally filtered by extension */
function collectFiles(dir, exts = null) {
  if (!fs.existsSync(dir)) return []
  const results = []
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) {
      results.push(...collectFiles(full, exts))
    } else if (!exts || exts.some(e => entry.name.endsWith(e))) {
      results.push(full)
    }
  }
  return results
}

function readFile(p) {
  try { return fs.readFileSync(p, 'utf8') } catch { return '' }
}

// ── 1. No usePhaseGates import ────────────────────────────────────────────────
test('@guard no usePhaseGates import in frontend src', () => {
  const files = collectFiles(FE_SRC, ['.js', '.jsx', '.ts', '.tsx'])
  const violations = []
  for (const f of files) {
    const content = readFile(f)
    if (/usePhaseGates/.test(content)) {
      const lines = content.split('\n')
      lines.forEach((line, i) => {
        if (/usePhaseGates/.test(line)) {
          violations.push(`${f}:${i + 1}: ${line.trim()}`)
        }
      })
    }
  }
  expect(violations, `usePhaseGates found:\n${violations.join('\n')}`).toHaveLength(0)
})

// ── 2. No EvidenceItem.query in live backend src ──────────────────────────────
test('@guard no EvidenceItem.query in backend src (outside migration)', () => {
  const files = collectFiles(BE_SRC, ['.py'])
  const violations = []
  for (const f of files) {
    // Skip the migration script and the model definition itself
    if (f.includes('migrate_evidence') || f.includes('venture_record.py')) continue
    const content = readFile(f)
    if (/EvidenceItem\.query/.test(content)) {
      const lines = content.split('\n')
      lines.forEach((line, i) => {
        if (/EvidenceItem\.query/.test(line)) {
          violations.push(`${f}:${i + 1}: ${line.trim()}`)
        }
      })
    }
  }
  expect(violations, `EvidenceItem.query found:\n${violations.join('\n')}`).toHaveLength(0)
})

// ── 3. No bad src.models.evidence import ─────────────────────────────────────
test('@guard no "from src.models.evidence" bad import in backend src', () => {
  const files = collectFiles(BE_SRC, ['.py'])
  const violations = []
  for (const f of files) {
    const content = readFile(f)
    if (/from src\.models\.evidence import/.test(content)) {
      const lines = content.split('\n')
      lines.forEach((line, i) => {
        if (/from src\.models\.evidence import/.test(line)) {
          violations.push(`${f}:${i + 1}: ${line.trim()}`)
        }
      })
    }
  }
  expect(violations, `Bad "from src.models.evidence" import:\n${violations.join('\n')}`).toHaveLength(0)
})

// ── 4. No EvidenceItem import in forbidden backend files ──────────────────────
test('@guard no EvidenceItem import in backend routes/services', () => {
  const FORBIDDEN_DIRS = [
    path.join(BE_SRC, 'routes'),
    path.join(BE_SRC, 'services'),
  ]
  const files = FORBIDDEN_DIRS.flatMap(d => collectFiles(d, ['.py']))
  const violations = []
  for (const f of files) {
    const content = readFile(f)
    // Only flag import lines, not comments
    const lines = content.split('\n')
    lines.forEach((line, i) => {
      if (/^\s*(from|import).*\bEvidenceItem\b/.test(line)) {
        violations.push(`${f}:${i + 1}: ${line.trim()}`)
      }
    })
  }
  expect(violations, `EvidenceItem import in routes/services:\n${violations.join('\n')}`).toHaveLength(0)
})

// ── 5. No gate/locked decisions from AssessmentContext in forbidden FE components ──
test('@guard no assessmentData gate logic in forbidden FE components', () => {
  const FORBIDDEN_COMPONENTS = [
    path.join(FE_SRC, 'App.jsx'),
    path.join(FE_SRC, 'components/AppSidebar.jsx'),
    path.join(FE_SRC, 'components/SideNav.jsx'),
    path.join(FE_SRC, 'components/dashboard/UnifiedDashboard.jsx'),
    // UserDashboard.jsx is intentionally excluded — it is dead code (not imported anywhere)
    // and will be cleaned up in S3. Guard only covers live-route components.
    path.join(FE_SRC, 'components/GlobalPlatformAlerts.jsx'),
    path.join(FE_SRC, 'components/PostJourneyPanel.jsx'),
    path.join(FE_SRC, 'pages/VentureProfilePage.jsx'),
    path.join(FE_SRC, 'pages/OperatingModePage.jsx'),
    path.join(FE_SRC, 'pages/ActionCenterPage.jsx'),
  ]

  // Patterns that indicate gate decisions coming from assessment context
  const GATE_PATTERNS = [
    /assessmentData\.(completed|phases|locked|progress)/,
    /getCompletedPhases\s*\(/,
    /calculateOverallProgress\s*\(/,
    /useAssessment\s*\(\s*\).*locked/,
  ]

  const violations = []
  for (const f of FORBIDDEN_COMPONENTS) {
    if (!fs.existsSync(f)) continue
    const content = readFile(f)
    const lines = content.split('\n')
    lines.forEach((line, i) => {
      for (const pat of GATE_PATTERNS) {
        if (pat.test(line) && !/\/\//.test(line.slice(0, line.search(pat)))) {
          violations.push(`${f}:${i + 1}: ${line.trim()}`)
          break
        }
      }
    })
  }
  expect(violations, `Assessment gate logic in forbidden components:\n${violations.join('\n')}`).toHaveLength(0)
})

// ── 6. No /assessment/phases API call in forbidden FE files ──────────────────
test('@guard no /assessment/phases used as product state in frontend', () => {
  const FORBIDDEN_FILES = [
    path.join(FE_SRC, 'contexts/VentureStateContext.jsx'),
    path.join(FE_SRC, 'components/AppSidebar.jsx'),
    path.join(FE_SRC, 'components/dashboard/UnifiedDashboard.jsx'),
    path.join(FE_SRC, 'pages/VentureProfilePage.jsx'),
    path.join(FE_SRC, 'pages/OperatingModePage.jsx'),
  ]

  const violations = []
  for (const f of FORBIDDEN_FILES) {
    if (!fs.existsSync(f)) continue
    const content = readFile(f)
    if (/\/assessment\/phases/.test(content)) {
      const lines = content.split('\n')
      lines.forEach((line, i) => {
        if (/\/assessment\/phases/.test(line)) {
          violations.push(`${f}:${i + 1}: ${line.trim()}`)
        }
      })
    }
  }
  expect(violations, `/assessment/phases used as product state:\n${violations.join('\n')}`).toHaveLength(0)
})
