import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(
  new URL('./UnifiedDashboard.jsx', import.meta.url),
  'utf8',
)

test('dashboard header stacks and keeps both actions reachable on narrow screens', () => {
  assert.match(
    source,
    /flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between/,
  )
  assert.match(
    source,
    /grid w-full grid-cols-2 gap-2 sm:flex sm:w-auto sm:items-center sm:gap-3/,
  )
  assert.equal(
    source.match(/w-full border-gray-700[\s\S]*?sm:w-auto/g)?.length,
    2,
  )
  assert.match(source, /break-words text-xl[\s\S]*?sm:text-2xl/)
})
