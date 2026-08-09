import fs from 'node:fs'
import path from 'node:path'

import { expect, test } from '@playwright/test'

const SANITIZER_PATH = [
  path.resolve(
    process.cwd(),
    '../changepreneurship-enhanced/src/lib/sanitize.js',
  ),
  '/workspace/changepreneurship-enhanced/src/lib/sanitize.js',
].find(candidate => fs.existsSync(candidate))
if (!SANITIZER_PATH) {
  throw new Error('Unable to locate the frontend insight sanitizer source')
}
const SANITIZER_SOURCE = fs
  .readFileSync(SANITIZER_PATH, 'utf8')
  .replace('export function sanitizeInsightHtml', 'function sanitizeInsightHtml')

test('@phase116 provider insight HTML is reduced to the explicit safe allowlist', async ({ page }) => {
  await page.setContent('<main id="result"></main>')

  const result = await page.evaluate((source) => {
    window.__insightXss = false
    const sanitize = Function(
      `${source}\nreturn sanitizeInsightHtml;`,
    )()
    const hostile = [
      '<img src=x onerror="window.__insightXss=true">',
      '<svg onload="window.__insightXss=true"><circle /></svg>',
      '<script>window.__insightXss=true</script>',
      '<a href="javascript:window.__insightXss=true">link</a>',
      '<b onclick="window.__insightXss=true" style="color:red">bold</b>',
      '<strong data-secret="provider-output">strong</strong>',
      '<span class="highlight green" onmouseover="window.__insightXss=true">safe</span>',
      '<span class="highlight green extra">not allowed</span>',
    ].join('')
    const sanitized = sanitize(hostile)
    const container = document.querySelector('#result')
    container.innerHTML = sanitized

    return {
      html: container.innerHTML,
      xss: window.__insightXss,
      forbiddenElements: container.querySelectorAll(
        'img,svg,script,a,iframe,object,embed',
      ).length,
      eventAttributes: container.querySelectorAll(
        '[onerror],[onload],[onclick],[onmouseover]',
      ).length,
      styledElements: container.querySelectorAll('[style]').length,
      allowedHighlight: container.querySelectorAll(
        'span.highlight.green',
      ).length,
      boldAttributes: container.querySelector('b')?.attributes.length,
      strongAttributes: container.querySelector('strong')?.attributes.length,
    }
  }, SANITIZER_SOURCE)

  expect(result.xss).toBe(false)
  expect(result.forbiddenElements).toBe(0)
  expect(result.eventAttributes).toBe(0)
  expect(result.styledElements).toBe(0)
  expect(result.allowedHighlight).toBe(1)
  expect(result.boldAttributes).toBe(0)
  expect(result.strongAttributes).toBe(0)
  expect(result.html).toContain('<b>bold</b>')
  expect(result.html).toContain('<strong>strong</strong>')
  expect(result.html).toContain('<span class="highlight green">safe</span>')
  expect(result.html).not.toContain('javascript:')
  expect(result.html).not.toContain('data-secret')
})
