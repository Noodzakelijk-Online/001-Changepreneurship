import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./WorkspaceTeamPage.jsx', import.meta.url), 'utf8')

test('workspace team page uses authenticated workspace APIs with role-limited controls', () => {
  assert.match(source, /apiService\.get\(`\/v1\/workspaces\?page=\$\{page\}&per_page=\$\{PAGE_SIZE\}`\)/)
  assert.match(source, /apiService\.post\('\/v1\/workspaces', \{ name \}\)/)
  assert.match(source, /apiService\.get\(`\/v1\/workspaces\/\$\{workspaceId\}\/members\?page=\$\{page\}&per_page=\$\{PAGE_SIZE\}`\)/)
  assert.match(source, /apiService\.patch\(`\/v1\/workspaces\/\$\{workspaceId\}\/members\/\$\{member\.id\}`/)
  assert.match(source, /function canManage\(role, targetRole\)/)
  assert.match(source, /aria-live="polite"/)
  assert.match(source, /t\('workspace\.notice\.invited'\)/)
  assert.match(source, /result\.data\?\.invitation_token/)
  assert.match(source, /url\.hash = new URLSearchParams\(\{ token \}\)\.toString\(\)/)
  assert.match(source, /t\('workspace\.invitation\.noEmail'/)
  assert.match(source, /navigator\.clipboard\?\.writeText/)
  assert.match(source, /readOnly value=\{invitation\.link\}/)
  assert.match(source, /readOnly value=\{invitation\.code\}/)
  assert.match(source, /review-actions\/\$\{actionId\}\/submit/)
  assert.match(source, /review-actions\/\$\{actionId\}\/decision/)
  assert.match(source, /review-actions\?page=\$\{page\}&limit=\$\{PAGE_SIZE\}/)
  assert.match(source, /action\.user_id !== user\?\.id/)
  assert.doesNotMatch(source, /setNotice\('Team member added\.'\)\s*loadMembers\(selectedWorkspace\.id\)/)
  assert.match(source, /<ul aria-label=\{t\('workspace\.membersLabel'\)\}/)
  assert.match(source, /htmlFor="workspace-name"/)
  assert.match(source, /window\.confirm\(t\('workspace\.confirmRemove'/)
  assert.match(source, /pb-8 pt-16 sm:px-6 md:py-8/)
  assert.doesNotMatch(source, /localStorage/)

  const inviteFlow = source.slice(source.indexOf('async function inviteMember'), source.indexOf('async function updateMemberRole'))
  assert.doesNotMatch(inviteFlow, /loadMembers\(/)
})
