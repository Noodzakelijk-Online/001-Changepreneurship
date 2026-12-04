/** Presentation only: edges come from the owner-scoped server graph. */
export const MATRIX_DOMAINS = {
  foundation: ['Foundation', 'Fundament'], governance: ['Governance', 'Besturing'], market: ['Market system', 'Marktsysteem'],
  strategy: ['Strategy', 'Strategie'], value: ['Value architecture', 'Waardearchitectuur'], access: ['Market access', 'Markttoegang'],
  operations: ['Operations', 'Uitvoering'], enablers: ['Enablers', 'Middelen'], viability: ['Viability', 'Levensvatbaarheid'],
  assurance: ['Assurance', 'Waarborgen'], evolution: ['Evolution', 'Ontwikkeling'],
}
export const matrixDomainLabel = (domain, locale) => MATRIX_DOMAINS[domain]?.[locale === 'nl' ? 1 : 0] || domain
export const matrixRelationLabel = (type, locale) => ({ depends_on: ['Depends on', 'Is afhankelijk van'], informed_by: ['Informed by', 'Gebruikt informatie uit'], conflicts_with: ['Conflicts with', 'Gemeld conflict met'] })[type]?.[locale === 'nl' ? 1 : 0] || type
export function isVentureGraph(value) {
  if (!value || value.schema_version !== 1 || value.launch_authorized !== false || !Array.isArray(value.nodes) || !value.nodes.length || !Array.isArray(value.edges)) return false
  const ids = new Set(value.nodes.map(node => node?.id))
  return ids.size === value.nodes.length && value.nodes.every(node => node && typeof node.id === 'string' && typeof node.title === 'string' && typeof node.domain === 'string' && typeof node.outcome === 'string')
    && value.edges.every(edge => edge && typeof edge.id === 'string' && ids.has(edge.source) && typeof edge.target === 'string'
      && ['canonical', 'declared'].includes(edge.origin) && ['depends_on', 'informed_by', 'conflicts_with'].includes(edge.type)
      && (edge.origin === 'canonical' ? edge.status === 'defined' : ['current', 'needs_review'].includes(edge.status))) && new Set(value.edges.map(edge => edge.id)).size === value.edges.length
}
export function matrixContext(graph, selectedId, { scope = 'context', type = 'all', origin = 'all', domain = 'all' } = {}) {
  const edges = graph.edges.filter(edge => (type === 'all' || edge.type === type) && (origin === 'all' || edge.origin === origin))
  const related = edges.filter(edge => edge.source === selectedId || edge.target === selectedId)
  const ids = new Set([selectedId, ...related.flatMap(edge => [edge.source, edge.target])])
  const nodes = scope === 'system' ? graph.nodes.filter(node => domain === 'all' || node.domain === domain) : graph.nodes.filter(node => ids.has(node.id))
  const visibleIds = new Set(nodes.map(node => node.id))
  return { nodes, edges: scope === 'system' ? edges.filter(edge => visibleIds.has(edge.source) && (visibleIds.has(edge.target) || !graph.nodes.some(node => node.id === edge.target))) : related }
}
export function matrixLayout(view, selectedId, scope) {
  const width = 210, height = 76, positions = new Map(), groups = []
  if (scope === 'system') {
    const domains = [...new Set(view.nodes.map(node => node.domain))]
    let rowTop = 24
    for (let row = 0; row < Math.ceil(domains.length / 3); row++) {
      const rowDomains = domains.slice(row * 3, row * 3 + 3)
      const rowHeight = Math.max(...rowDomains.map(domain => 58 + Math.ceil(view.nodes.filter(node => node.domain === domain).length / 2) * 100))
      rowDomains.forEach((domain, col) => {
        const nodes = view.nodes.filter(node => node.domain === domain), x = 24 + col * 480
        groups.push({ id: domain, x, y: rowTop, width: 456, height: rowHeight - 16, domain })
        nodes.forEach((node, index) => positions.set(node.id, { x: x + 12 + index % 2 * 222, y: rowTop + 45 + Math.floor(index / 2) * 100, width, height }))
      })
      rowTop += rowHeight + 12
    }
    return { positions, groups, width: 1464, height: rowTop + 12 }
  }
  const outgoing = new Set(view.edges.filter(edge => edge.source === selectedId).map(edge => edge.target))
  const left = view.nodes.filter(node => node.id !== selectedId && outgoing.has(node.id))
  const right = view.nodes.filter(node => node.id !== selectedId && !outgoing.has(node.id))
  const rows = Math.max(left.length, right.length, 1), worldHeight = Math.max(440, rows * 104 + 130)
  groups.push({ id: 'basis', label: 'References / basis', x: 20, y: 24, width: 246, height: worldHeight - 48 }, { id: 'impact', label: 'Referenced by / impact', x: 650, y: 24, width: 246, height: worldHeight - 48 })
  left.forEach((node, index) => positions.set(node.id, { x: 38, y: 80 + index * 104, width, height }))
  right.forEach((node, index) => positions.set(node.id, { x: 668, y: 80 + index * 104, width, height }))
  positions.set(selectedId, { x: 353, y: worldHeight / 2 - 38, width, height })
  return { positions, groups, width: 920, height: worldHeight }
}
/** Repack the complete graph for the measured workspace, rather than scaling a fixed poster. */
export function workspaceMatrixLayout(view, viewport) {
  const width = Math.max(280, viewport.width - 32), availableHeight = Math.max(240, viewport.height - 32)
  const domains = [...new Set(view.nodes.map(node => node.domain))], gap = 12, inset = 8, heading = 24
  if (!domains.length) return { positions: new Map(), groups: [], width, height: availableHeight }
  const pack = (columns, cardHeight) => {
    const groupWidth = (width - gap * (columns - 1)) / columns
    const bottoms = Array(columns).fill(0), positions = new Map(), groups = []
    let narrowest = Infinity
    for (const domain of domains) {
      const nodes = view.nodes.filter(node => node.domain === domain)
      const nodeColumns = Math.min(nodes.length, groupWidth >= 590 ? 3 : 2)
      const nodeWidth = (groupWidth - inset * 2 - (nodeColumns - 1) * 6) / nodeColumns
      const rows = Math.ceil(nodes.length / nodeColumns)
      const height = heading + rows * cardHeight + (rows - 1) * 6 + inset
      const column = bottoms.indexOf(Math.min(...bottoms)), x = column * (groupWidth + gap), y = bottoms[column]
      groups.push({ id: domain, domain, x, y, width: groupWidth, height })
      nodes.forEach((node, index) => positions.set(node.id, {
        x: x + inset + index % nodeColumns * (nodeWidth + 6), y: y + heading + Math.floor(index / nodeColumns) * (cardHeight + 6),
        width: nodeWidth, height: cardHeight,
      }))
      bottoms[column] += height + gap
      narrowest = Math.min(narrowest, nodeWidth)
    }
    const height = Math.max(...bottoms) - gap, fit = Math.min(1, availableHeight / height)
    return { positions, groups, width, height, score: Math.min(narrowest / 185, cardHeight / 82) * fit ** 3 }
  }
  let best = null
  for (let columns = 1; columns <= Math.min(6, domains.length); columns++) {
    if ((width - gap * (columns - 1)) / columns < 190) continue
    let low = 44, high = Math.max(124, availableHeight)
    for (let step = 0; step < 12; step++) {
      const middle = (low + high) / 2
      if (pack(columns, middle).height <= availableHeight) low = middle
      else high = middle
    }
    const candidate = pack(columns, low)
    if (!best || candidate.score > best.score) best = candidate
  }
  return best || pack(1, 44)
}
export function fitMatrix(layout, viewport) {
  const scale = Math.min(1.15, Math.max(.2, Math.min((viewport.width - 40) / layout.width, (viewport.height - 40) / layout.height)))
  return { scale, x: (viewport.width - layout.width * scale) / 2, y: (viewport.height - layout.height * scale) / 2 }
}
export function matrixEdgePath(from, to) {
  if (!from || !to) return null
  if (Math.abs(to.x - from.x) < Math.min(from.width, to.width) / 2) {
    const down = to.y > from.y, x1 = from.x + from.width / 2, x2 = to.x + to.width / 2
    const y1 = from.y + (down ? from.height : 0), y2 = to.y + (down ? 0 : to.height)
    const middle = (y1 + y2) / 2
    return `M ${x1} ${y1} C ${x1} ${middle}, ${x2} ${middle}, ${x2} ${y2}`
  }
  const forward = to.x > from.x
  const x1 = from.x + (forward ? from.width : 0), x2 = to.x + (forward ? 0 : to.width)
  const y1 = from.y + from.height / 2, y2 = to.y + to.height / 2
  const bend = Math.max(8, Math.min(100, Math.abs(x2 - x1) * .45))
  return `M ${x1} ${y1} C ${x1 + (forward ? bend : -bend)} ${y1}, ${x2 + (forward ? -bend : bend)} ${y2}, ${x2} ${y2}`
}
