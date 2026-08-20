import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { messages, translate } from '../i18n.js'

const source = readFileSync(new URL('./ConnectedAccountsPage.jsx', import.meta.url), 'utf8')

test('connected accounts renders truthful retryable EN/NL states', () => {
  assert.match(source, /from ['"]\.\.\/contexts\/I18nContext\.jsx['"]/)
  assert.match(source, /const loadConnections = useCallback\(async \(requestedPage = 1\) =>/)
  assert.match(source, /if \(!res\.success\) \{[\s\S]*setLoadError[\s\S]*return/)
  assert.match(source, /res\.error \|\| res\.data\?\.error \|\| t\('connections\.error\.load'\)/)
  assert.match(source, /res\.error \|\| res\.data\?\.error \|\| t\('connections\.error\.revoke'\)/)
  assert.match(source, /res\.data\.connections\.filter\(connection => connection\?\.is_active === true\)/)
  assert.match(source, /conn\.external_display_name[\s\S]*\|\| conn\.external_account_email[\s\S]*\|\| conn\.smtp_username/)
  assert.doesNotMatch(source, /conn\.account_identifier/)
  assert.match(source, /loadError && connections\.length === 0 \? null/)
  assert.match(source, /async function revoke\(id\) \{[\s\S]*if \(!res\.success\) \{[\s\S]*return[\s\S]*setConnections\(prev => prev\.filter/)
  assert.doesNotMatch(source, /Coming soon|LINKEDIN|CALENDAR/)

  for (const locale of ['en', 'nl']) {
    for (const key of [
      'connections.title',
      'connections.error.load',
      'connections.error.revoke',
      'connections.empty.title',
      'connections.revoke',
    ]) {
      assert.ok(messages[locale][key], `${locale} is missing ${key}`)
    }
  }
  assert.equal(translate('nl', 'connections.title'), 'Gekoppelde accounts')
})
