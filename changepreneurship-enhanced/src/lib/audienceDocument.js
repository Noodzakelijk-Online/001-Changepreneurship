const TARGETS = {
  MENTOR_BRIEF: {
    label: 'Mentor brief',
    purpose: 'A concise briefing to help a mentor understand the venture, its current assumptions, and where guidance would be useful.',
    sections: ['venture', 'market_and_offer', 'business_model', 'execution', 'operating_setup', 'risk_controls', 'founder_roadmap'],
  },
  INVESTOR_PITCH_DECK: {
    label: 'Investor pitch deck',
    purpose: 'An investor-oriented narrative covering the venture, customers, offer, business model, execution plan, and available financial inputs.',
    sections: ['venture', 'market_and_offer', 'business_model', 'structured_projection', 'execution'],
    warning: 'This founder-input-based draft is not an investment offer, due diligence, or investor-validated forecast.',
  },
  BANK_BUSINESS_PLAN: {
    label: 'Bank business plan',
    purpose: 'A structured overview of the venture, operating plan, assumptions, cash information, and risks for discussion with a lender.',
    sections: ['venture', 'business_model', 'structured_projection', 'cash_and_controls', 'operating_setup', 'risk_controls'],
    warning: 'This draft is not a loan application, credit assessment, tax opinion, or lender-approved forecast.',
  },
  GRANT_PROPOSAL: {
    label: 'Grant proposal',
    purpose: 'A proposal-oriented summary of the venture, intended customers, planned activity, milestones, risks, and any available budget inputs.',
    sections: ['venture', 'market_and_offer', 'structured_projection', 'execution', 'risk_controls', 'founder_roadmap'],
    warning: 'No funder eligibility, impact measure, grant condition, or budget requirement is inferred; check the chosen programme rules.',
  },
  PARTNER_PROPOSAL: {
    label: 'Partner proposal',
    purpose: 'A collaboration briefing focused on the offer, potential fit, partnership assumptions, operating needs, and shared risks.',
    sections: ['venture', 'market_and_offer', 'execution', 'operating_setup', 'risk_controls'],
  },
  COFOUNDER_BRIEF: {
    label: 'Co-founder brief',
    purpose: 'A working brief for a prospective co-founder covering the venture direction, customer, business model, operations, risks, and roadmap.',
    sections: ['venture', 'market_and_offer', 'business_model', 'operating_setup', 'risk_controls', 'founder_roadmap'],
    warning: 'Roles, equity, ownership, and legal terms are not proposed or inferred by this draft.',
  },
}

const BRAND_MODES = new Set(['NO_BRANDING', 'CO_BRANDED', 'WHITE_LABEL'])

function hasValue(value) {
  return value !== null && value !== undefined && value !== '' &&
    !(Array.isArray(value) && value.length === 0) &&
    !(typeof value === 'object' && !Array.isArray(value) && Object.keys(value).length === 0)
}

function selectSections(documents, target) {
  const targetConfig = TARGETS[target]
  const byKey = new Map()
  for (const document of documents) {
    for (const section of document?.document_content?.sections || []) {
      if (!byKey.has(section.key)) byKey.set(section.key, section)
    }
  }

  return targetConfig.sections
    .map(key => byKey.get(key))
    .filter(Boolean)
    .map(section => ({
      ...section,
      items: Array.isArray(section.items)
        ? section.items.filter(item => hasValue(item.value))
        : section.items,
    }))
}

export function generateAudienceDocument(documents, { target, branding = 'NO_BRANDING', brandName = '' } = {}) {
  if (!TARGETS[target]) throw new Error('Choose a supported document audience.')
  if (!BRAND_MODES.has(branding)) throw new Error('Choose a supported branding mode.')

  const currentDocuments = Array.isArray(documents)
    ? documents.filter(document => document?.status !== 'STALE')
    : []
  if (!currentDocuments.length) throw new Error('Generate current Phase 6 source documents before creating an audience draft.')

  const config = TARGETS[target]
  const cleanedBrandName = String(brandName || '').trim().slice(0, 120)
  const sections = selectSections(currentDocuments, target)
  if (!sections.length) throw new Error('The selected audience has no available source material yet.')

  return {
    title: `${currentDocuments[0]?.document_content?.title || 'Venture'} — ${config.label}`,
    target,
    target_label: config.label,
    purpose: config.purpose,
    branding,
    brand_name: branding === 'NO_BRANDING' ? '' : cleanedBrandName,
    brand_label: branding === 'NO_BRANDING'
      ? ''
      : branding === 'CO_BRANDED'
        ? (cleanedBrandName ? `Prepared with ${cleanedBrandName}` : 'Co-branded draft')
        : (cleanedBrandName ? `Prepared for ${cleanedBrandName}` : 'White-label draft'),
    source_documents: currentDocuments.map(document => ({
      id: document.id,
      type: document.document_type,
      source_version: document.source_version,
    })),
    sections,
    warnings: [
      'Audience framing is assembled from saved founder inputs; it does not add verified facts or replace professional review.',
      ...(config.warning ? [config.warning] : []),
    ],
    review_status: 'DRAFT_FOR_FOUNDER_REVIEW',
  }
}

export function isAudienceDocumentStale(audienceDocument, currentDocuments) {
  const sources = audienceDocument?.source_documents
  if (!Array.isArray(sources) || sources.length === 0 || !Array.isArray(currentDocuments)) return true

  return sources.some(source => {
    const current = currentDocuments.find(document =>
      String(document?.id) === String(source?.id) && document?.document_type === source?.type,
    )
    return !current || current.status === 'STALE' || current.source_version !== source.source_version
  })
}

function displayValue(value) {
  return typeof value === 'string' ? value : JSON.stringify(value, null, 2)
}

export function audienceDocumentMarkdown(document) {
  const branding = document.brand_label ? `\n${document.brand_label}\n` : ''
  const sections = document.sections.map(section => {
    const content = Array.isArray(section.items)
      ? section.items.map(item => `- **${item.label}:** ${displayValue(item.value)}${item.source ? ` _(Source: ${item.source})_` : ''}`).join('\n')
      : section.projection
        ? `\n\`\`\`json\n${JSON.stringify(section.projection, null, 2)}\n\`\`\``
        : ''
    return `## ${section.title}\n\n${content || '_No source inputs available._'}`
  }).join('\n\n')

  return `# ${document.title}\n${branding}\n> ${document.purpose}\n\n${sections}\n\n## Review notes\n\n${document.warnings.map(warning => `- ${warning}`).join('\n')}\n`
}

export const AUDIENCE_DOCUMENT_TARGETS = Object.entries(TARGETS).map(([value, config]) => ({ value, label: config.label }))
