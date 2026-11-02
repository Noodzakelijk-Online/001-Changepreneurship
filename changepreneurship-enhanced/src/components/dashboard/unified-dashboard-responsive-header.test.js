import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(
  new URL('./UnifiedDashboard.jsx', import.meta.url),
  'utf8',
)
const styles = readFileSync(new URL('../../styles/experience.css', import.meta.url), 'utf8')

test('dashboard header stacks and keeps both actions reachable on narrow screens', () => {
  assert.match(source, /<header className="cp-page-heading">/)
  assert.match(source, /<div className="cp-page-actions">/)
  assert.match(source, /onClick=\{refreshDashboard\}/)
  assert.match(source, /onClick=\{exportData\}/)
  assert.match(styles, /\.cp-page-heading \{ flex-wrap: wrap; \}/)
  assert.match(styles, /\.cp-page-actions \{[^}]*flex-wrap: wrap/)
  assert.match(styles, /\.cp-action \{[^}]*min-height: 44px/)
})
