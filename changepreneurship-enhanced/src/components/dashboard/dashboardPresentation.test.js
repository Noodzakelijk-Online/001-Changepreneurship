import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { resolveActionPath } from '../../lib/assessmentPhases.js'
import { dashboardNextActionLabel, dashboardWarningLabel } from './dashboardPresentation.js'

const phases = [
  ['self_discovery', 'Jouw vertrekpunt', 'Your starting point'],
  ['idea_discovery', 'Je idee', 'Your idea'],
  ['market_research', 'Je markt', 'Your market'],
  ['business_pillars', 'Je onderneming', 'Your business'],
  ['product_concept_testing', 'Je concept', 'Your concept'],
  ['business_development', 'Je groei', 'Your growth'],
  ['business_prototype_testing', 'Je praktijkproef', 'Your real-world test'],
]

for (const [type, nl, en] of [
  ['START_PHASE', 'Begin met stap', 'Start phase'],
  ['CONTINUE_PHASE', 'Ga verder met stap', 'Continue phase'],
  ['VALIDATE_PHASE', 'Onderbouw stap', 'Validate phase'],
]) {
  for (const [index, [phaseId, nlTitle, enTitle]] of phases.entries()) {
    test(`${type} phase ${index + 1} has human EN/NL labels without changing canonical routing`, () => {
      const action = Object.freeze({
        id: 'server-action', source: 'venture_state', type, phase: index + 1, phase_id: phaseId,
        message: `Continue Phase ${index + 1}: English assessment name`, url: '/assessment',
        requires_approval: true, blocks: ['next_phase_access'],
      })
      const original = JSON.stringify(action)
      const path = resolveActionPath(action, null)
      assert.equal(dashboardNextActionLabel(action, 'nl'), `${nl} ${index + 1}: ${nlTitle}`)
      assert.equal(dashboardNextActionLabel(action, 'en'), `${en} ${index + 1}: ${enTitle}`)
      assert.equal(JSON.stringify(action), original)
      assert.equal(resolveActionPath(action, null), path)
      if (type === 'VALIDATE_PHASE') assert.equal(path, '/evidence-ledger')
    })
  }
}

test('numeric legacy phase and action_type use canonical phase identity', () => {
  const action = { action_type: 'CONTINUE_PHASE', phase: 2, message: 'Continue Phase 2: Idea Discovery Assessment' }
  assert.equal(dashboardNextActionLabel(action, 'nl'), 'Ga verder met stap 2: Je idee')
  assert.equal(dashboardNextActionLabel(action, 'en'), 'Continue phase 2: Your idea')
  assert.equal(resolveActionPath(action), '/assessment/idea-discovery')
})

for (const [type, nl, en] of [
  ['RESOLVE_BLOCKER', 'Pak eerst de blokkade aan', 'Resolve the blocker first'],
  ['ADD_DIRECT_EVIDENCE', 'Voeg direct klantbewijs toe', 'Add direct customer evidence'],
  ['ADD_EVIDENCE', 'Voeg bewijs toe', 'Add evidence'],
]) {
  test(`${type} uses localized identity rather than arbitrary message replacements`, () => {
    const action = { type, message: 'Server compatibility label' }
    assert.equal(dashboardNextActionLabel(action, 'nl'), nl)
    assert.equal(dashboardNextActionLabel(action, 'en'), en)
  })
}

test('unknown/custom or incomplete actions preserve the exact supplied message', () => {
  for (const action of [
    { type: 'MY_CUSTOM_ACTION', message: 'Continue Phase 2: mijn_eigen wording' },
    { message: 'Continue Phase 2: Idea Discovery Assessment' },
    { type: 'CONTINUE_PHASE', phase_id: 'custom_phase', phase: 2, message: 'Mijn eigen volgende stap' },
    { type: 'START_PHASE', message: 'My custom instructions' },
    { type: 'constructor', message: 'Custom constructor message' },
    { type: { toString: {} }, message: 'Unknown structured identity' },
  ]) {
    assert.equal(dashboardNextActionLabel(action, 'nl'), action.message)
    assert.equal(dashboardNextActionLabel(action, 'en'), action.message)
  }
  assert.equal(dashboardNextActionLabel({ title: 'Eigen titel' }, 'nl'), 'Eigen titel')
})

test('absent action shows localized unknown state, not an invented next phase', () => {
  assert.equal(dashboardNextActionLabel(null, 'nl'), 'Je venture heeft nog geen bevestigde volgende stap.')
  assert.equal(dashboardNextActionLabel(undefined, 'en'), 'Your venture has no confirmed next step yet.')
})

for (const [code, activity, nl, en] of [
  ['DO_NOT_CONTACT_INVESTORS_YET', 'investor_pitch', 'Investeerders benaderen', 'Investor outreach'],
  ['DO_NOT_BUILD_PRODUCT_YET', 'product_build', 'Een product bouwen', 'Building a product'],
  ['DO_NOT_SPEND_ON_BRANDING_YET', 'branding_spend', 'Geld aan branding besteden', 'Branding spend'],
  ['DO_NOT_BUILD_COMPLEX_TECH_YET', 'complex_tech_build', 'Complexe technologie bouwen', 'Complex technology build'],
  ['DO_NOT_HIRE_TEAM_YET', 'team_hiring', 'Mensen aannemen', 'Hiring a team'],
  ['DO_NOT_LAUNCH_YET', 'public_launch', 'Publiek lanceren', 'Public launch'],
  ['DO_NOT_TREAT_AI_AS_VALIDATION', 'phase_gate_unlock', 'AI als bewijs gebruiken', 'Treating AI as validation'],
  ['FOUNDER_SPEND_GATE_REQUIRED', 'paid_build_or_agency_spend', 'Betaald bouwen of bureaus inschakelen', 'Paid builds or agency work'],
  ['FOUNDER_NO_CODE_FIRST', 'custom_software_build', 'Maatwerksoftware bouwen', 'Custom software development'],
  ['FOUNDER_COMPLIANCE_REVIEW_REQUIRED', 'regulated_external_commitment', 'Toezeggingen in een gereguleerde sector', 'Regulated-sector commitments'],
  ['GET_PROFESSIONAL_ADVICE_FIRST', 'regulated_build_or_launch', 'Bouwen of lanceren in een gereguleerde sector', 'Building or launching in a regulated sector'],
]) {
  test(`${code} and ${activity} have EN/NL titles without translating reason or clearance`, () => {
    const warning = Object.freeze({
      code, activity, severity: 'HIGH', reason: 'My own reason: team hiring',
      cleared_by: 'Mijn afspraak met Nicolai', referral_url: '/get-professional-help?type=REGULATORY',
    })
    const original = JSON.stringify(warning)
    assert.equal(dashboardWarningLabel(warning, 'nl'), nl)
    assert.equal(dashboardWarningLabel(warning, 'en'), en)
    assert.equal(dashboardWarningLabel({ activity }, 'nl'), nl)
    assert.equal(JSON.stringify(warning), original)
  })
}

test('canonical warning code takes precedence while custom unknown text stays untouched', () => {
  assert.equal(dashboardWarningLabel({ code: 'DO_NOT_HIRE_TEAM_YET', activity: 'unknown' }, 'nl'), 'Mensen aannemen')
  assert.equal(dashboardWarningLabel({ activity: 'My_custom warning' }, 'nl'), 'My_custom warning')
  assert.equal(dashboardWarningLabel({ code: 'constructor' }, 'nl'), 'constructor')
  assert.equal(dashboardWarningLabel({ title: 'Eigen waarschuwing' }, 'en'), 'Eigen waarschuwing')
  assert.equal(dashboardWarningLabel(null, 'nl'), 'Aandachtspunt')
})

test('dashboard renders the presentation helpers while retaining canonical route and safety filtering', () => {
  const source = fs.readFileSync(new URL('./UnifiedDashboard.jsx', import.meta.url), 'utf8')
  assert.ok(/const actionTitle = dashboardNextActionLabel\(nextAction, locale\)/.test(source), 'hero uses localized presentation')
  assert.ok(/<summary>\{dashboardWarningLabel\(w, locale\)\}<\/summary>/.test(source), 'warning summaries use localized presentation')
  assert.ok(/const nextPath = resolveActionPath\(nextAction, null\)/.test(source), 'route stays canonical')
  assert.ok(/w\.severity === 'HIGH'/.test(source), 'warning selection stays canonical')
  assert.ok(/\{w\.reason\}/.test(source), 'warning reason is preserved')
  assert.ok(/\{w\.cleared_by\}/.test(source), 'clearance requirement is preserved')
  assert.ok(/to=\{w\.referral_url\}/.test(source), 'referral route is preserved')
})

test('journey overview shares the action label and preserves the localized assessment fallback', () => {
  const source = fs.readFileSync(new URL('../assessment/JourneyRoadmap.jsx', import.meta.url), 'utf8')
  assert.ok(source.includes("from '../dashboard/dashboardPresentation.js'"), 'shared presentation helper is imported')
  assert.ok(/nextAction \? dashboardNextActionLabel\(nextAction, locale\)/.test(source), 'canonical next action uses shared label')
  assert.ok(/const route = resolveActionPath\(nextAction, null\)/.test(source), 'canonical route stays unchanged')
  assert.ok(/nextJourneyStage\(phaseGates, locale\)/.test(source), 'assessment fallback uses the display locale')
  assert.ok(/next \? next\.title/.test(source), 'fallback identifies the real assessment')
})
