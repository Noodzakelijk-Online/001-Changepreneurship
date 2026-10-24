// @ts-check
/**
 * Truth Purge Guard Tests — S0/S1/S2/S3/S4/S5 enforcement.
 *
 * These tests scan source files to enforce architectural rules:
 *   - No usePhaseGates import anywhere in frontend
 *   - No EvidenceItem.query in live backend src (outside migration scripts)
 *   - No bad src.models.evidence import in backend routes/services
 *   - No FE gate decisions from AssessmentContext in forbidden components
 *   - No /assessment/phases used as product state source in frontend
 *   - Guards 83-85: S0-3 canonical status vocabulary + S1-3 evidence counting consistency
 *   - Guards 86-87: S0-2 EnhancedAssessmentContext dead in active routes + S0-4 EvidenceItem.query purge
 *   - Guard  88: S1-1 venture/state gate response must expose validated + blocked fields
 *   - Guard  89: S2-1 actions.py must not directly assign approval_status
 *   - Guards 90-92: S2-4 outcome → evidence auto-creation + EvidenceLedgerEntry.source_action_id
 *   - Guards 93-94: S5-1 mind_map_service.py + S5-2 value_zone_service.py use canonical sources
 *   - Guards 95-97: S3-1 onboarding canonical backend + FE posts to backend (not localStorage-only)
 *   - Guard  98: S6-1 deliverables.py unified GET /deliverables registry endpoint
 *   - Guards 99-102: S4-2 VOS service + S4-3 action→VOS link + S6-2 export + S7-1 AI context
 */
import { test, expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

const WORKSPACE_ROOT = process.env.CHANGEPRENEURSHIP_WORKSPACE_ROOT || '/workspace'
const FE_ROOT = path.join(WORKSPACE_ROOT, 'changepreneurship-enhanced')
const FE_SRC = path.join(FE_ROOT, 'src')
const BE_ROOT = path.join(WORKSPACE_ROOT, 'changepreneurship-backend')
const BE_SRC = path.join(BE_ROOT, 'src')
const PLAYWRIGHT_DIR = process.env.CHANGEPRENEURSHIP_WORKSPACE_ROOT
  ? path.join(WORKSPACE_ROOT, 'playwright')
  : '/app'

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

test('@guard scans actual frontend and backend sources, never an absent workspace', () => {
  expect(fs.existsSync(path.join(FE_SRC, 'App.jsx'))).toBe(true)
  expect(fs.existsSync(path.join(BE_SRC, 'main.py'))).toBe(true)
  expect(collectFiles(FE_SRC, ['.jsx']).length).toBeGreaterThan(0)
  expect(collectFiles(BE_SRC, ['.py']).length).toBeGreaterThan(0)
})

const journeyPresentation = () => import(pathToFileURL(path.join(FE_SRC, 'lib/journeyPresentation.js')).href)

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

// ── 7. ValueZonePage calls canonical /v1/value-zone ──────────────────────────
test('@guard ValueZonePage calls /v1/value-zone (not legacy /api/value-zone)', () => {
  const f = path.join(FE_SRC, 'pages/ValueZonePage.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Must call the canonical v1 endpoint
  expect(content, 'ValueZonePage must call /v1/value-zone').toMatch(/\/v1\/value-zone/)

  // Must NOT call the old session-based legacy route
  const legacyHits = content.split('\n').filter(l => /\/api\/value-zone/.test(l))
  expect(legacyHits, `ValueZonePage calls legacy /api/value-zone:\n${legacyHits.join('\n')}`).toHaveLength(0)
})

// ── 8. MindMappingPage calls canonical /v1/mind-map ──────────────────────────
test('@guard MindMappingPage calls /v1/mind-map (not legacy /api/mind-mapping)', () => {
  const f = path.join(FE_SRC, 'pages/MindMappingPage.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Must call the canonical v1 endpoint
  expect(content, 'MindMappingPage must call /v1/mind-map').toMatch(/\/v1\/mind-map/)

  // Must NOT call the old session-based legacy route
  const legacyHits = content.split('\n').filter(l => /\/api\/mind-mapping/.test(l))
  expect(legacyHits, `MindMappingPage calls legacy /api/mind-mapping:\n${legacyHits.join('\n')}`).toHaveLength(0)
})

// ── 9. ValueZoneService has no hardcoded market_data ─────────────────────────
test('@guard no hardcoded market_data in value_zone_service', () => {
  const f = path.join(BE_SRC, 'services/value_zone_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)
  const violations = content.split('\n').filter((l, i) => /market_data\s*=\s*\{/.test(l))
  expect(violations, `Hardcoded market_data in value_zone_service:\n${violations.join('\n')}`).toHaveLength(0)
})

// ── 10. ValueZonePage does not equate DRAFT_COMPLETE with validated ───────────
test('@guard ValueZonePage does not treat DRAFT_COMPLETE as fully validated', () => {
  const f = path.join(FE_SRC, 'pages/ValueZonePage.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // The old pattern: gateCompleted treating DRAFT_COMPLETE as done for Value Zone "active" state
  // New page must NOT have: g.status === 'DRAFT_COMPLETE' in a condition that unlocks ACTIVE state
  // Guard: the string "ACTIVE_VALIDATED" must exist (backend-driven), not be set locally
  const lines = content.split('\n')
  const violations = lines.filter(l =>
    /allThreeDone.*DRAFT_COMPLETE|DRAFT_COMPLETE.*active/i.test(l) &&
    !/\/\//.test(l.slice(0, 80)) &&  // not a // comment
    !/^\s*\*/.test(l)               // not a JSDoc * comment
  )
  expect(violations, `DRAFT_COMPLETE treated as active in ValueZonePage:\n${violations.join('\n')}`).toHaveLength(0)
})

// ── 11. No legacy /api/value-zone/* or /api/mind-mapping/* in FE canonical pages ──
test('@guard canonical FE pages never call legacy /api/value-zone/* routes', () => {
  const CANONICAL_PAGES = [
    path.join(FE_SRC, 'pages/ValueZonePage.jsx'),
    path.join(FE_SRC, 'pages/MindMappingPage.jsx'),
    path.join(FE_SRC, 'pages/EvidenceLedgerPage.jsx'),
    path.join(FE_SRC, 'pages/DashboardPage.jsx'),
    path.join(FE_SRC, 'contexts/VentureStateContext.jsx'),
  ]

  const violations = []
  for (const f of CANONICAL_PAGES) {
    if (!fs.existsSync(f)) continue
    const lines = readFile(f).split('\n')
    lines.forEach((line, i) => {
      // Detect calls to /api/value-zone/* (legacy, not /api/v1/value-zone)
      if (/\/api\/value-zone(?!\/)/.test(line) || /['"`]\/api\/value-zone/.test(line)) {
        violations.push(`${f}:${i + 1}: ${line.trim()}`)
      }
    })
  }
  expect(violations, `Legacy /api/value-zone/* call in canonical page:\n${violations.join('\n')}`).toHaveLength(0)
})

test('@guard canonical FE pages never call legacy /api/mind-mapping/* routes', () => {
  const CANONICAL_PAGES = [
    path.join(FE_SRC, 'pages/ValueZonePage.jsx'),
    path.join(FE_SRC, 'pages/MindMappingPage.jsx'),
    path.join(FE_SRC, 'pages/EvidenceLedgerPage.jsx'),
    path.join(FE_SRC, 'pages/DashboardPage.jsx'),
    path.join(FE_SRC, 'contexts/VentureStateContext.jsx'),
  ]

  const violations = []
  for (const f of CANONICAL_PAGES) {
    if (!fs.existsSync(f)) continue
    const lines = readFile(f).split('\n')
    lines.forEach((line, i) => {
      if (/\/api\/mind-mapping(?!\/)/.test(line) || /['"`]\/api\/mind-mapping/.test(line)) {
        violations.push(`${f}:${i + 1}: ${line.trim()}`)
      }
    })
  }
  expect(violations, `Legacy /api/mind-mapping/* call in canonical page:\n${violations.join('\n')}`).toHaveLength(0)
})

// ── 12. ValueZoneService status logic requires P3 VALIDATED_COMPLETE ──────────
test('@guard ValueZoneService checks VALIDATED_COMPLETE for P3 gate (not just DRAFT_COMPLETE)', () => {
  const f = path.join(BE_SRC, 'services/value_zone_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Must have explicit VALIDATED_COMPLETE check for market_research gate
  expect(content, 'value_zone_service must check market_research for VALIDATED_COMPLETE').toMatch(
    /market_research.*VALIDATED_COMPLETE|VALIDATED_COMPLETE.*market_research/
  )
})

// ── 13. evidence_basis_details present in ValueZoneService return ─────────────
test('@guard ValueZoneService returns evidence_basis_details in response', () => {
  const f = path.join(BE_SRC, 'services/value_zone_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'value_zone_service must include evidence_basis_details in return dict').toMatch(
    /evidence_basis_details/
  )
})

// ── 15. Phase 4 regression guard ─────────────────────────────────────────────
// The Phase 4 direct evidence gate must count ALL DIRECT/BEHAVIORAL evidence,
// NOT only evidence tagged with phase=4. This guard ensures the logic is never
// regressed back to the naive phase==4 filter.
test('@guard Phase 4 direct count does NOT filter by phase==4', () => {
  const f = path.join(BE_SRC, 'services/evidence_analysis_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // The _direct_count_for_phase method must exist
  expect(content, 'evidence_analysis_service must define _direct_count_for_phase').toMatch(
    /_direct_count_for_phase/
  )

  // Within the phase_num == 4 branch there must NOT be a ".phase == 4" or ".phase=4" filter
  // Strategy: extract the lines around "if phase_num == 4" and assert no `phase == 4` filter
  const lines = content.split('\n')
  const p4BranchStart = lines.findIndex(l => /if phase_num == 4/.test(l))
  if (p4BranchStart === -1) {
    // Method exists but uses different approach — just verify no hard phase==4 ORM filter
    const hasHardPhase4Filter = /\.filter\([^)]*phase\s*==\s*4/.test(content) ||
                                /filter_by\([^)]*phase\s*=\s*4/.test(content)
    expect(hasHardPhase4Filter, 'Phase 4 gate must not filter EvidenceLedgerEntry by phase==4').toBe(false)
    return
  }

  // Scan the branch: lines between p4BranchStart and the next `else` or dedent
  const branchLines = []
  for (let i = p4BranchStart + 1; i < Math.min(lines.length, p4BranchStart + 15); i++) {
    const line = lines[i]
    // Stop at else/elif at the same indentation level
    if (/^\s*(else|elif)\s/.test(line) && !/^\s{8,}/.test(line)) break
    branchLines.push(line)
  }
  const branchText = branchLines.join('\n')

  // The phase==4 branch must NOT add a phase filter to the query
  const hasBadPhaseFilter = /\.phase\s*==\s*4/.test(branchText) ||
                            /phase\s*=\s*4/.test(branchText) ||
                            /filter\([^)]*EvidenceLedgerEntry\.phase/.test(branchText)

  expect(hasBadPhaseFilter,
    'Phase 4 direct count branch must NOT filter by phase==4 — it must count evidence from ALL phases'
  ).toBe(false)
})

// ── 16. Phase 4 regression guard — unit test coverage exists ─────────────────
test('@guard phase4 regression unit test exists', () => {
  const f = path.join('/workspace/changepreneurship-backend/tests', 'test_value_zone_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'test_value_zone_service.py must include test_phase4_counts_phase3_evidence').toMatch(
    /test_phase4_counts_phase3_evidence/
  )
})

// ── 17. recent_changes items have required schema fields ─────────────────────
test('@guard mind_map_service recent_changes items include source field', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // _build_recent_changes must include 'source' key in change dicts
  expect(content, 'mind_map_service._build_recent_changes must emit source field').toMatch(
    /'source'/
  )

  // Must include 'impact' (not just 'detail') per new schema
  expect(content, 'mind_map_service._build_recent_changes must emit impact field').toMatch(
    /'impact'/
  )

  // Must include created_at field
  expect(content, 'mind_map_service._build_recent_changes must emit created_at field').toMatch(
    /'created_at'/
  )
})

// ── 18. T2: validating_evidence key in VZ service response ───────────────────
test('@guard ValueZoneService returns validating_evidence in response', () => {
  const f = path.join(BE_SRC, 'services/value_zone_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'value_zone_service must include validating_evidence in return dict').toMatch(
    /'validating_evidence'/
  )
})

// ── 19. T2: informing_evidence key in VZ service response ────────────────────
test('@guard ValueZoneService returns informing_evidence in response', () => {
  const f = path.join(BE_SRC, 'services/value_zone_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'value_zone_service must include informing_evidence in return dict').toMatch(
    /'informing_evidence'/
  )
})

// ── 20. T6: truncated boolean in MM source_version ───────────────────────────
test('@guard mind_map_service source_version includes truncated field', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, "mind_map_service source_version must include 'truncated'").toMatch(
    /'truncated'/
  )
  expect(content, "mind_map_service source_version must include 'total_evidence_count'").toMatch(
    /'total_evidence_count'/
  )
})

// ── 21. T4: DELIVERABLE node type defined in mind_map_service ────────────────
test('@guard mind_map_service defines DELIVERABLE node type', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, "mind_map_service must use 'DELIVERABLE' node type (T4)").toMatch(
    /'DELIVERABLE'/
  )
})

// ── 22. T5: REFRESHES edge type defined in mind_map_service ──────────────────
test('@guard mind_map_service defines REFRESHES edge type', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, "mind_map_service must use 'REFRESHES' edge type (T5)").toMatch(
    /'REFRESHES'/
  )
})

// ── 23. T3: _level_to_score returns 0 for None, not 50 ───────────────────────
test('@guard value_zone_service _level_to_score returns 0 for None (not 50)', () => {
  const f = path.join(BE_SRC, 'services/value_zone_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  const lines = content.split('\n')
  const fnStart = lines.findIndex(l => /def _level_to_score/.test(l))
  expect(fnStart, 'value_zone_service must define _level_to_score').toBeGreaterThan(-1)

  // Scan up to 10 lines after function def for the None-guard
  const fnBody = lines.slice(fnStart + 1, fnStart + 11).join('\n')

  // Must return 0 for None — not 50
  const returns50 = /if level is None.*return 50|return 50.*level is None/.test(fnBody)
  expect(returns50, '_level_to_score must not return 50 for None (T3 fix)').toBe(false)

  const returns0 = /if level is None.*return 0|return 0.*level is None/.test(fnBody.replace(/\n/g, ' '))
    || /level is None[\s\S]{0,40}return 0/.test(fnBody)
  expect(returns0, '_level_to_score must return 0 when level is None (T3 fix)').toBe(true)
})

// ── 24. T1: blocks_active_validated in fit_summary ───────────────────────────
test('@guard value_zone_service fit_summary includes blocks_active_validated', () => {
  const f = path.join(BE_SRC, 'services/value_zone_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, "value_zone_service fit_summary must include 'blocks_active_validated' (T1)").toMatch(
    /blocks_active_validated/
  )
})

// ─── T10: Canonical source-of-truth architecture guards ─────────────────────
// Guards 25-31 enforce the v3-canonical VentureState contract introduced in
// the eco-system-wiring sprint T2/T3/T4/T6.

// ── 25. T2: venture_state_service only counts VALIDATED_COMPLETE in completed_phases ─
test('@guard venture_state_service completed_phases must NOT include DRAFT_COMPLETE', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // The list that feeds completed_phases must be VALIDATED_COMPLETE only
  expect(content, 'completed_phases must reference validated_complete_phases (VALIDATED_COMPLETE only)').toMatch(
    /validated_complete_phases/
  )
  // The old ambiguous pattern must be gone — mixing DRAFT_COMPLETE into completed_phases
  expect(content, 'completed_phases must NOT count DRAFT_COMPLETE as completed').not.toMatch(
    /completed_phases\s*=\s*\[[\s\S]{0,200}DRAFT_COMPLETE[\s\S]{0,50}\]/
  )
})

// ── 26. T3: venture_state_service returns phase_summary block ────────────────
test('@guard venture_state_service must return phase_summary with validated_complete_count', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'venture_state_service must include phase_summary key in return dict').toMatch(
    /'phase_summary'/
  )
  expect(content, 'phase_summary must include validated_complete_count').toMatch(
    /validated_complete_count/
  )
  expect(content, 'phase_summary must include draft_complete_count').toMatch(
    /draft_complete_count/
  )
})

// ── 27. T3: venture_state_service returns source_version block ───────────────
test('@guard venture_state_service must return source_version with schema_version', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'venture_state_service must include source_version key').toMatch(
    /'source_version'/
  )
  expect(content, "source_version must include 'schema_version'").toMatch(
    /'schema_version'/
  )
  expect(content, "source_version must include 'inputs_hash'").toMatch(
    /'inputs_hash'/
  )
})

// ── 28. T4: VentureStateContext exposes phaseSummary ────────────────────────
test('@guard VentureStateContext must expose phaseSummary derived value', () => {
  const f = path.join(FE_SRC, 'contexts/VentureStateContext.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'VentureStateContext must expose phaseSummary').toMatch(
    /phaseSummary/
  )
  expect(content, 'VentureStateContext must expose validatedCompletePhases').toMatch(
    /validatedCompletePhases/
  )
  expect(content, 'VentureStateContext must expose draftCompletePhases').toMatch(
    /draftCompletePhases/
  )
})

// ── 29. T4: UnifiedDashboard must NOT use _completedGates with DRAFT_COMPLETE ─
test('@guard UnifiedDashboard progress must use validated_complete_count not DRAFT_COMPLETE mix', () => {
  const f = path.join(FE_SRC, 'components/dashboard/UnifiedDashboard.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bug: _completedGates counting DRAFT_COMPLETE as complete
  expect(content, 'UnifiedDashboard must NOT mix DRAFT_COMPLETE into _completedGates').not.toMatch(
    /_completedGates.*DRAFT_COMPLETE|DRAFT_COMPLETE.*_completedGates/
  )
  // New canonical pattern
  expect(content, 'UnifiedDashboard must use phaseSummary.validated_complete_count').toMatch(
    /validated_complete_count/
  )
})

// ── 30. T6: venture_state route must have state/actions endpoint ─────────────
test('@guard venture_state route must expose /venture/state/actions endpoint', () => {
  const f = path.join(BE_SRC, 'routes/venture_state.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'venture_state route must have /venture/state/actions endpoint').toMatch(
    /\/venture\/state\/actions/
  )
  expect(content, 'state/actions must call _derive_actions_from_state').toMatch(
    /_derive_actions_from_state/
  )
})

// ── 31. T4: App.jsx calculateProgress must NOT use DRAFT_COMPLETE as done ────
test('@guard journey progress counts only VALIDATED_COMPLETE, never drafts or legacy completion', async () => {
  const f = path.join(FE_SRC, 'App.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old pattern: DONE_STATUSES including DRAFT_COMPLETE used for progress
  expect(content, 'App.jsx calculateProgress must use validated_complete_count not DRAFT_COMPLETE mix').not.toMatch(
    /DONE_STATUSES.*DRAFT_COMPLETE[\s\S]{0,300}calculateProgress|calculateProgress[\s\S]{0,300}DONE_STATUSES.*DRAFT_COMPLETE/
  )
  expect(content).toContain('JourneyOverview')
  const { validatedJourneyCount } = await journeyPresentation()
  expect(validatedJourneyCount({ self_discovery: { status: 'VALIDATED_COMPLETE' }, idea_discovery: { status: 'DRAFT_COMPLETE' }, market_research: { status: 'COMPLETED' } })).toBe(1)
  expect(validatedJourneyCount({})).toBe(0)
})

// ─── T11: Deep source-of-truth guards — these FAIL before the fixes, PASS after ──

// ── 32. App.jsx must NOT use array-includes pattern mixing COMPLETED+DRAFT_COMPLETE ─
test('@guard journey segments distinguish validated, draft, stale and locked phases', async () => {
  const f = path.join(FE_SRC, 'App.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bad pattern: ['COMPLETED', 'DRAFT_COMPLETE'].includes(...)
  expect(content, "App.jsx must NOT use ['COMPLETED', 'DRAFT_COMPLETE'].includes for phase done status").not.toMatch(
    /\[['"]COMPLETED['"],\s*['"]DRAFT_COMPLETE['"]\]\.includes/
  )
  expect(content).toContain('JourneyStageStrip')
  const { journeyStages, presentJourneyStage } = await journeyPresentation()
  const phase = journeyStages.find(stage => stage.id === 'idea_discovery')
  for (const [status, state] of [['VALIDATED_COMPLETE', 'validated'], ['DRAFT_COMPLETE', 'draft'], ['STALE', 'stale']]) {
    expect(presentJourneyStage(phase, { [phase.id]: { status, locked: false } }).state).toBe(state)
  }
  expect(presentJourneyStage(phase, { [phase.id]: { status: 'VALIDATED_COMPLETE', locked: true } }).state).toBe('locked')
})

// ── 33. App.jsx phase cards must NOT alias isCompleted to include DRAFT_COMPLETE ─
test('@guard journey cards render draft labels without a validated checkmark', async () => {
  const f = path.join(FE_SRC, 'App.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bad pattern: const isCompleted = gateInfo.status === 'COMPLETED' || isDraftComplete
  expect(content, "App.jsx must NOT assign isDraftComplete to isCompleted").not.toMatch(
    /isCompleted\s*=\s*.*\|\|\s*isDraftComplete|isCompleted\s*=.*COMPLETED.*\|\|.*DRAFT/
  )
  const roadmap = readFile(path.join(FE_SRC, 'components/assessment/JourneyRoadmap.jsx'))
  expect(roadmap).toContain("item.state === 'validated' ? <Check")
  expect(roadmap).toContain('{item.statusLabel}')
  const { journeyStages, presentJourneyStage } = await journeyPresentation()
  const draft = presentJourneyStage(journeyStages[0], { self_discovery: { status: 'DRAFT_COMPLETE' } })
  expect(draft.state).toBe('draft')
  expect(draft.statusLabel).toContain('evidence needed')
})

// ── 34. VentureProfilePage must NOT use is_completed or progress_percentage as validated ─
test('@guard VentureProfilePage assessmentDone must use VALIDATED_COMPLETE only', () => {
  const f = path.join(FE_SRC, 'pages/VentureProfilePage.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Find the assessmentDone line(s)
  const lines = content.split('\n')
  const doneLine = lines.find(l => /assessmentDone\s*=/.test(l))

  // Bad patterns: is_completed or progress_percentage used as done signal
  expect(doneLine, 'assessmentDone must NOT use is_completed as validated signal').not.toMatch(
    /is_completed/
  )
  expect(doneLine, 'assessmentDone must NOT use progress_percentage >= 100 as validated signal').not.toMatch(
    /progress_percentage\s*>=\s*100/
  )
  // Must only check VALIDATED_COMPLETE
  expect(content, 'assessmentDone must check VALIDATED_COMPLETE').toMatch(
    /assessmentDone\s*=\s*progressInfo\?\.status\s*===\s*['"]VALIDATED_COMPLETE['"]/
  )
})

// ── 35. AppSidebar DONE_STATUSES must NOT contain DRAFT_COMPLETE ─────────────
test('@guard AppSidebar DONE_STATUSES must NOT contain DRAFT_COMPLETE', () => {
  const f = path.join(FE_SRC, 'components/layout/AppSidebar.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bad pattern: new Set(['COMPLETED', 'DRAFT_COMPLETE'])
  expect(content, "AppSidebar DONE_STATUSES must NOT include 'DRAFT_COMPLETE'").not.toMatch(
    /DONE_STATUSES\s*=\s*new Set\(\[.*['"]DRAFT_COMPLETE['"]/
  )
  // Must use VALIDATED_COMPLETE
  expect(content, "AppSidebar DONE_STATUSES must include 'VALIDATED_COMPLETE'").toMatch(
    /DONE_STATUSES\s*=\s*new Set\(\[['"]VALIDATED_COMPLETE['"]/
  )
  // PhaseStatusBadge must NOT check for legacy 'COMPLETED' status
  expect(content, "AppSidebar PhaseStatusBadge must NOT use status === 'COMPLETED' (legacy)").not.toMatch(
    /status\s*===\s*['"]COMPLETED['"]/
  )
})

// ── 36. venture_state_service prev_completed must be VALIDATED_COMPLETE only ─
test('@guard venture_state_service prev_completed must NOT include DRAFT_COMPLETE', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bad pattern: status in ('VALIDATED_COMPLETE', 'DRAFT_COMPLETE')
  expect(content, "venture_state_service prev_completed must NOT use 'DRAFT_COMPLETE' for sequential unlock").not.toMatch(
    /prev_completed\s*=\s*\(status\s+in\s+\(.*DRAFT_COMPLETE/
  )
  // Must use strict equality
  expect(content, "venture_state_service prev_completed must use status == 'VALIDATED_COMPLETE'").toMatch(
    /prev_completed\s*=\s*\(status\s*==\s*['"]VALIDATED_COMPLETE['"]\)/
  )
})

// ── 37. evidence_summary.missing_required must NOT be hardcoded empty ────────
test('@guard venture_state_service evidence_summary.missing_required must not be hardcoded []', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bad pattern: 'missing_required': [] as a final assignment in _get_evidence_summary
  // (it's OK for _empty_state or _get_evidence_summary to init it as [] temporarily,
  //  but _build_state must populate it from missing_evidence)
  expect(content, 'venture_state_service must populate missing_required from missing_evidence in _build_state').toMatch(
    /evidence_summary\[.missing_required.\]\s*=\s*\[/
  )
  // Must NOT have any comment/note saying it's "hardcoded" or "populated by callers if needed"
  expect(content, 'evidence_summary.missing_required must not say "populated by callers if needed"').not.toMatch(
    /missing_required.*populated by callers if needed/
  )
})

// ── 38. state/actions endpoint — every action must have source field ──────────
test('@guard venture_state route _derive_actions_from_state must set source on all actions', () => {
  const f = path.join(BE_SRC, 'routes/venture_state.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Must set action['source'] = 'venture_state' somewhere in _derive_actions_from_state
  expect(content, "_derive_actions_from_state must set action['source'] = 'venture_state'").toMatch(
    /\[['"]source['"]\]\s*=\s*['"]venture_state['"]/
  )
  // Must set derived_from_state_version on actions
  expect(content, '_derive_actions_from_state must set derived_from_state_version on actions').toMatch(
    /derived_from_state_version/
  )
  // Must set related_phase on actions
  expect(content, '_derive_actions_from_state must set related_phase on actions').toMatch(
    /related_phase/
  )
})

// ─── T2-T5: App-wide source-of-truth guards ───────────────────────────────────

// ── 39. UnifiedDashboard must NOT use pp.is_completed for phase completion ────
test('@guard UnifiedDashboard must NOT use pp.is_completed for phase completion', () => {
  const f = path.join(FE_SRC, 'components/dashboard/UnifiedDashboard.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bad pattern: phaseProgressMap[pp.phase_id] = { isCompleted: pp.is_completed, ... }
  // Only match code lines, not comments (comments would have // or * before the pattern)
  const codeLines = content.split('\n').filter(l => !/^\s*(\/\/|\/\*|\*)/.test(l))
  const codeStr = codeLines.join('\n')
  expect(codeStr, 'UnifiedDashboard must NOT access pp.is_completed in live code').not.toMatch(
    /pp\.is_completed/
  )
  // Must NOT build phaseProgressMap from analytics pp
  expect(codeStr, 'UnifiedDashboard must NOT build phaseProgressMap from metrics.phase_progress with isCompleted').not.toMatch(
    /phaseProgressMap\[.*\]\s*=.*isCompleted.*is_completed/
  )
})

// ── 40. UnifiedDashboard must NOT use responses.by_phase for completion ───────
test('@guard UnifiedDashboard must NOT use responses.by_phase heuristic for phase done', () => {
  const f = path.join(FE_SRC, 'components/dashboard/UnifiedDashboard.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bad pattern: responses?.by_phase?.[phase.id]?.length >= 10
  expect(content, 'UnifiedDashboard must NOT use responses.by_phase.length >= N as phase completion').not.toMatch(
    /responses\?\.by_phase.*\.length.*>=\s*\d+/
  )
  // Old bad pattern used in isPhaseCompleted fallback
  expect(content, 'UnifiedDashboard must NOT have isPhaseCompleted using responses heuristic').not.toMatch(
    /isPhaseCompleted.*responses.*by_phase/
  )
  // The server's next action is authoritative; local questionnaire length is not.
  expect(content).toMatch(/nextAction[\s\S]{0,300}useVentureState\(\)/)
  expect(content).toContain('resolveActionPath(nextAction, null)')
  expect(content).toContain('getDashboardProgressSummary(phaseSummary, gatesLoaded)')
  expect(content).not.toMatch(/metrics\?\.completed_phases|metrics\?\.overall_progress/)
})

// ── 41. progress_dashboard_service must NOT use Assessment.is_completed for status ─
test('@guard progress_dashboard_service _get_phase_statuses must NOT use Assessment.is_completed', () => {
  const f = path.join(BE_SRC, 'services/progress_dashboard_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bad pattern in _get_phase_statuses: assessment.is_completed or assessment.progress_percentage >= 100
  // Find the _get_phase_statuses block and ensure it doesn't compute COMPLETED from Assessment
  expect(content, '_get_phase_statuses must NOT compute status from assessment.is_completed').not.toMatch(
    /assessment\.is_completed or assessment\.progress_percentage >= 100/
  )
  // Must use VentureStateService
  expect(content, '_get_phase_statuses must call VentureStateService().get_or_compute').toMatch(
    /VentureStateService\(\)\.get_or_compute/
  )
})

// ── 42. analytics overview must NOT compute product completion from Assessment.is_completed ─
test('@guard analytics overview must NOT compute completed_phases from Assessment.is_completed', () => {
  const f = path.join(BE_SRC, 'routes/analytics.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bad pattern: completed_phases = len([a for a in assessments if a.is_completed])
  expect(content, 'analytics overview must NOT compute completed_phases from Assessment.is_completed').not.toMatch(
    /completed_phases\s*=\s*len\(\[.*is_completed\]\)/
  )
  // Old bad pattern: current_phase determined by is_completed loop
  expect(content, 'analytics overview must NOT determine current_phase from is_completed loop').not.toMatch(
    /if not assessment or not assessment\.is_completed:\s*\n\s*current_phase = phase_id/
  )
  // Must use VentureStateService for canonical completion
  expect(content, 'analytics overview must use VentureStateService for completed_phases').toMatch(
    /VentureStateService\(\)\.get_or_compute/
  )
  expect(content, 'analytics completed_phases must use validated_complete_count').toMatch(
    /validated_complete_count/
  )
})

// ── 43. VentureStateService must NOT use DRAFT_COMPLETE for SCALE or all-complete ─
test('@guard VentureStateService must NOT use DRAFT_COMPLETE for SCALE or all-complete decision', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bad pattern: phase7 in ('VALIDATED_COMPLETE', 'DRAFT_COMPLETE') → SCALE
  expect(content, "_determine_venture_mode must NOT include DRAFT_COMPLETE in SCALE trigger").not.toMatch(
    /status.*in\s*\(.*VALIDATED_COMPLETE.*DRAFT_COMPLETE.*\)[\s\S]{0,50}return\s+['"]SCALE['"]/
  )
  // Validation alone must not authorize scale: require the current reviewed,
  // non-invalidated report's explicit decision. Behavior is tested in pytest.
  const mode = content.slice(content.indexOf('def _determine_venture_mode('), content.indexOf('def _compute_founder_matrix('))
  expect(mode).toContain("phase7.get('status') == 'VALIDATED_COMPLETE'")
  expect(mode).toContain("'SCALE_CAREFULLY': 'SCALE'")
  expect(mode).toContain('result.invalidated_at is None')
  expect(mode).toContain("result.deliverable_status == 'APPROVED'")
  expect(mode).toContain("return decision_modes.get(result.decision, 'CONTINUE')")
  expect(mode).not.toMatch(/return\s+['"]SCALE['"]|DRAFT_COMPLETE/)
  const regressions = readFile(path.join(BE_ROOT, 'tests/test_phase_gate_exit_artifacts.py'))
  expect(regressions).toContain('def test_completed_phase7_uses_its_decision_instead_of_assuming_scale')
  expect(regressions).toContain('def test_phase7_mode_does_not_use_invalidated_or_other_venture_report')
  // Old bad pattern in _compute_next_action: g['status'] in ('VALIDATED_COMPLETE', 'DRAFT_COMPLETE')
  expect(content, "_compute_next_action all-complete check must NOT count DRAFT_COMPLETE").not.toMatch(
    /g\[.status.\]\s+in\s+\(.*VALIDATED_COMPLETE.*DRAFT_COMPLETE.*\)[\s\S]{0,100}REVIEW_INSIGHTS/
  )
})

// ─── T3-T4: Progress compatibility wrapper field correctness ──────────────────

// ── 44. progress.py current-phase must use current_phase_id (string), NOT current_phase (int) ─
test('@guard progress.py current-phase must use current_phase_id not current_phase', () => {
  const f = path.join(BE_SRC, 'routes/progress.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bug: state.get('current_phase') reads the int order number, not the phase id string
  // The fix scopes it to the current-phase endpoint block only
  const lines = content.split('\n')
  const cpStart = lines.findIndex(l => /def get_current_phase/.test(l))
  const cpEnd = lines.findIndex((l, i) => i > cpStart && /^@progress_bp\.route|^def /.test(l))
  const cpBlock = lines.slice(cpStart, cpEnd > cpStart ? cpEnd : cpStart + 40).join('\n')

  expect(cpBlock, "current-phase endpoint must use state.get('current_phase_id')").toMatch(
    /state\.get\(['"]current_phase_id['"]\)/
  )
  expect(cpBlock, "current-phase endpoint must NOT use state.get('current_phase') to get the phase id").not.toMatch(
    /current_phase_id\s*=\s*state\.get\(['"]current_phase['"]\)/
  )
})

// ── 45. progress.py next-action must use next_required_action, NOT next_action ─
test('@guard progress.py next-action must use next_required_action not next_action', () => {
  const f = path.join(BE_SRC, 'routes/progress.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Scope to get_next_action function
  const lines = content.split('\n')
  const naStart = lines.findIndex(l => /def get_next_action/.test(l))
  const naEnd = lines.findIndex((l, i) => i > naStart && /^@progress_bp\.route|^def /.test(l))
  const naBlock = lines.slice(naStart, naEnd > naStart ? naEnd : naStart + 30).join('\n')

  expect(naBlock, "next-action endpoint must use state.get('next_required_action')").toMatch(
    /state\.get\(['"]next_required_action['"]\)/
  )
  expect(naBlock, "next-action endpoint must NOT use state.get('next_action')").not.toMatch(
    /state\.get\(['"]next_action['"]\)/
  )
})

// ── 46. smoke test must use vs.phase_summary.next_recommended_phase (not vs.next_recommended_phase) ─
test('@guard smoke.spec.js must use phase_summary.next_recommended_phase not top-level field', () => {
  const f = '/app/tests/smoke.spec.js'
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Old bug: vs.next_recommended_phase (top-level, doesn't exist — it's in phase_summary)
  expect(content, 'smoke.spec.js must NOT read vs.next_recommended_phase at top level').not.toMatch(
    /vs\.next_recommended_phase(?!\s*\?)/
  )
  // Correct path
  expect(content, 'smoke.spec.js must use vs.phase_summary?.next_recommended_phase').toMatch(
    /phase_summary\?\.next_recommended_phase/
  )
})

// ── 47. progress.py current-phase and next-action must NOT use ProgressDashboardService ─
test('@guard progress.py current-phase and next-action must use VentureStateService not ProgressDashboardService', () => {
  const f = path.join(BE_SRC, 'routes/progress.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  const lines = content.split('\n')
  const cpStart = lines.findIndex(l => /def get_current_phase/.test(l))
  const naStart = lines.findIndex(l => /def get_next_action/.test(l))
  const blockers = lines.findIndex(l => /def get_blockers/.test(l))
  const endBound = blockers > 0 ? blockers : lines.length

  // Both current-phase and next-action blocks must NOT call _dashboard_svc
  const wrapperBlock = lines.slice(cpStart, endBound).join('\n')
  expect(wrapperBlock, 'current-phase and next-action must not call _dashboard_svc').not.toMatch(
    /_dashboard_svc\.(get_current_stage_summary|get_next_recommended_action)/
  )
  // Both must call _venture_state.get_or_compute
  expect(wrapperBlock, 'current-phase and next-action must use _venture_state.get_or_compute').toMatch(
    /_venture_state\.get_or_compute/
  )
})

// ═══════════════════════════════════════════════════════════════════════════════
// Sprint 1 — Execution Spine guards (48–58)
// Enforce canonical action lifecycle architecture.
// ═══════════════════════════════════════════════════════════════════════════════

// ── 48. UserAction model has Sprint 1 fields ──────────────────────────────────
test('@guard UserAction model has Sprint 1 source/phase_id/is_stale/outcome_type fields', () => {
  const f = path.join(BE_SRC, 'models/user_action.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'UserAction must have source column').toMatch(/source\s*=\s*db\.Column/)
  expect(content, 'UserAction must have phase_id column').toMatch(/phase_id\s*=\s*db\.Column/)
  expect(content, 'UserAction must have is_stale column').toMatch(/is_stale\s*=\s*db\.Column/)
  expect(content, 'UserAction must have source_version column').toMatch(/source_version\s*=\s*db\.Column/)
})

// ── 49. UserAction VALID_TRANSITIONS includes EXECUTING and STALE ─────────────
test('@guard UserAction VALID_TRANSITIONS includes EXECUTING and STALE statuses', () => {
  const f = path.join(BE_SRC, 'models/user_action.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'VALID_TRANSITIONS must include EXECUTING').toMatch(/'EXECUTING'/)
  expect(content, 'VALID_TRANSITIONS must include STALE').toMatch(/'STALE'/)
})

// ── 50. sync-from-state endpoint exists in actions.py ───────────────────────────
test('@guard actions.py has sync-from-state endpoint', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'actions.py must define sync-from-state route').toMatch(
    /['"]\/actions\/sync-from-state['"]/
  )
})

// ── 51. execute endpoint exists in actions.py ─────────────────────────────────
test('@guard actions.py has execute endpoint', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'actions.py must define execute route').toMatch(
    /['"]\/actions\/<int:action_id>\/execute['"]/
  )
})

// ── 52. ValidationInterviewExecutor service exists ────────────────────────────
test('@guard ValidationInterviewExecutor service exists and has execute method', () => {
  const f = path.join(BE_SRC, 'services/validation_interview_executor.py')
  expect(fs.existsSync(f), 'validation_interview_executor.py must exist').toBe(true)
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'ValidationInterviewExecutor must define execute()').toMatch(/def execute\s*\(/)
  expect(content, 'ValidationInterviewExecutor must set artifact_type').toMatch(/artifact_type/)
})

// ── 53. Sprint 1 migration file exists ───────────────────────────────────────
test('@guard Sprint 1 migration file exists', () => {
  const migrationsDir = '/workspace/changepreneurship-backend/migrations/versions'
  if (!fs.existsSync(migrationsDir)) return
  const files = fs.readdirSync(migrationsDir)
  const sprint1Migration = files.find(f =>
    f.includes('sprint1_execution_spine') || f.includes('sprint1_action_lifecycle')
  )
  expect(sprint1Migration, 'Sprint 1 execution spine migration file must exist').toBeTruthy()
})

// ── 54. Outcome endpoint accepts outcome_type (not only outcome.result) ────────
test('@guard actions.py outcome endpoint accepts canonical outcome_type', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Must validate against CANONICAL_OUTCOME_TYPES set
  expect(content, 'actions.py outcome must validate outcome_type').toMatch(/CANONICAL_OUTCOME_TYPES/)
  // Must include Sprint 1 canonical values
  expect(content, 'actions.py must include REPLIED_POSITIVE in outcome types').toMatch(/REPLIED_POSITIVE/)
  expect(content, 'actions.py must include MEETING_BOOKED in outcome types').toMatch(/MEETING_BOOKED/)
})

// ── 55. ActionCenterPage has Execute button for APPROVED actions ──────────────
test('@guard ActionCenterPage has execute button and EXECUTING status handling', () => {
  const f = path.join(FE_SRC, 'pages/ActionCenterPage.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'ActionCenterPage must have execute handler').toMatch(/handleExecute/)
  expect(content, 'ActionCenterPage must check isApproved state').toMatch(/isApproved/)
  expect(content, 'ActionCenterPage must handle EXECUTING status').toMatch(/EXECUTING/)
  expect(content, 'ActionCenterPage must have sync-from-state handler').toMatch(/handleSyncFromState/)
})

// ── 56. ActionCenterPage shows staleness badge ────────────────────────────────
test('@guard ActionCenterPage renders staleness badge for stale actions', () => {
  const f = path.join(FE_SRC, 'pages/ActionCenterPage.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  expect(content, 'ActionCenterPage must reference is_stale field').toMatch(/is_stale/)
  expect(content, 'ActionCenterPage must have STALE status in STATUS_META').toMatch(/STALE.*Stale/)
})

// ── 57. Outcome modal uses canonical outcome types (not legacy SUCCESS/PARTIAL) ─
test('@guard ActionCenterPage OutcomeModal uses CANONICAL_OUTCOME_TYPES not legacy SUCCESS/PARTIAL buttons', () => {
  const f = path.join(FE_SRC, 'pages/ActionCenterPage.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // Must define CANONICAL_OUTCOME_TYPES
  expect(content, 'ActionCenterPage must define CANONICAL_OUTCOME_TYPES').toMatch(/CANONICAL_OUTCOME_TYPES/)
  // Must include SENT and MEETING_BOOKED
  expect(content, 'CANONICAL_OUTCOME_TYPES must include SENT').toMatch(/'SENT'/)
  expect(content, 'CANONICAL_OUTCOME_TYPES must include MEETING_BOOKED').toMatch(/'MEETING_BOOKED'/)
})

// ── 58. actions.py execute endpoint delegates and preserves async truth ─
test('@guard actions.py execute endpoint returns 202 for pending live work', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // The route delegates lifecycle policy and must never turn queue acceptance
  // into a synchronous provider-success response.
  expect(content, 'execute_action route must call prepare_execution service method').toMatch(
    /prepare_execution\s*\(/
  )
  // The approval_status guard is now in the service — route should NOT do its own guard
  // (checking this ensures we haven't reverted to a fat route)
  // Just verify the route does NOT directly transition to EXECUTING or EXECUTED
  const lines = content.split('\n')
  const execFnStart = lines.findIndex(l => /def execute_action/.test(l))
  if (execFnStart === -1) return
  // Find end of execute_action (next def)
  let execEnd = lines.findIndex((l, i) => i > execFnStart + 2 && /^def |^@/.test(l))
  if (execEnd === -1) execEnd = execFnStart + 60
  const execBlock = lines.slice(execFnStart, execEnd).join('\n')
  expect(execBlock, 'execute_action route must not directly transition to EXECUTING').not.toMatch(
    /transition\s*\(\s*['"]EXECUTING['"]/
  )
  expect(execBlock, 'execute_action route must not directly transition to EXECUTED').not.toMatch(
    /transition\s*\(\s*['"]EXECUTED['"]/
  )
  expect(execBlock, 'pending live execution must select HTTP 202').toMatch(
    /status_code\s*=\s*202\s+if[\s\S]*execution_pending/
  )
  expect(execBlock, 'route must return the selected pending status').toMatch(
    /return\s+jsonify\s*\(\s*result\s*\)\s*,\s*status_code/
  )
})

// =============================================================================
// Sprint 2 — Platform-Wide Single Source of Truth guards (59–72)
// Every surface must project from VentureStateService, not local heuristics.
// =============================================================================

// ── 59. mind_map_service._DONE must NOT include DRAFT_COMPLETE ───────────────
test('@guard mind_map_service _DONE must only contain VALIDATED_COMPLETE (not DRAFT_COMPLETE)', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  expect(fs.existsSync(f), 'mind_map_service.py must exist').toBeTruthy()
  const content = readFile(f)

  // Must have the canonical _VALIDATED constant
  expect(content, 'mind_map_service must define _VALIDATED tuple').toMatch(/_VALIDATED/)
  // Must NOT assign _DONE to include DRAFT_COMPLETE
  const lines = content.split('\n')
  const doneLine = lines.find(l => /^_DONE\s*=/.test(l.trim()))
  expect(doneLine, '_DONE assignment must exist').toBeTruthy()
  expect(doneLine, '_DONE must NOT include DRAFT_COMPLETE').not.toMatch(/DRAFT_COMPLETE/)
})

// ── 60. mind_map_service evidence nodes must use canonical evidence_status ───
test('@guard mind_map_service evidence nodes must NOT default status to "VALIDATED"', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  expect(fs.existsSync(f), 'mind_map_service.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'mind_map_service must use ev.evidence_status for evidence nodes').toMatch(
    /ev\.evidence_status/
  )
  expect(content, "mind_map_service must NOT hardcode 'VALIDATED' as default evidence status").not.toMatch(
    /else\s*['"]\s*VALIDATED\s*['"]/
  )
})

// ── 61. assessment /phases API must return canonical_status field ─────────────
test('@guard assessment.py get_assessment_phases must add canonical_status from VentureState', () => {
  const f = path.join(BE_SRC, 'routes/assessment.py')
  expect(fs.existsSync(f), 'assessment.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'assessment.py must use CanonicalPhaseStatusAdapter').toMatch(
    /CanonicalPhaseStatusAdapter/
  )
  expect(content, "assessment.py /phases must set phase['canonical_status']").toMatch(
    /canonical_status/
  )
  expect(content, "assessment.py /phases must set validated_complete").toMatch(
    /validated_complete/
  )
})

// ── 62. assessment.py must label is_completed as form-level only ──────────────
test('@guard assessment.py must label is_completed as form-level only, not product completion', () => {
  const f = path.join(BE_SRC, 'routes/assessment.py')
  expect(fs.existsSync(f), 'assessment.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'assessment.py must expose form_completed alias').toMatch(/form_completed/)
  expect(content, 'assessment.py /phases must include validation_missing').toMatch(/validation_missing/)
})

// ── 63. venture_profile.py must use VentureState for completed_phases ─────────
test('@guard venture_profile.py completed_phases must come from VentureStateService', () => {
  const f = path.join(BE_SRC, 'routes/venture_profile.py')
  expect(fs.existsSync(f), 'venture_profile.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'venture_profile.py must use CanonicalPhaseStatusAdapter for completed_phases').toMatch(
    /CanonicalPhaseStatusAdapter/
  )
  expect(content, 'venture_profile.py must get validated_complete_count from phase_summary').toMatch(
    /validated_complete_count/
  )
})

// ── 64. venture_profile.py must expose draft_phases separately ───────────────
test('@guard venture_profile.py response must include draft_phases (not conflated with completed_phases)', () => {
  const f = path.join(BE_SRC, 'routes/venture_profile.py')
  expect(fs.existsSync(f), 'venture_profile.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'venture_profile.py must return draft_phases field').toMatch(/draft_phases/)
})

// ── 65. CanonicalPhaseStatusAdapter must exist with required methods ──────────
test('@guard CanonicalPhaseStatusAdapter must exist with required canonical methods', () => {
  const f = path.join(BE_SRC, 'services/canonical_phase_status_adapter.py')
  expect(fs.existsSync(f), 'canonical_phase_status_adapter.py must exist').toBeTruthy()
  const content = readFile(f)

  const requiredMethods = [
    'get_phase_status',
    'is_validated_complete',
    'is_draft_complete',
    'is_locked',
    'get_validation_missing',
    'get_phase_progress_display',
    'get_current_phase',
    'get_next_phase',
    'get_evidence_status',
    'get_phase_summary',
  ]
  for (const method of requiredMethods) {
    expect(content, `CanonicalPhaseStatusAdapter must have ${method}()`).toMatch(
      new RegExp(`def ${method}`)
    )
  }
})

// ── 66. CanonicalPhaseStatusAdapter must load from VentureStateService ────────
test('@guard CanonicalPhaseStatusAdapter must delegate to VentureStateService, not Assessment.is_completed', () => {
  const f = path.join(BE_SRC, 'services/canonical_phase_status_adapter.py')
  expect(fs.existsSync(f), 'canonical_phase_status_adapter.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'CanonicalPhaseStatusAdapter must import VentureStateService').toMatch(
    /VentureStateService/
  )
  expect(content, 'CanonicalPhaseStatusAdapter must not import Assessment model').not.toMatch(
    /from src\.models.*import.*Assessment\b/
  )
})

// ── 67. EVIDENCE_STATUS_MAP must have canonical vocabulary ───────────────────
test('@guard CanonicalPhaseStatusAdapter EVIDENCE_STATUS_MAP must map all 7 strengths canonically', () => {
  const f = path.join(BE_SRC, 'services/canonical_phase_status_adapter.py')
  expect(fs.existsSync(f), 'canonical_phase_status_adapter.py must exist').toBeTruthy()
  const content = readFile(f)

  const strengths = ['BEHAVIORAL', 'DIRECT', 'INDIRECT', 'DESK_RESEARCH', 'AI_RESEARCH', 'OPINION', 'BELIEF']
  for (const s of strengths) {
    expect(content, `EVIDENCE_STATUS_MAP must include ${s}`).toMatch(new RegExp(`'${s}'`))
  }
  expect(content, 'BEHAVIORAL must map to VALIDATING').toMatch(/'BEHAVIORAL':\s*'VALIDATING'/)
  expect(content, 'DIRECT must map to VALIDATING').toMatch(/'DIRECT':\s*'VALIDATING'/)
  expect(content, 'BELIEF must map to WEAK').toMatch(/'BELIEF':\s*'WEAK'/)
})

// ── 68. EvidenceLedgerEntry.to_dict must include evidence_status ─────────────
test('@guard EvidenceLedgerEntry.to_dict must include evidence_status canonical field', () => {
  const f = path.join(BE_SRC, 'models/ecosystem.py')
  expect(fs.existsSync(f), 'ecosystem.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'EvidenceLedgerEntry must have evidence_status property').toMatch(
    /def evidence_status/
  )
  expect(content, 'EvidenceLedgerEntry.to_dict must include evidence_status').toMatch(
    /'evidence_status':\s*self\.evidence_status/
  )
  expect(content, 'EvidenceLedgerEntry.to_dict must include counts_for_direct_gate').toMatch(
    /counts_for_direct_gate/
  )
})

// ── 69. EvidenceLedgerEntry must reject founder self-validation ─
test('@guard EvidenceLedgerEntry must respect STALE and reject founder self-validation', () => {
  const f = path.join(BE_SRC, 'models/ecosystem.py')
  expect(fs.existsSync(f), 'ecosystem.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'evidence_status must return STALE when is_stale').toMatch(/is_stale.*STALE|STALE.*is_stale/)
  expect(content, 'evidence table must forbid self-asserted validation state').toMatch(
    /ck_evidence_ledger_no_self_validation/
  )
  expect(content, 'evidence_status must not trust the legacy boolean').not.toMatch(/if self\.externally_validated/)
})

// ── 70. mind_map_service._critical_gap must distinguish DRAFT_COMPLETE from VALIDATED ─
test('@guard mind_map_service _critical_gap must treat DRAFT_COMPLETE phases as gaps', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  expect(fs.existsSync(f), 'mind_map_service.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, '_critical_gap must flag DRAFT_COMPLETE as needing validation').toMatch(
    /DRAFT_COMPLETE.*valid|draft.*not.*validated|draft complete but not validated/i
  )
})

// ── 71. mind_map_service._recommended_action must suggest VALIDATE for DRAFT_COMPLETE ─
test('@guard mind_map_service _recommended_action must suggest validation for DRAFT_COMPLETE phases', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  expect(fs.existsSync(f), 'mind_map_service.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, '_recommended_action must include VALIDATE_PHASE_1 for draft p1').toMatch(
    /VALIDATE_PHASE_1/
  )
  expect(content, '_recommended_action must include VALIDATE_PHASE_2 for draft p2').toMatch(
    /VALIDATE_PHASE_2/
  )
})

// ── 72. canonical_state_contract.md must exist ───────────────────────────────
test('@guard canonical_state_contract.md must exist at repo root', () => {
  const contractPath = path.join(BE_ROOT, 'canonical_state_contract.md')
  expect(fs.existsSync(contractPath), 'canonical_state_contract.md must exist').toBeTruthy()
  const content = readFile(contractPath)

  expect(content, 'contract must define VALIDATED_COMPLETE as only completion').toMatch(
    /VALIDATED_COMPLETE/
  )
  expect(content, 'contract must address DRAFT_COMPLETE treatment').toMatch(/DRAFT_COMPLETE/)
  expect(content, 'contract must define evidence status vocabulary').toMatch(
    /VALIDATING|SUPPORTING|INFORMING/
  )
})

// =============================================================================
// Sprint 3 — Contradiction Elimination guards (73–80)
// Enforce: VentureState is the authority; no surface may contradict it.
// =============================================================================

// ── 73. PhaseGateEvaluator Phase 1 must check FounderReadinessProfile ────────
test('@guard PhaseGateEvaluator _gate_phase1 must check FounderReadinessProfile existence', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  expect(fs.existsSync(f), 'phase_gate_evaluator.py must exist').toBeTruthy()
  const content = readFile(f)

  // Phase 1 gate must NOT be a pass-through _open()
  // It must check for FounderReadinessProfile
  expect(content, '_gate_phase1 must import or reference FounderReadinessProfile').toMatch(
    /FounderReadinessProfile/
  )
  expect(content, '_gate_phase1 must call _validated() when profile exists').toMatch(
    /_validated\(\)/
  )
  // Verify that _gate_phase1 has real validation logic — it must import the model inside the function
  expect(content, '_gate_phase1 must import FounderReadinessProfile inside the function body').toMatch(
    /from src\.models\.founder_profile import FounderReadinessProfile/
  )
})

// ── 74. PhaseGateEvaluator Phase 2 must check VentureRecord canonical fields ─
test('@guard PhaseGateEvaluator _gate_phase2 must check VentureRecord with canonical field validation', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  expect(fs.existsSync(f), 'phase_gate_evaluator.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, '_gate_phase2 must import or reference VentureRecord').toMatch(/VentureRecord/)
  expect(content, '_gate_phase2 must check problem_statement field').toMatch(/problem_statement/)
  expect(content, '_gate_phase2 must check target_user_hypothesis field').toMatch(/target_user_hypothesis/)
  expect(content, '_gate_phase2 must check value_proposition field').toMatch(/value_proposition/)

  // Verify that _gate_phase2 has real validation logic — it must import VentureRecord inside function
  expect(content, '_gate_phase2 must import VentureRecord inside the function body').toMatch(
    /from src\.models\.venture_record import VentureRecord/
  )
})

// ── 75. _bridge_phase2 must handle new frontend QIDs problem-experiences ──────
test('@guard assessment.py _bridge_phase2 must handle new QID problem-experiences', () => {
  const f = path.join(BE_SRC, 'routes/assessment.py')
  const mapper = path.join(BE_SRC, 'services/phase2_artifact_service.py')
  expect(fs.existsSync(f), 'assessment.py must exist').toBeTruthy()
  const content = readFile(f)
  const mapperContent = readFile(mapper)

  expect(content, '_bridge_phase2 must use the shared canonical Phase 2 mapper')
    .toMatch(/phase2_service_responses/)
  for (const questionId of [
    'problem-experiences',
    'problem-observation',
    'target-customer',
    'value-proposition',
  ]) {
    expect(mapperContent, `canonical Phase 2 mapper must handle ${questionId}`)
      .toContain(questionId)
  }
})

// ── 76. _bridge_phase2 must UPSERT existing VentureRecords ───────────────────
test('@guard assessment.py _bridge_phase2 must upsert existing VentureRecord (not skip it)', () => {
  const f = path.join(BE_SRC, 'routes/assessment.py')
  expect(fs.existsSync(f), 'assessment.py must exist').toBeTruthy()
  const content = readFile(f)

  // Old code just returned if venture exists — new code must update empty fields
  expect(content, '_bridge_phase2 must have upsert logic (UPSERT / updated_fields)').toMatch(
    /updated_fields|upsert/i
  )
  // Must NOT have the old "return bridged=False if venture exists" only pattern
  expect(content, "_bridge_phase2 must NOT just return 'venture_already_exists' without upsert").not.toMatch(
    /return.*venture_already_exists['"]\s*,\s*'venture_id'/
  )
})

// ── 77. AssessmentToCanonicalArtifactSyncService must exist ──────────────────
test('@guard AssessmentToCanonicalArtifactSyncService must exist with sync_phase2_venture_record', () => {
  const f = path.join(BE_SRC, 'services/assessment_to_canonical_artifact_sync.py')
  expect(fs.existsSync(f), 'assessment_to_canonical_artifact_sync.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'ArtifactSync must have sync_all method').toMatch(/def sync_all/)
  expect(content, 'ArtifactSync must have sync_phase2_venture_record method').toMatch(
    /def sync_phase2_venture_record/
  )
  expect(content, 'ArtifactSync must reuse the shared Phase 2 response mapper')
    .toMatch(/phase2_service_responses/)
  expect(content, 'ArtifactSync must persist through Phase2ArtifactService')
    .toMatch(/Phase2ArtifactService\(\)\.persist/)
})

// ── 78. venture_state.py must have /state/sync endpoint ──────────────────────
test('@guard venture_state.py must expose POST /venture/state/sync endpoint', () => {
  const f = path.join(BE_SRC, 'routes/venture_state.py')
  expect(fs.existsSync(f), 'venture_state.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'venture_state.py must define /venture/state/sync route').toMatch(
    /venture\/state\/sync/
  )
  expect(content, 'venture_state.py sync endpoint must use AssessmentToCanonicalArtifactSyncService').toMatch(
    /AssessmentToCanonicalArtifactSyncService/
  )
})

// ── 79. mind_map_service._critical_gap must NOT contradict VALIDATED_COMPLETE ─
test('@guard mind_map_service _critical_gap must never report a VALIDATED_COMPLETE phase as incomplete', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  expect(fs.existsSync(f), 'mind_map_service.py must exist').toBeTruthy()
  const content = readFile(f)

  // Must check _VALIDATED (VALIDATED_COMPLETE only) before checking artifact fields
  expect(content, '_critical_gap must use _VALIDATED tuple for phase completion check').toMatch(
    /_VALIDATED/
  )
  // The contradiction bug: returning "Phase 2 incomplete" when customer_val is empty
  // regardless of phase status. This specific message must be gone.
  expect(content, '_critical_gap must NOT have unconditional "Target customer not defined — Phase 2 incomplete"').not.toMatch(
    /return\s+['"]Target customer not defined — Phase 2 incomplete['"]/
  )
  // T-SOT-2: The fix must guard the customer_val check with phase status
  expect(content, '_critical_gap must check p2_status before checking customer_val').toMatch(
    /p2_status.*not.*_VALIDATED|_VALIDATED.*p2_status/
  )
})

// ── 80. mind_map_service._recommended_action must use state_next_action ───────
test('@guard mind_map_service _recommended_action must accept state_next_action from VentureState', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  expect(fs.existsSync(f), 'mind_map_service.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, '_recommended_action must accept state_next_action parameter').toMatch(
    /state_next_action/
  )
  // The _build method must call state.get('next_required_action') and pass it to _recommended_action
  expect(content, '_build must read next_required_action from state').toMatch(
    /state\.get\(['"]next_required_action/
  )
  // state_next_action must be used as keyword arg or positional in the _recommended_action call
  expect(content, '_build must pass state_next_action to _recommended_action call').toMatch(
    /state_next_action\s*=\s*state\.get/
  )
})

// =============================================================================
// Sprint 3 — Runtime import safety guards (81–82)
// These prevent the ModuleNotFoundError: No module named 'src.extensions' bug
// from silently breaking the sync service at runtime.
// =============================================================================

// ── 81. assessment_to_canonical_artifact_sync.py must NOT import from src.extensions ─
test('@guard assessment_to_canonical_artifact_sync must NOT import from src.extensions', () => {
  const f = path.join(BE_SRC, 'services/assessment_to_canonical_artifact_sync.py')
  expect(fs.existsSync(f), 'assessment_to_canonical_artifact_sync.py must exist').toBeTruthy()
  const content = readFile(f)

  // The module src.extensions does not exist in this project — importing it crashes at runtime
  expect(content, 'sync service must NOT import from src.extensions (module does not exist)').not.toMatch(
    /^\s*from src\.extensions import/m
  )
  // Must use the correct import: db comes from src.models.assessment
  expect(content, 'sync service must import db from src.models.assessment').toMatch(
    /^\s*from src\.models\.assessment import\s*\([\s\S]*?\bdb\b[\s\S]*?\)/m
  )
  // AssessmentResponse must NOT be imported from a non-existent src.models.assessment_response
  expect(content, 'sync service must NOT import from src.models.assessment_response (does not exist)').not.toMatch(
    /from src\.models\.assessment_response import/
  )
  // AssessmentResponse must be imported from src.models.assessment
  expect(content, 'sync service must import AssessmentResponse from src.models.assessment').toMatch(
    /^\s*from src\.models\.assessment import\s*\([\s\S]*?\bAssessmentResponse\b[\s\S]*?\)/m
  )
})

// ── 82. assessment_to_canonical_artifact_sync.py must use get_response_value(), not .answer ─
test('@guard assessment_to_canonical_artifact_sync must use get_response_value() not .answer', () => {
  const f = path.join(BE_SRC, 'services/assessment_to_canonical_artifact_sync.py')
  expect(fs.existsSync(f), 'assessment_to_canonical_artifact_sync.py must exist').toBeTruthy()
  const content = readFile(f)

  // AssessmentResponse model has get_response_value() / response_value, NOT .answer
  expect(content, 'sync service must NOT access r.answer (field does not exist)').not.toMatch(
    /\br\.answer\b/
  )
  expect(content, 'sync service must use get_response_value() to read response data').toMatch(
    /get_response_value\(\)/
  )
})

// =============================================================================
// Sprint 4 — S0 Truth Purge / S1 Evidence-Based Gates guards (83–85)
// Enforce: canonical status vocabulary, evidence counting consistency.
// =============================================================================

// ── 83. S0-3: GlobalPlatformAlerts must check canonical BLOCKED status (not legacy LOCKED) ─
test('@guard GlobalPlatformAlerts must use canonical BLOCKED status, not legacy LOCKED', () => {
  const f = path.join(FE_SRC, 'components/layout/GlobalPlatformAlerts.jsx')
  if (!fs.existsSync(f)) return
  const content = readFile(f)

  // S0-3: The canonical status field emitted by VentureStateService is 'BLOCKED'.
  // 'LOCKED' is only in the compat_status field (never in phase.status).
  // Any check against status === 'LOCKED' will always be false and the alert will never show.
  expect(content, "GlobalPlatformAlerts must NOT check p.status === 'LOCKED' (compat field only)").not.toMatch(
    /p\.status\s*===\s*['"]LOCKED['"]/
  )
  // Must check canonical BLOCKED
  expect(content, "GlobalPlatformAlerts must check p.status === 'BLOCKED' for hard blockers").toMatch(
    /p\.status\s*===\s*['"]BLOCKED['"]/
  )
})

// ── 84. S1-3: PhaseGateEvaluator Phase 3 evidence strength comparison must be uppercase ─
test('@guard PhaseGateEvaluator _gate_phase3_market must use the canonical direct-evidence predicate', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  expect(fs.existsSync(f), 'phase_gate_evaluator.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, '_gate_phase3_market must use EvidenceLedgerEntry.counts_for_direct_gate')
    .toMatch(/e\.counts_for_direct_gate/)
})

// ── 85. S1-3: EvidenceAnalysisService.strength_distribution must use EVIDENCE_STRENGTH_ORDER ─
test('@guard EvidenceAnalysisService.strength_distribution must use EVIDENCE_STRENGTH_ORDER (uppercase)', () => {
  const f = path.join(BE_SRC, 'services/evidence_analysis_service.py')
  expect(fs.existsSync(f), 'evidence_analysis_service.py must exist').toBeTruthy()
  const content = readFile(f)

  // Must import EVIDENCE_STRENGTH_ORDER from venture_record (source of truth for strength enum)
  expect(content, 'evidence_analysis_service must import EVIDENCE_STRENGTH_ORDER').toMatch(
    /EVIDENCE_STRENGTH_ORDER/
  )
  // DIRECT_STRENGTHS must use uppercase strings
  expect(content, "DIRECT_STRENGTHS must include 'DIRECT' in uppercase").toMatch(
    /DIRECT_STRENGTHS\s*=\s*\{[^}]*'DIRECT'/
  )
  expect(content, "DIRECT_STRENGTHS must include 'BEHAVIORAL' in uppercase").toMatch(
    /DIRECT_STRENGTHS\s*=\s*\{[^}]*'BEHAVIORAL'/
  )
  // strength_distribution must NOT filter out valid strengths by normalizing to lowercase
  expect(content, 'strength_distribution must NOT call .lower() on item.strength before comparison').not.toMatch(
    /item\.strength\.lower\(\)|strength\.lower\(\)/
  )
})

// =============================================================================
// Sprint 4 — S0-2, S0-4, S1-1 guards (86–88)
// =============================================================================

// ── 86. S0-2: EnhancedAssessmentContext must not be imported by any active page/component ─
test('@guard EnhancedAssessmentContext must not be in any active product route (S0-2)', () => {
  // Active product pages and components are in pages/, components/ (excluding _deprecated/ and adaptive/)
  const activeDirs = [
    path.join(FE_SRC, 'pages'),
    path.join(FE_SRC, 'components/layout'),
    path.join(FE_SRC, 'components/dashboard'),
    path.join(FE_SRC, 'contexts/VentureStateContext.jsx'),
    path.join(FE_SRC, 'App.jsx'),
  ]
  const jsxFiles = []
  for (const d of activeDirs) {
    if (!fs.existsSync(d)) continue
    if (fs.statSync(d).isFile()) {
      jsxFiles.push(d)
    } else {
      jsxFiles.push(...collectFiles(d, ['.jsx', '.js']))
    }
  }

  const violators = jsxFiles.filter(f => {
    const c = readFile(f)
    return /EnhancedAssessmentContext|useEnhancedAssessment/.test(c)
  })

  expect(
    violators.length,
    `S0-2: Active product files must NOT import EnhancedAssessmentContext. Violations: ${violators.map(f => path.relative(path.join(FE_SRC, '..'), f)).join(', ')}`
  ).toBe(0)
})

// ── 87. S0-4: No EvidenceItem.query must appear in active backend services/routes ──────────
test('@guard No EvidenceItem.query in active backend services or routes (S0-4)', () => {
  // Check services/ and routes/ — migration scripts live in root and are excluded by name
  const activeDirs = [
    path.join(BE_SRC, 'services'),
    path.join(BE_SRC, 'routes'),
  ]
  const pyFiles = []
  for (const d of activeDirs) {
    if (fs.existsSync(d)) pyFiles.push(...collectFiles(d, ['.py']))
  }

  const violators = pyFiles.filter(f => {
    const c = readFile(f)
    // EvidenceItem.query is the legacy table — must never appear in live services/routes
    return /EvidenceItem\.query/.test(c)
  })

  expect(
    violators.length,
    `S0-4: Live backend services/routes must NOT use EvidenceItem.query. Violations: ${violators.map(f => path.relative(path.join(BE_SRC, '..'), f)).join(', ')}`
  ).toBe(0)
})

// ── 88. S1-1: venture_state_service gate dict must include validated and blocked fields ─────
test('@guard venture_state_service phase gate dict must expose validated and blocked (S1-1)', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  expect(fs.existsSync(f), 'venture_state_service.py must exist').toBeTruthy()
  const content = readFile(f)

  // S1-1: The gate dict must expose a 'validated' boolean field (True = VALIDATED_COMPLETE)
  expect(content, "venture_state_service must set 'validated' in gate dict").toMatch(
    /'validated'\s*:\s*(status\s*==\s*'VALIDATED_COMPLETE'|True|False)/
  )
  // S1-1: The gate dict must expose a 'blocked' boolean field (alias of locked)
  expect(content, "venture_state_service must set 'blocked' in gate dict").toMatch(
    /'blocked'\s*:\s*locked/
  )
  // S1-1: The gate dict must expose a 'missing_evidence' field (renamed alias of validation_missing)
  expect(content, "venture_state_service must set 'missing_evidence' in gate dict").toMatch(
    /'missing_evidence'\s*:\s*validation_missing/
  )
})

// ── 89. S2-1: actions.py must NOT directly mutate approval_status outside transition() ──────
test('@guard actions.py must not directly assign approval_status outside transition() (S2-1)', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  expect(fs.existsSync(f), 'routes/actions.py must exist').toBeTruthy()
  const content = readFile(f)

  // S2-1: All state changes must go through action.transition() or UserActionService.
  // Direct assignment like action.approval_status = 'EXECUTING' bypasses state machine validation
  // and loses the audit trail written by UserAction.transition().
  // Note: approval_status='PROPOSED' in UserAction() constructor is allowed (object creation).
  //       approval_status.in_([...]) for queries is allowed.
  //       approval_status == 'APPROVED' for reads is allowed.
  //       Only direct assignment violations are caught here.
  const directAssignments = [...content.matchAll(/action\.approval_status\s*=\s*['"][A-Z_]+['"]/g)]
  expect(
    directAssignments.length,
    `S2-1: actions.py must not directly assign action.approval_status. Found: ${directAssignments.map(m => m[0]).join(', ')}. Use action.transition() or UserActionService instead.`
  ).toBe(0)
})

// ── 90. S2-4: record_outcome must include VALIDATED_ASSUMPTION in canonical vocabulary ──────
test('@guard record_outcome endpoint must accept VALIDATED_ASSUMPTION as canonical outcome_type (S2-4)', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  expect(fs.existsSync(f), 'routes/actions.py must exist').toBeTruthy()
  const content = readFile(f)

  // S2-4: VALIDATED_ASSUMPTION was missing from canonical outcome types in the original implementation
  expect(content, "record_outcome must include 'VALIDATED_ASSUMPTION' in CANONICAL_OUTCOME_TYPES").toMatch(
    /CANONICAL_OUTCOME_TYPES[^}]*VALIDATED_ASSUMPTION/s
  )
})

// ── 91. S2-4: record_outcome must use _OUTCOME_EVIDENCE_MAP (auto evidence, no caller-provided type required) ──
test('@guard record_outcome must auto-create evidence via _OUTCOME_EVIDENCE_MAP without requiring caller evidence_type (S2-4)', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  expect(fs.existsSync(f), 'routes/actions.py must exist').toBeTruthy()
  const content = readFile(f)

  // S2-4: The map drives automatic evidence creation — no evidence_type needed from caller
  expect(content, "record_outcome must define _OUTCOME_EVIDENCE_MAP").toMatch(/_OUTCOME_EVIDENCE_MAP/)
  expect(content, "_OUTCOME_EVIDENCE_MAP must map VALIDATED_ASSUMPTION").toMatch(
    /'VALIDATED_ASSUMPTION'\s*:\s*\(/
  )
  expect(content, "_OUTCOME_EVIDENCE_MAP must map INSIGHT_COLLECTED").toMatch(
    /'INSIGHT_COLLECTED'\s*:\s*\(/
  )
  // SENT must NOT be in the map (no evidence for SENT alone)
  expect(content, "SENT must not be in _OUTCOME_EVIDENCE_MAP (not a validation signal)").not.toMatch(
    /'SENT'\s*:\s*\(/
  )
})

// ── 92. S2-4: EvidenceLedgerEntry model must have source_action_id FK column ────────────────
test('@guard EvidenceLedgerEntry must have source_action_id FK for action traceability (S2-4)', () => {
  const f = path.join(BE_SRC, 'models/ecosystem.py')
  expect(fs.existsSync(f), 'models/ecosystem.py must exist').toBeTruthy()
  const content = readFile(f)

  // S2-4: CEO doc requires evidence created from actions to link back to action id
  expect(content, "EvidenceLedgerEntry must have source_action_id column").toMatch(/source_action_id/)
  expect(content, "source_action_id must be an Integer FK column").toMatch(
    /source_action_id\s*=\s*db\.Column\s*\(\s*db\.Integer/
  )
  // to_dict must expose source_action_id
  expect(content, "to_dict must expose source_action_id").toMatch(
    /'source_action_id'\s*:\s*self\.source_action_id/
  )
})

// ── 93. S5-1: mind_map_service.py must derive nodes from VentureState (not hardcoded) ───────
test('@guard mind_map_service.py must derive nodes from VentureStateService and EvidenceLedgerEntry (S5-1)', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  expect(fs.existsSync(f), 'services/mind_map_service.py must exist').toBeTruthy()
  const content = readFile(f)

  // S5-1: Must import VentureStateService as the canonical source
  expect(content, "must import VentureStateService").toMatch(/VentureStateService/)
  // S5-1: Must import EvidenceLedgerEntry for evidence nodes
  expect(content, "must import EvidenceLedgerEntry").toMatch(/EvidenceLedgerEntry/)
  // S5-1: Must not have hardcoded node data (no lorem ipsum or fake user stories)
  expect(content, "must not contain hardcoded user story data").not.toMatch(
    /Sarah Chen|lorem ipsum|FAKE_NODE|hardcoded_user/i
  )
  // S5-1: Nodes are built from real data — foundational evidence nodes must use DB queries
  expect(content, "must query EvidenceLedgerEntry by user_id").toMatch(
    /EvidenceLedgerEntry\.query\.filter_by\s*\(\s*user_id/
  )
})

// ── 94. S5-2: value_zone_service.py must use VentureState hard limits (ACTIVE_VALIDATED cap) ─
test('@guard value_zone_service.py must enforce hard limit: no ACTIVE_VALIDATED without direct evidence (S5-2)', () => {
  const f = path.join(BE_SRC, 'services/value_zone_service.py')
  expect(fs.existsSync(f), 'services/value_zone_service.py must exist').toBeTruthy()
  const content = readFile(f)

  // S5-2: Must import VentureStateService as canonical source
  expect(content, "must use VentureStateService or venture_state").toMatch(/venture_state/i)
  // S5-2: Hard limit — no direct evidence → max MAPPED_UNVALIDATED
  // The service must check for direct/behavioral evidence before granting ACTIVE_VALIDATED
  expect(content, "must check for direct/behavioral evidence before ACTIVE_VALIDATED").toMatch(
    /ACTIVE_VALIDATED/
  )
  expect(content, "must check has_direct_evidence or direct/behavioral counts").toMatch(
    /direct|behavioral|has_direct/i
  )
  // S5-2: do_not_claim field must be in the compute output (AI disclaimer)
  expect(content, "compute output must include do_not_claim disclaimer field").toMatch(/do_not_claim/)
})

// ── 95. S3-1: onboarding_v1.py must exist with canonical intake + state endpoints ─────────
test('@guard onboarding_v1.py must implement POST /onboarding/intake and GET /onboarding/state (S3-1)', () => {
  const f = path.join(BE_SRC, 'routes/onboarding_v1.py')
  expect(fs.existsSync(f), 'routes/onboarding_v1.py must exist').toBeTruthy()
  const content = readFile(f)

  // S3-1: must have the two canonical endpoints
  expect(content, "must define POST /onboarding/intake route").toMatch(/['"]\/onboarding\/intake['"]/)
  expect(content, "must define GET /onboarding/state route").toMatch(/['"]\/onboarding\/state['"]/)
  // S3-1: must upsert (one canonical record per user)
  expect(content, "must upsert snapshot (filter_by user_id)").toMatch(
    /OnboardingSnapshot\.query\.filter_by\s*\(\s*user_id/
  )
  // S3-1: intake must recompute VentureState, report whether it succeeded,
  // and fail soft so a persisted onboarding snapshot is not discarded merely
  // because the derived-state refresh was temporarily unavailable.
  const intakeStart = content.indexOf('def onboarding_intake():')
  const nextRoute = content.indexOf('# ─── GET /api/v1/onboarding/snapshot', intakeStart)
  const intake = content.slice(intakeStart, nextRoute)
  expect(intakeStart, 'onboarding_intake function must be present').toBeGreaterThan(-1)
  expect(nextRoute, 'onboarding intake block must be bounded by the snapshot route').toBeGreaterThan(intakeStart)
  expect(intake, 'intake must compute canonical VentureState and record success').toMatch(
    /state_refreshed\s*=\s*False[\s\S]*try:[\s\S]*VentureStateService\(\)\.compute\(user\.id\)[\s\S]*state_refreshed\s*=\s*True/
  )
  expect(intake, 'venture-state refresh failure must be handled without failing the intake response').toMatch(
    /except Exception as exc:[\s\S]*db\.session\.rollback\(\)[\s\S]*logger\.error\(/
  )
  expect(intake, 'intake response must expose the real refresh result').toMatch(
    /['"]venture_state_refreshed['"]\s*:\s*state_refreshed/
  )
})

// ── 96. S3-1: OnboardingSnapshot model must exist with completed flag ────────────────────
test('@guard OnboardingSnapshot model must exist with completed, venture_state_refreshed triggers (S3-1)', () => {
  const f = path.join(BE_SRC, 'models/onboarding.py')
  expect(fs.existsSync(f), 'models/onboarding.py must exist').toBeTruthy()
  const content = readFile(f)

  // S3-1: must have completed flag (canonical truth, not localStorage)
  expect(content, "model must have completed column").toMatch(/completed\s*=\s*db\.Column\s*\(\s*db\.Boolean/)
  // S3-1: must have user_id FK (per-user canonical record)
  expect(content, "model must have user_id FK").toMatch(/user_id\s*=\s*db\.Column/)
  // S3-1: must link to venture_id
  expect(content, "model must have venture_id FK").toMatch(/venture_id\s*=\s*db\.Column/)
})

// ── 97. S3-1: OnboardingPage FE must POST to backend, not just write localStorage ──────────
test('@guard OnboardingPage must POST to /api/v1/onboarding/intake on completion (S3-1)', () => {
  const f = path.join(FE_SRC, 'pages/OnboardingPage.jsx')
  expect(fs.existsSync(f), 'pages/OnboardingPage.jsx must exist').toBeTruthy()
  const content = readFile(f)

  // S3-1: Frontend must POST to backend on completion (localStorage is cache only)
  expect(content, "OnboardingPage must POST to the canonical /v1/onboarding/intake API").toMatch(
    /fetch\(`\$\{apiService\.getApiBaseUrl\(\)\}\/v1\/onboarding\/intake`/
  )
  // S3-1: Must use the session-bound shared API headers and reject missing auth.
  expect(content, "intake POST must use session-bound API headers").toMatch(
    /apiService\.getHeaders\(requestSession\)/
  )
  expect(content, "intake POST must require a Bearer authorization header").toMatch(
    /headers\.Authorization[\s\S]*startsWith\(['"]Bearer /
  )
})

// ── 98. S6-1: deliverables.py must have unified GET /deliverables registry ──────────────
test('@guard deliverables.py must expose GET /api/v1/deliverables registry endpoint (S6-1)', () => {
  const f = path.join(BE_SRC, 'routes/deliverables.py')
  expect(fs.existsSync(f), 'routes/deliverables.py must exist').toBeTruthy()
  const content = readFile(f)

  // S6-1: unified list endpoint (no phase_key parameter)
  expect(content, "must have GET /deliverables route without phase param").toMatch(
    /@deliverables_bp\.route\s*\(\s*['"]\/deliverables['"]\s*,\s*methods=\['GET'\]/
  )
  // S6-1: must compute effective_status for staleness
  expect(content, "must compute effective_status from VentureState").toMatch(/effective_status/)
  // S6-1: must enforce EXTERNAL_READY rule (validated phase required)
  expect(content, "must enforce external_ready via gate validation").toMatch(/external_ready/)
  // S6-1: must return count summary
  expect(content, "must return exists_count").toMatch(/exists_count/)
  expect(content, "must return approved_count").toMatch(/approved_count/)
})

// ── 99. S4-2: vos_record_service.py must answer canonical operating questions ──────────
test('@guard vos_record_service.py must implement get_summary and VOS record helpers (S4-2)', () => {
  const f = path.join(BE_SRC, 'services/vos_record_service.py')
  expect(fs.existsSync(f), 'services/vos_record_service.py must exist').toBeTruthy()
  const content = readFile(f)

  // S4-2: must answer what assumptions are untested
  expect(content, "must summarise assumptions").toMatch(/def _summarise_assumptions/)
  // S4-2: must answer what contacts/outreach are active
  expect(content, "must summarise outreach").toMatch(/def _summarise_outreach/)
  // S4-2: must answer what risks are unresolved
  expect(content, "must summarise risks").toMatch(/def _summarise_risks/)
  // S4-2: must answer what decisions are open
  expect(content, "must summarise decisions").toMatch(/def _summarise_decisions/)
  // S4-2: main public entry point
  expect(content, "must have get_summary method").toMatch(/def get_summary/)
})

// ── 100. S4-3: actions.py record_outcome must create VOS records ──────────────────────
test('@guard actions.py record_outcome must link to VOS records after outcome (S4-3)', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  expect(fs.existsSync(f), 'routes/actions.py must exist').toBeTruthy()
  const content = readFile(f)

  // S4-3: must call VentureOperatingRecordService
  expect(content, "must import vos_record_service").toMatch(/vos_record_service|VentureOperatingRecordService/)
  // S4-3: assumption + decision records for VALIDATED_ASSUMPTION / INVALIDATED_ASSUMPTION
  expect(content, "must call record_assumption_from_outcome").toMatch(/record_assumption_from_outcome/)
  // S4-3: outreach record for SENT / REPLIED / etc.
  expect(content, "must call record_outreach_from_outcome").toMatch(/record_outreach_from_outcome/)
})

// ── 101. S6-2: onboarding_v1.py must expose export endpoint with external_ready rule ──
test('@guard onboarding_v1.py must expose export endpoint with external_ready rule (S6-2)', () => {
  const f = path.join(BE_SRC, 'routes/onboarding_v1.py')
  expect(fs.existsSync(f), 'routes/onboarding_v1.py must exist').toBeTruthy()
  const content = readFile(f)

  // S6-2: export endpoint must exist
  expect(content, "must have /onboarding/export route").toMatch(/\/onboarding\/export/)
  // S6-2: must compute external_ready
  expect(content, "export must compute external_ready flag").toMatch(/external_ready/)
  // S6-2: must NOT allow EXTERNAL_READY while blockers exist
  expect(content, "must check blockers for external_ready").toMatch(/len\(blockers\)/)
})

// ── 102. S7-1: ai_context_builder.py must implement canonical AI input contract ────────
test('@guard ai_context_builder.py must enforce canonical AI input contract (S7-1)', () => {
  const f = path.join(BE_SRC, 'services/ai_context_builder.py')
  expect(fs.existsSync(f), 'services/ai_context_builder.py must exist').toBeTruthy()
  const content = readFile(f)

  // S7-1: must build venture context from VentureState
  expect(content, "must include VentureStateService in context").toMatch(/VentureStateService/)
  // S7-1: must include EvidenceLedger in context
  expect(content, "must include EvidenceLedgerEntry in context").toMatch(/EvidenceLedgerEntry/)
  // S7-1: must define governance rules (AI cannot validate, cannot remove blockers)
  expect(content, "must define governance rules").toMatch(/_GOVERNANCE_RULES/)
  // S7-1: AI cannot mark phase as validated (rule must exist)
  expect(content, "governance must forbid phase validation by AI").toMatch(
    /AI cannot mark a phase as validated/
  )
  // S7-1: must label output
  expect(content, "must label AI output with governance envelope").toMatch(/label_ai_output/)
  // S7-1: InsightsReportService must inject canonical context
  const irs = path.join(BE_SRC, 'services/insights_report_service.py')
  const irsContent = readFile(irs)
  expect(irsContent, "InsightsReportService must import ai_context_builder").toMatch(
    /ai_context_builder/
  )
  expect(irsContent, "InsightsReportService must inject venture context into prompt").toMatch(
    /venture_context_str/
  )
})

// ── 103. P0-1: migrate_upgrade.py must resolve the single Alembic head dynamically ─────
test('@guard migrate_upgrade.py dynamically resolves the actual single Alembic head (P0-1)', () => {
  const f = path.join(BE_ROOT, 'migrate_upgrade.py')
  expect(fs.existsSync(f), 'migrate_upgrade.py must exist').toBeTruthy()
  const content = readFile(f)

  const versionsDir = path.join(BE_ROOT, 'migrations', 'versions')
  const migrationFiles = collectFiles(versionsDir, ['.py'])
  const revisions = new Set()
  const downRevisions = new Set()

  for (const mf of migrationFiles) {
    const m = readFile(mf)
    const rev = m.match(/^revision(?:\s*:[^=\r\n]+)?\s*=\s*['"]([^'"]+)['"]/m)
    const down = m.match(/^down_revision(?:\s*:[^=\r\n]+)?\s*=\s*([^#\r\n]+)/m)

    expect(rev, `${path.basename(mf)} must declare one revision`).toBeTruthy()
    revisions.add(rev[1])

    // Alembic merge revisions use a tuple of parent revisions. Extract every
    // quoted id from the assignment instead of treating the first parent as
    // the only down_revision.
    for (const parent of down?.[1].matchAll(/['"]([^'"]+)['"]/g) ?? []) {
      downRevisions.add(parent[1])
    }
  }

  const heads = [...revisions].filter(rev => !downRevisions.has(rev))
  expect(heads, 'Alembic migration graph must have exactly one head').toHaveLength(1)

  // P0-1: Runtime migration bootstrap must use Alembic's graph, fail closed
  // on multiple heads, and return the sole resolved revision.
  expect(content, 'must define a dynamic Alembic head resolver').toMatch(
    /def\s+get_head_revision\s*\(/
  )
  expect(content, 'must build the migration graph through ScriptDirectory').toMatch(
    /return\s+ScriptDirectory\.from_config\(config\)/
  )
  expect(content, 'must resolve heads from that migration graph').toMatch(
    /heads\s*=\s*_script_directory\(\)\.get_heads\(\)/
  )
  expect(content, 'must fail closed unless Alembic exposes exactly one head').toMatch(
    /if\s+len\(heads\)\s*!=\s*1\s*:/
  )
  expect(content, `must return the dynamically resolved head ${heads[0]}`).toMatch(
    /return\s+heads\[0\]/
  )
  expect(content, 'must not rely on a stale hard-coded HEAD_REVISION').not.toMatch(
    /^\s*HEAD_REVISION\s*=/m
  )
  // P0-1: Fresh DB bootstrap must resolve the head first, open one transaction,
  // load the application model registry, create the shared metadata on that
  // connection, and stamp the same resolved revision. Executable release
  // guards separately verify the resulting current-head table set.
  expect(content, 'fresh bootstrap must create and stamp registered metadata atomically').toMatch(
    /def\s+_run_migration_with_lock_held\([^)]*head_revision[^)]*\)[\s\S]*with\s+engine\.begin\(\)\s+as\s+conn:[\s\S]*from\s+src\.main\s+import\s+app\s+as\s+_app[\s\S]*from\s+src\.models\.assessment\s+import\s+db\s+as\s+_db[\s\S]*with\s+_app\.app_context\(\):[\s\S]*_db\.metadata\.create_all\s*\(\s*bind\s*=\s*conn\s*\)[\s\S]*\{\s*["']v["']\s*:\s*head_revision\s*\}/
  )
  expect(content, 'main must hold the advisory lock around the complete migration operation').toMatch(
    /def\s+main\(\):[\s\S]*head_revision\s*=\s*get_head_revision\(\)[\s\S]*with\s+_migration_advisory_lock\(engine\):[\s\S]*_run_migration_with_lock_held\(engine,\s*head_revision\)/
  )
  // P0-1: Upgrade exception must re-raise (not silently swallow)
  expect(content, "Upgrade exception must call raise (not just print)").toMatch(
    /except Exception.*\n.*print.*\n.*raise/s
  )
})

// ── 103b. S0 runtime routes must stay registered ─────────────────────────────
test('@guard S0 runtime dashboard endpoints must be registered', () => {
  const main = readFile(path.join(BE_SRC, 'main.py'))
  const phase1 = readFile(path.join(BE_SRC, 'routes/phase1.py'))
  const metrics = readFile(path.join(BE_SRC, 'routes/metrics.py'))

  expect(main, '/api/v1/user/runway requires user_bp registered under /api/v1').toMatch(
    /register_blueprint\(user_bp,\s*url_prefix=["']\/api\/v1["']/
  )
  expect(phase1, 'ContradictionBanner requires GET /phase1/report').toMatch(
    /@phase1_bp\.route\(["']\/phase1\/report["'],\s*methods=\[['"]GET['"]\]\)/
  )
  expect(metrics, 'AdminAnalyticsPage requires GET /metrics/platform-kpis').toMatch(
    /@metrics_bp\.route\(["']\/metrics\/platform-kpis["'],\s*methods=\[['"]GET['"]\]\)/
  )
  expect(metrics, 'platform-kpis must not use non-existent Assessment.updated_at').not.toMatch(
    /Assessment\.updated_at/
  )
})

// ── 104. P1-1: OnboardingPage must NOT call markOnboardingDone() before backend save ──
test('@guard OnboardingPage must not call markOnboardingDone() before backend POST (P1-1)', () => {
  const f = path.join(FE_SRC, 'pages/OnboardingPage.jsx')
  expect(fs.existsSync(f), 'pages/OnboardingPage.jsx must exist').toBeTruthy()
  const content = readFile(f)

  // P1-1: markOnboardingDone() must come AFTER the canonical intake call.
  // Check that markOnboardingDone appears after the fetch, not before it
  const fetchIdx = content.indexOf('/v1/onboarding/intake')
  const markIdx  = content.lastIndexOf('markOnboardingDone()')
  expect(fetchIdx, "OnboardingPage must call /api/v1/onboarding/intake before markOnboardingDone()").toBeGreaterThan(-1)
  expect(markIdx, "OnboardingPage must call markOnboardingDone()").toBeGreaterThan(-1)
  expect(markIdx, "markOnboardingDone() must come AFTER the intake POST (not before)").toBeGreaterThan(fetchIdx)

  // P1-1: backend failure must be blocking — should NOT navigate on fetch failure
  // Check for error state handling (not silent catch)
  expect(content, "must show error when backend save fails (setSaveError or similar)").toMatch(
    /setSaveError|setError|saveError/
  )
  // P1-1: must not silently ignore the POST (no empty catch blocks that continue)
  expect(content, "must not have empty catch that silently ignores backend failure").not.toMatch(
    /catch\s*\([^)]*\)\s*\{\s*\/\/ Silently ignore/
  )
})

// ── 105. P1-1: LoginPage must check backend before allowing localStorage bypass ────────
test('@guard LoginPage must verify backend onboarding state, not use localStorage-only bypass (P1-1)', () => {
  const f = path.join(FE_SRC, 'pages/LoginPage.jsx')
  expect(fs.existsSync(f), 'pages/LoginPage.jsx must exist').toBeTruthy()
  const content = readFile(f)

  // P1-1: must check /v1/onboarding/state (canonical backend truth)
  expect(content, "LoginPage must check /v1/onboarding/state from backend").toMatch(
    /\/v1\/onboarding\/state/
  )
  // P1-1: isOnboardingDone() must NOT be used as the primary gate (only as fallback)
  // It must appear after the backend check, not before it as the first guard
  const onbStateIdx = content.indexOf('/v1/onboarding/state')
  const isOnbDoneIdx = content.indexOf('if (isOnboardingDone())')
  // If isOnboardingDone() is used as primary guard (appears before backend check), it's a bug
  expect(
    isOnbDoneIdx === -1 || onbStateIdx < isOnbDoneIdx || isOnbDoneIdx === -1,
    "isOnboardingDone() localStorage check must not be the primary gate — backend must be checked first"
  ).toBeTruthy()
})

// ── 106. P0-2: phase1.py must not directly assign approval_status outside service ────────
test('@guard phase1.py must not directly assign approval_status (P0-2)', () => {
  const f = path.join(BE_SRC, 'routes/phase1.py')
  expect(fs.existsSync(f), 'routes/phase1.py must exist').toBeTruthy()
  const content = readFile(f)

  // P0-2: Direct status assignment bypasses the state machine audit trail
  const directAssignments = [...content.matchAll(/action\.approval_status\s*=\s*['"][A-Z_]+['"]/g)]
  expect(
    directAssignments.length,
    `P0-2: phase1.py must not directly assign action.approval_status. Found: ${directAssignments.map(m => m[0]).join(', ')}. Use UserActionService instead.`
  ).toBe(0)

  // P0-2: phase1.py action creation must use UserActionService
  expect(content, "phase1.py must use UserActionService for action creation").toMatch(
    /UserActionService/
  )
})

// ── 107. P0-4: action-lifecycle.spec.js must not use test.skip in Suite 4 core flow ──
test('@guard action-lifecycle.spec.js Suite 4 core flow must not use test.skip (P0-4)', () => {
  const f = path.join(__dirname, 'action-lifecycle.spec.js')
  expect(fs.existsSync(f), 'tests/action-lifecycle.spec.js must exist').toBeTruthy()
  const content = readFile(f)

  // P0-4: The core lifecycle loop test must not be skippable
  // Extract Suite 4 section and check for test.skip usage within it
  const suite4Match = content.match(/Suite 4.*?\/\/ ═{10,}/s)
  if (suite4Match) {
    expect(
      suite4Match[0],
      "Suite 4 core lifecycle loop must not use test.skip — use deterministic seed instead"
    ).not.toMatch(/test\.skip/)
  }

  // P0-4: Must have seed-action-lifecycle endpoint call
  expect(content, "must call seed-action-lifecycle endpoint for deterministic fixture").toMatch(
    /seed-action-lifecycle/
  )
})

// ── 108. P0-3: ActionCenterPage must reference execution_mode (honest execution) ────────
test('@guard ActionCenterPage.jsx must reference execution_mode and not show "Executed successfully" (P0-3)', () => {
  const f = path.join(FE_SRC, 'pages/ActionCenterPage.jsx')
  expect(fs.existsSync(f), 'pages/ActionCenterPage.jsx must exist').toBeTruthy()
  const content = readFile(f)

  // P0-3: UI must handle manual vs automatic execution differently
  expect(content, "ActionCenterPage must reference execution_mode").toMatch(/execution_mode/)

  // P0-3: Must NOT show misleading 'Executed successfully' fallback
  expect(content, "ActionCenterPage must not show 'Executed successfully' as fallback").not.toMatch(
    /['"]Executed successfully['"]/
  )

  // P0-3: Must have confirm-manual-execution endpoint call or reference
  expect(content, "ActionCenterPage must reference confirm-manual-execution endpoint").toMatch(
    /confirm-manual-execution/
  )
})

// ── 109. P1-3: ai_context_builder.py must use approval_status, not a.status ──────────
test('@guard ai_context_builder.py _get_action_history must use a.approval_status not a.status (P1-3)', () => {
  const f = path.join(BE_SRC, 'services/ai_context_builder.py')
  expect(fs.existsSync(f), 'services/ai_context_builder.py must exist').toBeTruthy()
  const content = readFile(f)

  // P1-3: UserAction uses approval_status, not status — must use correct field name
  // The _get_action_history method must not use 'a.status' (no such field)
  expect(content, "ai_context_builder must use a.approval_status not a.status").toMatch(
    /'status'\s*:\s*a\.approval_status/
  )
  // Must NOT use 'a.status' as a field access (would return None/error at runtime)
  expect(content, "must not use a.status (field does not exist on UserAction)").not.toMatch(
    /'status'\s*:\s*a\.status[^_]/
  )
})

// ── 110. P1-4: phase_gate_evaluator.py must use _error() on exception, not _open() ────
test('@guard phase_gate_evaluator.py must use _error() fail-safe on exceptions, not _open() (P1-4)', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  expect(fs.existsSync(f), 'services/phase_gate_evaluator.py must exist').toBeTruthy()
  const content = readFile(f)

  // P1-4: _error() helper must be defined
  expect(content, "must define _error() fail-safe helper").toMatch(/def _error\(/)

  // P1-4: _error must return blocked=True (safe default)
  expect(content, "_error() must return blocked=True").toMatch(
    /'blocked'\s*:\s*True/
  )

  // P1-4: No exception handler should return _open() (would unlock phases on errors)
  // Find all except blocks and verify none return _open()
  const exceptOpenMatches = [...content.matchAll(/except Exception[\s\S]{0,200}return _open\(\)/g)]
  expect(
    exceptOpenMatches.length,
    "P1-4: exception handlers must return _error(), not _open(). _open() on exception can accidentally validate phases."
  ).toBe(0)
})

// ── 111. P1-5: deliverables.py approve endpoint must require approval_confirmed ────────
test('@guard deliverables.py approve endpoint must require approval_confirmed in body (P1-5)', () => {
  const f = path.join(BE_SRC, 'routes/deliverables.py')
  expect(fs.existsSync(f), 'routes/deliverables.py must exist').toBeTruthy()
  const content = readFile(f)

  // P1-5: Must check approval_confirmed field explicitly
  expect(content, "approve endpoint must require approval_confirmed in request body").toMatch(
    /approval_confirmed/
  )
  // P1-5: Must reject if not confirmed (400 error)
  expect(content, "must return 400 if approval_confirmed is missing").toMatch(
    /approval_confirmed.*400|400.*approval_confirmed/s
  )
  // P1-5: Must store audit data
  expect(content, "must store approval audit data").toMatch(/approval_audit|audit_record/)
})

// ── 112. P1-1 complete: vos.py must declare v1_structural and all 13 record families ────
test('@guard vos.py summary must declare v1_structural version and all 13 record families (P1-1 complete)', () => {
  const f = path.join(BE_SRC, 'routes/vos.py')
  expect(fs.existsSync(f), 'routes/vos.py must exist').toBeTruthy()
  const content = readFile(f)

  // P1-1: version label upgraded from v0_partial to v1_structural once all 13 families have models + endpoints
  expect(content, "vos/summary must include version = v1_structural").toMatch(/v1_structural/)
  // P1-1: missing_record_types key must still exist (honest labeling) — list is now []
  expect(content, "vos/summary must declare missing_record_types").toMatch(/missing_record_types/)
  // P1-1: all 7 new record types must be in implemented_record_types
  expect(content, "implemented_record_types must include relationships").toMatch(/relationships/)
  expect(content, "implemented_record_types must include tasks").toMatch(/tasks/)
  expect(content, "implemented_record_types must include documents").toMatch(/documents/)
  expect(content, "implemented_record_types must include approvals").toMatch(/approvals/)
  expect(content, "implemented_record_types must include versions").toMatch(/versions/)
  expect(content, "implemented_record_types must include opportunities").toMatch(/opportunities/)
  expect(content, "opportunity pipeline endpoints must exist").toMatch(/list_opportunities/)
})

// ══════════════════════════════════════════════════════════════════════════════
// P1-1: Stronger guards that actually catch real product bugs
// ══════════════════════════════════════════════════════════════════════════════

// ── 113. Guard A — No legacy lifecycle statuses in live source ────────────────
test('@guard Guard-A: no REVIEWED or QUEUED status strings in live product routes/services (P1-1)', () => {
  // Scan live backend files (not migrations, not test fixtures, not comments)
  const routeFiles = collectFiles(path.join(BE_SRC, 'routes'), ['.py'])
  const serviceFiles = collectFiles(path.join(BE_SRC, 'services'), ['.py'])
  const allLive = [...routeFiles, ...serviceFiles]

  const violations = []
  for (const f of allLive) {
    const content = readFile(f)
    const lines = content.split('\n')
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i]
      // Skip pure comment lines, docstrings, and migration references
      const stripped = line.replace(/^\s*#.*$/, '').replace(/^\s*""".*$/, '').trim()
      if (!stripped) continue

      // Fail if code creates/transitions to REVIEWED or QUEUED as a new status
      // Allow: reading REVIEWED for legacy compat (e.g., 'REVIEWED' in filter for existing rows)
      if (/\.transition\s*\(\s*['"]REVIEWED['"]/.test(stripped)) {
        violations.push(`${path.basename(f)}:${i + 1}: action.transition('REVIEWED') creates legacy status — use APPROVED directly`)
      }
      if (/\.transition\s*\(\s*['"]QUEUED['"]/.test(stripped)) {
        violations.push(`${path.basename(f)}:${i + 1}: action.transition('QUEUED') creates legacy status — remove queue from MVP lifecycle`)
      }
      if (/approval_status\s*=\s*['"]REVIEWED['"]/.test(stripped)) {
        violations.push(`${path.basename(f)}:${i + 1}: Direct assignment approval_status='REVIEWED' — not allowed in new code`)
      }
      if (/approval_status\s*=\s*['"]QUEUED['"]/.test(stripped)) {
        violations.push(`${path.basename(f)}:${i + 1}: Direct assignment approval_status='QUEUED' — not allowed in new code`)
      }
    }
  }

  expect(
    violations.length,
    `Guard-A violations (legacy lifecycle in live source):\n${violations.join('\n')}`
  ).toBe(0)
})

// ── 114. Guard B — No direct route lifecycle mutation ────────────────────────
test('@guard Guard-B: backend routes must not directly mutate action lifecycle state (P1-1)', () => {
  const routeFiles = collectFiles(path.join(BE_SRC, 'routes'), ['.py'])

  // Files that ARE allowed to mutate directly (service + model)
  const ALLOWED_FILES = ['user_action.py', 'user_action_service.py', 'test_helpers.py']

  const violations = []
  for (const f of routeFiles) {
    if (ALLOWED_FILES.some(a => f.endsWith(a))) continue
    const content = readFile(f)
    const lines = content.split('\n')
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i]
      const stripped = line.replace(/^\s*#.*$/, '').trim()
      if (!stripped) continue

      // Catch direct lifecycle mutation patterns forbidden in routes
      if (/action\.approval_status\s*=\s*['"][A-Z_]+['"]/.test(stripped)) {
        violations.push(`${path.basename(f)}:${i + 1}: direct assignment action.approval_status = '...' not allowed in routes`)
      }
      if (/action\.executed_at\s*=/.test(stripped)) {
        violations.push(`${path.basename(f)}:${i + 1}: direct assignment action.executed_at not allowed in routes`)
      }
      // Note: action.result_data = is allowed in routes (it's output, not lifecycle state)
      // Note: action.transition(...) is allowed in routes/actions.py for now (refactor in S9)
    }
  }

  expect(
    violations.length,
    `Guard-B violations (direct route lifecycle mutation):\n${violations.join('\n')}`
  ).toBe(0)
})

// ── 115. Guard C — Route execute must delegate to service, not auto-execute manual types (P0-1/P0-2) ──
test('@guard Guard-C: execute_action route must delegate to service, not transition MANUAL actions to EXECUTED (P0-1/P0-2)', () => {
  const routeF = path.join(BE_SRC, 'routes/actions.py')
  expect(fs.existsSync(routeF), 'routes/actions.py must exist').toBeTruthy()
  const routeContent = readFile(routeF)

  // P0-1: Route must call prepare_execution service method (thin controller)
  expect(routeContent, "execute_action route must delegate to prepare_execution service").toMatch(
    /prepare_execution\s*\(/
  )
  // P0-1: Route must NOT directly transition to EXECUTING or EXECUTED
  expect(routeContent.replace(/[^\n]*#.*$/gm, ''), // strip comments
    "execute_action route must NOT call action.transition('EXECUTING') — that belongs in service"
  ).not.toMatch(/action\.transition\s*\(\s*['"]EXECUTING['"]/)
  expect(routeContent.replace(/[^\n]*#.*$/gm, ''),
    "execute_action route must NOT call action.transition('EXECUTED') — that belongs in service"
  ).not.toMatch(/action\.transition\s*\(\s*['"]EXECUTED['"]/)

  // P0-2: Service (not route) owns MANUAL_SEND_REQUIRED logic
  const serviceF = path.join(BE_SRC, 'services/user_action_service.py')
  expect(fs.existsSync(serviceF), 'services/user_action_service.py must exist').toBeTruthy()
  const serviceContent = readFile(serviceF)
  expect(serviceContent, "prepare_execution service must transition to MANUAL_SEND_REQUIRED for non-live types").toMatch(
    /MANUAL_SEND_REQUIRED/
  )
  const prepareStart = serviceContent.indexOf('    def prepare_execution')
  const prepareEnd = serviceContent.indexOf('\n    def ', prepareStart + 8)
  const prepareBlock = serviceContent.slice(
    prepareStart,
    prepareEnd === -1 ? serviceContent.length : prepareEnd,
  )
  expect(prepareBlock, 'live prepare_execution must notify the durable queue').toMatch(
    /_enqueue_live_action\s*\(/
  )
  expect(prepareBlock, 'live prepare_execution must return truthful pending state').toMatch(
    /['"]execution_pending['"]\s*:\s*True/
  )
  expect(prepareBlock, 'HTTP request must report provider was not contacted').toMatch(
    /['"]provider_contacted['"]\s*:\s*False/
  )
  expect(prepareBlock, 'prepare_execution must never invoke a live provider executor').not.toMatch(
    /_run_live_executor\s*\(/
  )
  expect(routeContent, 'execute route must map execution_pending to HTTP 202').toMatch(
    /status_code\s*=\s*202\s+if[\s\S]*execution_pending/
  )
  // confirm-manual-execution is the ONLY way to EXECUTED for manual actions
  expect(routeContent, "confirm-manual-execution endpoint must be the gate for MANUAL → EXECUTED").toMatch(
    /confirm-manual-execution/
  )
})

// ── 116. Guard D — LoginPage catch block must not fallback to localStorage ───
test('@guard Guard-D: LoginPage catch block must not call isOnboardingDone() after backend failure (P1-1 / P0-3)', () => {
  const f = path.join(FE_SRC, 'pages/LoginPage.jsx')
  expect(fs.existsSync(f), 'pages/LoginPage.jsx must exist').toBeTruthy()
  const content = readFile(f)

  // Find the catch block that handles /v1/onboarding/state failure
  // It must NOT call isOnboardingDone() inside the catch
  const catchBlock = content.match(/\/v1\/onboarding\/state[\s\S]{0,300}catch\s*\([^)]*\)\s*\{[\s\S]{0,400}?\}/)?.[0] || ''

  expect(
    catchBlock,
    "Guard-D: LoginPage catch block (after /v1/onboarding/state failure) must not call isOnboardingDone() — stale localStorage must not bypass onboarding"
  ).not.toMatch(/isOnboardingDone\(\)/)

  // Must set onboardingDone = false in the catch (safe default)
  expect(content, "catch block must set onboardingDone = false (safe default on backend failure)").toMatch(
    /catch.*[\s\S]{0,300}onboardingDone\s*=\s*false/
  )
})

// ── 117. Guard E — Deliverable approval FE must send approval_confirmed ──────
test('@guard Guard-E: VentureProfilePage approve call must include approval_confirmed: true (P1-1 / P0-4)', () => {
  const f = path.join(FE_SRC, 'pages/VentureProfilePage.jsx')
  expect(fs.existsSync(f), 'pages/VentureProfilePage.jsx must exist').toBeTruthy()
  const content = readFile(f)

  // Must call the approve endpoint
  expect(content, "must call /approve deliverable endpoint").toMatch(/\/approve/)
  // Must include approval_confirmed: true in the body
  expect(content, "approve call must include approval_confirmed: true").toMatch(
    /approval_confirmed\s*:\s*true/
  )
})

// ── 118. Guard F — Gate evaluation_error handled before form_complete ─────────
test('@guard Guard-F: VentureStateService must handle evaluation_error before form_complete logic (P1-1 / P0-5)', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  expect(fs.existsSync(f), 'services/venture_state_service.py must exist').toBeTruthy()
  const content = readFile(f)

  // evaluation_error must be checked
  expect(content, "must check verdict.get('evaluation_error')").toMatch(/evaluation_error/)

  // evaluation_error check must appear BEFORE form_complete status assignment (DRAFT_COMPLETE)
  const evalErrIdx = content.indexOf("evaluation_error")
  const draftCompleteIdx = content.indexOf("status = 'DRAFT_COMPLETE'")
  expect(evalErrIdx, "evaluation_error check must exist in venture_state_service.py").toBeGreaterThan(-1)
  expect(draftCompleteIdx, "DRAFT_COMPLETE assignment must exist").toBeGreaterThan(-1)
  expect(
    evalErrIdx,
    "Guard-F: evaluation_error must be handled BEFORE DRAFT_COMPLETE assignment — gate errors must not become DRAFT_COMPLETE"
  ).toBeLessThan(draftCompleteIdx)

  // Must set locked = True when evaluation_error
  expect(content, "evaluation_error must set locked = True").toMatch(
    /evaluation_error[\s\S]{0,200}locked\s*=\s*True/
  )
})

// ── 119. P1-3: VOS never claims full completion ───────────────────────────────
test('@guard Guard-G: VOS must be v1_structural (P1-1 done) and never claim v1_complete (P1-3)', () => {
  // Check vos.py summary endpoint
  const vosF = path.join(BE_SRC, 'routes/vos.py')
  expect(fs.existsSync(vosF), 'routes/vos.py must exist').toBeTruthy()
  const vosContent = readFile(vosF)

  // P1-1 done: version is v1_structural (all record types have model + endpoint)
  expect(vosContent, "VOS summary must declare v1_structural version (P1-1 complete)").toMatch(/v1_structural/)
  expect(vosContent, "VOS summary must declare missing_record_types").toMatch(/missing_record_types/)
  // Must NOT claim "full" VOS — write paths (P1-2) are still needed for v1_complete
  expect(vosContent, "VOS must not claim v1_complete or full VOS").not.toMatch(/v1_complete|full_vos|complete_vos/i)

  // Check FE does not display full VOS claim
  const feFiles = collectFiles(FE_SRC, ['.jsx', '.js'])
  const violations = []
  for (const f of feFiles) {
    const c = readFile(f)
    if (/Full Venture Operating System|VOS Complete|v1_complete/i.test(c)) {
      violations.push(path.basename(f))
    }
  }
  expect(
    violations.length,
    `Guard-G: Frontend must not claim full VOS. Files with violation: ${violations.join(', ')}`
  ).toBe(0)
})

// ══════════════════════════════════════════════════════════════════════════════
// P0-5: Stronger guards that catch the EXACT bugs from fixes.md v3 review
// ══════════════════════════════════════════════════════════════════════════════

// ── 120. P0-5 Guard H — Routes must not mutate UserAction lifecycle fields ────
test('@guard Guard-H: routes must not directly mutate UserAction lifecycle fields (P0-5/P0-1)', () => {
  const routeFiles = collectFiles(path.join(BE_SRC, 'routes'), ['.py'])
  // Files allowed to mutate directly (model, service, test helpers only)
  const ALLOWED = ['user_action.py', 'user_action_service.py', 'test_helpers.py']

  const FORBIDDEN_PATTERNS = [
    { re: /action\.transition\s*\(/, msg: 'action.transition( — must be in service, not route' },
    { re: /action\.result_data\s*=/, msg: 'action.result_data = — must be in service, not route' },
    { re: /action\.execution_finished_at\s*=/, msg: 'action.execution_finished_at = — must be in service' },
    { re: /action\.execution_started_at\s*=/, msg: 'action.execution_started_at = — must be in service' },
    { re: /action\.executor_type\s*=/, msg: 'action.executor_type = — must be in service' },
    { re: /action\.execution_is_mock\s*=/, msg: 'action.execution_is_mock = — must be in service' },
  ]

  const violations = []
  for (const f of routeFiles) {
    if (ALLOWED.some(a => f.endsWith(a))) continue
    const lines = readFile(f).split('\n')
    for (let i = 0; i < lines.length; i++) {
      const stripped = lines[i].replace(/^\s*#.*$/, '').trim()
      if (!stripped) continue
      for (const { re, msg } of FORBIDDEN_PATTERNS) {
        if (re.test(stripped)) {
          violations.push(`${path.basename(f)}:${i + 1}: ${msg}`)
        }
      }
    }
  }
  expect(
    violations.length,
    `Guard-H violations (route lifecycle mutation):\n${violations.join('\n')}`
  ).toBe(0)
})

// ── 121. P0-5 Guard I — action-lifecycle test must not accept EXECUTED for non-real execution ──
test('@guard Guard-I: action-lifecycle.spec.js must not accept EXECUTED for non-real execution (P0-5/P0-2)', () => {
  const f = path.join(PLAYWRIGHT_DIR, 'tests/action-lifecycle.spec.js')
  expect(fs.existsSync(f), 'action-lifecycle.spec.js must exist').toBeTruthy()
  const content = readFile(f)

  // The weak assertion that allows both MANUAL_SEND_REQUIRED and EXECUTED must not exist
  expect(
    content,
    "Guard-I: must NOT use toContain() check that accepts EXECUTED for non-real execution.\n" +
    "Replace with: expect(resultAction?.approval_status).toBe('MANUAL_SEND_REQUIRED')"
  ).not.toMatch(/\['MANUAL_SEND_REQUIRED',\s*'EXECUTED'\][\s\S]{0,80}toContain/)

  // The correct strict assertion must exist
  expect(
    content,
    "Guard-I: must have strict toBe('MANUAL_SEND_REQUIRED') assertion for execute result"
  ).toMatch(/toBe\s*\(\s*['"]MANUAL_SEND_REQUIRED['"]\s*\)/)

  // Manual confirmation required must be asserted
  expect(
    content,
    "Guard-I: must assert manual_confirmation_required === true in execute result"
  ).toMatch(/manual_confirmation_required.*true|toBe\s*\(\s*true\s*\)[\s\S]{0,200}manual_confirmation/)
})

// ── 122. P0-5 Guard J — smoke.spec.js deliverable approve must include confirmation body ──
test('@guard Guard-J: smoke.spec.js deliverable approve must send approval_confirmed body (P0-5/P0-3)', () => {
  const f = path.join(PLAYWRIGHT_DIR, 'tests/smoke.spec.js')
  expect(fs.existsSync(f), 'tests/smoke.spec.js must exist').toBeTruthy()
  const content = readFile(f)

  // Must NOT post approve without a data body
  // Bad: request.post(.../approve, { headers }) with no data
  const approveWithoutBody = /\.post\s*\([^)]*\/approve[^)]*\)\s*[^{]/.test(content)
  // Find all approve calls and check they have data
  const approveCallsRaw = content.split('\n')
  const violations = []
  for (let i = 0; i < approveCallsRaw.length; i++) {
    const line = approveCallsRaw[i]
    if (/\.post\(.*\/approve.*\{.*headers/.test(line) && !/data:/.test(line)) {
      // Check next 5 lines for data:
      const block = approveCallsRaw.slice(i, i + 8).join('\n')
      if (!/data\s*:/.test(block)) {
        violations.push(`smoke.spec.js:${i + 1}: approve call missing data body with approval_confirmed`)
      }
    }
  }
  expect(
    violations.length,
    `Guard-J violations:\n${violations.join('\n')}`
  ).toBe(0)

  // Must include approval_confirmed: true
  expect(content, "smoke.spec.js must send approval_confirmed: true in deliverable approve").toMatch(
    /approval_confirmed\s*:\s*true/
  )

  // Must include a negative test (missing body → 400)
  expect(content, "smoke.spec.js must test missing approval body returns 400").toMatch(
    /\.toBe\s*\(\s*400\s*\)/
  )
})

// ── 123. P0-5 Guard K — deliverables.py must read approval_note (not only legacy note) ──
test('@guard Guard-K: deliverables.py approve must read approval_note key from body (P0-5/P0-3)', () => {
  const f = path.join(BE_SRC, 'routes/deliverables.py')
  expect(fs.existsSync(f), 'routes/deliverables.py must exist').toBeTruthy()
  const content = readFile(f)

  // Must NOT store only data.get('note', '')  without also checking approval_note
  const onlyLegacyNote = /data\.get\s*\(\s*['"]note['"]\s*,\s*['"]['"]/.test(content) &&
    !/data\.get\s*\(\s*['"]approval_note['"]/.test(content)
  expect(
    onlyLegacyNote,
    "Guard-K: deliverables.py must read approval_note key.\n" +
    "Use: data.get('approval_note') or data.get('note') or ''"
  ).toBe(false)

  // Must explicitly read approval_note
  expect(content, "deliverables.py must call data.get('approval_note')").toMatch(
    /data\.get\s*\(\s*['"]approval_note['"]/
  )
})

// ── 124. P0-5 Guard L — mock execution cannot become EXECUTED without live guard ──
test('@guard Guard-L: mock execution must never auto-transition to EXECUTED (P0-5/P0-2)', () => {
  const serviceF = path.join(BE_SRC, 'services/user_action_service.py')
  expect(fs.existsSync(serviceF), 'user_action_service.py must exist').toBeTruthy()
  const content = readFile(serviceF)

  // If execution_is_mock appears near EXECUTED transition in prepare_execution, that's a bug.
  // Specifically: prepare_execution must NOT set execution_is_mock=True AND then transition EXECUTED
  const prepExecMatch = content.match(/def prepare_execution[\s\S]{0,3000}?def /)
  const prepExecBody = prepExecMatch ? prepExecMatch[0] : content

  // Should not have execution_is_mock = True near a transition to EXECUTED
  const mockAndExecuted = /execution_is_mock\s*=\s*True[\s\S]{0,300}transition\s*\(\s*['"]EXECUTED['"]/.test(prepExecBody)
  expect(
    mockAndExecuted,
    "Guard-L: prepare_execution must not set execution_is_mock=True and then transition to EXECUTED.\n" +
    "Mock execution → MANUAL_SEND_REQUIRED only. EXECUTED requires real integration or user confirmation."
  ).toBe(false)

  // LIVE_EXECUTABLE_TYPES must be empty (or at least not include SEND_VALIDATION_OUTREACH / VALIDATE_PHASE)
  const modelF = path.join(BE_SRC, 'models/user_action.py')
  expect(fs.existsSync(modelF), 'models/user_action.py must exist').toBeTruthy()
  const modelContent = readFile(modelF)

  expect(
    modelContent,
    "Guard-L: LIVE_EXECUTABLE_TYPES must not include SEND_VALIDATION_OUTREACH (mock executor)"
  ).not.toMatch(/LIVE_EXECUTABLE_TYPES\s*=\s*\{[^}]*SEND_VALIDATION_OUTREACH/)

  expect(
    modelContent,
    "Guard-L: LIVE_EXECUTABLE_TYPES must not include VALIDATE_PHASE (mock executor)"
  ).not.toMatch(/LIVE_EXECUTABLE_TYPES\s*=\s*\{[^}]*VALIDATE_PHASE/)
})

// ── 125. P0-4 Guard M — no live code may transition to legacy statuses ──────
test('@guard Guard-M: no route or service may transition action to REVIEWED, QUEUED, or EXPIRED (P0-4)', () => {
  const routeDir  = path.join(BE_SRC, 'routes')
  const svcDir    = path.join(BE_SRC, 'services')
  const forbidden = [
    /transition\(['"]REVIEWED['"]/,
    /transition\(['"]QUEUED['"]/,
    /transition\(['"]EXPIRED['"]/,
    /approval_status\s*=\s*['"]REVIEWED['"]/,
    /approval_status\s*=\s*['"]QUEUED['"]/,
    /approval_status\s*=\s*['"]EXPIRED['"]/,
  ]
  for (const dir of [routeDir, svcDir]) {
    if (!fs.existsSync(dir)) continue
    for (const f of fs.readdirSync(dir).filter(n => n.endsWith('.py'))) {
      const content = readFile(path.join(dir, f))
      for (const re of forbidden) {
        expect(
          content,
          `Guard-M: ${f} must not transition to legacy status (${re.source})`
        ).not.toMatch(re)
      }
    }
  }
})

// ── 126. P0-4 Guard N — ActionCenterPage must not mix legacy statuses into main STATUS_META ──
test('@guard Guard-N: ActionCenterPage main STATUS_META must not contain REVIEWED, QUEUED, or EXPIRED (P0-4)', () => {
  const fe = path.join(FE_SRC, 'pages/ActionCenterPage.jsx')
  expect(fs.existsSync(fe), 'ActionCenterPage.jsx must exist').toBeTruthy()
  const content = readFile(fe)

  // STATUS_META block should not contain legacy keys — they must be in LEGACY_STATUS_META
  const statusMetaMatch = content.match(/const STATUS_META\s*=\s*\{([\s\S]*?)\n\}/)
  expect(statusMetaMatch, 'Guard-N: STATUS_META block must be findable').toBeTruthy()
  const statusMetaBlock = statusMetaMatch ? statusMetaMatch[1] : ''

  expect(
    statusMetaBlock,
    'Guard-N: STATUS_META must not contain REVIEWED (must be in LEGACY_STATUS_META)'
  ).not.toMatch(/REVIEWED\s*:/)

  expect(
    statusMetaBlock,
    'Guard-N: STATUS_META must not contain QUEUED (must be in LEGACY_STATUS_META)'
  ).not.toMatch(/QUEUED\s*:/)

  expect(
    statusMetaBlock,
    'Guard-N: STATUS_META must not contain EXPIRED (must be in LEGACY_STATUS_META)'
  ).not.toMatch(/EXPIRED\s*:/)

  // LEGACY_STATUS_META must exist
  expect(
    content,
    'Guard-N: LEGACY_STATUS_META must be defined to render legacy DB rows'
  ).toMatch(/const LEGACY_STATUS_META/)
})

// ── 127. P1-1 Guard O — LoginPage catch block must not fall back to localStorage ──────────
test('@guard Guard-O: LoginPage backend-failure catch must set onboardingDone=false, not localStorage (P1-1)', () => {
  const fe = path.join(FE_SRC, 'pages/LoginPage.jsx')
  expect(fs.existsSync(fe), 'LoginPage.jsx must exist').toBeTruthy()
  const content = readFile(fe)

  // Guard: catch block must explicitly set onboardingDone = false (safe default)
  expect(
    content,
    'Guard-O: catch block after /v1/onboarding/state must set onboardingDone = false'
  ).toMatch(/catch\s*\([^)]*\)\s*\{[^}]*onboardingDone\s*=\s*false/)

  // Guard: catch block must NOT call isOnboardingDone() as a fallback
  // localStorage bypass in the catch path is the exact regression we prevent
  const catchBlocks = [...content.matchAll(/catch\s*\([^)]*\)\s*\{([\s\S]*?)\}/g)]
  for (const match of catchBlocks) {
    const catchBody = match[1] || ''
    expect(
      catchBody,
      'Guard-O: catch block must not call isOnboardingDone() as localStorage fallback'
    ).not.toMatch(/isOnboardingDone\s*\(/)
  }
})

// ── 128. P1-1 Guard P — markOnboardingDone must only be called after backend confirms ────
test('@guard Guard-P: markOnboardingDone must only be called after successful backend call in LoginPage (P1-1)', () => {
  const fe = path.join(FE_SRC, 'pages/LoginPage.jsx')
  expect(fs.existsSync(fe), 'LoginPage.jsx must exist').toBeTruthy()
  const content = readFile(fe)

  // markOnboardingDone() must only appear in the success branch (after backend call)
  // It must NEVER appear inside a catch block
  const catchBlocks = [...content.matchAll(/catch\s*\([^)]*\)\s*\{([\s\S]*?)\}/g)]
  for (const match of catchBlocks) {
    const catchBody = match[1] || ''
    expect(
      catchBody,
      'Guard-P: markOnboardingDone must not be called in catch block (only call after backend confirms)'
    ).not.toMatch(/markOnboardingDone\s*\(/)
  }

  // markOnboardingDone must only follow a backend response check
  // Verify it appears after the /v1/onboarding/state or /v1/venture/state call
  expect(
    content,
    'Guard-P: markOnboardingDone must exist in LoginPage (must cache after backend confirms)'
  ).toMatch(/markOnboardingDone\s*\(/)
})

// ────────────────────────────────────────────────────────────────────────────
// Phase Lock Enforcement Guards (lock.md P0 — Guards Q through V)
// ────────────────────────────────────────────────────────────────────────────

// ── 129. Guard-Q: App.jsx must import isPhaseAccessible from phaseAccess.js ─────
test('@guard Guard-Q: App.jsx must import isPhaseAccessible from phaseAccess.js (lock.md P0)', () => {
  const fe = path.join(FE_SRC, 'App.jsx')
  expect(fs.existsSync(fe), 'App.jsx must exist').toBeTruthy()
  const content = readFile(fe)

  expect(
    content,
    'Guard-Q: App.jsx must import isPhaseAccessible from ./lib/phaseAccess.js'
  ).toMatch(/import\s*\{[^}]*isPhaseAccessible[^}]*\}\s*from\s*['"][^'"]*phaseAccess/)

  // The phaseAccess.js file itself must exist
  const lib = path.join(FE_SRC, 'lib/phaseAccess.js')
  expect(fs.existsSync(lib), 'Guard-Q: lib/phaseAccess.js must exist').toBeTruthy()
})

// ── 130. Guard-R: handlePhaseSelect must call isPhaseAccessible before setSelectedPhase ──
test('@guard Guard-R: URL selection is access-checked before mounting, including live revocation (lock.md P0)', () => {
  const fe = path.join(FE_SRC, 'App.jsx')
  const content = readFile(fe)

  // Extract the handlePhaseSelect function body
  const match = content.match(/const handlePhaseSelect\s*=\s*\([^)]*\)\s*=>\s*\{([\s\S]*?)\n\s*\}/)
  expect(
    match,
    'Guard-R: handlePhaseSelect function must exist in App.jsx'
  ).toBeTruthy()

  const body = match ? match[1] : ''
  expect(body).toContain('navigate(path)')
  expect(body).not.toMatch(/openPhase|setSelectedPhase/)
  expect(content).toMatch(/if \(!gatesLoaded\) return;[\s\S]{0,150}if \(isPhaseAccessible\(phaseGates, pendingRequestedPhaseId, gatesLoaded\)\) \{\s*openPhase\(pendingRequestedPhaseId\);\s*\} else \{\s*setBlockedPhaseId\(pendingRequestedPhaseId\)/)
  expect(content).toMatch(/const liveRevokedPhaseId = selectedPhase\s*&& !isPhaseAccessible\(phaseGates, selectedPhase, gatesLoaded\)/)
  expect(content).toContain('const activeBlockedPhaseId = blockedPhaseId || liveRevokedPhaseId')
})

// ── 131. Guard-S: URL slug init must use pendingRequestedPhaseId, not direct setSelectedPhase ──
test('@guard Guard-S: URL slug init must use setPendingRequestedPhaseId, not direct setSelectedPhase (lock.md P0)', () => {
  const fe = path.join(FE_SRC, 'App.jsx')
  const content = readFile(fe)

  // The init effect must call setPendingRequestedPhaseId, not setSelectedPhase(slugPhaseId)
  expect(
    content,
    'Guard-S: App.jsx must use setPendingRequestedPhaseId for slug-to-phase resolution'
  ).toMatch(/setPendingRequestedPhaseId\s*\(/)

  // The direct pattern setSelectedPhase(slugPhaseId) without guard must not exist in init
  // We check the init useEffect: it must NOT call setSelectedPhase or updatePhase directly with slugPhaseId
  const directSlugPattern = /if\s*\(\s*slugPhaseId\s*\)[\s\S]{0,60}(setSelectedPhase|updatePhase)\s*\(\s*slugPhaseId/
  expect(
    content,
    'Guard-S: URL slug init must NOT directly call setSelectedPhase(slugPhaseId) without gate check'
  ).not.toMatch(directSlugPattern)
})

// ── 132. Guard-T: Query param init must use pendingRequestedPhaseId pattern ─────
test('@guard Guard-T: query param init must use setPendingRequestedPhaseId, not direct navigation (lock.md P0)', () => {
  const fe = path.join(FE_SRC, 'App.jsx')
  const content = readFile(fe)

  // Query param parsing should lead to setPendingRequestedPhaseId (not openPhase/setSelectedPhase directly)
  // Verify: PHASE_NUMBER_TO_ID is imported (required for query param → phaseId mapping)
  expect(
    content,
    'Guard-T: App.jsx must import PHASE_NUMBER_TO_ID from phaseAccess.js for query param support'
  ).toMatch(/PHASE_NUMBER_TO_ID/)

  // The resolution of pendingRequestedPhaseId must check isPhaseAccessible
  const resolveBlock = content.match(/pendingRequestedPhaseId[\s\S]{0,800}setPendingRequestedPhaseId\s*\(\s*null\s*\)/)
  expect(
    resolveBlock,
    'Guard-T: pending phase resolution effect must exist and clear pendingRequestedPhaseId'
  ).toBeTruthy()

  const resolveText = resolveBlock ? resolveBlock[0] : ''
  expect(
    resolveText,
    'Guard-T: pending phase resolution must call isPhaseAccessible before openPhase'
  ).toMatch(/isPhaseAccessible\s*\(/)
})

// ── 133. Guard-U: blockedPhaseId render block must exist in App.jsx ──────────
test('@guard Guard-U: App.jsx must render PhaseGate when blockedPhaseId is set (lock.md P0)', () => {
  const fe = path.join(FE_SRC, 'App.jsx')
  const content = readFile(fe)

  // blockedPhaseId state must exist
  expect(
    content,
    'Guard-U: App.jsx must declare blockedPhaseId state'
  ).toMatch(/\bblockedPhaseId\b/)

  // PhaseGate must be imported
  expect(
    content,
    'Guard-U: App.jsx must import PhaseGate component'
  ).toMatch(/import\s+PhaseGate\s+from/)

  // PhaseGate must be rendered for either an explicit block or a live gate revocation.
  expect(
    content,
    'Guard-U: App.jsx must render <PhaseGate ... when activeBlockedPhaseId is truthy'
  ).toMatch(/if\s*\(\s*activeBlockedPhaseId\s*\)[\s\S]{0,240}<PhaseGate/)
})

// ── 134. Guard-V: Backend phase submit routes must call require_phase_unlocked ──
test('@guard Guard-V: backend phase2-7 submit routes must call require_phase_unlocked (lock.md P0)', () => {
  const phaseRoutes = [
    { file: 'routes/phase2.py', phaseId: 'idea_discovery' },
    { file: 'routes/phase3.py', phaseId: 'market_research' },
    { file: 'routes/phase4.py', phaseId: 'business_pillars' },
    { file: 'routes/phase5.py', phaseId: 'product_concept_testing' },
    { file: 'routes/phase6.py', phaseId: 'business_development' },
    { file: 'routes/phase7.py', phaseId: 'business_prototype_testing' },
  ]

  for (const { file, phaseId } of phaseRoutes) {
    const fullPath = path.join(BE_SRC, file)
    expect(fs.existsSync(fullPath), `Guard-V: ${file} must exist`).toBeTruthy()
    const content = readFile(fullPath)

    expect(
      content,
      `Guard-V: ${file} must import require_phase_unlocked`
    ).toMatch(/from\s+src\.utils\.phase_access\s+import\s+require_phase_unlocked/)

    expect(
      content,
      `Guard-V: ${file} must call require_phase_unlocked with '${phaseId}'`
    ).toMatch(new RegExp(`require_phase_unlocked\\s*\\([^,]+,\\s*['"]${phaseId}['"]`))
  }

  // The utility file itself must exist
  const utilPath = path.join(BE_SRC, 'utils/phase_access.py')
  expect(fs.existsSync(utilPath), 'Guard-V: src/utils/phase_access.py must exist').toBeTruthy()
  const utilContent = readFile(utilPath)
  expect(
    utilContent,
    'Guard-V: phase_access.py must define require_phase_unlocked'
  ).toMatch(/def\s+require_phase_unlocked\s*\(/)
})

// ── 135. Guard-W: mind_map_service must map action lifecycle status to canonical node status ──
test('@guard Guard-W: mind_map_service must use _action_to_node_status mapping (fixes.md P0-1)', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  expect(fs.existsSync(f), 'mind_map_service.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(
    content,
    'Guard-W: mind_map_service must define ACTION_STATUS_TO_NODE_STATUS mapping dict'
  ).toMatch(/_ACTION_STATUS_TO_NODE_STATUS/)

  expect(
    content,
    'Guard-W: mind_map_service must define _action_to_node_status helper function'
  ).toMatch(/_action_to_node_status/)

  expect(
    content,
    'Guard-W: MANUAL_SEND_REQUIRED must map to VALIDATING (not leaking as node status)'
  ).toMatch(/['"]MANUAL_SEND_REQUIRED['"]\s*:\s*['"]VALIDATING['"]/)

  expect(
    content,
    'Guard-W: OUTCOME_RECORDED must map to VALIDATED'
  ).toMatch(/['"]OUTCOME_RECORDED['"]\s*:\s*['"]VALIDATED['"]/)
})

// ── 136. Guard-X: mind_map_service ACTION nodes must NOT use action.approval_status directly ──
test('@guard Guard-X: mind_map_service ACTION nodes must NOT expose raw approval_status as node status (fixes.md P0-1)', () => {
  const f = path.join(BE_SRC, 'services/mind_map_service.py')
  expect(fs.existsSync(f), 'mind_map_service.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(
    content,
    'Guard-X: ACTION node status must NOT be set directly to action.approval_status'
  ).not.toMatch(/'status'\s*:\s*action\.approval_status/)
})

// ── 137. Guard-Y: confirm_manual_execution must reject APPROVED (no bypass) ──────────────
test('@guard Guard-Y: confirm_manual_execution must only accept MANUAL_SEND_REQUIRED (fixes.md P0-4)', () => {
  const f = path.join(BE_SRC, 'services/user_action_service.py')
  expect(fs.existsSync(f), 'user_action_service.py must exist').toBeTruthy()
  const content = readFile(f)

  // Must NOT allow APPROVED in the guard check
  expect(
    content,
    'Guard-Y: confirm_manual_execution must NOT accept APPROVED status'
  ).not.toMatch(/['"]MANUAL_SEND_REQUIRED['"],\s*['"]APPROVED['"]|['"]APPROVED['"],\s*['"]MANUAL_SEND_REQUIRED['"]/)

  // Must check for MANUAL_SEND_REQUIRED only
  expect(
    content,
    'Guard-Y: confirm_manual_execution must guard with approval_status != MANUAL_SEND_REQUIRED'
  ).toMatch(/approval_status\s*!=\s*['"]MANUAL_SEND_REQUIRED['"]/)
})

// ── 138. Guard-Z: Phase 1 active flow must use canonical /phase1/submit ─────
test('@guard Guard-Z: App.jsx must render Phase1Form for active Phase 1 (lock.md regression)', () => {
  const fe = path.join(FE_SRC, 'App.jsx')
  expect(fs.existsSync(fe), 'App.jsx must exist').toBeTruthy()
  const content = readFile(fe)

  expect(
    content,
    'Guard-Z: App.jsx must lazy import Phase1Form so Phase 1 creates FounderReadinessProfile'
  ).toMatch(/const\s+Phase1Form\s*=\s*React\.lazy\s*\(/)

  const phase1Block = content.match(/id:\s*['"]self_discovery['"][\s\S]{0,500}/)
  expect(phase1Block, 'Guard-Z: self_discovery phase config must be findable').toBeTruthy()

  expect(
    phase1Block ? phase1Block[0] : '',
    'Guard-Z: self_discovery component must be Phase1Form, not legacy SelfDiscoveryAssessment'
  ).toMatch(/component:\s*Phase1Form/)

  expect(
    content,
    'Guard-Z: App.jsx must not lazy import legacy SelfDiscoveryAssessment as the live Phase 1 flow'
  ).not.toMatch(/const\s+SelfDiscoveryAssessment\s*=\s*React\.lazy/)
})

// ── 139. Guard-AA: Legacy Phase 1 sync must create valid FounderReadinessProfile ──
test('@guard Guard-AA: artifact sync must not synthesize a legacy Phase 1 profile', () => {
  const f = path.join(BE_SRC, 'services/assessment_to_canonical_artifact_sync.py')
  expect(fs.existsSync(f), 'assessment_to_canonical_artifact_sync.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'legacy assessment responses must not create a Phase 1 profile')
    .not.toMatch(/FounderReadinessProfile\.create_latest/)
  expect(content, 'sync must report that canonical Phase 1 submission is required')
    .toContain('canonical_phase1_submit_required')
  expect(content, 'sync may only expose an already-current canonical profile')
    .toMatch(/FounderReadinessProfile\.query\.filter_by\([\s\S]*?is_latest=True/)
})

// ── 140. Guard-AB: ecosystem-source-of-truth.spec.js must NOT read sessionStorage for auth ──
test('@guard Guard-AB: ecosystem-source-of-truth.spec.js must use headersFor() not sessionStorage read (next_to_do N0-1)', () => {
  const f = path.join(PLAYWRIGHT_DIR, 'tests/ecosystem-source-of-truth.spec.js')
  expect(fs.existsSync(f), 'ecosystem-source-of-truth.spec.js must exist').toBeTruthy()
  const content = readFile(f)

  // Must define headersFor() or use _currentToken pattern
  expect(
    content,
    'Guard-AB: must define headersFor() helper for direct token auth'
  ).toMatch(/function headersFor\s*\(/)

  // Must NOT read auth token from sessionStorage
  expect(
    content,
    'Guard-AB: authHeaders must NOT call page.evaluate/sessionStorage for the token'
  ).not.toMatch(/sessionStorage\.getItem\s*\(\s*['"]changepreneurship_session_token['"]\s*\)/)

  // API auth must default to the demo token and must not use mutable UI token
  // state as a fallback. UI token tracking is allowed only for diagnostics.
  expect(
    content,
    'Guard-AB: headersFor must default to _demoToken'
  ).toMatch(/function headersFor\s*\(\s*token\s*=\s*_demoToken\s*\)/)
  expect(
    content,
    'Guard-AB: API auth must not use legacy _currentToken fallback'
  ).not.toMatch(/_currentToken/)
})

// ── 141. Guard-AC: action-lifecycle.spec.js must NOT read sessionStorage for auth ──
test('@guard Guard-AC: action-lifecycle.spec.js must use headersFor() not sessionStorage read (next_to_do N0-1)', () => {
  const f = path.join(PLAYWRIGHT_DIR, 'tests/action-lifecycle.spec.js')
  expect(fs.existsSync(f), 'action-lifecycle.spec.js must exist').toBeTruthy()
  const content = readFile(f)

  // Must define headersFor() for direct token auth
  expect(
    content,
    'Guard-AC: must define headersFor() helper for direct token auth'
  ).toMatch(/function headersFor\s*\(/)

  // Must NOT read auth token from sessionStorage in any helper
  expect(
    content,
    'Guard-AC: authHeaders/apiGet/apiPost must NOT call page.evaluate/sessionStorage for the token'
  ).not.toMatch(/sessionStorage\.getItem\s*\(\s*['"]changepreneurship_session_token['"]\s*\)/)

  // apiGet must use headersFor(), not await authHeaders(page)
  expect(
    content,
    'Guard-AC: apiGet must use headersFor() directly, not await authHeaders(page)'
  ).toMatch(/headers:\s*headersFor\s*\(\s*\)/)

  // authHeaders must be synchronous (function, not async function)
  expect(
    content,
    'Guard-AC: authHeaders must be synchronous (not async) — no sessionStorage read needed'
  ).toMatch(/^function authHeaders/m)
})

// ── 142. Guard-AD: platform-source-of-truth.spec.js must NOT read sessionStorage for auth ──
test('@guard Guard-AD: platform-source-of-truth.spec.js must use headersFor() not sessionStorage read (next_to_do N0-2)', () => {
  const f = path.join(PLAYWRIGHT_DIR, 'tests/platform-source-of-truth.spec.js')
  expect(fs.existsSync(f), 'platform-source-of-truth.spec.js must exist').toBeTruthy()
  const content = readFile(f)

  // Must define headersFor() for direct token auth
  expect(
    content,
    'Guard-AD: must define headersFor() helper for direct token auth'
  ).toMatch(/function headersFor\s*\(/)

  // Must NOT read auth token from sessionStorage in any helper
  expect(
    content,
    'Guard-AD: authHeaders/apiGet must NOT call page.evaluate/sessionStorage for the token'
  ).not.toMatch(/sessionStorage\.getItem\s*\(\s*['"]changepreneurship_session_token['"]\s*\)/)

  // apiGet must use headersFor(), not await authHeaders(page)
  expect(
    content,
    'Guard-AD: apiGet must use headersFor() directly, not await authHeaders(page)'
  ).toMatch(/headers:\s*headersFor\s*\(/)

  // authHeaders must be synchronous (function, not async function)
  expect(
    content,
    'Guard-AD: authHeaders must be synchronous (not async) — no sessionStorage read needed'
  ).toMatch(/^function authHeaders/m)
})

// ── 143. Guard-AE: ActionExecutionPolicyService must exist and not raise on missing connection ──
test('@guard Guard-AE: action_execution_policy.py must exist with evaluate() and _find_best_connection() (P2-1)', () => {
  const f = path.join(BE_SRC, 'services/action_execution_policy.py')
  expect(fs.existsSync(f), 'services/action_execution_policy.py must exist').toBeTruthy()
  const content = readFile(f)

  // Must define the service class
  expect(content, 'must define ActionExecutionPolicyService class').toMatch(/class ActionExecutionPolicyService/)

  // Must have evaluate() method
  expect(content, 'must define evaluate() method').toMatch(/def evaluate\s*\(/)

  // Must have _find_best_connection() helper
  expect(content, 'must define _find_best_connection() helper').toMatch(/def _find_best_connection\s*\(/)

  // Must return a dict with execution_mode key
  expect(content, 'evaluate() must return execution_mode').toMatch(/execution_mode/)

  // Must handle the case where connection is None (missing_connection)
  expect(content, 'must handle missing connection').toMatch(/missing_connection/)

  // Must check can_execute_live
  expect(content, 'must check for can_execute_live').toMatch(/can_execute_live/)
})

// ── 144. Guard-AF: prepare_execution must embed execution_policy in response (P2-1) ──
test('@guard Guard-AF: user_action_service.py prepare_execution must include execution_policy in response (P2-1)', () => {
  const f = path.join(BE_SRC, 'services/user_action_service.py')
  expect(fs.existsSync(f), 'user_action_service.py must exist').toBeTruthy()
  const content = readFile(f)

  // prepare_execution must import ActionExecutionPolicyService
  expect(content, 'prepare_execution must import ActionExecutionPolicyService').toMatch(
    /ActionExecutionPolicyService/
  )

  // prepare_execution must include execution_policy in the return dict
  expect(content, 'prepare_execution must return execution_policy key').toMatch(
    /['"]execution_policy['"]\s*:\s*policy/
  )

  // The policy call must be non-blocking (wrapped in try/except)
  expect(content, 'policy evaluation must be wrapped in try/except').toMatch(
    /try:[\s\S]{0,200}ActionExecutionPolicyService\(\)\.evaluate/
  )
})

// ── 145. Guard-AG: ActionExecutionPolicyService must never add types to LIVE_EXECUTABLE_TYPES (P2-1) ──
test('@guard Guard-AG: action_execution_policy.py must NOT add types to LIVE_EXECUTABLE_TYPES (P2-1)', () => {
  const f = path.join(BE_SRC, 'services/action_execution_policy.py')
  expect(fs.existsSync(f), 'services/action_execution_policy.py must exist').toBeTruthy()
  const content = readFile(f)

  // Must NOT modify LIVE_EXECUTABLE_TYPES
  expect(content, 'policy service must not add to LIVE_EXECUTABLE_TYPES').not.toMatch(
    /LIVE_EXECUTABLE_TYPES\s*\.\s*add\s*\(/
  )
  expect(content, 'policy service must not reassign LIVE_EXECUTABLE_TYPES').not.toMatch(
    /LIVE_EXECUTABLE_TYPES\s*=/
  )
})

// ── 146. Guard-AH: SandboxWebhookExecutor must exist with idempotency check (P2-2) ──
test('@guard Guard-AH: sandbox_webhook_executor.py must exist with idempotency + all P2-2 fields (P2-2)', () => {
  const f = path.join(BE_SRC, 'services/sandbox_webhook_executor.py')
  expect(fs.existsSync(f), 'services/sandbox_webhook_executor.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'must define SandboxWebhookExecutor').toMatch(/class SandboxWebhookExecutor/)
  expect(content, 'must store connection_id').toMatch(/connection_id/)
  expect(content, 'must set execution_mode = LIVE_EXTERNAL_SEND').toMatch(/LIVE_EXTERNAL_SEND/)
  expect(content, 'must store content_hash').toMatch(/content_hash/)
  expect(content, 'must store external_request_id').toMatch(/external_request_id/)
  expect(content, 'must store external_receipt_id').toMatch(/external_receipt_id/)
  expect(content, 'must store execution_started_at').toMatch(/execution_started_at/)
  expect(content, 'must store approval_id').toMatch(/approval_id/)
  expect(content, 'must store result_summary').toMatch(/result_summary/)
  expect(content, 'must have idempotency check').toMatch(/already executed|Cannot execute twice|existing/)
  expect(content, 'live execution must set manual_confirmation_required=False').toMatch(
    /manual_confirmation_required.*False/
  )
})

// ── 147. Guard-AI: SandboxExecutionLog model must exist with required columns (P2-2) ──
test('@guard Guard-AI: sandbox_execution_log.py model must exist with all P2-2 audit columns (P2-2)', () => {
  const f = path.join(BE_SRC, 'models/sandbox_execution_log.py')
  expect(fs.existsSync(f), 'models/sandbox_execution_log.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'must define SandboxExecutionLog').toMatch(/class SandboxExecutionLog/)
  expect(content, 'must have connection_id column').toMatch(/connection_id/)
  expect(content, 'must have executor_type column').toMatch(/executor_type/)
  expect(content, 'must have execution_mode column').toMatch(/execution_mode/)
  expect(content, 'must have content_hash column').toMatch(/content_hash/)
  expect(content, 'must have external_request_id column').toMatch(/external_request_id/)
  expect(content, 'must have external_receipt_id column').toMatch(/external_receipt_id/)
  expect(content, 'must have approval_id column').toMatch(/approval_id/)
  expect(content, 'must have result_summary column').toMatch(/result_summary/)
  expect(content, 'must have status column').toMatch(/status/)
})

// ── 148. Guard-AJ: SANDBOX_OUTREACH must only be in LIVE_EXECUTABLE_TYPES when env enabled (P2-2) ──
test('@guard Guard-AJ: SANDBOX_OUTREACH must only enter LIVE_EXECUTABLE_TYPES via env guard (P2-2)', () => {
  const f = path.join(BE_SRC, 'models/user_action.py')
  expect(fs.existsSync(f), 'models/user_action.py must exist').toBeTruthy()
  const content = readFile(f)

  // LIVE_EXECUTABLE_TYPES must start as empty set (not pre-populated)
  expect(
    content,
    'LIVE_EXECUTABLE_TYPES must start as empty set()'
  ).toMatch(/LIVE_EXECUTABLE_TYPES\s*(?::\s*set\[str\])?\s*=\s*set\(\)/)

  // SANDBOX_OUTREACH must be inside an env-gated block (getenv must appear before SANDBOX_OUTREACH)
  const getenvIdx = content.indexOf('getenv')
  const sandboxIdx = content.indexOf("'SANDBOX_OUTREACH'")
  expect(getenvIdx, 'getenv must appear before SANDBOX_OUTREACH assignment').toBeGreaterThan(-1)
  expect(sandboxIdx, 'SANDBOX_OUTREACH must be present').toBeGreaterThan(-1)
  expect(
    getenvIdx < sandboxIdx,
    'SANDBOX_OUTREACH must appear after getenv guard (env-gated)'
  ).toBe(true)

  // _run_live_executor must route SANDBOX_OUTREACH to SandboxWebhookExecutor
  const svcF = path.join(BE_SRC, 'services/user_action_service.py')
  const svcContent = readFile(svcF)
  expect(svcContent, '_run_live_executor must handle SANDBOX_OUTREACH').toMatch(
    /SANDBOX_OUTREACH[\s\S]{0,300}SandboxWebhookExecutor|SandboxWebhookExecutor[\s\S]{0,300}SANDBOX_OUTREACH/
  )
})

// ── 149. Guard-AK: venture_cockpit_service.py must exist with all P3-1 required fields (P3-1) ──
test('@guard Guard-AK: venture_cockpit_service.py must exist and return all P3-1 cockpit fields (P3-1)', () => {
  const f = path.join(BE_SRC, 'services/venture_cockpit_service.py')
  expect(fs.existsSync(f), 'services/venture_cockpit_service.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'must define VentureCockpitService').toMatch(/class VentureCockpitService/)
  expect(content, 'must have build() method').toMatch(/def build\s*\(/)
  expect(content, 'must use VentureStateService').toMatch(/VentureStateService/)
  expect(content, 'must use EvidenceLedgerEntry').toMatch(/EvidenceLedgerEntry/)
  expect(content, 'must use UserAction').toMatch(/UserAction/)
  expect(content, 'must return top_blockers').toMatch(/top_blockers/)
  expect(content, 'must return next_action').toMatch(/next_action/)
  expect(content, 'must return evidence_quality').toMatch(/evidence_quality/)
  expect(content, 'must return do_not_do_warnings').toMatch(/do_not_do_warnings/)
  expect(content, 'must return stale_deliverables').toMatch(/stale_deliverables/)

  // The duplicate public cockpit route was retired. Keep its canonical state
  // and guidance replacements; the internal service still informs review.
  const routeF = path.join(BE_SRC, 'routes/venture_cockpit.py')
  expect(fs.existsSync(routeF), 'routes/venture_cockpit.py must exist').toBeTruthy()
  const routeContent = readFile(routeF)
  expect(routeContent).not.toMatch(/\.route\(['"]\/venture\/cockpit['"]/)
  expect(routeContent).toContain("'/venture/guidance'")
  expect(readFile(path.join(BE_SRC, 'routes/venture_state.py'))).toContain("'/venture/state'")
  expect(readFile(path.join(BE_ROOT, 'tests/test_api_retention_manifest.py'))).toContain('def test_unused_cockpit_and_duplicate_founder_routes_are_retired')
})

// ── 150. Guard-AL: venture_changes.py must exist with all P3-2 required fields (P3-2) ──
test('@guard Guard-AL: routes/venture_changes.py must exist and return all P3-2 change fields (P3-2)', () => {
  const f = path.join(BE_SRC, 'routes/venture_changes.py')
  expect(fs.existsSync(f), 'routes/venture_changes.py must exist').toBeTruthy()
  const content = readFile(f)

  expect(content, 'must have GET /venture/changes route').toMatch(/venture\/changes/)
  expect(content, 'must return change_type').toMatch(/change_type/)
  expect(content, 'must return title').toMatch(/'title'/)
  expect(content, 'must return summary').toMatch(/'summary'/)
  expect(content, 'must return source_type').toMatch(/source_type/)
  expect(content, 'must return source_id').toMatch(/source_id/)
  expect(content, 'must return affected_phase').toMatch(/affected_phase/)
  expect(content, 'must return created_at').toMatch(/created_at/)
  expect(content, 'must return severity').toMatch(/'severity'/)
  expect(content, 'must return next_action_hint').toMatch(/next_action_hint/)
  expect(content, 'must use EvidenceLedgerEntry').toMatch(/EvidenceLedgerEntry/)
  expect(content, 'must use UserAction').toMatch(/UserAction/)
  expect(content, 'must use BlockerEvent').toMatch(/BlockerEvent/)
})

// ── 151. Guard-AM: P4-1 — deliverables registry must include document_id, approval_id, version_id ──
test('@guard Guard-AM: deliverables.py GET registry must include document_id + approval_id + version_id (P4-1)', () => {
  const f = path.join(BE_SRC, 'routes/deliverables.py')
  expect(fs.existsSync(f), 'routes/deliverables.py must exist').toBeTruthy()
  const content = readFile(f)

  // Must look up VOS links
  expect(content, 'must define _get_vos_links helper').toMatch(/_get_vos_links/)
  expect(content, 'must use DocumentRecord in registry').toMatch(/DocumentRecord/)
  expect(content, 'must use ApprovalRecord in registry').toMatch(/ApprovalRecord/)
  expect(content, 'must use VersionRecord in registry').toMatch(/VersionRecord/)
  expect(content, 'must include document_id in registry response').toMatch(/'document_id'/)
  expect(content, 'must include approval_id in registry response').toMatch(/'approval_id'/)
  expect(content, 'must include version_id in registry response').toMatch(/'version_id'/)

  // VOS service must upsert DocumentRecord on approve (not just update by title-like)
  const svcF = path.join(BE_SRC, 'services/vos_record_service.py')
  const svcContent = readFile(svcF)
  expect(svcContent, 'vos_record_service must create DocumentRecord on approve if none exists').toMatch(
    /Create DocumentRecord|document_type.*DELIVERABLE|upsert.*DocumentRecord/
  )
})

// ── 152. Guard-AN: P4-2 — venture snapshot export endpoint ──
test('@guard Guard-AN: deliverables.py must have GET /export/venture-snapshot (P4-2)', () => {
  const f = path.join(BE_SRC, 'routes/deliverables.py')
  const content = readFile(f)

  expect(content, 'must define /export/venture-snapshot route').toMatch(/export\/venture-snapshot/)
  expect(content, 'must include known_facts in snapshot').toMatch(/known_facts/)
  expect(content, 'must include assumptions in snapshot').toMatch(/assumptions/)
  expect(content, 'must include missing_evidence in snapshot').toMatch(/missing_evidence/)
  expect(content, 'missing_evidence must never be hidden — always included').toMatch(/missing_evidence/)
  expect(content, 'must include blockers in snapshot').toMatch(/blockers/)
  expect(content, 'must include next_responsible_action in snapshot').toMatch(/next_responsible_action/)
  expect(content, 'must include what_not_to_do_yet in snapshot').toMatch(/what_not_to_do_yet/)
  expect(content, 'must include traceability metadata').toMatch(/traceability/)
  expect(content, 'must include investor_ready_blocked guard').toMatch(/investor_ready_blocked/)
  expect(content, 'snapshot deliverables must include document_id + approval_id + version_id').toMatch(/document_id/)
})


// ── 153. Guard-AO: P5-1 — ai_consensus.py must use AIContextBuilder (governance wired) ──
test('@guard Guard-AO: ai_consensus.py must use ai_context_builder for venture context (P5-1)', () => {
  const f = path.join(BE_SRC, 'services/ai_consensus.py')
  expect(fs.existsSync(f), 'services/ai_consensus.py must exist').toBeTruthy()
  const content = readFile(f)
  expect(content, 'must import ai_context_builder').toMatch(/ai_context_builder/)
  expect(content, 'must call build_venture_context').toMatch(/build_venture_context/)
  expect(content, 'must include governance label in output').toMatch(/AI_INTERPRETATION/)
  expect(content, 'must prepend venture context to LLM prompt').toMatch(/venture_context_str/)
})

// ── 154. Guard-AP: phase_summary_service.py stays local and rule-based ───────
test('@guard Guard-AP: phase_summary_service.py must disclose local rule-based output', () => {
  const f = path.join(BE_SRC, 'services/phase_summary_service.py')
  expect(fs.existsSync(f), 'services/phase_summary_service.py must exist').toBeTruthy()
  const content = readFile(f)
  expect(content, 'must identify the service as rule-based').toMatch(/rule-based summary/i)
  expect(content, 'must label generated summaries as rule-based').toContain("governance_label'] = 'RULE_BASED'")
  expect(content, 'must not claim provider-backed AI output').not.toMatch(/build_venture_context|AI_INTERPRETATION/)
})

// ── 155-162. Guard-AQ through Guard-AX: P6-1 — 7-phase gate matrix structural guards ──

test('@guard Guard-AQ: P6-1 — PhaseGateEvaluator must evaluate all 7 phases (P6-1)', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  expect(fs.existsSync(f), 'phase_gate_evaluator.py must exist').toBeTruthy()
  const content = readFile(f)
  expect(content, 'must have _gate_phase1').toMatch(/_gate_phase1/)
  expect(content, 'must have _gate_phase2').toMatch(/_gate_phase2/)
  expect(content, 'must have _gate_phase3').toMatch(/_gate_phase3/)
  expect(content, 'must have _gate_phase4').toMatch(/_gate_phase4/)
  expect(content, 'must have _gate_phase5').toMatch(/_gate_phase5/)
  expect(content, 'must have _gate_phase6').toMatch(/_gate_phase6/)
  expect(content, 'must have _gate_phase7').toMatch(/_gate_phase7/)
  expect(content, 'must have evaluate_all').toMatch(/evaluate_all/)
})

test('@guard Guard-AR: P6-1 — Phase 1 gate requires FounderReadinessProfile (P6-1)', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  const content = readFile(f)
  expect(content, 'Phase 1 gate must check FounderReadinessProfile').toMatch(/FounderReadinessProfile/)
  expect(content, 'Phase 1 missing returns _draft').toMatch(/_draft\(/)
})

test('@guard Guard-AS: P6-1 — Phase 2 gate requires VentureRecord + 3 fields (P6-1)', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  const content = readFile(f)
  expect(content, 'Phase 2 gate must check VentureRecord').toMatch(/VentureRecord/)
  expect(content, 'Phase 2 must check problem_statement').toMatch(/problem_statement/)
  expect(content, 'Phase 2 must check target_user_hypothesis').toMatch(/target_user_hypothesis/)
  expect(content, 'Phase 2 must check value_proposition').toMatch(/value_proposition/)
})

test('@guard Guard-AT: P6-1 — Phase 3 gate requires evidence + market segment (P6-1)', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  const content = readFile(f)
  expect(content, 'Phase 3 gate must check target_segment').toMatch(/target_segment/)
  expect(content, 'Phase 3 gate must check CompetitorEntry').toMatch(/CompetitorEntry/)
  expect(content, 'Phase 3 gate must check EvidenceLedgerEntry').toMatch(/EvidenceLedgerEntry/)
  expect(content, 'Phase 3 gate must require DIRECT evidence').toMatch(/DIRECT/)
})

test('@guard Guard-AU: P6-1 — Phase 4 gate is a HARD_BLOCK without direct evidence (P6-1)', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  const content = readFile(f)
  expect(content, 'Phase 4 gate must use _hard_block').toMatch(/_hard_block/)
  expect(content, 'Phase 4 gate must use EvidenceAnalysisService').toMatch(/EvidenceAnalysisService/)
  expect(content, 'Phase 4 must explicitly exclude AI_RESEARCH').toMatch(/AI_RESEARCH|ai_research/i)
})

test('@guard Guard-AV: P6-1 — Phase 5 gate requires BusinessPillarsBlueprint APPROVED (P6-1)', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  const content = readFile(f)
  expect(content, 'Phase 5 gate must check BusinessPillarsBlueprint').toMatch(/BusinessPillarsBlueprint/)
  expect(content, 'Phase 5 gate must check APPROVED status').toMatch(/APPROVED/)
})

test('@guard Guard-AW: P6-1 — Phase 6 gate requires ConceptTestResult adoption_signal != NONE (P6-1)', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  const content = readFile(f)
  expect(content, 'Phase 6 gate must check ConceptTestResult').toMatch(/ConceptTestResult/)
  expect(content, 'Phase 6 gate must check adoption_signal').toMatch(/adoption_signal/)
  expect(content, 'Phase 6 gate must reject NONE adoption signal').toMatch(/NONE/)
})

test('@guard Guard-AX: P6-1 — Phase 7 gate requires VentureEnvironment APPROVED (P6-1)', () => {
  const f = path.join(BE_SRC, 'services/phase_gate_evaluator.py')
  const content = readFile(f)
  expect(content, 'Phase 7 gate must check VentureEnvironment').toMatch(/VentureEnvironment/)
  expect(content, 'Phase 7 gate must fail safe with _error').toMatch(/_error\(/)
})

// ── 163. Guard-AY: P6-1 — PHASE_GATE_MATRIX.md must exist in repo root ──
test('@guard Guard-AY: P6-1 — PHASE_GATE_MATRIX.md must exist in repo root (P6-1)', () => {
  const matrixPath = path.join(BE_ROOT, 'PHASE_GATE_MATRIX.md')
  expect(fs.existsSync(matrixPath), 'PHASE_GATE_MATRIX.md must exist in repo root').toBeTruthy()
  const content = fs.readFileSync(matrixPath, 'utf8')
  for (let i = 1; i <= 7; i++) {
    expect(content, `matrix must cover Phase ${i}`).toMatch(new RegExp(`Phase ${i}`))
  }
  expect(content, 'matrix must cover DRAFT_COMPLETE').toMatch(/DRAFT_COMPLETE/)
  expect(content, 'matrix must cover VALIDATED_COMPLETE').toMatch(/VALIDATED_COMPLETE/)
  expect(content, 'matrix must cover HARD_BLOCK').toMatch(/HARD_BLOCK/)
})

  // P7-1: Meaningful Activity Metrics Service
  test('Guard-AZ (164): meaningful_activity_service.py exists and has MeaningfulActivityService', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/meaningful_activity_service.py'), 'utf8')
    expect(src).toContain('class MeaningfulActivityService')
    expect(src).toContain('def record_event')
    expect(src).toContain('def get_user_metrics')
    expect(src).toContain('def get_benchmark_summary')
    expect(src).toContain('_BENCHMARK_MIN_SAMPLE')
  })

  test('Guard-BA (165): metrics.py has activity + benchmark + safety endpoints', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/routes/metrics.py'), 'utf8')
    expect(src).toContain('/metrics/activity')
    expect(src).toContain('/metrics/benchmark')
    expect(src).toContain('/venture/safety')
    expect(src).toContain('metrics_bp')
  })

  test('Guard-BB (166): meaningful_activity_service records events with non-raising error handling', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/meaningful_activity_service.py'), 'utf8')
    expect(src).toContain('METRIC_ACTION_PROPOSED')
    expect(src).toContain('METRIC_OUTCOME_RECORDED')
    expect(src).toContain('METRIC_EVIDENCE_FROM_OUTCOME')
    expect(src).toContain('METRIC_PHASE_VALIDATED')

    const recordEvent = src.match(
      /    def record_event\([\s\S]*?(?=\n    # -{10,}|\n    def )/
    )?.[0]
    expect(recordEvent, 'record_event method must remain present').toBeTruthy()
    expect(recordEvent, 'record_event must catch persistence failures').toMatch(
      /except Exception as exc:/
    )
    expect(recordEvent, 'failure log must include structured event, user, and error type fields').toMatch(
      /logger\.error\([\s\S]*event=%s[\s\S]*user_id=%d[\s\S]*error_type=%s[\s\S]*event_type[\s\S]*user_id[\s\S]*type\(exc\)\.__name__/
    )
    expect(recordEvent, 'record_event must fail soft instead of re-raising').not.toMatch(
      /^\s+raise\b/m
    )
    expect(recordEvent, 'privacy-safe metrics logging must not emit tracebacks').not.toMatch(
      /logger\.exception|exc_info\s*=\s*True|traceback\./
    )
    expect(recordEvent, 'privacy-safe metrics logging must not serialize raw exception messages').not.toMatch(
      /str\(exc\)|repr\(exc\)/
    )
  })

  // P7-2: Venture Safety Guidance Service
  test('Guard-BC (167): venture_safety_guidance_service.py exists with all required warning codes', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/venture_safety_guidance_service.py'), 'utf8')
    expect(src).toContain('class VentureSafetyGuidanceService')
    expect(src).toContain('def get_warnings')
    expect(src).toContain('DO_NOT_BUILD_PRODUCT_YET')
    expect(src).toContain('DO_NOT_CONTACT_INVESTORS_YET')
    expect(src).toContain('DO_NOT_LAUNCH_YET')
    expect(src).toContain('DO_NOT_TREAT_AI_AS_VALIDATION')
  })

  test('Guard-BD (168): safety guidance delegates warning truth to VentureState not_ready_for', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/venture_safety_guidance_service.py'), 'utf8')
    expect(src).toContain('VentureStateService')
    expect(src).toContain("state.get('not_ready_for', [])")
    // Must be deterministic -- no AI call
    expect(src).not.toContain('groq')
    expect(src).not.toContain('openai')
    expect(src).not.toContain('generate_consensus')
  })


  // P8-1: Mind Map as Operating Graph
  test('Guard-BE (169): mind_map_service.py has operating edge types SUPPORTS WEAKENS CREATED_BY STALES DECIDES', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/mind_map_service.py'), 'utf8')
    expect(src).toContain("'type': 'SUPPORTS'")
    expect(src).toContain("'type': 'WEAKENS'")
    expect(src).toContain("'type': 'CREATED_BY'")
    expect(src).toContain("'type': 'STALES'")
    expect(src).toContain("'type': 'DECIDES'")
  })

  test('Guard-BF (170): mind_map operating edges have canonical id from to type note fields', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/mind_map_service.py'), 'utf8')
    // Operating edge section must exist
    expect(src).toContain('Operating Graph Edges')
    // Each edge must have id, from, to, type, note pattern
    expect(src).toContain("'from':")
    expect(src).toContain("'to':")
    expect(src).toContain("'note':")
  })

  // P8-2: Value Zone as Market-Fit Radar
  test('Guard-BG (171): value_zone_service.py has _enrich_dimensions_with_radar method', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/value_zone_service.py'), 'utf8')
    expect(src).toContain('_enrich_dimensions_with_radar')
    expect(src).toContain('evidence_basis')
    expect(src).toContain('weakest_missing_proof')
    expect(src).toContain('related_assumptions')
    expect(src).toContain('related_risks')
    expect(src).toContain('what_improves_score')
    expect(src).toContain('what_not_to_claim_yet')
  })

  test('Guard-BH (172): value zone never claims market fit from weak evidence', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/value_zone_service.py'), 'utf8')
    expect(src).toContain('Do not claim market demand is validated without DIRECT or BEHAVIORAL evidence')
    expect(src).toContain('Do not claim market fit from desk research or AI research alone')
  })

  test('Guard-BI (173): founder operating matrix reads canonical EvidenceLedgerEntry only', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/founder_operating_matrix_service.py'), 'utf8')
    expect(src).toContain('from src.models.ecosystem import EvidenceLedgerEntry')
    expect(src).not.toContain('src.models.evidence_ledger')
    expect(src).not.toContain('EvidenceItem.query')
  })

  test('Guard-BJ (174): founder operating matrix must not reference nonexistent Phase 1 score fields', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/founder_operating_matrix_service.py'), 'utf8')
    for (const badField of [
      'resilience_score',
      'risk_tolerance_score',
      'learning_agility_score',
      'commitment_score',
      'market_insight_score',
      'execution_capability_score',
    ]) {
      expect(src, `must not reference old/non-model field ${badField}`).not.toContain(badField)
    }
    expect(src).toContain('idea_clarity_score')
    expect(src).toContain('founder_idea_fit_score')
    expect(src).toContain('market_validity_score')
    expect(src).toContain('business_model_score')
  })

  test('Guard-BK (175): founder matrix exposes computation_warnings instead of silent fake certainty', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/founder_operating_matrix_service.py'), 'utf8')
    expect(src).toContain('computation_warnings')
    expect(src).toContain('Evidence Ledger signal unavailable')
    expect(src).toContain("'total_count': None")
  })

  test('Guard-BL (176): canonical VentureState owns founder_matrix; duplicate endpoint stays retired', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/routes/venture_cockpit.py'), 'utf8')
    expect(src).not.toMatch(/\.route\(['"]\/venture\/founder-matrix['"]/)
    const state = readFile(path.join(BE_SRC, 'services/venture_state_service.py'))
    expect(state).toContain("'founder_matrix': founder_matrix")
    expect(state).toContain("'founder_matrix_source': 'venture_state'")
    const context = readFile(path.join(FE_SRC, 'contexts/VentureStateContext.jsx'))
    expect(context).toMatch(/founderMatrix\s*= ventureState\?\.founder_matrix/)
  })

  test('Guard-BM (177): Venture State owns not_ready_for warnings and founder modifiers', async () => {
    const src = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/venture_state_service.py'), 'utf8')
    expect(src).toContain("'not_ready_for': not_ready_for")
    expect(src).toContain('def _compute_not_ready_for')
    expect(src).toContain('FOUNDER_SPEND_GATE_REQUIRED')
    expect(src).toContain('FOUNDER_NO_CODE_FIRST')
    expect(src).toContain('FOUNDER_COMPLIANCE_REVIEW_REQUIRED')
    expect(src).toContain('def _apply_founder_matrix_to_next_action')
  })

  test('Guard-BN (178): guidance and cockpit render VentureState not_ready_for, not competing warning logic', async () => {
    const guidance = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/venture_guidance_service.py'), 'utf8')
    const cockpit = await fs.promises.readFile(
      path.join(BE_ROOT, 'src/services/venture_cockpit_service.py'), 'utf8')
    expect(guidance).toContain("state.get('not_ready_for', [])")
    expect(cockpit).toContain("state.get('not_ready_for')")
  })

// ── P9-P11: Post-Journey Guards ──────────────────────────────────────────────

test('@guard Guard-BO (179): venture_state_service post-journey fallback uses POST_JOURNEY_REVIEW_REQUIRED not REVIEW_INSIGHTS', async () => {
  const src = await fs.promises.readFile(
    path.join(BE_ROOT, 'src/services/venture_state_service.py'), 'utf8')
  expect(src, 'fallback must use POST_JOURNEY_REVIEW_REQUIRED').toContain('POST_JOURNEY_REVIEW_REQUIRED')
  expect(src, 'must not use REVIEW_INSIGHTS as canonical post-journey action').not.toContain('REVIEW_INSIGHTS')
})

test('@guard Guard-BP (180): venture_state_service post-journey fallback URL is /post-journey not /ai-insights', async () => {
  const src = await fs.promises.readFile(
    path.join(BE_ROOT, 'src/services/venture_state_service.py'), 'utf8')
  // The post-journey block must link to /post-journey (either dict literal or keyword arg form)
  const hasPostJourneyUrl = src.includes("'url': '/post-journey'") || src.includes("url='/post-journey'")
  expect(hasPostJourneyUrl, 'post-journey fallback must link to /post-journey').toBe(true)
  // Must never send post-journey users to /ai-insights
  const postJourneyBlock = src.match(/POST_JOURNEY_REVIEW_REQUIRED[\s\S]{0,400}/)
  if (postJourneyBlock) {
    expect(postJourneyBlock[0], 'post-journey block must not use /ai-insights').not.toContain('/ai-insights')
  }
})

test('@guard Guard-BQ (181): post-journey roadmap items use structured source objects', async () => {
  const src = await fs.promises.readFile(
    path.join(BE_ROOT, 'src/services/post_journey_roadmap_service.py'), 'utf8')
  // Every dict that has a 'period' key must also have a 'source' key nearby
  const itemBlocks = src.match(/'period'\s*:/g)
  expect(itemBlocks, 'roadmap service must define period-based items').toBeTruthy()
  expect(src, 'roadmap service must include source field on items').toContain("'source'")
  expect(src, 'roadmap service must not omit source from any item template').toMatch(/'source'\s*:/)
  expect(src, 'roadmap service must convert labels to structured source objects').toContain('_structured_sources')
  expect(src, 'structured source must expose type').toContain("'type'")
  expect(src, 'structured source must expose field').toContain("'field'")
  expect(src, 'structured source must expose summary').toContain("'summary'")
})

test('@guard Guard-BR (182): post_journey export artifacts each include readiness_label', async () => {
  const src = await fs.promises.readFile(
    path.join(BE_ROOT, 'src/routes/post_journey.py'), 'utf8')
  expect(src, 'export must include readiness_label field').toContain('readiness_label')
  // _build_export_artifacts or equivalent must set it
  expect(src, 'must define _export_readiness or readiness label logic').toMatch(
    /_export_readiness|readiness_label\s*=|'readiness_label'\s*:/
  )
})

test('@guard Guard-BS (183): PostJourneyPanel quick nav must not link to /ai-insights', async () => {
  const src = await fs.promises.readFile(
    path.join(FE_ROOT, 'src/components/dashboard/PostJourneyPanel.jsx'), 'utf8')
  // ai-insights must not appear in quick nav section
  const quickNavMatch = src.match(/quickNav|quick_nav|Quick Nav|platform.*sections[\s\S]{0,800}/)
  if (quickNavMatch) {
    expect(quickNavMatch[0], 'quick nav must not reference /ai-insights').not.toContain('/ai-insights')
  }
  expect(src, 'file must not reference /ai-insights at all').not.toContain('/ai-insights')
})

test('@guard Guard-BT (184): UnifiedDashboard CockpitHeroPanel delegates to PostJourneyHeroPanel for POST_JOURNEY source', async () => {
  const src = await fs.promises.readFile(
    path.join(FE_ROOT, 'src/components/dashboard/UnifiedDashboard.jsx'), 'utf8')
  expect(src, 'must define PostJourneyHeroPanel component').toContain('PostJourneyHeroPanel')
  expect(src, 'must check for POST_JOURNEY_DECISION_ENGINE source').toContain('POST_JOURNEY_DECISION_ENGINE')
  expect(src, 'CockpitHeroPanel must delegate to PostJourneyHeroPanel').toMatch(
    /source.*POST_JOURNEY_DECISION_ENGINE|POST_JOURNEY_DECISION_ENGINE.*source/
  )
})

test('@guard Guard-BU (185): post-journey decision service never emits REVIEW_INSIGHTS as graduation_status', async () => {
  const src = await fs.promises.readFile(
    path.join(BE_ROOT, 'src/services/post_journey_decision_service.py'), 'utf8')
  expect(src, 'must not use REVIEW_INSIGHTS as a graduation_status value').not.toContain('REVIEW_INSIGHTS')
  // All terminal graduation_status values must be from the approved set
  for (const status of [
    'GRADUATED_READY_TO_OPERATE',
    'GRADUATED_READY_TO_SEEK_FUNDING',
    'GRADUATED_FIX_OPERATIONS_FIRST',
    'GRADUATED_STABLE_SMALL_VENTURE',
    'PIVOT_REQUIRED',
    'REJECTED_NOT_VIABLE_CURRENT_FORM',
    'POST_JOURNEY_REVIEW_REQUIRED',
  ]) {
    expect(src, `must include graduation_status ${status}`).toContain(status)
  }
})

// ── TASK-20: Guards BV–CI (186–199) — new pages and services from TASK-03 to TASK-14 ──

test('@guard Guard-BV (186): AssumptionTrackerPage routed at /assumptions in App.jsx', () => {
  const app = fs.readFileSync(path.join(FE_SRC, 'App.jsx'), 'utf8')
  expect(app, 'App.jsx must route /assumptions').toContain('path="/assumptions"')
  expect(app, 'App.jsx must import AssumptionTrackerPage').toContain('AssumptionTrackerPage')
})

test('@guard Guard-BW (187): ReentryPage routed at /welcome-back in App.jsx', () => {
  const app = fs.readFileSync(path.join(FE_SRC, 'App.jsx'), 'utf8')
  expect(app, 'App.jsx must route /welcome-back').toContain('path="/welcome-back"')
  expect(app, 'App.jsx must import ReentryPage').toContain('ReentryPage')
})

test('@guard Guard-BX (188): StabilizationTrackPage routed at /prepare in App.jsx', () => {
  const app = fs.readFileSync(path.join(FE_SRC, 'App.jsx'), 'utf8')
  expect(app, 'App.jsx must route /prepare').toContain('path="/prepare"')
  expect(app, 'App.jsx must import StabilizationTrackPage').toContain('StabilizationTrackPage')
})

test('@guard Guard-BY (189): VentureEnvironmentPage routed at /venture-environment in App.jsx', () => {
  const app = fs.readFileSync(path.join(FE_SRC, 'App.jsx'), 'utf8')
  expect(app, 'App.jsx must route /venture-environment').toContain('path="/venture-environment"')
  expect(app, 'App.jsx must import VentureEnvironmentPage').toContain('VentureEnvironmentPage')
})

test('@guard Guard-BZ (190): retired AdminAnalyticsPage is not routed', () => {
  const app = fs.readFileSync(path.join(FE_SRC, 'App.jsx'), 'utf8')
  expect(app, 'App.jsx must not route the retired /admin/analytics page').not.toContain('/admin/analytics')
  expect(app, 'App.jsx must not import the retired AdminAnalyticsPage').not.toContain('AdminAnalyticsPage')
  expect(fs.existsSync(path.join(FE_SRC, 'pages/AdminAnalyticsPage.jsx')), 'retired page file must remain absent').toBe(false)
})

test('@guard Guard-CA (191): ChangeImpactBanner imported and used in UnifiedDashboard.jsx', () => {
  const src = fs.readFileSync(path.join(FE_SRC, 'components/dashboard/UnifiedDashboard.jsx'), 'utf8')
  expect(src, 'UnifiedDashboard must import ChangeImpactBanner').toContain('ChangeImpactBanner')
})

test('@guard Guard-CB (192): AssumptionTrackerPage calls /v1/vos/assumptions (correct URL prefix)', () => {
  const src = fs.readFileSync(path.join(FE_SRC, 'pages/AssumptionTrackerPage.jsx'), 'utf8')
  expect(src, 'must call /v1/vos/assumptions').toContain('/v1/vos/assumptions')
  expect(src, 'must NOT call /v1/assumptions (wrong path)').not.toMatch(/['"`]\/v1\/assumptions['"`]/)
})

test('@guard Guard-CC (193): MentorSearchPanel calls POST /v1/actions/mentors/request-match', () => {
  const src = fs.readFileSync(path.join(FE_SRC, 'components/MentorSearchPanel.jsx'), 'utf8')
  expect(src, 'must call /v1/actions/mentors/request-match').toContain('/v1/actions/mentors/request-match')
})

test('@guard Guard-CD (194): phase1.py submit includes stabilization_plan in response', () => {
  const src = fs.readFileSync(path.join(BE_SRC, 'routes/phase1.py'), 'utf8')
  expect(src, 'must include stabilization_plan in response builder').toContain('stabilization_plan')
})

test('@guard Guard-CE (195): OperatingModePage VALID_MODES includes both optimization and monitoring', () => {
  const src = fs.readFileSync(path.join(FE_SRC, 'pages/OperatingModePage.jsx'), 'utf8')
  expect(src, "VALID_MODES must include 'optimization'").toContain("'optimization'")
  expect(src, "VALID_MODES must include 'monitoring'").toContain("'monitoring'")
})

test('@guard Guard-CF (196): post_journey_decision_service.py defines both optimization and monitoring modes', () => {
  const src = fs.readFileSync(path.join(BE_SRC, 'services/post_journey_decision_service.py'), 'utf8')
  expect(src, "must define mode_id: 'optimization'").toContain("'mode_id': 'optimization'")
  expect(src, "must define mode_id: 'monitoring'").toContain("'mode_id': 'monitoring'")
})

test('@guard Guard-CG (197): VersionHistoryDrawer maps phase 1 to /v1/phase1/history', () => {
  const src = fs.readFileSync(path.join(FE_SRC, 'components/VersionHistoryDrawer.jsx'), 'utf8')
  expect(src, 'must reference /v1/phase1/history').toContain('/v1/phase1/history')
})

test('@guard Guard-CH (198): AIInsightsPage.jsx contains AI Estimate disclaimer', () => {
  const src = fs.readFileSync(path.join(FE_SRC, 'pages/AIInsightsPage.jsx'), 'utf8')
  expect(src, 'must contain "AI Estimate" disclaimer text').toContain('AI Estimate')
})

test('@guard Guard-CI (199): retired AdminAnalyticsPage.jsx stays removed', () => {
  expect(fs.existsSync(path.join(FE_SRC, 'pages/AdminAnalyticsPage.jsx')), 'retired page file must remain absent').toBe(false)
})

// ── TASK-02/03/04: Guards CJ–CL (200–202) ──────────────────────────────────
test('@guard Guard-CJ (200): VentureGuidanceService has _adapt_for_user_type and _LANGUAGE_MAP (TASK-02)', () => {
  const f = path.join(BE_SRC, 'services/venture_guidance_service.py')
  expect(fs.existsSync(f), 'venture_guidance_service.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must define _LANGUAGE_MAP').toContain('_LANGUAGE_MAP')
  expect(content, 'must define _adapt_for_user_type').toContain('_adapt_for_user_type')
  expect(content, '_adapt_for_user_type must set user_type_adapted').toContain('user_type_adapted')
})

test('@guard Guard-CK (201): phase2.py auto-creates AssumptionRecord with AI_RESEARCH — never VERIFIED_FACT (TASK-03)', () => {
  const f = path.join(BE_SRC, 'routes/phase2.py')
  expect(fs.existsSync(f), 'routes/phase2.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must create AssumptionRecord').toContain('AssumptionRecord')
  expect(content, 'must use assumption_type AI_RESEARCH').toContain("'AI_RESEARCH'")
  expect(content, 'must never use VERIFIED_FACT in assumption_type').not.toContain("assumption_type='VERIFIED_FACT'")
})

test('@guard Guard-CL (202): change_impact_trigger.py creates DecisionRecord with status OPEN (TASK-04)', () => {
  const f = path.join(BE_SRC, 'services/change_impact_trigger.py')
  expect(fs.existsSync(f), 'change_impact_trigger.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must create DecisionRecord').toContain('DecisionRecord')
  expect(content, 'must use status OPEN').toContain("'OPEN'")
  expect(content, 'must use decision_type CHANGE_IMPACT').toContain("'CHANGE_IMPACT'")
})

// ── TASK-19: ClosurePivotPage ─────────────────────────────────────────────────

test('@guard Guard-CM (203): ClosurePivotPage.jsx exists and calls /v1/post-journey/closure-plan (TASK-19)', () => {
  const f = path.join(FE_SRC, 'pages/ClosurePivotPage.jsx')
  expect(fs.existsSync(f), 'ClosurePivotPage.jsx must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must call closure-plan endpoint').toContain('closure-plan')
})

test('@guard Guard-CN (204): GraduationPage.jsx links to /pivot-or-close for PIVOT/REJECTED (TASK-19)', () => {
  const f = path.join(FE_SRC, 'pages/GraduationPage.jsx')
  expect(fs.existsSync(f), 'GraduationPage.jsx must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must contain pivot-or-close link').toContain('pivot-or-close')
  expect(content, 'must check PIVOT_REQUIRED').toContain('PIVOT_REQUIRED')
})

// ── TASK-21: Professional referral routing ────────────────────────────────────

test('@guard Guard-CO (205): ProfessionalReferralPage.jsx exists and calls /v1/actions/request-referral (TASK-21)', () => {
  const f = path.join(FE_SRC, 'pages/ProfessionalReferralPage.jsx')
  expect(fs.existsSync(f), 'ProfessionalReferralPage.jsx must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must call request-referral endpoint').toContain('request-referral')
})

test('@guard Guard-CP (206): venture_state_service.py emits GET_PROFESSIONAL_ADVICE_FIRST warning (TASK-21)', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  expect(fs.existsSync(f), 'venture_state_service.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must contain GET_PROFESSIONAL_ADVICE_FIRST').toContain('GET_PROFESSIONAL_ADVICE_FIRST')
  expect(content, 'must contain referral_url').toContain('referral_url')
})

test('@guard Guard-CQ (207): SafetyWarningsCard in UnifiedDashboard.jsx renders referral link (TASK-21)', () => {
  const f = path.join(FE_SRC, 'components/dashboard/UnifiedDashboard.jsx')
  expect(fs.existsSync(f), 'UnifiedDashboard.jsx must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must check referral_url').toContain('referral_url')
  expect(content, 'must render GET_PROFESSIONAL_ADVICE_FIRST').toContain('GET_PROFESSIONAL_ADVICE_FIRST')
})

test('@guard Guard-CQ2: actions.py must never query UserAction.status', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  expect(fs.existsSync(f), 'actions.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  const badStatusLines = content
    .split(/\r?\n/)
    .filter(line => /\bUserAction\.status\b/.test(line))
  expect(badStatusLines, 'UserAction has approval_status, not status').toEqual([])
  expect(content, 'UserAction has approval_status, not .status').not.toMatch(/action\.status\b/)
  expect(content, 'referral duplicate lookup must use approval_status').toContain("approval_status='PROPOSED'")
})

// ── TASK-22: Evidence gate enforcement ───────────────────────────────────────

test('@guard Guard-CR (208): phase2.py submit includes _evaluate_phase_gates (TASK-22)', () => {
  const f = path.join(BE_SRC, 'routes/phase2.py')
  expect(fs.existsSync(f), 'phase2.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must call _evaluate_phase_gates').toContain('_evaluate_phase_gates')
  expect(content, 'must include gates in response').toContain("'gates'")
})

test('@guard Guard-CS (209): PhasePage.jsx shows gate warning when DRAFT_COMPLETE (TASK-22)', () => {
  const f = path.join(FE_SRC, 'pages/PhasePage.jsx')
  expect(fs.existsSync(f), 'PhasePage.jsx must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must check isDraftComplete').toContain('isDraftComplete')
  expect(content, 'must render gate-warning').toContain('gate-warning')
})

// ── TASK-15: PathDecisionEngine in PhasePage ─────────────────────────────────

test('@guard Guard-CT (210): PhasePage.jsx calls evaluateRouting and handles STABILIZE (TASK-15)', () => {
  const f = path.join(FE_SRC, 'pages/PhasePage.jsx')
  expect(fs.existsSync(f), 'PhasePage.jsx must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must call evaluateRouting').toContain('evaluateRouting')
  expect(content, 'must handle STABILIZE navigation').toContain('STABILIZE')
  expect(content, 'must show routing-decision-card').toContain('routing-decision-card')
})

// ── TASK-24: LandingPage CEO §3.1 audit ──────────────────────────────────────

test('@guard Guard-CU (211): LandingPage.jsx contains honest feedback statement (TASK-24)', () => {
  const f = path.join(FE_SRC, 'components/LandingPage.jsx')
  expect(fs.existsSync(f), 'LandingPage.jsx must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content).toContain('Revising, researching further or pausing')
  expect(content).toContain('Bijstellen, extra onderzoek doen of pauzeren')
  expect(content).toContain('copy.questions.map(')
})

test('@guard Guard-CV (212): landing CTA enters the actual guided start in both languages (TASK-24)', () => {
  const f = path.join(FE_SRC, 'components/LandingPage.jsx')
  expect(fs.existsSync(f), 'LandingPage.jsx must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  const copy = readFile(path.join(FE_SRC, 'components/landingCopy.js'))
  expect(copy).toContain('Start your readiness check')
  expect(content).toContain("openAuth('register')")
  expect(content).toContain('copy.startFree')
  expect(copy).toContain('Begin met jouw idee')
})

// ── TASK-17: Subscription + pricing tier model ────────────────────────────────

test('@guard Guard-CW (213): legacy subscription record has no feature entitlement behavior (TASK-17)', () => {
  const f = path.join(BE_SRC, 'models/subscription.py')
  expect(fs.existsSync(f), 'subscription.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must preserve the legacy UserSubscription row').toContain('UserSubscription')
  expect(content, 'must retain legacy recurring-subscription status').toContain('stripe_subscription_id')
  expect(content, 'must not contain a feature access matrix').not.toContain('_FEATURE_TIERS')
  expect(content, 'must not derive entitlements from tier').not.toContain('effective_tier')
})

test('@guard Guard-CX (214): subscription_service.py feature gates are retired (TASK-17)', () => {
  const f = path.join(BE_SRC, 'services/subscription_service.py')
  expect(fs.existsSync(f), 'subscription tier enforcement must be removed').toBeFalsy()
})

test('@guard Guard-CY (215): PricingPage.jsx explains usage-based pricing, not feature tiers (TASK-17)', () => {
  const f = path.join(FE_SRC, 'pages/PricingPage.jsx')
  expect(fs.existsSync(f), 'PricingPage.jsx must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must explain usage-based pricing').toContain('Usage economics')
  expect(content, 'must disclose that there are no feature tiers').toMatch(/no feature tiers/i)
  expect(content, 'must link to usage and receipts').toContain('/billing')
})

test('@guard Guard-CZ (216): App.jsx includes /pricing and /billing routes (TASK-17)', () => {
  const f = path.join(FE_SRC, 'App.jsx')
  expect(fs.existsSync(f), 'App.jsx must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have /pricing route').toContain('path="/pricing"')
  expect(content, 'must have /billing route').toContain('path="/billing"')
})

// ── Sprint S1/S3/S5 guards ───────────────────────────────────────────────────

test('@guard Guard-DA (217): venture_state_service produces canonical NRA with id/title/why_now/blocks/unlocks (S1-2)', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  expect(fs.existsSync(f), 'venture_state_service.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must define _nra helper').toContain("def _nra(")
  expect(content, 'must produce id field').toContain("'id': nra_id")
  expect(content, 'must produce title field').toContain("'title': title")
  expect(content, 'must produce why_now field').toContain("'why_now': why_now")
  expect(content, 'must produce blocks field').toContain("'blocks': blocks")
  expect(content, 'must produce unlocks field').toContain("'unlocks': unlocks")
  expect(content, 'must expose next_responsible_action alias').toContain("'next_responsible_action': next_action")
})

test('@guard Guard-DB (218): venture_state_service never says AI Insights Report as final NRA (S1-2)', () => {
  const f = path.join(BE_SRC, 'services/venture_state_service.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must not use AI Insights dead-end').not.toMatch(/All phases validated.*AI Insights Report/i)
})

test('@guard Guard-DC (219): progress_dashboard_service never says "review your AI Insights Report" (S1-2)', () => {
  const f = path.join(BE_SRC, 'services/progress_dashboard_service.py')
  expect(fs.existsSync(f), 'progress_dashboard_service.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must not use AI Insights dead-end phrase').not.toMatch(/review your AI Insights Report/i)
})

test('@guard Guard-DD (220): approve_action endpoint returns post_approval_state (S3-1)', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must return post_approval_state').toContain('post_approval_state')
  expect(content, 'must define MANUAL_SEND_REQUIRED state').toContain('MANUAL_SEND_REQUIRED')
  expect(content, 'must define APPROVED_READY_TO_EXECUTE state').toContain('APPROVED_READY_TO_EXECUTE')
  expect(content, 'must define PLAN_ACTIVATION_REQUIRED state').toContain('PLAN_ACTIVATION_REQUIRED')
})

test('@guard Guard-DE (221): record_outcome auto-creates EvidenceLedgerEntry for valid outcome types (S3-2)', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must create EvidenceLedgerEntry on outcome').toContain('EvidenceLedgerEntry(')
  expect(content, 'must link evidence to action via source_action_id').toContain('source_action_id=action.id')
  expect(content, 'must trigger venture state refresh after outcome').toContain('trigger_state_refresh')
})

test('@guard Guard-DF (222): PostJourneyRoadmapService assigns workstream to items (S5-1)', () => {
  const f = path.join(BE_SRC, 'services/post_journey_roadmap_service.py')
  expect(fs.existsSync(f), 'post_journey_roadmap_service.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must define _assign_workstream method').toContain('def _assign_workstream(')
  expect(content, 'must have Operations workstream').toContain("'Operations'")
  expect(content, 'must have Customers/Market workstream').toContain("'Customers/Market'")
  expect(content, 'must have Finance/Funding workstream').toContain("'Finance/Funding'")
  expect(content, 'must have Compliance/Review workstream').toContain("'Compliance/Review'")
  expect(content, 'must have Founder Capacity workstream').toContain("'Founder Capacity'")
  expect(content, 'roadmap returns workstreams list').toContain("'workstreams'")
})

test('@guard Guard-DG (223): VOS service has record_operating_plan_approved for S5-2', () => {
  const f = path.join(BE_SRC, 'services/vos_record_service.py')
  expect(fs.existsSync(f), 'vos_record_service.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have record_operating_plan_approved').toContain('def record_operating_plan_approved(')
  expect(content, 'must create DocumentRecord').toContain("document_type='OPERATING_PLAN'")
  expect(content, 'must create DecisionRecord').toContain("decision_type='OPERATING_MODE_SELECTED'")
  expect(content, 'must create TaskRecord for plan items').toContain("task_type='MANUAL_EXECUTION'")
})

test('@guard Guard-DH (224): approve_action hooks S5-2 VOS for APPROVE_OPERATING_MODE (S5-2)', () => {
  const f = path.join(BE_SRC, 'routes/actions.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must hook operating plan approval').toContain('APPROVE_OPERATING_MODE')
  expect(content, 'must call record_operating_plan_approved').toContain('record_operating_plan_approved(')
  expect(content, 'must return plan_activated in response').toContain("'plan_activated'")
})

// ── S2-1 Phase Deliverables upgrade guards ──────────────────────────────────

test('@guard Guard-DI (225): DeliverableEnrichmentService exists with CEO Section 5 contract (S2-1)', () => {
  const f = path.join(BE_SRC, 'services/deliverable_enrichment_service.py')
  expect(fs.existsSync(f), 'deliverable_enrichment_service.py must exist').toBeTruthy()
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have enrich method').toContain('def enrich(')
  expect(content, 'must return confidence field').toContain("'confidence': confidence")
  expect(content, 'must return evidence_basis field').toContain("'evidence_basis': evidence_basis")
  expect(content, 'must return blocked_by field').toContain("'blocked_by': blocked_by")
  expect(content, 'must return what_was_learned field').toContain("'what_was_learned': what_was_learned")
  expect(content, 'must return what_was_created field').toContain("'what_was_created': what_was_created")
  expect(content, 'must return what_not_to_do_yet field').toContain("'what_not_to_do_yet': what_not_to_do_yet")
  expect(content, 'must return next_actions field').toContain("'next_actions': next_actions")
  expect(content, 'must have LOW/MODERATE/HIGH confidence vocab').toContain("'LOW'")
})

test('@guard Guard-DJ (226): deliverables.py uses DeliverableEnrichmentService for registry (S2-1)', () => {
  const f = path.join(BE_SRC, 'routes/deliverables.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must import DeliverableEnrichmentService').toContain('DeliverableEnrichmentService')
  expect(content, 'must call enrich').toContain('_enricher.enrich(')
  expect(content, 'must never expose INTERNAL as status to frontend').not.toContain("'status': 'INTERNAL'")
})

test('@guard Guard-DK (227): ActionCenterPage shows post-approval state banner (S3-1 frontend)', () => {
  const f = path.join(FE_SRC, 'pages/ActionCenterPage.jsx')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have PostApprovalBanner component').toContain('PostApprovalBanner')
  expect(content, 'must store postApprovalState').toContain('postApprovalState')
  expect(content, 'must read post_approval_state from approve response').toContain('post_approval_state')
  expect(content, 'must handle MANUAL_SEND_REQUIRED status').toContain('MANUAL_SEND_REQUIRED')
  expect(content, 'must have dismiss handler').toContain('onDismiss')
})

// ── S2-2 Venture Environment workspace guards ─────────────────────────────────

test('@guard Guard-DL (228): phase6.py has venture-environment/workspace endpoint (S2-2)', () => {
  const f = path.join(BE_SRC, 'routes/phase6.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have workspace endpoint').toContain('/venture-environment/workspace')
  expect(content, 'must return components list').toContain("'components': components")
  expect(content, 'must return exists_count').toContain("'exists_count': exists_count")
  expect(content, 'must have task_board module').toContain('task_board')
  expect(content, 'must have risk_register module').toContain('risk_register')
  expect(content, 'must have roadmap_preview module').toContain('roadmap_preview')
})

test('@guard Guard-DM (229): VentureEnvironmentPage has workspace tab with ModuleCard (S2-2)', () => {
  const f = path.join(FE_SRC, 'pages/VentureEnvironmentPage.jsx')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have workspace tab').toContain("'workspace'")
  expect(content, 'must have ModuleCard component').toContain('ModuleCard')
  expect(content, 'must call workspace endpoint').toContain('/v1/venture-environment/workspace')
  expect(content, 'must show completed and total module counts').toContain('completeCount')
  expect(content, 'must show total module count').toContain('totalCount')
  expect(content, 'must have workspace-components testid').toContain('workspace-components')
})

// ── S4-1 Strategy Engine decision cockpit guards ───────────────────────────

test('@guard Guard-DN (230): venture_cockpit.py has /venture/strategy endpoint (S4-1)', () => {
  const f = path.join(BE_SRC, 'routes/venture_cockpit.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have strategy route').toContain('/venture/strategy')
  expect(content, 'must return diagnosis').toContain("'diagnosis'")
  expect(content, 'must return options').toContain("'options'")
  expect(content, 'must return evidence_sentences').toContain("'evidence_sentences'")
  expect(content, 'must return sensitivity').toContain("'sensitivity'")
  expect(content, 'must have source_version strategy_v1').toContain("'strategy_v1'")
})

test('@guard Guard-DO (231): evidence_formatter.py has EvidenceFormatter class (S4-2)', () => {
  const f = path.join(BE_SRC, 'services/evidence_formatter.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have EvidenceFormatter class').toContain('class EvidenceFormatter')
  expect(content, 'must have format_sentence').toContain('def format_sentence')
  expect(content, 'must have format_evidence_list').toContain('def format_evidence_list')
  expect(content, 'must have PHASE_7_REPORT template').toContain('PHASE_7_REPORT')
  expect(content, 'must not expose raw field path as main message').not.toContain('field was considered')
})

test('@guard Guard-DP (232): StrategyEnginePage uses /v1/venture/strategy (S4-1 frontend)', () => {
  const f = path.join(FE_SRC, 'pages/StrategyEnginePage.jsx')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must call strategy endpoint').toContain('/v1/venture/strategy')
  expect(content, 'must show DiagnosisPanel').toContain('DiagnosisPanel')
  expect(content, 'must show OptionCard').toContain('OptionCard')
  expect(content, 'must show NextActionPanel').toContain('NextActionPanel')
  expect(content, 'must show SensitivityPanel').toContain('SensitivityPanel')
  expect(content, 'must have strategy-diagnosis testid').toContain('strategy-diagnosis')
  expect(content, 'must not contain PHASE_7_REPORT / what_broke raw token').not.toContain('PHASE_7_REPORT / what_broke')
})

// ── S6-1 VOS write paths guards ───────────────────────────────────────────

test('@guard Guard-DQ (233): VOS write paths exist for product events (S6-1)', () => {
  // Action outcome → 2+ VOS records
  const actF = path.join(BE_SRC, 'routes/actions.py')
  const actContent = fs.readFileSync(actF, 'utf8')
  expect(actContent, 'action outcome must write assumption record').toContain('record_assumption_from_outcome')
  expect(actContent, 'action outcome must write decision record').toContain('record_decision_from_outcome')

  // Deliverable approve → DocumentRecord + ApprovalRecord
  const dlF = path.join(BE_SRC, 'routes/deliverables.py')
  const dlContent = fs.readFileSync(dlF, 'utf8')
  expect(dlContent, 'deliverable approval must write VOS records').toContain('record_deliverable_approved')
  expect(dlContent, 'deliverable approval must write VersionRecord').toContain('record_version_created')

  // Evidence add → MetricRecord (S6-1)
  const evF = path.join(BE_SRC, 'routes/evidence.py')
  const evContent = fs.readFileSync(evF, 'utf8')
  expect(evContent, 'evidence add must write VOS metric').toContain("metric_type='EVIDENCE_ADDED'")
  expect(evContent, 'evidence add must pass source_evidence_id').toContain('source_evidence_id=entry.id')
})

// ── S7-1 Claim/evidence impact guards ────────────────────────────────────

test('@guard Guard-DR (234): evidence_impact_service has EvidenceImpactService (S7-1)', () => {
  const f = path.join(BE_SRC, 'services/evidence_impact_service.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have EvidenceImpactService').toContain('class EvidenceImpactService')
  expect(content, 'must have compute_impact method').toContain('def compute_impact')
  expect(content, 'must produce impact_sentence').toContain('impact_sentence')
  expect(content, 'must have claim_key mapping').toContain('claim_key')
  expect(content, 'must have PHASE_CLAIMS').toContain('_PHASE_CLAIMS')
  expect(content, 'must not say "field was considered"').not.toContain('field was considered')
})

test('@guard Guard-DS (235): evidence add endpoint returns impact with claim info (S7-1)', () => {
  const f = path.join(BE_SRC, 'routes/evidence.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'evidence add must return impact').toContain("'impact': evidence_impact")
  expect(content, 'must use EvidenceImpactService').toContain('EvidenceImpactService')
  expect(content, 'must call compute_impact').toContain('.compute_impact(')
})

test('@guard Guard-DT (236): StrategyEnginePage shows claim-level evidence (S7-1)', () => {
  const f = path.join(FE_SRC, 'pages/StrategyEnginePage.jsx')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must show evidence_with_claims').toContain('evidence_with_claims')
  expect(content, 'must show claim_label').toContain('claim_label')
  expect(content, 'must have claim-evidence-item testid').toContain('claim-evidence-item')
  expect(content, 'must show impact_sentence').toContain('impact_sentence')
})

test('@guard Guard-DU (237): ValueZonePage shows claim-level evidence (S7-1)', () => {
  const f = path.join(FE_SRC, 'pages/ValueZonePage.jsx')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must show validates claim label').toContain('validates:')
  expect(content, 'must show claim_label field').toContain('claim_label')
  expect(content, 'must have claim-evidence-item testid').toContain('claim-evidence-item')
})

// ── S8-1 Stabilization route guards ──────────────────────────────────────────

test('@guard Guard-DV (238): phase1.py stabilization-plan returns S8-1 fields (S8-1)', () => {
  const f = path.join(BE_SRC, 'routes/phase1.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must return diagnosis').toContain("'diagnosis'")
  expect(content, 'must return allowed_actions').toContain("'allowed_actions'")
  expect(content, 'must return blocked_actions').toContain("'blocked_actions'")
  expect(content, 'must return low_cost_validation_steps').toContain("'low_cost_validation_steps'")
  expect(content, 'must return review_checklist').toContain("'review_checklist'")
  expect(content, 'must have runway-update endpoint').toContain('/phase1/runway-update')
  expect(content, 'runway-update must trigger state refresh').toContain('trigger_state_refresh')
})

test('@guard Guard-DW (239): StabilizationTrackPage shows all S8-1 sections (S8-1)', () => {
  const f = path.join(FE_SRC, 'pages/StabilizationTrackPage.jsx')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must use apiService.request').toContain('apiService.request')
  expect(content, 'must NOT use apiService.get').not.toContain('apiService.get')
  expect(content, 'must show diagnosis').toContain('stabilization-diagnosis')
  expect(content, 'must show allowed actions').toContain('allowed-actions')
  expect(content, 'must show blocked actions').toContain('blocked-actions')
  expect(content, 'must show runway calculator').toContain('runway-calculator')
  expect(content, 'must show low-cost validation').toContain('low-cost-validation')
  expect(content, 'must show review checklist').toContain('review-checklist')
  expect(content, 'must call runway-update endpoint').toContain('/phase1/runway-update')
})

// ── S8-2 Professional review trigger guards ───────────────────────────────────

test('@guard Guard-DX (240): professional_review_service.py has all required domains (S8-2)', () => {
  const f = path.join(BE_SRC, 'services/professional_review_service.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have ProfessionalReviewService').toContain('class ProfessionalReviewService')
  expect(content, 'must have detect method').toContain('def detect(')
  expect(content, 'must have LEGAL domain').toContain("'LEGAL'")
  expect(content, 'must have MEDICAL_HEALTH domain').toContain("'MEDICAL_HEALTH'")
  expect(content, 'must have FINANCE_REGULATED domain').toContain("'FINANCE_REGULATED'")
  expect(content, 'must have EMPLOYMENT_IP_PATENT domain').toContain("'EMPLOYMENT_IP_PATENT'")
  expect(content, 'must have SAFETY_CRITICAL domain').toContain("'SAFETY_CRITICAL'")
  expect(content, 'must have PUBLIC_SECTOR domain').toContain("'PUBLIC_SECTOR'")
  expect(content, 'must have review_pack').toContain('review_pack')
  expect(content, 'AI must not claim legal conclusions — must have cannot_claim').toContain('cannot_claim')
  expect(content, 'must not make legal conclusions').toContain('AI must not give legal')
})

test('@guard Guard-DY (241): professional-review endpoint registered and returns correct fields (S8-2)', () => {
  const f = path.join(BE_SRC, 'routes/professional_review.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have GET /professional-review').toContain('/professional-review')
  expect(content, 'must have POST /check endpoint').toContain('/professional-review/check')
  expect(content, 'must return is_regulated').toContain('is_regulated')
  expect(content, 'must return external_ready_blocked').toContain('external_ready_blocked')
  expect(content, 'must return review_pack').toContain('review_pack')
  expect(content, 'must return compliance_notes').toContain('compliance_notes')
  expect(content, 'must return cannot_claim').toContain('cannot_claim')
  // AI must never give legal conclusions — check cannot_claim is passed through
  const mainF = path.join(BE_SRC, 'main.py')
  const mainContent = fs.readFileSync(mainF, 'utf8')
  expect(mainContent, 'must register professional_review_bp').toContain('professional_review_bp')
})

// ── S10-1 Metrics reliability guards ─────────────────────────────────────────

test('@guard Guard-DZ (242): metrics.py user-progress returns S10-1 fields (S10-1)', () => {
  const f = path.join(BE_SRC, 'routes/metrics.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must return validated_phase_count').toContain('validated_phase_count')
  expect(content, 'must return external_ready_count').toContain('external_ready_count')
  expect(content, 're_entry_after_inactivity must be tracked').toContain('re_entry_after_inactivity')
  expect(content, 'must use MeaningfulActivityService').toContain('meaningful_activity_service')
  expect(content, 'must have platform-kpis endpoint').toContain('/metrics/platform-kpis')

  // Privacy: benchmark service uses min sample
  const svcF = path.join(BE_SRC, 'services/meaningful_activity_service.py')
  const svcContent = fs.readFileSync(svcF, 'utf8')
  expect(svcContent, 'benchmark must use min sample for privacy').toContain('_BENCHMARK_MIN_SAMPLE')
  expect(svcContent, 'must never expose individual user_ids in benchmark').toContain('user_ids are never')
})

test('@guard Guard-EA (243): retired AdminAnalyticsPage stays removed (S10-1)', () => {
  expect(fs.existsSync(path.join(FE_SRC, 'pages/AdminAnalyticsPage.jsx')), 'retired page file must remain absent').toBe(false)
})

// ── S11-1 Data privacy guards ──────────────────────────────────────────────────

test('@guard Guard-EB (244): data_privacy_service.py implements real deletion (S11-1)', () => {
  const f = path.join(BE_SRC, 'services/data_privacy_service.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have DataPrivacyService').toContain('class DataPrivacyService')
  expect(content, 'must have export_user_data').toContain('def export_user_data')
  expect(content, 'must have delete_account').toContain('def delete_account')
  expect(content, 'must return receipt_id').toContain('receipt_id')
  expect(content, 'must revoke connected accounts').toContain('ExternalConnection')
  expect(content, 'must delete MetricRecord identifiable data').toContain('MetricRecord')
  expect(content, 'must retain only aggregates not fake anonymize').toContain('Irreversible aggregate')
  expect(content, 'must use real anonymization not just ID replacement').toContain('anonymized.invalid')
})

test('@guard Guard-EC (245): privacy route has export + delete + registered (S11-1)', () => {
  const f = path.join(BE_SRC, 'routes/privacy.py')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have export endpoint').toContain('/privacy/export')
  expect(content, 'must have delete endpoint').toContain('/privacy/delete-account')
  expect(content, 'must require DELETE MY ACCOUNT confirm').toContain('DELETE MY ACCOUNT')
  expect(content, 'must return deletion receipt').toContain('receipt')
  expect(content, 'must have connected-accounts endpoint').toContain('/privacy/connected-accounts')

  const mainF = path.join(BE_SRC, 'main.py')
  const mainContent = fs.readFileSync(mainF, 'utf8')
  expect(mainContent, 'must register privacy_bp').toContain('privacy_bp')
})

test('@guard Guard-ED (246): PrivacyPage has export, delete, and receipt sections (S11-1)', () => {
  const f = path.join(FE_SRC, 'pages/PrivacyPage.jsx')
  const receiptPage = path.join(FE_SRC, 'pages/AccountDeletionConfirmationPage.jsx')
  const content = fs.readFileSync(f, 'utf8')
  const receiptContent = fs.readFileSync(receiptPage, 'utf8')
  expect(content, 'must have export-data testid').toContain('export-data')
  expect(content, 'must have connected-accounts testid').toContain('connected-accounts')
  expect(content, 'must have delete-account testid').toContain('delete-account')
  expect(receiptContent, 'confirmation page must have deletion-receipt testid').toContain('deletion-receipt')
  expect(content, 'must call export endpoint').toContain('/v1/privacy/export')
  expect(content, 'must call delete endpoint').toContain('/v1/privacy/delete-account')
  expect(content, 'must require confirmation text').toContain('DELETE MY ACCOUNT')
  expect(content, 'must use apiService.request').toContain('apiService.request')
})

// ── S12-1 Full QA suite guard ─────────────────────────────────────────────────

test('@guard Guard-EE (247): all-clicks.spec.js exists with complete QA suite (S12-1)', () => {
  const f = path.join(PLAYWRIGHT_DIR, 'tests/all-clicks.spec.js')
  const content = fs.readFileSync(f, 'utf8')
  expect(content, 'must have AQ-1 page navigation suite').toContain('Suite AQ-1')
  expect(content, 'must have AQ-2 API error suite').toContain('Suite AQ-2')
  expect(content, 'must have AQ-3 duplicated next action guard').toContain('Suite AQ-3')
  expect(content, 'must have AQ-4 debug token guard').toContain('Suite AQ-4')
  expect(content, 'must have AQ-5 visual viewport tests').toContain('Suite AQ-5')
  expect(content, 'must test 1920 viewport').toContain('1920')
  expect(content, 'must test 1366 viewport').toContain('1366')
  expect(content, 'must test mobile viewport').toContain('375')
  expect(content, 'must check for forbidden tokens').toContain('FORBIDDEN_TOKENS')
  expect(content, 'must check PHASE_7_REPORT token').toContain('PHASE_7_REPORT')
  expect(content, 'must screenshot on test run').toContain('screenshot')
  expect(content, 'must cover privacy page').toContain('/privacy')
  expect(content, 'must cover strategy-engine').toContain('/strategy-engine')
  expect(content, 'must cover evidence-ledger').toContain('/evidence-ledger')
})










