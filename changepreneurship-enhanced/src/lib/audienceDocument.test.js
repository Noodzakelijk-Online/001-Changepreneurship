import test from 'node:test'
import assert from 'node:assert/strict'
import {
  AUDIENCE_DOCUMENT_TARGETS,
  audienceDocumentMarkdown,
  generateAudienceDocument,
  isAudienceDocumentStale,
} from './audienceDocument.js'

const docs = [
  {
    id: 12,
    document_type: 'PITCH_DECK',
    source_version: 'phase6-v1',
    status: 'GENERATED',
    document_content: {
      title: 'Aster',
      sections: [
        { key: 'venture', title: 'Venture', items: [
          { label: 'Summary', value: 'A founder-entered summary', source: 'Phase 6' },
          { label: 'Target customer', value: null, source: 'Phase 6' },
        ] },
        { key: 'business_model', title: 'Business model', items: [
          { label: 'Revenue model', value: 'Direct sales', source: 'Phase 6' },
        ] },
        { key: 'execution', title: 'Execution', items: [
          { label: 'Launch milestones', value: 'Pilot', source: 'Phase 6' },
        ] },
      ],
    },
  },
  {
    id: 13,
    document_type: 'FINANCIAL_MODEL',
    source_version: 'phase6-v1',
    status: 'GENERATED',
    document_content: {
      sections: [{
        key: 'structured_projection',
        title: 'Structured projection',
        projection: { status: 'NOT_PROVIDED' },
      }],
    },
  },
  {
    id: 14,
    document_type: 'SOP',
    source_version: 'phase6-v1',
    status: 'GENERATED',
    document_content: {
      sections: [{ key: 'operating_setup', title: 'Operating setup', items: [
        { label: 'Key processes', value: 'Weekly review', source: 'Phase 6' },
      ] }],
    },
  },
]

test('supports each requested audience with real source-backed sections', () => {
  assert.equal(AUDIENCE_DOCUMENT_TARGETS.length, 6)
  for (const { value } of AUDIENCE_DOCUMENT_TARGETS) {
    const generated = generateAudienceDocument(docs, { target: value })
    assert.equal(generated.review_status, 'DRAFT_FOR_FOUNDER_REVIEW')
    assert.ok(generated.sections.length > 0, value)
    assert.equal(generated.source_documents.length, 3)
  }
})

test('removes empty source fields and keeps available projection values', () => {
  const generated = generateAudienceDocument(docs, { target: 'INVESTOR_PITCH_DECK' })
  const venture = generated.sections.find(section => section.key === 'venture')
  assert.deepEqual(venture.items.map(item => item.label), ['Summary'])
  assert.deepEqual(generated.sections.find(section => section.key === 'structured_projection').projection, { status: 'NOT_PROVIDED' })
  assert.match(generated.warnings.join(' '), /not an investment offer/)
})

test('branding modes are metadata-only, bounded, and no-branding omits brand values', () => {
  const plain = generateAudienceDocument(docs, {
    target: 'PARTNER_PROPOSAL', branding: 'NO_BRANDING', brandName: 'Should not appear',
  })
  assert.equal(plain.brand_name, '')
  assert.equal(plain.brand_label, '')

  const coBranded = generateAudienceDocument(docs, {
    target: 'PARTNER_PROPOSAL', branding: 'CO_BRANDED', brandName: '  Acme  ',
  })
  assert.equal(coBranded.brand_label, 'Prepared with Acme')

  const whiteLabel = generateAudienceDocument(docs, {
    target: 'MENTOR_BRIEF', branding: 'WHITE_LABEL', brandName: 'X'.repeat(200),
  })
  assert.equal(whiteLabel.brand_name.length, 120)
  assert.equal(whiteLabel.brand_label, `Prepared for ${'X'.repeat(120)}`)
})

test('rejects unsupported targets, branding modes, and stale-only inputs', () => {
  assert.throws(() => generateAudienceDocument(docs, { target: 'UNKNOWN' }), /supported document audience/)
  assert.throws(() => generateAudienceDocument(docs, { target: 'MENTOR_BRIEF', branding: 'LOGO_UPLOAD' }), /supported branding mode/)
  assert.throws(() => generateAudienceDocument(docs.map(document => ({ ...document, status: 'STALE' })), { target: 'MENTOR_BRIEF' }), /current Phase 6/)
})

test('markdown export preserves source provenance and includes review caveats', () => {
  const generated = generateAudienceDocument(docs, { target: 'BANK_BUSINESS_PLAN' })
  const markdown = audienceDocumentMarkdown(generated)
  assert.match(markdown, /Bank business plan/)
  assert.match(markdown, /Source: Phase 6/)
  assert.match(markdown, /not a loan application/)
})

test('audience drafts become stale when a source is missing, stale, or has a changed type or version', () => {
  const draft = generateAudienceDocument(docs, { target: 'MENTOR_BRIEF' })
  assert.equal(isAudienceDocumentStale(draft, docs), false)
  assert.equal(isAudienceDocumentStale(draft, docs.slice(1)), true)
  assert.equal(isAudienceDocumentStale(draft, docs.map(document =>
    document.id === 12 ? { ...document, status: 'STALE' } : document,
  )), true)
  assert.equal(isAudienceDocumentStale(draft, docs.map(document =>
    document.id === 12 ? { ...document, source_version: 'phase6-v2' } : document,
  )), true)
  assert.equal(isAudienceDocumentStale(draft, docs.map(document =>
    document.id === 12 ? { ...document, document_type: 'SOP' } : document,
  )), true)
  assert.equal(isAudienceDocumentStale({ ...draft, source_documents: [] }, docs), true)
})
