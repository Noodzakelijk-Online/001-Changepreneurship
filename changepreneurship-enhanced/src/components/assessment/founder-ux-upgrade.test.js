import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

import { evaluateLocalDraftClarity, hasMeaningfulDraft } from './answerCoachState.js'
import { filterNavigatorItems, resolveReturnTarget, summarizeAnswerPreview } from './smartQuestionNavigatorState.js'
import { STEP_ZERO_STAGE, journeyStages, presentStepZeroStage } from '../../lib/journeyPresentation.js'
import { phaseIdToAssessmentPath, phaseIdToSlug, slugToPhaseId } from '../../lib/assessmentPhases.js'
import { isPhaseAccessible } from '../../lib/phaseAccess.js'

const HERE = path.dirname(fileURLToPath(import.meta.url))

test('evaluateLocalDraftClarity gives immediate EN/NL guidance for empty, vague, and specific answers', () => {
  assert.equal(hasMeaningfulDraft('   '), false)
  assert.equal(evaluateLocalDraftClarity('', 'idea_description', 'nl').level, 'stuck')
  assert.equal(evaluateLocalDraftClarity('An app for everyone', 'idea_description', 'en').level, 'stuck')
  const concrete = evaluateLocalDraftClarity(
    'Solo dental clinic owners in Utrecht save 6 hours every week by automating invoice checks instead of manual spreadsheets',
    'idea_description',
    'en',
  )
  assert.equal(concrete.level, 'clear_and_specific')
  assert.ok(concrete.score >= 75)
})

test('smartQuestionNavigatorState previews answers, filters, and resolves return-to-step pill', () => {
  const items = [
    { id: 'q1', index: 0, title: 'Your idea', answered: true, locked: false, preview: summarizeAnswerPreview('Invoice tool', 'en') },
    { id: 'q2', index: 1, title: 'Target buyer', answered: true, locked: false, preview: summarizeAnswerPreview('', 'en') },
    { id: 'q3', index: 2, title: 'Weekly hours', answered: false, locked: false, preview: '10' },
  ]
  assert.equal(items[1].preview, 'Not answered yet')
  assert.equal(filterNavigatorItems(items, { filter: 'answered' }).length, 2)
  assert.equal(filterNavigatorItems(items, { query: 'invoice' }).map(i => i.id).join(','), 'q1')
  assert.deepEqual(resolveReturnTarget({ currentIndex: 0, furthestIndex: 2, items }), { index: 2, title: 'Weekly hours' })
  assert.equal(resolveReturnTarget({ currentIndex: 2, furthestIndex: 2, items }), null)
})

test('Step 0 entrepreneurial readiness stays accessible without altering 7 canonical phase stages', () => {
  assert.equal(journeyStages.length, 7)
  assert.equal(STEP_ZERO_STAGE.stepNumber, 0)
  assert.equal(slugToPhaseId('founder-readiness-check'), 'founder_readiness_check')
  assert.equal(phaseIdToSlug('founder_readiness_check'), 'founder-readiness-check')
  assert.equal(phaseIdToAssessmentPath('founder_readiness_check'), '/assessment/founder-readiness-check')
  assert.equal(isPhaseAccessible({}, 'founder_readiness_check', false), true)

  const unassessed = presentStepZeroStage(null, 'nl')
  assert.equal(unassessed.state, 'not_started')
  const completed = presentStepZeroStage({ completed: true, score: 85 }, 'en')
  assert.equal(completed.state, 'validated')
  assert.match(completed.statusLabel, /85%/)
})

test('End-user AssessmentShell and Phase1Form hide internal Feeds chips while keeping Coach and Smart Navigator', () => {
  const p1Src = fs.readFileSync(path.join(HERE, 'Phase1Form.jsx'), 'utf8')
  const shellSrc = fs.readFileSync(path.join(HERE, 'AssessmentShell.jsx'), 'utf8')
  const apiSrc = fs.readFileSync(path.resolve(HERE, '../../services/api.js'), 'utf8')

  assert.doesNotMatch(p1Src, /Voedt:|Feeds:/)
  assert.doesNotMatch(shellSrc, /Feeds into:|cp-guided-downstream/)
  assert.match(shellSrc, /AnswerCoachPanel/)
  assert.match(shellSrc, /SmartQuestionNavigator/)
  assert.match(apiSrc, /async coachAssessmentAnswer\(/)
  assert.match(apiSrc, /async getStep0FounderFit\(/)
  assert.match(apiSrc, /async saveStep0FounderFit\(/)
})

test('Step 0, AnswerCoachPanel, JourneyRoadmap, and JourneyStageStrip fail closed on !res?.success API responses', () => {
  const step0Src = fs.readFileSync(path.join(HERE, 'FounderReadinessStep0.jsx'), 'utf8')
  const coachSrc = fs.readFileSync(path.join(HERE, 'AnswerCoachPanel.jsx'), 'utf8')
  const roadmapSrc = fs.readFileSync(path.join(HERE, 'JourneyRoadmap.jsx'), 'utf8')
  const stripSrc = fs.readFileSync(path.join(HERE, 'JourneyStageStrip.jsx'), 'utf8')

  const step0SuccessChecks = step0Src.match(/if\s*\(\s*!res\?\.success/g) || []
  assert.equal(step0SuccessChecks.length, 2, 'Both load and handleSave in FounderReadinessStep0 must check !res?.success')
  assert.doesNotMatch(step0Src, /const (payload|saved) = res\?\.data \|\| res/)

  assert.match(coachSrc, /if\s*\(\s*!res\?\.success/)
  assert.doesNotMatch(coachSrc, /const payload = res\?\.data \|\| res/)

  assert.match(roadmapSrc, /res\?\.success && res\.data/)
  assert.doesNotMatch(roadmapSrc, /res\?\.data \|\| res/)

  assert.match(stripSrc, /!res\?\.success \|\| !res\.data/)
  assert.doesNotMatch(stripSrc, /res\?\.data \|\| res/)
})
