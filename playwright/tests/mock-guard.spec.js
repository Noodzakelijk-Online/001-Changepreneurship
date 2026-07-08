// @ts-check
/**
 * Source guard for runtime-critical files.
 *
 * This is deliberately blunt. It keeps placeholders out of the live app path:
 * pages, dashboard widgets, routes, and integrations that users can actually
 * hit through the product.
 */
import { test, expect } from '@playwright/test'
import fs from 'node:fs'

const ROOTS = [
  '/workspace/changepreneurship-enhanced/src/pages',
  '/workspace/changepreneurship-enhanced/src/components/dashboard',
  '/workspace/changepreneurship-enhanced/src/services',
  '/workspace/changepreneurship-backend/src/routes',
]

const EXTRA_FILES = [
  '/workspace/changepreneurship-enhanced/src/components/ExecutiveSummaryDashboard.jsx',
  '/workspace/changepreneurship-enhanced/src/contexts/AuthContext.jsx',
  '/workspace/changepreneurship-backend/src/services/micromentor_integration.py',
]

const IGNORED_PATTERNS = [
  /\/__tests__\//,
  /\.test\.[jt]sx?$/,
]

const BANNED = /\b(getMock|static_mentor|safe fallback|MVP stub|mock_user|fake_user|example_user|test@example\.com)\b/i

function walk(dir) {
  if (!fs.existsSync(dir)) return []
  const entries = fs.readdirSync(dir, { withFileTypes: true })
  return entries.flatMap(entry => {
    const full = `${dir}/${entry.name}`
    if (entry.isDirectory()) return walk(full)
    return full
  })
}

test('@guard runtime source files do not contain placeholder data markers', async () => {
  const files = [
    ...ROOTS.flatMap(walk),
    ...EXTRA_FILES.filter(file => fs.existsSync(file)),
  ].filter(file => /\.(jsx?|py)$/.test(file))
   .filter(file => !IGNORED_PATTERNS.some(pattern => pattern.test(file)))

  const offenders = []
  for (const file of files) {
    const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/)
    lines.forEach((line, index) => {
      if (BANNED.test(line)) {
        offenders.push(`${file}:${index + 1}: ${line.trim()}`)
      }
    })
  }

  expect(offenders, offenders.join('\n')).toEqual([])
})
