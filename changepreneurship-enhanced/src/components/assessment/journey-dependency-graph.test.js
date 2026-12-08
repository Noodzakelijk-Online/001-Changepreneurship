import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

import {
  PHASE3_LOGICAL_SECTION_ORDER,
  PHASE1_DOWNSTREAM_MAP,
  mapOnboardingToPhase1Prefill,
  resolveQuestionDependencies,
  resolveActiveStaleInfo,
} from './journeyDependencyGraph.js'
import { SkipLogicEngine } from '../../contexts/AdaptiveAssessmentEngine.js'
import { SECTION_PRESENTATION } from './assessmentPresentation.js'

const HERE = path.dirname(fileURLToPath(import.meta.url))

test('PHASE3_LOGICAL_SECTION_ORDER places problem analysis before competitors', () => {
  assert.deepEqual(PHASE3_LOGICAL_SECTION_ORDER, [
    'problem-classification',
    'customer-research',
    'stakeholder-mapping',
    'competitive-analysis',
    'market-validation',
    'research-insights',
  ])

  const marketResearchSrc = fs.readFileSync(path.join(HERE, 'MarketResearchTools.jsx'), 'utf8')
  assert.match(marketResearchSrc, /useState\('problem-classification'\)/)
  const problemPos = marketResearchSrc.indexOf("id: 'problem-classification'")
  const customerPos = marketResearchSrc.indexOf("id: 'customer-research'")
  const competitorPos = marketResearchSrc.indexOf("id: 'competitive-analysis'")
  assert.ok(problemPos > 0 && problemPos < customerPos && customerPos < competitorPos)

  // Preserve SECTION_PRESENTATION[3] key order required by assessmentPresentation.test.js
  assert.deepEqual(Object.keys(SECTION_PRESENTATION[3]), [
    'competitive-analysis',
    'customer-research',
    'stakeholder-mapping',
    'problem-classification',
    'market-validation',
    'research-insights',
  ])
})

test('mapOnboardingToPhase1Prefill carries onboarding answers safely', () => {
  const ctx = {
    stages: {
      onboarding: {
        answers: {
          q_problem: 'Clinics waste 10 hours a week reconciling manual PDF invoices',
          q_who: 'Independent dental and physiotherapy clinic managers',
          q_evidence: 'customerConversations',
          q_runway: 'threeToSixMonths',
          q_time: 'fiveToFifteenHours',
          q_fear: 'Sales cycles taking longer than runway',
        },
      },
    },
  }
  const { values, sources } = mapOnboardingToPhase1Prefill(ctx)
  assert.equal(values.idea_description, 'Clinics waste 10 hours a week reconciling manual PDF invoices')
  assert.equal(values.target_user_description, 'Independent dental and physiotherapy clinic managers')
  assert.equal(values.has_spoken_to_users, 'yes_briefly')
  assert.equal(values.financial_runway_months, 4)
  assert.equal(values.weekly_available_hours, 10)
  assert.equal(values.primary_fear, 'Sales cycles taking longer than runway')
  assert.equal(sources.idea_description, 'Onboarding')
  assert.ok(Array.isArray(PHASE1_DOWNSTREAM_MAP.idea_description))
})

test('resolveQuestionDependencies surfaces upstream items, conversion metric, and warnings', () => {
  const allAssessmentData = {
    idea_discovery: {
      responses: {
        'core-alignment': {
          'core-problem': 'Manual clinic billing causes late payments',
        },
      },
    },
    market_research: {
      responses: {
        'problem-classification': {
          'problem-urgency': '9',
          'problem-severity': 'high',
        },
        'market-validation': {
          'validation-method': 'interviews',
        },
      },
    },
    business_pillars: {
      responses: {
        'customer-segmentation': { 'segment-priority': 'Mid-size Dutch clinics' },
        'financial-planning': { 'funding-strategy': 'Bootstrapped' },
      },
    },
    product_concept_testing: {
      responses: {
        'test-execution': { 'pct-s2-2': '20' },
        'customer-response': { 'pct-s3-5': '6' },
      },
    },
  }
  const journeyContext = {
    stages: {
      phase_1: {
        runway_months: 3,
        weekly_available_hours: 4,
        has_non_compete: true,
        employer_ip_risk: true,
        paying_customers_exist: false,
      },
      phase_2: { sector_family: 'health_wellness_care', problem_statement: 'Manual clinic billing' },
    },
  }

  const p3Bridge = resolveQuestionDependencies({
    phaseNumber: 3,
    sectionId: 'customer-research',
    questionId: 'primary-persona',
    journeyContext,
    allAssessmentData,
    currentPhaseResponses: {},
  })
  assert.ok(p3Bridge.upstreamItems.length > 0)

  const pctConversion = resolveQuestionDependencies({
    phaseNumber: 5,
    sectionId: 'customer-response',
    questionId: 'pct-s3-5',
    journeyContext,
    allAssessmentData,
    currentPhaseResponses: { 'test-execution': { 'pct-s2-2': '20' }, 'customer-response': { 'pct-s3-5': '6' } },
  })
  assert.ok(pctConversion.liveConversionMetric)
  assert.match(pctConversion.liveConversionMetric, /30%/)

  const liveOverridePct = resolveQuestionDependencies({
    phaseNumber: 5,
    sectionId: 'customer-response',
    questionId: 'pct-s3-5',
    journeyContext,
    allAssessmentData: {},
    currentPhaseResponses: { 'test-execution': { 'pct-s2-2': '10' }, 'customer-response': { 'pct-s3-5': '5' } },
  })
  assert.match(liveOverridePct.liveConversionMetric, /50%/)

  const legalBridge = resolveQuestionDependencies({
    phaseNumber: 6,
    sectionId: 'operations',
    questionId: 'bd-s4-1',
    journeyContext,
    allAssessmentData,
    currentPhaseResponses: {},
  })
  assert.ok(legalBridge.consistencyWarnings.length > 0)
})

test('SkipLogicEngine skips pt-s1-2 when pt-s1-1 is none', () => {
  const skipped = SkipLogicEngine.getSkippedQuestions({ 'pt-s1-1': 'none' })
  assert.ok(skipped.includes('pt-s1-2'))
})

test('Phases 1-7, VentureBuilderPage, and StartupToolkitPage wire journey bridges', () => {
  for (const file of [
    'Phase1Form.jsx',
    'IdeaDiscoveryAssessment.jsx',
    'MarketResearchTools.jsx',
    'BusinessPillarsPlanning.jsx',
    'ProductConceptTesting.jsx',
    'BusinessDevelopmentDecisionMaking.jsx',
    'BusinessPrototypeTesting.jsx',
  ]) {
    const src = fs.readFileSync(path.join(HERE, file), 'utf8')
    if (file === 'Phase1Form.jsx') {
      assert.match(src, /mapOnboardingToPhase1Prefill/)
      assert.doesNotMatch(src, /PHASE1_DOWNSTREAM_MAP/)
      assert.match(src, /AnswerCoachPanel/)
      assert.match(src, /SmartQuestionNavigator/)
    } else {
      assert.match(src, /journeyContext=\{journeyContext\}/)
      assert.match(src, /allAssessmentData=\{assessmentData\}/)
    }
  }

  const builderSrc = fs.readFileSync(path.resolve(HERE, '../../pages/VentureBuilderPage.jsx'), 'utf8')
  assert.match(builderSrc, /\/v1\/journey\/context/)
  assert.match(builderSrc, /venture_builder_seed/)

  const toolkitSrc = fs.readFileSync(path.resolve(HERE, '../../pages/StartupToolkitPage.jsx'), 'utf8')
  assert.match(toolkitSrc, /\/v1\/journey\/context/)
  assert.match(toolkitSrc, /applyJourneyPrefill/)
})

test('resolveQuestionDependencies exposes CKPG v3.0 node_index data when present', () => {
  const v3Context = {
    dependency_graph_version: '3.0',
    stages: { phase_1: { runway_months: 4 }, phase_2: {} },
    knowledge_graph: {
      node_index: {
        'P3:primary-persona': {
          downstream_ripple: [
            { node_id: 'P4:target-segments', phase_code: 'P4', hop: 1 },
            { node_id: 'P6:bd-s1-3', phase_code: 'P6', hop: 2 },
          ],
          computed_formulas: [
            {
              id: 'FX_LTV_CAC_RATIO',
              status: 'computed',
              title_en: 'LTV : CAC Ratio',
              result_display_en: 'LTV:CAC = 3.2:1',
            },
          ],
          matched_chapters: [
            { id: 'CH-01', title_en: 'Ch. 1', summary_en: 'Market niche focus' },
          ],
          matched_failure_rules: [
            { id: 'FP_NO_NICHE', severity: 'warning', title_en: 'Broad target' },
          ],
          stale_info: {
            is_stale: true,
            reason_en: 'Upstream inputs changed: Target User. Review if your answer here still holds.',
          },
        },
      },
    },
  }

  const resolved = resolveQuestionDependencies({
    phaseNumber: 3,
    sectionId: 'customer-research',
    questionId: 'primary-persona',
    journeyContext: v3Context,
    allAssessmentData: {},
    currentPhaseResponses: {},
  })

  assert.equal(resolved.canonicalNodeId, 'P3:primary-persona')
  assert.equal(resolved.transitiveDownstream.length, 2)
  assert.equal(resolved.computedFormulas[0].id, 'FX_LTV_CAC_RATIO')
  assert.equal(resolved.matchedChapters[0].id, 'CH-01')
  assert.equal(resolved.matchedFailureRules[0].id, 'FP_NO_NICHE')
  assert.equal(resolved.staleInfo.is_stale, true)

  assert.equal(resolveActiveStaleInfo(resolved, {})?.is_stale, true)
  assert.equal(resolveActiveStaleInfo(resolved, { 'P3:primary-persona': true }), null)
  assert.equal(
    resolveActiveStaleInfo({ canonicalNodeId: 'P3:primary-persona', staleInfo: { is_stale: false } }, {}),
    null
  )

  const shellSrc = fs.readFileSync(path.join(HERE, 'AssessmentShell.jsx'), 'utf8')
  assert.match(shellSrc, /dependencyMeta\?\.staleInfo\?\.is_stale/)
})
