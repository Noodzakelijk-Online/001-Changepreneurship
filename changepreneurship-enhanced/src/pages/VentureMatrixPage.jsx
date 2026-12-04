import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Link, useSearchParams } from 'react-router'
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, ArrowUpRight, GitBranch, List, Maximize2, Minus, Plus, RefreshCw, Search, SlidersHorizontal, X } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext.jsx'
import apiService from '../services/api'
import { fitMatrix, isVentureGraph, matrixContext, matrixDomainLabel, matrixEdgePath, workspaceMatrixLayout, matrixRelationLabel } from '../lib/ventureMatrix.js'
import './VentureMatrixPage.css'

function MatrixCanvas({ graph, selected, type, origin, domain, onSelect, locale, listView }) {
  const viewportRef = useRef(null), drag = useRef(null)
  const [viewport, setViewport] = useState({ width: 800, height: 650 })
  const [camera, setCamera] = useState(null)
  const view = useMemo(() => matrixContext(graph, selected, { scope: 'system', type, origin }), [graph, selected, type, origin])
  const layout = useMemo(() => workspaceMatrixLayout(view, viewport), [view, viewport])
  const frame = `${viewport.width}:${viewport.height}`
  const initial = { ...fitMatrix(layout, viewport), frame }, transform = camera?.frame === frame ? camera : initial
  const nl = locale === 'nl'
  useLayoutEffect(() => {
    const element = viewportRef.current
    if (!element) return undefined
    const measure = () => setViewport({ width: element.clientWidth, height: element.clientHeight })
    measure()
    const observer = new ResizeObserver(entries => {
      const { width, height } = entries[0].contentRect
      setViewport({ width, height })
    })
    if (viewportRef.current) observer.observe(viewportRef.current)
    return () => observer.disconnect()
  }, [])
  const zoom = factor => setCamera(current => {
    const before = current?.frame === frame ? current : initial, scale = Math.min(2, Math.max(.2, before.scale * factor))
    const ratio = scale / before.scale
    return { scale, frame, x: viewport.width / 2 - (viewport.width / 2 - before.x) * ratio, y: viewport.height / 2 - (viewport.height / 2 - before.y) * ratio }
  })
  const pan = (x, y) => setCamera({ ...transform, x: transform.x + x, y: transform.y + y })
  const relatedIds = new Set([selected, ...graph.edges.filter(edge => edge.source === selected || edge.target === selected).flatMap(edge => [edge.source, edge.target])])
  const visibleEdges = view.edges.filter(edge => layout.positions.has(edge.source) && layout.positions.has(edge.target))
  return <div className={'vm-canvas-wrap' + (listView ? ' vm-is-list' : '')}>
    <div className="vm-canvas" ref={viewportRef} aria-label={nl ? 'Interactieve venturekaart' : 'Interactive venture map'} onPointerDown={event => {
      if (event.button !== 0 || event.target.closest('button,a,select')) return
      drag.current = { x: event.clientX, y: event.clientY, camera: transform }
      event.currentTarget.setPointerCapture(event.pointerId)
    }} onPointerMove={event => {
      if (drag.current) setCamera({ ...drag.current.camera, x: drag.current.camera.x + event.clientX - drag.current.x, y: drag.current.camera.y + event.clientY - drag.current.y })
    }} onPointerUp={() => { drag.current = null }} onPointerCancel={() => { drag.current = null }}>

      <div className="vm-world" style={{ width: layout.width, height: layout.height, transform: `translate(${transform.x}px,${transform.y}px) scale(${transform.scale})` }}>
        {layout.groups.map(group => <div key={group.id} className="vm-domain-boundary" style={{ left: group.x, top: group.y, width: group.width, height: group.height }}><span>{group.domain ? matrixDomainLabel(group.domain, locale) : group.id === 'basis' ? (nl ? 'REFERENTIES / BASIS' : 'REFERENCES / BASIS') : (nl ? 'VERWIJZINGEN / IMPACT' : 'REFERENCED BY / IMPACT')}</span></div>)}
        <svg className="vm-edges" width={layout.width} height={layout.height} aria-hidden="true">
          <defs><marker id="vm-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="context-stroke" /></marker></defs>
          {visibleEdges.map(edge => <path key={edge.id} d={matrixEdgePath(layout.positions.get(edge.source), layout.positions.get(edge.target))} className={`vm-edge vm-edge-${edge.type} ${edge.source === selected || edge.target === selected ? 'is-connected' : ''} ${edge.origin === 'declared' ? 'is-declared' : ''}`} markerEnd="url(#vm-arrow)" />)}
        </svg>
        {view.nodes.map(node => {
          const position = layout.positions.get(node.id)
          return <button type="button" key={node.id} className={'vm-node' + (position.height < 64 ? ' is-compact' : '') + (node.id === selected ? ' is-selected' : '') + (relatedIds.has(node.id) ? ' is-related' : '') + (domain !== 'all' && node.domain !== domain && !relatedIds.has(node.id) ? ' is-muted' : '')} aria-pressed={node.id === selected} title={node.title} data-component-id={node.id} onClick={event => onSelect(node.id, event)} style={{ left: position.x, top: position.y, width: position.width, height: position.height, '--vm-card-lines': position.height >= 84 ? 3 : 2 }}><small>{matrixDomainLabel(node.domain, locale)} · {node.state?.maturity_level || (nl ? 'niet vastgelegd' : 'not recorded')}</small><strong>{node.title}</strong></button>
        })}
      </div>
    </div>
    <div className="vm-camera" aria-label={nl ? 'Kaartbediening' : 'Map controls'}>
      <button type="button" aria-label="Zoom in" onClick={() => zoom(1.2)}><Plus size={17} /></button><button type="button" aria-label="Zoom out" onClick={() => zoom(1 / 1.2)}><Minus size={17} /></button><button type="button" onClick={() => setCamera(null)}><Maximize2 size={15} />Fit</button>
      <button type="button" aria-label={nl ? 'Kaart naar links' : 'Pan left'} onClick={() => pan(-100, 0)}><ArrowLeft size={16} /></button><button type="button" aria-label={nl ? 'Kaart naar rechts' : 'Pan right'} onClick={() => pan(100, 0)}><ArrowRight size={16} /></button><button type="button" aria-label={nl ? 'Kaart omhoog' : 'Pan up'} onClick={() => pan(0, -100)}><ArrowUp size={16} /></button><button type="button" aria-label={nl ? 'Kaart omlaag' : 'Pan down'} onClick={() => pan(0, 100)}><ArrowDown size={16} /></button><span>{Math.round(transform.scale * 100)}%</span>
    </div>
    <div className="vm-adjacency"><h3>{nl ? 'Referentielijst' : 'Reference list'}</h3>{view.edges.length ? <ul>{view.edges.map(edge => <li key={edge.id}><button onClick={event => onSelect(edge.source, event)} type="button">{graph.nodes.find(node => node.id === edge.source)?.title}</button><span>{matrixRelationLabel(edge.type, locale)} · {edge.origin === 'canonical' ? (nl ? 'gedefinieerd' : 'defined') : edge.status}</span><button disabled={!graph.nodes.some(node => node.id === edge.target)} onClick={event => onSelect(edge.target, event)} type="button">{graph.nodes.find(node => node.id === edge.target)?.title || (nl ? 'Niet beschikbaar' : 'Unavailable')}</button></li>)}</ul> : <p>{nl ? 'Geen verbanden voor deze filters.' : 'No connections match these filters.'}</p>}</div>
    <footer className="vm-legend"><span><i />{nl ? 'Afhankelijk van' : 'Depends on'}</span><span><i className="vm-dashed" />{nl ? 'Informatie uit' : 'Informed by'}</span><span><i className="vm-dotted" />{nl ? 'Gemeld conflict' : 'Reported conflict'}</span><span className="vm-legend-note">{nl ? 'Pijl: component → referentie' : 'Arrow: component → reference'}</span></footer>
  </div>
}

function MatrixWorkspace() {
  const { locale } = useI18n(), nl = locale === 'nl'
  const [params, setParams] = useSearchParams()
  const [graph, setGraph] = useState(null), [error, setError] = useState(''), [loading, setLoading] = useState(true), [revision, setRevision] = useState(0)
  const [type, setType] = useState('all'), [origin, setOrigin] = useState('all'), [domain, setDomain] = useState('all')
  const [query, setQuery] = useState(''), [listView, setListView] = useState(false), [tab, setTab] = useState('references'), [trail, setTrail] = useState([])
  const [detailsOpen, setDetailsOpen] = useState(false), [toolbarHost, setToolbarHost] = useState(null)
  const lastTrigger = useRef(null), detailsRef = useRef(null)
  const restoreFocus = () => {
    const node = document.querySelector('.vm-node.is-selected')
    const target = lastTrigger.current?.isConnected ? lastTrigger.current : node?.getClientRects().length ? node : document.querySelector('.vm-picker select')
    target?.focus({ preventScroll: true })
  }
  const closeDetails = () => { setDetailsOpen(false); requestAnimationFrame(restoreFocus) }
  useEffect(() => {
    if (!detailsOpen) return undefined
    const frame = requestAnimationFrame(() => detailsRef.current?.querySelector('button')?.focus({ preventScroll: true }))
    const keydown = event => { if (event.key === 'Escape') { event.preventDefault(); setDetailsOpen(false); requestAnimationFrame(() => {
      const node = document.querySelector('.vm-node.is-selected')
      const target = lastTrigger.current?.isConnected ? lastTrigger.current : node?.getClientRects().length ? node : document.querySelector('.vm-picker select')
      target?.focus({ preventScroll: true })
    }) } }
    const outside = event => {
      if (event.target.closest('.vm-details-slot,.vm-node,.vm-picker,.vm-adjacency button,.vm-map-footnote button')) return
      setDetailsOpen(false)
    }
    document.addEventListener('keydown', keydown)
    document.addEventListener('click', outside)
    return () => { cancelAnimationFrame(frame); document.removeEventListener('keydown', keydown); document.removeEventListener('click', outside) }
  }, [detailsOpen])
  useEffect(() => { setToolbarHost(document.getElementById('matrix-workspace-toolbar')) }, [])
  useEffect(() => {
    const controller = new AbortController(), session = apiService.captureSession()
    apiService.get('/v1/venture-builder/graph', { signal: controller.signal }).then(response => {
      if (controller.signal.aborted || !apiService.isSessionCurrent(session)) return
      if (response.success && isVentureGraph(response.data)) { setGraph(response.data); setError('') }
      else setError(nl ? 'De verbanden konden niet worden geladen. Probeer opnieuw.' : 'The relationship map could not be loaded. Please retry.')
      setLoading(false)
    }).catch(() => { if (!controller.signal.aborted && apiService.isSessionCurrent(session)) { setError(nl ? 'De kaart is niet beschikbaar.' : 'The map is unavailable.'); setLoading(false) } })
    return () => controller.abort()
  }, [revision, nl])
  const selected = graph?.nodes.find(node => node.id === params.get('component')) || graph?.nodes[0]
  const select = id => {
    if (id === selected?.id || !graph.nodes.some(node => node.id === id)) return
    if (domain !== 'all' && graph.nodes.find(node => node.id === id)?.domain !== domain) setDomain('all')
    setTrail(current => [...current.slice(-3), selected.id]); setParams({ component: id }, { replace: true })
  }
  const openDetails = (id, event) => {
    select(id)
    if (event?.currentTarget) lastTrigger.current = event.currentTarget
    setDetailsOpen(true)
  }
  const refresh = () => { setLoading(true); setRevision(current => current + 1) }
  if (!graph) return <section className="vm-loading" aria-live="polite"><GitBranch size={30} /><h1>{nl ? 'Venturematrix' : 'Venture matrix'}</h1><p>{error || (nl ? 'Je systeem en verbanden laden…' : 'Loading your system and its relationships…')}</p>{error && <button className="cp-action" onClick={refresh} type="button">{nl ? 'Opnieuw proberen' : 'Try again'}</button>}</section>
  const domains = [...new Set(graph.nodes.map(node => node.domain))]
  const outgoing = graph.edges.filter(edge => edge.source === selected.id), incoming = graph.edges.filter(edge => edge.target === selected.id)
  const visible = graph.nodes.filter(node => (domain === 'all' || node.domain === domain) && node.title.toLowerCase().includes(query.toLowerCase()))
  const renderReferences = (edges, direction) => edges.length ? <ul>{edges.map(edge => {
    const target = graph.nodes.find(node => node.id === (direction === 'out' ? edge.target : edge.source))
    return <li key={edge.id}><button type="button" disabled={!target} onClick={() => target && select(target.id)}><small>{matrixRelationLabel(edge.type, locale)}</small><strong>{target?.title || (nl ? 'Niet beschikbare component' : 'Unavailable component')}</strong><span>{edge.origin === 'canonical' ? (nl ? 'Gedefinieerde afhankelijkheid' : 'Defined dependency') : (nl ? 'Opgeslagen verband' : 'Saved connection')}{edge.status === 'needs_review' ? (nl ? ' · herbeoordeling nodig' : ' · needs review') : ''}</span><ArrowUpRight size={14} aria-hidden="true" /></button>{edge.origin === 'declared' && edge.rationale && <p>{edge.rationale}</p>}</li>
  })}</ul> : <p className="vm-empty">{nl ? 'Geen verbanden vastgelegd.' : 'No connections recorded.'}</p>
  const toolbar = <div className="vm-commandbar">
    <h1>{nl ? 'Venturematrix' : 'Venture matrix'}</h1>
    <button type="button" className="vm-list-toggle" aria-pressed={listView} onClick={() => setListView(current => !current)}><List size={15} />{listView ? (nl ? 'Kaart' : 'Graph') : (nl ? 'Lijst' : 'List')}</button>
    <label className="vm-search"><Search size={15} /><input aria-label={nl ? 'Component zoeken' : 'Find component'} value={query} onChange={event => setQuery(event.target.value)} placeholder={nl ? 'Zoek component…' : 'Find component…'} /></label>
    <label className="vm-picker"><span className="sr-only">{nl ? 'Component kiezen' : 'Choose component'}</span><select value="" onChange={event => { if (event.target.value) openDetails(event.target.value, event) }}><option value="">{query ? `${visible.length} ${nl ? 'resultaten' : 'results'}` : (nl ? 'Spring naar component…' : 'Jump to component…')}</option>{domains.map(area => <optgroup key={area} label={matrixDomainLabel(area, locale)}>{visible.filter(node => node.domain === area).map(node => <option key={node.id} value={node.id}>{node.title}</option>)}</optgroup>)}</select></label>
    <details className="vm-filter-menu"><summary><SlidersHorizontal size={16} /><span>{nl ? 'Filters' : 'Filters'}</span>{(type !== 'all' || origin !== 'all') && <i />}</summary><div><label>{nl ? 'Verbanden' : 'Relationships'}<select value={type} onChange={event => setType(event.target.value)}><option value="all">{nl ? 'Alle typen' : 'All types'}</option>{['depends_on', 'informed_by', 'conflicts_with'].map(value => <option key={value} value={value}>{matrixRelationLabel(value, locale)}</option>)}</select></label><label>{nl ? 'Basis' : 'Basis'}<select value={origin} onChange={event => setOrigin(event.target.value)}><option value="all">{nl ? 'Architectuur + opgeslagen' : 'Architecture + saved'}</option><option value="canonical">{nl ? 'Alleen architectuur' : 'Architecture only'}</option><option value="declared">{nl ? 'Alleen opgeslagen' : 'Saved only'}</option></select></label></div></details>
    <button type="button" className="vm-refresh" aria-label={nl ? 'Vernieuwen' : 'Refresh'} onClick={refresh} disabled={loading}><RefreshCw size={16} className={loading ? 'animate-spin' : ''} /></button>
  </div>
  return <div className="vm-page vm-streamlined" data-testid="venture-matrix">
      {toolbarHost ? createPortal(toolbar, toolbarHost) : toolbar}
      {error && <p role="alert" className="vm-error">{error} {nl ? 'De vorige momentopname blijft zichtbaar.' : 'The previous snapshot remains visible.'}</p>}
      <nav className="vm-area-tabs" aria-label={nl ? 'Venturegebieden' : 'Venture areas'}><button type="button" aria-current={domain === 'all' ? 'true' : undefined} onClick={() => setDomain('all')}>{nl ? 'Alle gebieden' : 'All areas'}<span>{graph.nodes.length}</span></button>{domains.map(area => <button key={area} type="button" aria-current={domain === area ? 'true' : undefined} onClick={() => { select(graph.nodes.find(node => node.domain === area).id); setDomain(area); setQuery(''); setDetailsOpen(false) }}>{matrixDomainLabel(area, locale)}<span>{graph.nodes.filter(node => node.domain === area).length}</span></button>)}</nav>
      <div className="vm-workspace" data-details-open={detailsOpen || undefined}><section className="vm-map-section" aria-label={nl ? 'Verbandenkaart' : 'Reference map'}>
        <MatrixCanvas key={`${type}:${origin}`} graph={graph} selected={selected.id} type={type} origin={origin} domain={domain} onSelect={openDetails} locale={locale} listView={listView} />
        <footer className="vm-map-footnote"><button type="button" onClick={event => openDetails(selected.id, event)}><span>{matrixDomainLabel(selected.domain, locale)}</span><strong>{selected.title}</strong><ArrowUpRight size={13} /></button>{trail.length > 0 && <button type="button" className="vm-previous" onClick={() => { const id = trail.at(-1); setTrail(current => current.slice(0, -1)); setParams({ component: id }, { replace: true }); setDetailsOpen(false) }}><ArrowLeft size={13} />{nl ? 'Vorige' : 'Previous'}</button>}<span>{graph.nodes.length} {nl ? 'componenten' : 'components'} · {graph.edges.filter(edge => edge.origin === 'canonical').length} {nl ? 'afhankelijkheden' : 'dependencies'} · {graph.edges.filter(edge => edge.origin === 'declared').length} {nl ? 'opgeslagen verbanden' : 'saved connections'}</span></footer>
      </section>
      {detailsOpen && <div className="vm-details-slot"><div className="vm-component-card" role="dialog" aria-modal="false" aria-label={nl ? 'Componentdetails' : 'Component details'} ref={detailsRef}>
      <section className="vm-inspector"><header><span>{matrixDomainLabel(selected.domain, locale)}</span><button type="button" aria-label={nl ? 'Details sluiten' : 'Close details'} onClick={closeDetails}><X size={18} /></button></header><div className="vm-inspector-heading"><h2>{selected.title}</h2><p>{selected.outcome}</p></div><div className="vm-inspector-tabs"><button type="button" aria-pressed={tab === 'references'} onClick={() => setTab('references')}>{nl ? 'Referenties' : 'References'} <span>{incoming.length + outgoing.length}</span></button><button type="button" aria-pressed={tab === 'details'} onClick={() => setTab('details')}>{nl ? 'Gegevens' : 'Details'}</button></div><div className="vm-inspector-body">{tab === 'references' ? <><h3>{nl ? 'Verwijst naar' : 'References'} <span>{outgoing.length}</span></h3>{renderReferences(outgoing, 'out')}<h3>{nl ? 'Wordt gebruikt door' : 'Referenced by'} <span>{incoming.length}</span></h3>{renderReferences(incoming, 'in')}</> : <dl className="vm-facts"><dt>{nl ? 'Huidige situatie' : 'Current state'}</dt><dd>{selected.state?.current_state || (nl ? 'Nog niet vastgelegd.' : 'Not recorded yet.')}</dd><dt>{nl ? 'Verantwoordelijke' : 'Accountable owner'}</dt><dd>{selected.state?.accountable_owner || (nl ? 'Niet toegewezen' : 'Not assigned')}</dd><dt>{nl ? 'Ontwikkeling' : 'Maturity'}</dt><dd>{selected.state?.maturity_level || (nl ? 'Niet vastgelegd' : 'Not recorded')}</dd></dl>}</div><footer><Link className="vm-open-component" to={'/venture-builder?component=' + encodeURIComponent(selected.id)}>{nl ? 'Open component & acties' : 'Open component & actions'}<ArrowUpRight size={16} /></Link><p>{nl ? 'Verbanden tonen geen gevalideerde gereedheid aan.' : 'Connections do not establish validated readiness.'}</p></footer></section>
      </div></div>}
      </div>
    </div>
}
export default function VentureMatrixPage() {
  const { user } = useAuth()
  return <MatrixWorkspace key={`${user?.id}:${apiService.captureSession().generation}`} />
}
