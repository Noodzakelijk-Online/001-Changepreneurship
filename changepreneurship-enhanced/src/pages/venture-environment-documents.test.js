import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./VentureEnvironmentPage.jsx', import.meta.url), 'utf8')
const viewer = readFileSync(new URL('../components/phase6/PitchDeckViewer.jsx', import.meta.url), 'utf8')
const { messages } = await import('../i18n.js')

test('venture workspace loads and displays owner-scoped generated Phase 6 drafts', () => {
  assert.match(source, /apiService\.request\('\/v1\/phase6\/documents'\)/)
  assert.match(source, /\['documents', `Generated documents/)
  assert.match(source, /data-testid="phase6-generated-documents"/)
  assert.match(source, /data-testid={`generated-document-\$\{document\.document_type\}`}/)
  assert.match(source, /Draft for founder review/)
  assert.match(source, /Source: \{item\.source\}/)
})

test('stale drafts explain their source change and financial projections do not imply unsupported forecasts', () => {
  assert.match(source, /Source inputs changed after this draft was generated/)
  assert.match(source, /section\.projection/)
  assert.match(source, /\(content\.warnings \|\| \[\]\)/)
})

test('audience export is disabled and visibly marked stale when any source document changes', () => {
  assert.match(source, /isAudienceDocumentStale\(generatedAudience, documents\)/)
  assert.match(source, /status: audienceDraftStale \? 'STALE' : 'GENERATED'/)
  assert.match(source, /if \(!generatedAudience \|\| audienceDraftStale\) return/)
  assert.match(source, /disabled=\{audienceDraftStale\}/)
  assert.match(source, /Source documents changed or are no longer available/)
})

test('pitch deck viewer has accessible slide navigation, honest provenance, and localized copy', () => {
  assert.match(source, /<PitchDeckViewer document=\{document\} \/>/)
  assert.match(viewer, /role="tablist"/)
  assert.match(viewer, /aria-selected=\{selected\}/)
  assert.match(viewer, /aria-controls="pitch-deck-slide-preview"/)
  assert.match(viewer, /role="tabpanel"/)
  assert.match(viewer, /event\.key === 'ArrowRight'/)
  assert.match(viewer, /slide\.subtitle_key \? t\(slide\.subtitle_key\)/)
  for (const locale of ['en', 'nl']) {
    for (const key of [
      'phase6.pitchDeck.viewer',
      'phase6.pitchDeck.draft',
      'phase6.pitchDeck.slideCount',
      'phase6.pitchDeck.slideNavigation',
      'phase6.pitchDeck.notProvided',
      'phase6.pitchDeck.subtitle.overview',
      'phase6.pitchDeck.field.ventureSummary',
      'phase6.pitchDeck.field.next90Days',
    ]) assert.equal(typeof messages[locale][key], 'string', `${locale} is missing ${key}`)
  }
})
