import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./WorkspaceTeamPage.jsx', import.meta.url), 'utf8')

function extractFunction(name) {
  const start = source.indexOf(`function ${name}(`)
  assert.notEqual(start, -1, `${name} must remain an executable page helper`)
  const bodyStart = source.indexOf('{', start)
  let depth = 0

  for (let index = bodyStart; index < source.length; index += 1) {
    if (source[index] === '{') depth += 1
    if (source[index] === '}') depth -= 1
    if (depth === 0) return source.slice(start, index + 1)
  }

  throw new Error(`Could not extract ${name}`)
}

function loadRaceHelpers() {
  const helperSource = [
    extractFunction('isCurrentWorkspaceResult'),
    extractFunction('isCurrentWorkspaceLoad'),
    extractFunction('pageAfterRemoval'),
    extractFunction('workspaceSavingSet'),
  ].join('\n')

  return Function(`
    ${helperSource}
    return { isCurrentWorkspaceResult, isCurrentWorkspaceLoad, pageAfterRemoval, workspaceSavingSet }
  `)()
}

test('late workspace A results are rejected after workspace B becomes active', () => {
  const { isCurrentWorkspaceResult } = loadRaceHelpers()
  const requestWorkspaceId = 101
  let activeWorkspaceId = requestWorkspaceId

  assert.equal(isCurrentWorkspaceResult(requestWorkspaceId, activeWorkspaceId), true)
  activeWorkspaceId = 202
  assert.equal(isCurrentWorkspaceResult(requestWorkspaceId, activeWorkspaceId), false)
})

test('an older load for the same workspace cannot replace a newer load', () => {
  const { isCurrentWorkspaceLoad } = loadRaceHelpers()

  assert.equal(isCurrentWorkspaceLoad(101, 101, 1, 2), false)
  assert.equal(isCurrentWorkspaceLoad(101, 101, 2, 2), true)
  assert.equal(isCurrentWorkspaceLoad(101, 202, 2, 2), false)
})

test('removing the final visible member returns to the preceding valid page', () => {
  const { pageAfterRemoval } = loadRaceHelpers()

  assert.equal(pageAfterRemoval(2, 1), 1)
  assert.equal(pageAfterRemoval(3, 1), 2)
  assert.equal(pageAfterRemoval(3, 2), 3)
  assert.equal(pageAfterRemoval(1, 1), 1)
})

test('busy state remains independently keyed while multiple workspaces have requests in flight', () => {
  const { workspaceSavingSet } = loadRaceHelpers()
  let saving = new Set()

  saving = workspaceSavingSet(saving, 101, true)
  saving = workspaceSavingSet(saving, 202, true)
  saving = workspaceSavingSet(saving, 101, false)

  assert.deepEqual([...saving], [202])
})

test('invitation and review handlers apply responses only to their request workspace', () => {
  const inviteFlow = source.slice(
    source.indexOf('async function inviteMember'),
    source.indexOf('async function copyInvitation'),
  )
  const reviewFlow = source.slice(
    source.indexOf('async function submitForReview'),
    source.indexOf('return (', source.indexOf('async function submitForReview')),
  )

  assert.match(inviteFlow, /const workspaceId = selectedWorkspace\.id/)
  assert.match(inviteFlow, /isCurrentWorkspaceResult\(workspaceId, activeWorkspaceIdRef\.current\)/)
  assert.match(reviewFlow, /const workspaceId = selectedWorkspace\.id/g)
  assert.match(reviewFlow, /isCurrentWorkspaceResult\(workspaceId, activeWorkspaceIdRef\.current\)/g)
})
