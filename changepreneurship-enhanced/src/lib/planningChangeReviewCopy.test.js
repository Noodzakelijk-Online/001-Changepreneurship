import assert from 'node:assert/strict'
import test from 'node:test'
import { localizePlanningChangeNextAction, PLANNING_PRIORITY_CONTEXT_ISSUE } from './planningChangeReviewCopy.js'

test('priority-context next action follows the selected Dutch locale without exposing internal terms', () => {
  const result = localizePlanningChangeNextAction(
    'Record the reason for this priority and the capacity assumptions it depends on; no work is ranked or allocated.',
    [PLANNING_PRIORITY_CONTEXT_ISSUE],
    'nl',
  )
  assert.equal(result, 'Leg de reden voor deze prioriteit en de bijbehorende capaciteitsaannames vast; werk wordt niet gerangschikt of verdeeld.')
  assert.doesNotMatch(result, /framework|begrensde rationaliteit|bias/i)
})

test('all other locales preserve the backend action and unrelated issue lists do not replace it', () => {
  const action = 'Review the timing and the remaining assumptions.'
  assert.equal(localizePlanningChangeNextAction(action, [PLANNING_PRIORITY_CONTEXT_ISSUE], 'en'), action)
  assert.equal(localizePlanningChangeNextAction(action, ['planning_change_review_due'], 'nl'), action)
})
