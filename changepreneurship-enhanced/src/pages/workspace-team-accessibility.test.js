import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./WorkspaceTeamPage.jsx', import.meta.url), 'utf8')

test('workspace team page uses authenticated workspace APIs with role-limited controls', () => {
  assert.match(source, /apiService\.get\('\/v1\/workspaces'\)/)
  assert.match(source, /apiService\.post\('\/v1\/workspaces', \{ name \}\)/)
  assert.match(source, /apiService\.get\(`\/v1\/workspaces\/\$\{workspaceId\}\/members`\)/)
  assert.match(source, /apiService\.patch\(`\/v1\/workspaces\/\$\{selectedWorkspace\.id\}\/members\/\$\{member\.id\}`/)
  assert.match(source, /function canManage\(role, targetRole\)/)
  assert.match(source, /aria-live="polite"/)
  assert.match(source, /Invitation request accepted\. If the account is eligible, it can access this workspace\./)
  assert.doesNotMatch(source, /setNotice\('Team member added\.'\)\s*loadMembers\(selectedWorkspace\.id\)/)
  assert.match(source, /<ul aria-label="Workspace members"/)
  assert.match(source, /htmlFor="workspace-name"/)
  assert.match(source, /window\.confirm\(`Remove \$\{member\.username \|\| member\.email \|\| 'this member'\} from \$\{selectedWorkspace\.name\}\?`\)/)
  assert.match(source, /pb-8 pt-16 sm:px-6 md:py-8/)
})
